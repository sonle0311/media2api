"""An account rests a random 5-10 s after each image it finishes before it is given the next one."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from src.services.concurrency_manager import ConcurrencyManager
from src.services.load_balancer import LoadBalancer


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _manager(clock, cooldown=(5.0, 10.0), draw=7.5):
    manager = ConcurrencyManager(image_cooldown_seconds=cooldown, clock=clock, uniform=lambda low, high: draw)
    return manager


async def _init(manager, image_limits):
    await manager.initialize([SimpleNamespace(id=i, image_concurrency=limit, video_concurrency=-1)
                              for i, limit in image_limits.items()])


class CooldownTests(unittest.IsolatedAsyncioTestCase):
    async def test_the_next_image_waits_until_the_random_pause_is_over(self):
        clock = FakeClock()
        manager = _manager(clock, draw=7.5)
        await _init(manager, {1: 2})
        self.assertTrue(await manager.acquire_image(1))
        self.assertTrue(await manager.can_use_image(1))          # still running: no pause yet
        await manager.release_image(1)                            # finished: the pause starts
        self.assertFalse(await manager.can_use_image(1))
        self.assertFalse(await manager.acquire_image(1))
        self.assertAlmostEqual(await manager.image_cooldown_remaining(1), 7.5)
        clock.now += 7.4
        self.assertFalse(await manager.acquire_image(1))
        clock.now += 0.2
        self.assertTrue(await manager.acquire_image(1))

    async def test_the_pause_is_drawn_from_the_configured_range(self):
        clock = FakeClock()
        seen = []
        manager = ConcurrencyManager(image_cooldown_seconds=(5, 10), clock=clock,
                                     uniform=lambda low, high: seen.append((low, high)) or low)
        await _init(manager, {1: 1})
        await manager.acquire_image(1)
        await manager.release_image(1)
        self.assertEqual(seen, [(5.0, 10.0)])

    async def test_an_account_without_a_limit_pauses_too_and_others_are_unaffected(self):
        clock = FakeClock()
        manager = _manager(clock)
        await _init(manager, {1: -1, 2: 2})
        await manager.acquire_image(1)
        await manager.release_image(1)
        self.assertFalse(await manager.can_use_image(1))
        self.assertTrue(await manager.can_use_image(2))
        self.assertTrue(await manager.acquire_image(2))

    async def test_two_images_finishing_close_together_do_not_shorten_the_pause(self):
        clock = FakeClock()
        draws = iter([9.0, 5.0])
        manager = ConcurrencyManager(image_cooldown_seconds=(5, 10), clock=clock, uniform=lambda low, high: next(draws))
        await _init(manager, {1: 2})
        await manager.acquire_image(1)
        await manager.acquire_image(1)
        await manager.release_image(1)             # pause until +9
        await manager.release_image(1)             # a 5 s draw must not shorten it
        self.assertAlmostEqual(await manager.image_cooldown_remaining(1), 9.0)

    async def test_off_by_default_and_when_the_range_is_zero(self):
        clock = FakeClock()
        for manager in (ConcurrencyManager(clock=clock), _manager(clock, cooldown=(0, 0))):
            await _init(manager, {1: 2})
            await manager.acquire_image(1)
            await manager.release_image(1)
            self.assertTrue(await manager.can_use_image(1))

    async def test_a_restart_or_a_removed_account_clears_the_pause(self):
        clock = FakeClock()
        manager = _manager(clock)
        await _init(manager, {1: 2})
        await manager.acquire_image(1)
        await manager.release_image(1)
        await _init(manager, {1: 2})
        self.assertTrue(await manager.can_use_image(1))
        await manager.acquire_image(1)
        await manager.release_image(1)
        await manager.remove_token(1)
        self.assertEqual(await manager.image_cooldown_remaining(1), 0.0)

    async def test_videos_are_not_paced(self):
        clock = FakeClock()
        manager = _manager(clock)
        await _init(manager, {1: 2})
        await manager.acquire_video(1)
        await manager.release_video(1)
        self.assertTrue(await manager.can_use_video(1))


class CrowdedTests(unittest.IsolatedAsyncioTestCase):
    """Too few accounts for the demand: the rest after each image or video widens from 5-10 s to 7-15 s."""

    def _manager(self, ranges, crowded=(7.0, 15.0), ratio=1.0, waiting=0, video=(5.0, 10.0)):
        manager = ConcurrencyManager(
            image_cooldown_seconds=(5.0, 10.0), video_cooldown_seconds=video,
            crowded_cooldown_seconds=crowded, crowded_ratio=ratio,
            clock=FakeClock(), uniform=lambda low, high: ranges.append((low, high)) or low)
        manager.set_waiting_probe(lambda kind: waiting)
        return manager

    async def _finish_one(self, manager, running, kind="image"):
        """`running` requests are in flight on account 1; one of them finishes."""
        acquire, release = (
            (manager.acquire_image, manager.release_image) if kind == "image"
            else (manager.acquire_video, manager.release_video)
        )
        for _ in range(running):
            await acquire(1)
        await release(1)

    async def test_more_requests_than_accounts_widen_the_rest(self):
        ranges = []
        manager = self._manager(ranges)
        await _init(manager, {1: 5, 2: 5})
        await self._finish_one(manager, 4)          # 3 still running, 2 accounts
        self.assertEqual(ranges, [(7.0, 15.0)])

    async def test_demand_within_the_accounts_keeps_the_normal_rest(self):
        ranges = []
        manager = self._manager(ranges)
        await _init(manager, {1: 5, 2: 5, 3: 5})
        await self._finish_one(manager, 3)          # 2 still running, 3 accounts
        self.assertEqual(ranges, [(5.0, 10.0)])

    async def test_requests_waiting_for_a_slot_count_as_demand(self):
        ranges = []
        manager = self._manager(ranges, waiting=3)
        await _init(manager, {1: 5, 2: 5})
        await self._finish_one(manager, 1)          # nothing running, but 3 wait for 2 accounts
        self.assertEqual(ranges, [(7.0, 15.0)])

    async def test_the_account_count_comes_from_the_accounts_able_to_make_images(self):
        ranges = []
        manager = self._manager(ranges)
        await _init(manager, {1: 5, 2: 5, 3: 5, 4: 5})
        manager.note_accounts("image", 1)           # the other three cannot make this kind of image
        await self._finish_one(manager, 3)          # 2 still running, one usable account
        self.assertEqual(ranges, [(7.0, 15.0)])

    async def test_the_ratio_moves_the_threshold(self):
        ranges = []
        manager = self._manager(ranges, ratio=2.0)
        await _init(manager, {1: 5, 2: 5})
        await self._finish_one(manager, 4)          # 3 outstanding, 2 accounts x 2 = 4
        self.assertEqual(ranges, [(5.0, 10.0)])

    async def test_the_wider_rest_is_never_shorter_than_the_normal_one(self):
        ranges = []
        manager = ConcurrencyManager(image_cooldown_seconds=(10.0, 20.0), crowded_cooldown_seconds=(7.0, 15.0),
                                     clock=FakeClock(), uniform=lambda low, high: ranges.append((low, high)) or low)
        await _init(manager, {1: 5})
        await self._finish_one(manager, 3)
        self.assertEqual(ranges, [(10.0, 20.0)])

    async def test_the_wider_rest_can_be_switched_off(self):
        ranges = []
        manager = self._manager(ranges, crowded=(0.0, 0.0))
        await _init(manager, {1: 5, 2: 5})
        await self._finish_one(manager, 4)
        self.assertEqual(ranges, [(5.0, 10.0)])

    async def test_a_failing_waiting_probe_does_not_break_a_release(self):
        ranges = []
        manager = self._manager(ranges)
        manager.set_waiting_probe(lambda kind: 1 / 0)
        await _init(manager, {1: 5, 2: 5})
        await self._finish_one(manager, 1)
        self.assertEqual(ranges, [(5.0, 10.0)])

    async def test_videos_rest_too_and_widen_on_their_own_demand(self):
        ranges = []
        manager = self._manager(ranges)
        await _init(manager, {1: 5, 2: 5})
        await self._finish_one(manager, 1, kind="video")      # 1 account-load, 2 accounts: normal rest
        self.assertEqual(ranges, [(5.0, 10.0)])
        self.assertFalse(await manager.can_use_video(1))
        self.assertTrue(await manager.can_use_image(1))       # an image is not held back by a video's rest
        self.assertAlmostEqual(await manager.video_cooldown_remaining(1), 5.0)
        ranges.clear()
        manager2 = self._manager(ranges)
        await _init(manager2, {1: 5, 2: 5})
        await self._finish_one(manager2, 4, kind="video")     # 3 still running, 2 accounts
        self.assertEqual(ranges, [(7.0, 15.0)])

    async def test_video_demand_does_not_widen_the_image_rest(self):
        ranges = []
        manager = self._manager(ranges)
        await _init(manager, {1: 9, 2: 9})
        for _ in range(6):
            await manager.acquire_video(1)                    # plenty of videos running
        await self._finish_one(manager, 1, kind="image")
        self.assertEqual(ranges, [(5.0, 10.0)])

    async def test_a_video_rest_is_blocked_until_it_is_over_and_then_released(self):
        clock = FakeClock()
        manager = ConcurrencyManager(video_cooldown_seconds=(5.0, 10.0), clock=clock, uniform=lambda low, high: 8.0)
        await _init(manager, {1: 2})
        self.assertTrue(await manager.acquire_video(1))
        await manager.release_video(1)
        self.assertFalse(await manager.acquire_video(1))
        clock.now += 8.1
        self.assertTrue(await manager.acquire_video(1))
        await manager.remove_token(1)
        self.assertEqual(await manager.video_cooldown_remaining(1), 0.0)

    async def test_the_load_balancer_reports_only_accounts_that_can_serve_the_request(self):
        manager = ConcurrencyManager()
        tokens = [SimpleNamespace(id=i, email=f"u{i}@example.com", user_paygate_tier="PAYGATE_TIER_TWO",
                                  image_enabled=image, video_enabled=video, credits=100, plan_owner=False,
                                  image_concurrency=2, video_concurrency=-1)
                  for i, image, video in ((1, True, True), (2, True, False), (3, False, True), (4, True, True))]
        await manager.initialize(tokens)
        token_manager = MagicMock()
        token_manager.get_active_tokens = AsyncMock(return_value=tokens)
        token_manager.ensure_valid_token = AsyncMock(side_effect=lambda token: token)
        token_manager.needs_at_refresh = MagicMock(return_value=False)
        balancer = LoadBalancer(token_manager, manager)
        balancer._check_extension_route = AsyncMock(return_value=(True, ""))
        await balancer.select_token(for_image_generation=True, model="gemini-3.1-flash-image-landscape")
        await balancer.select_token(for_video_generation=True, model="veo-3.1-lite-4s-landscape")
        self.assertEqual(manager._accounts, {"image": 3, "video": 3})


class SelectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_a_resting_account_is_skipped_for_one_that_is_ready(self):
        clock = FakeClock()
        concurrency = _manager(clock)
        await _init(concurrency, {1: 2, 2: 2})
        await concurrency.acquire_image(1)
        await concurrency.release_image(1)           # account 1 rests

        tokens = [SimpleNamespace(id=i, email=f"u{i}@example.com", user_paygate_tier="PAYGATE_TIER_TWO",
                                  image_enabled=True, video_enabled=True, credits=100,
                                  image_concurrency=2, video_concurrency=-1) for i in (1, 2)]
        manager = MagicMock()
        manager.get_active_tokens = AsyncMock(return_value=tokens)
        manager.ensure_valid_token = AsyncMock(side_effect=lambda token: token)
        manager.needs_at_refresh = MagicMock(return_value=False)
        balancer = LoadBalancer(manager, concurrency)
        balancer._check_extension_route = AsyncMock(return_value=(True, ""))
        for _ in range(10):
            chosen = await balancer.select_token(for_image_generation=True, reserve=True, model="gemini-3.1-flash-image-landscape")
            self.assertEqual(chosen.id, 2)
            await concurrency.release_image(2)
            clock.now += 0.01
            # account 2 now rests too: nobody is ready until the pause is over
            self.assertIsNone(await balancer.select_token(for_image_generation=True, reserve=True,
                                                           model="gemini-3.1-flash-image-landscape"))
            clock.now += 20
            # both are ready again; put 1 back to resting for the next round
            await concurrency.acquire_image(1)
            await concurrency.release_image(1)


if __name__ == "__main__":
    unittest.main()
