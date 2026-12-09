"""Zero-credit "Lower Priority" models are given only to accounts marked as plan owner."""

import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from src.core.account_tiers import account_can_use_model, requires_plan_owner
from src.core.database import Database
from src.core.models import Token
from src.services.load_balancer import LoadBalancer

LOWER = "veo-3.1-lite-lower-priority-4s-landscape"
PAID = "veo-3.1-lite-4s-landscape"
ULTRA = "PAYGATE_TIER_TWO"
PRO = "PAYGATE_TIER_ONE"


def _token(token_id, plan_owner, tier=ULTRA):
    return SimpleNamespace(
        id=token_id, email=f"u{token_id}@example.com", user_paygate_tier=tier, plan_owner=plan_owner,
        image_enabled=True, video_enabled=True, credits=100, image_concurrency=-1, video_concurrency=-1,
    )


def _balancer(tokens):
    manager = MagicMock()
    manager.get_active_tokens = AsyncMock(return_value=tokens)
    manager.ensure_valid_token = AsyncMock(side_effect=lambda token: token)
    manager.needs_at_refresh = MagicMock(return_value=False)
    balancer = LoadBalancer(manager)
    balancer._check_extension_route = AsyncMock(return_value=(True, ""))
    return balancer


class RuleTests(unittest.TestCase):
    def test_only_the_zero_credit_models_need_a_plan_owner(self):
        self.assertTrue(requires_plan_owner(LOWER))
        self.assertTrue(requires_plan_owner("veo-3.1-lite-lower-priority-i2v-6s-portrait"))
        self.assertTrue(requires_plan_owner("veo_3_1_t2v_lite_4s_low_priority"))
        self.assertFalse(requires_plan_owner(PAID))
        self.assertFalse(requires_plan_owner("omni-1.2-flash-8s-landscape"))
        self.assertFalse(requires_plan_owner(None))

    def test_the_flag_decides_and_the_tier_does_not(self):
        self.assertFalse(account_can_use_model(LOWER, ULTRA, False))
        self.assertTrue(account_can_use_model(LOWER, ULTRA, True))
        self.assertTrue(account_can_use_model(LOWER, PRO, True))
        # An unflagged account is still fine for every other model
        self.assertTrue(account_can_use_model(PAID, PRO, False))
        # The tier rules still apply on top
        self.assertFalse(account_can_use_model("gemini-3.0-pro-image-landscape-4k", PRO, True))


class SelectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_zero_credit_model_goes_only_to_the_owner(self):
        balancer = _balancer([_token(1, False), _token(2, True), _token(3, False)])
        for _ in range(20):
            chosen = await balancer.select_token(for_video_generation=True, model=LOWER)
            self.assertEqual(chosen.id, 2)

    async def test_other_models_still_use_every_account(self):
        balancer = _balancer([_token(1, False), _token(2, True), _token(3, False)])
        seen = set()
        for _ in range(60):
            seen.add((await balancer.select_token(for_video_generation=True, model=PAID)).id)
        self.assertEqual(seen, {1, 2, 3})

    async def test_without_an_owner_the_reason_names_the_flag(self):
        balancer = _balancer([_token(1, False), _token(2, False)])
        self.assertIsNone(await balancer.select_token(for_video_generation=True, model=LOWER))
        reason = await balancer.get_unavailable_reason(for_video_generation=True, model=LOWER)
        self.assertIn("付费主号", reason)
        self.assertIn(LOWER, reason)

    async def test_a_disabled_owner_does_not_make_the_others_eligible(self):
        owner = _token(2, True)
        owner.video_enabled = False
        balancer = _balancer([_token(1, False), owner])
        self.assertIsNone(await balancer.select_token(for_video_generation=True, model=LOWER))


class StorageTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.db = Database(db_path=f"{self._temp.name}/flow.db")
        await self.db.init_db()

    async def asyncTearDown(self):
        self._temp.cleanup()

    async def test_new_accounts_are_not_owners_and_the_flag_round_trips(self):
        token_id = await self.db.add_token(Token(st="s", at="a", email="a@example.com", name="a"))
        self.assertFalse((await self.db.get_token(token_id)).plan_owner)
        await self.db.update_token(token_id, plan_owner=True)
        self.assertTrue((await self.db.get_token(token_id)).plan_owner)
        row = (await self.db.get_all_tokens_with_stats())[0]
        self.assertTrue(row["plan_owner"])
        saved = await self.db.add_token(Token(st="s2", at="a2", email="b@example.com", name="b", plan_owner=True))
        self.assertTrue((await self.db.get_token(saved)).plan_owner)

    async def test_adding_the_column_marks_nobody_and_never_touches_a_flag_set_by_hand(self):
        ultra = await self.db.add_token(Token(st="s1", at="a1", email="u@example.com", name="u", user_paygate_tier=ULTRA))
        pro = await self.db.add_token(Token(st="s2", at="a2", email="p@example.com", name="p", user_paygate_tier=PRO))
        async with self.db._connect(write=True) as conn:
            await conn.execute("ALTER TABLE tokens DROP COLUMN plan_owner")
            await conn.commit()
        await self.db.check_and_migrate_db()
        # Only the person who pays the plan knows who the owner is: the tier says nothing about it
        self.assertFalse((await self.db.get_token(ultra)).plan_owner)
        self.assertFalse((await self.db.get_token(pro)).plan_owner)
        await self.db.update_token(ultra, plan_owner=True)
        await self.db.check_and_migrate_db()
        self.assertTrue((await self.db.get_token(ultra)).plan_owner)

    async def test_the_account_update_path_sets_and_clears_the_flag_and_leaves_it_alone_when_absent(self):
        from src.services.token_manager import TokenManager

        manager = TokenManager(self.db, MagicMock())
        token_id = await self.db.add_token(Token(st="s", at="a", email="a@example.com", name="a"))
        await manager.update_token(token_id, plan_owner=True)
        self.assertTrue((await self.db.get_token(token_id)).plan_owner)
        await manager.update_token(token_id, remark="edited")
        self.assertTrue((await self.db.get_token(token_id)).plan_owner)
        await manager.update_token(token_id, plan_owner=False)
        self.assertFalse((await self.db.get_token(token_id)).plan_owner)


if __name__ == "__main__":
    unittest.main()
