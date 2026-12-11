"""Concurrency manager for token-based rate limiting"""

import asyncio
import random
import time
from typing import Callable, Dict, Optional, Tuple
from ..core.logger import debug_logger


class ConcurrencyManager:
    """Manages concurrent request limits for each token"""

    def __init__(
        self,
        image_cooldown_seconds: Tuple[float, float] = (0.0, 0.0),
        clock: Callable[[], float] = time.monotonic,
        uniform: Callable[[float, float], float] = random.uniform,
        crowded_image_cooldown_seconds: Tuple[float, float] = (0.0, 0.0),
        crowded_ratio: float = 1.0,
    ):
        """Initialize concurrency manager.

        ``image_cooldown_seconds`` is the (min, max) pause an account takes after each image it finishes
        (successful or not) before it may start the next one; the pause is drawn at random from that range.
        (0, 0) turns the pause off.

        ``crowded_image_cooldown_seconds`` replaces it while the accounts are too few for the demand: more
        image requests are in flight or waiting for a slot than ``crowded_ratio`` times the number of
        accounts that can make images. The range is never shorter than the normal one; (0, 0) turns the
        wider pause off.
        """
        # token_id -> max concurrency limit (only stores >0 values, missing means unlimited)
        self._image_limits: Dict[int, int] = {}
        self._video_limits: Dict[int, int] = {}
        # token_id -> current in-flight requests
        self._image_inflight: Dict[int, int] = {}
        self._video_inflight: Dict[int, int] = {}
        low = max(0.0, float(image_cooldown_seconds[0]))
        self._image_cooldown = (low, max(low, float(image_cooldown_seconds[1])))
        crowded_low = max(0.0, float(crowded_image_cooldown_seconds[0]))
        self._crowded_cooldown = (crowded_low, max(crowded_low, float(crowded_image_cooldown_seconds[1])))
        self._crowded_ratio = max(0.0, float(crowded_ratio))
        # accounts able to make images, as last seen by the load balancer; None until it has looked
        self._image_accounts: Optional[int] = None
        # how many image requests wait for a slot (the admission queue); set by the generation handler
        self._waiting_images: Callable[[], int] = lambda: 0
        self._clock = clock
        self._uniform = uniform
        # token_id -> monotonic time before which the account starts no new image
        self._image_ready_at: Dict[int, float] = {}
        self._lock = asyncio.Lock()  # Protect concurrent access

    def note_image_accounts(self, count: int) -> None:
        """The load balancer reports how many accounts can make images for the request it is placing."""
        self._image_accounts = max(0, int(count))

    def set_waiting_probe(self, probe: Callable[[], int]) -> None:
        """``probe()`` returns the number of image requests waiting for a slot."""
        self._waiting_images = probe

    def _crowded_now(self) -> bool:
        """Caller holds the lock. True when image demand outstrips the accounts that can serve it."""
        high = self._crowded_cooldown[1]
        accounts = self._image_accounts if self._image_accounts is not None else len(self._image_inflight)
        if high <= 0 or accounts <= 0:
            return False
        try:
            waiting = max(0, int(self._waiting_images()))
        except Exception:
            waiting = 0
        demand = sum(self._image_inflight.values()) + waiting
        return demand > accounts * self._crowded_ratio

    def _next_image_pause(self) -> float:
        """Caller holds the lock. The pause an account takes after finishing an image."""
        low, high = self._image_cooldown
        if self._crowded_now():
            crowded_low, crowded_high = self._crowded_cooldown
            low, high = max(low, crowded_low), max(high, crowded_high)
        return self._uniform(low, high)

    def _image_cooling_down(self, token_id: int) -> bool:
        """Caller holds the lock."""
        return self._image_ready_at.get(token_id, 0.0) > self._clock()

    async def image_cooldown_remaining(self, token_id: int) -> float:
        """Seconds until the account may start another image (0 when it may now)."""
        async with self._lock:
            return max(0.0, self._image_ready_at.get(token_id, 0.0) - self._clock())

    async def initialize(self, tokens: list):
        """
        Initialize concurrency counters from token list

        Args:
            tokens: List of Token objects with image_concurrency and video_concurrency fields
        """
        async with self._lock:
            self._image_limits.clear()
            self._video_limits.clear()

            # 初始化时重置 in-flight，避免重启后带入脏状态
            self._image_inflight.clear()
            self._image_ready_at.clear()
            self._video_inflight.clear()

            for token in tokens:
                self._image_inflight[token.id] = 0
                self._video_inflight[token.id] = 0

                if token.image_concurrency and token.image_concurrency > 0:
                    self._image_limits[token.id] = token.image_concurrency
                if token.video_concurrency and token.video_concurrency > 0:
                    self._video_limits[token.id] = token.video_concurrency

            debug_logger.log_info(
                f"Concurrency manager initialized with {len(tokens)} tokens"
            )

    async def can_use_image(self, token_id: int) -> bool:
        """
        Check if token can be used for image generation

        Args:
            token_id: Token ID

        Returns:
            True if token has available image concurrency, False if concurrency is 0
        """
        async with self._lock:
            if self._image_cooling_down(token_id):
                return False
            limit = self._image_limits.get(token_id)
            # Missing limit means unlimited (-1)
            if limit is None:
                return True

            inflight = self._image_inflight.get(token_id, 0)
            if inflight >= limit:
                debug_logger.log_info(
                    f"Token {token_id} image concurrency exhausted (inflight: {inflight}/{limit})"
                )
                return False

            return True

    async def can_use_video(self, token_id: int) -> bool:
        """
        Check if token can be used for video generation

        Args:
            token_id: Token ID

        Returns:
            True if token has available video concurrency, False if concurrency is 0
        """
        async with self._lock:
            limit = self._video_limits.get(token_id)
            # Missing limit means unlimited (-1)
            if limit is None:
                return True

            inflight = self._video_inflight.get(token_id, 0)
            if inflight >= limit:
                debug_logger.log_info(
                    f"Token {token_id} video concurrency exhausted (inflight: {inflight}/{limit})"
                )
                return False

            return True

    async def acquire_image(self, token_id: int) -> bool:
        """
        Acquire image concurrency slot

        Args:
            token_id: Token ID

        Returns:
            True if acquired, False if not available
        """
        async with self._lock:
            if self._image_cooling_down(token_id):
                return False
            limit = self._image_limits.get(token_id)
            inflight = self._image_inflight.get(token_id, 0)

            if limit is not None and inflight >= limit:
                return False

            new_inflight = inflight + 1
            self._image_inflight[token_id] = new_inflight
            if limit is None:
                debug_logger.log_info(
                    f"Token {token_id} acquired image slot (inflight: {new_inflight}, limit: unlimited)"
                )
            else:
                debug_logger.log_info(
                    f"Token {token_id} acquired image slot (inflight: {new_inflight}/{limit})"
                )
            return True

    async def wait_acquire_image(
        self, token_id: int, timeout_seconds: float
    ) -> tuple[bool, int]:
        """等待获取图片硬并发槽位，避免请求在短暂竞争下直接失败。"""
        wait_started = time.monotonic()
        timeout_seconds = max(1.0, float(timeout_seconds or 1.0))
        deadline = wait_started + timeout_seconds

        while True:
            if await self.acquire_image(token_id):
                waited_ms = int((time.monotonic() - wait_started) * 1000)
                return True, waited_ms

            if time.monotonic() >= deadline:
                waited_ms = int((time.monotonic() - wait_started) * 1000)
                return False, waited_ms

            await asyncio.sleep(0.05)

    async def wait_acquire_video(
        self, token_id: int, timeout_seconds: float
    ) -> tuple[bool, int]:
        """等待获取视频硬并发槽位，避免请求在短暂竞争下直接失败。"""
        wait_started = time.monotonic()
        timeout_seconds = max(1.0, float(timeout_seconds or 1.0))
        deadline = wait_started + timeout_seconds

        while True:
            if await self.acquire_video(token_id):
                waited_ms = int((time.monotonic() - wait_started) * 1000)
                return True, waited_ms

            if time.monotonic() >= deadline:
                waited_ms = int((time.monotonic() - wait_started) * 1000)
                return False, waited_ms

            await asyncio.sleep(0.05)

    async def acquire_video(self, token_id: int) -> bool:
        """
        Acquire video concurrency slot

        Args:
            token_id: Token ID

        Returns:
            True if acquired, False if not available
        """
        async with self._lock:
            limit = self._video_limits.get(token_id)
            inflight = self._video_inflight.get(token_id, 0)

            if limit is not None and inflight >= limit:
                return False

            new_inflight = inflight + 1
            self._video_inflight[token_id] = new_inflight
            if limit is None:
                debug_logger.log_info(
                    f"Token {token_id} acquired video slot (inflight: {new_inflight}, limit: unlimited)"
                )
            else:
                debug_logger.log_info(
                    f"Token {token_id} acquired video slot (inflight: {new_inflight}/{limit})"
                )
            return True

    async def release_image(self, token_id: int):
        """
        Release image concurrency slot

        Args:
            token_id: Token ID
        """
        async with self._lock:
            inflight = self._image_inflight.get(token_id, 0)
            if inflight <= 0:
                self._image_inflight[token_id] = 0
                debug_logger.log_warning(
                    f"Token {token_id} release_image called with inflight=0"
                )
                return

            new_inflight = inflight - 1
            self._image_inflight[token_id] = new_inflight
            high = self._image_cooldown[1]
            if high > 0 or self._crowded_now():
                # one image finished: this account rests a random while before it starts the next
                ready_at = self._clock() + self._next_image_pause()
                self._image_ready_at[token_id] = max(self._image_ready_at.get(token_id, 0.0), ready_at)
            limit = self._image_limits.get(token_id)
            if limit is None:
                debug_logger.log_info(
                    f"Token {token_id} released image slot (inflight: {new_inflight}, limit: unlimited)"
                )
            else:
                debug_logger.log_info(
                    f"Token {token_id} released image slot (inflight: {new_inflight}/{limit})"
                )

    async def release_video(self, token_id: int):
        """
        Release video concurrency slot

        Args:
            token_id: Token ID
        """
        async with self._lock:
            inflight = self._video_inflight.get(token_id, 0)
            if inflight <= 0:
                self._video_inflight[token_id] = 0
                debug_logger.log_warning(
                    f"Token {token_id} release_video called with inflight=0"
                )
                return

            new_inflight = inflight - 1
            self._video_inflight[token_id] = new_inflight
            limit = self._video_limits.get(token_id)
            if limit is None:
                debug_logger.log_info(
                    f"Token {token_id} released video slot (inflight: {new_inflight}, limit: unlimited)"
                )
            else:
                debug_logger.log_info(
                    f"Token {token_id} released video slot (inflight: {new_inflight}/{limit})"
                )

    async def get_image_remaining(self, token_id: int) -> Optional[int]:
        """
        Get remaining image concurrency for token

        Args:
            token_id: Token ID

        Returns:
            Remaining count or None if no limit
        """
        async with self._lock:
            limit = self._image_limits.get(token_id)
            if limit is None:
                return None
            inflight = self._image_inflight.get(token_id, 0)
            return max(0, limit - inflight)

    async def get_video_remaining(self, token_id: int) -> Optional[int]:
        """
        Get remaining video concurrency for token

        Args:
            token_id: Token ID

        Returns:
            Remaining count or None if no limit
        """
        async with self._lock:
            limit = self._video_limits.get(token_id)
            if limit is None:
                return None
            inflight = self._video_inflight.get(token_id, 0)
            return max(0, limit - inflight)

    async def get_image_inflight(self, token_id: int) -> int:
        """Get current in-flight image request count for token"""
        async with self._lock:
            return self._image_inflight.get(token_id, 0)

    async def get_video_inflight(self, token_id: int) -> int:
        """Get current in-flight video request count for token"""
        async with self._lock:
            return self._video_inflight.get(token_id, 0)

    async def reset_token(
        self, token_id: int, image_concurrency: int = -1, video_concurrency: int = -1
    ):
        """
        Reset concurrency counters for a token

        Args:
            token_id: Token ID
            image_concurrency: New image concurrency limit (-1 for no limit)
            video_concurrency: New video concurrency limit (-1 for no limit)
        """
        async with self._lock:
            if image_concurrency > 0:
                self._image_limits[token_id] = image_concurrency
            elif token_id in self._image_limits:
                del self._image_limits[token_id]

            if video_concurrency > 0:
                self._video_limits[token_id] = video_concurrency
            elif token_id in self._video_limits:
                del self._video_limits[token_id]

            # 重置时确保存在 in-flight 计数字段
            self._image_inflight.setdefault(token_id, 0)
            self._video_inflight.setdefault(token_id, 0)

            debug_logger.log_info(
                f"Token {token_id} concurrency reset (image: {image_concurrency}, video: {video_concurrency})"
            )

    async def remove_token(self, token_id: int):
        """Remove all concurrency state for a deleted token."""
        async with self._lock:
            self._image_limits.pop(token_id, None)
            self._video_limits.pop(token_id, None)
            self._image_inflight.pop(token_id, None)
            self._image_ready_at.pop(token_id, None)
            self._video_inflight.pop(token_id, None)
            debug_logger.log_info(f"Token {token_id} concurrency state removed")
