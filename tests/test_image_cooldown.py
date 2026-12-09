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
