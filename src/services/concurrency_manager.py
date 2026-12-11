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
        crowded_cooldown_seconds: Tuple[float, float] = (0.0, 0.0),
        crowded_ratio: float = 1.0,
        video_cooldown_seconds: Tuple[float, float] = (0.0, 0.0),
    ):
        """Initialize concurrency manager.

        ``image_cooldown_seconds`` / ``video_cooldown_seconds`` are the (min, max) pause an account takes after
        each image / video it finishes (successful or not) before it may start the next one of that kind; the
        pause is drawn at random from that range. (0, 0) turns the pause off.

        ``crowded_cooldown_seconds`` replaces it while the accounts are too few for the demand: more requests
        of that kind are in flight or waiting for a slot than ``crowded_ratio`` times the number of accounts
        that can serve it. The range is never shorter than the normal one; (0, 0) turns the wider pause off.
        """
        # token_id -> max concurrency limit (only stores >0 values, missing means unlimited)
        self._image_limits: Dict[int, int] = {}
        self._video_limits: Dict[int, int] = {}
        # token_id -> current in-flight requests
        self._image_inflight: Dict[int, int] = {}
        self._video_inflight: Dict[int, int] = {}

        def _range(value: Tuple[float, float]) -> Tuple[float, float]:
            low = max(0.0, float(value[0]))
            return (low, max(low, float(value[1])))

        self._cooldown = {"image": _range(image_cooldown_seconds), "video": _range(video_cooldown_seconds)}
        self._crowded_cooldown = _range(crowded_cooldown_seconds)
        self._crowded_ratio = max(0.0, float(crowded_ratio))
        # accounts able to serve each kind, as last seen by the load balancer; None until it has looked
        self._accounts: Dict[str, Optional[int]] = {"image": None, "video": None}
        # how many requests of a kind wait for a slot (the admission queue); set by the generation handler
        self._waiting: Callable[[str], int] = lambda kind: 0
        self._clock = clock
        self._uniform = uniform
        # token_id -> monotonic time before which the account starts no new image / video
        self._image_ready_at: Dict[int, float] = {}
        self._video_ready_at: Dict[int, float] = {}
        self._lock = asyncio.Lock()  # Protect concurrent access

    def note_accounts(self, kind: str, count: int) -> None:
        """The load balancer reports how many accounts can serve the ``kind`` request it is placing."""
        self._accounts[kind] = max(0, int(count))

    def set_waiting_probe(self, probe: Callable[[str], int]) -> None:
        """``probe(kind)`` returns the number of ``kind`` ("image" or "video") requests waiting for a slot."""
        self._waiting = probe

    def _crowded_now(self, kind: str) -> bool:
        """Caller holds the lock. True when demand for ``kind`` outstrips the accounts that can serve it."""
        inflight = self._image_inflight if kind == "image" else self._video_inflight
        accounts = self._accounts[kind] if self._accounts[kind] is not None else len(inflight)
        if self._crowded_cooldown[1] <= 0 or accounts <= 0:
            return False
        try:
            waiting = max(0, int(self._waiting(kind)))
        except Exception:
            waiting = 0
        return sum(inflight.values()) + waiting > accounts * self._crowded_ratio

    def _next_pause(self, kind: str) -> float:
        """Caller holds the lock. The pause an account takes after finishing a ``kind`` request."""
        low, high = self._cooldown[kind]
        if self._crowded_now(kind):
            crowded_low, crowded_high = self._crowded_cooldown
            low, high = max(low, crowded_low), max(high, crowded_high)
        return self._uniform(low, high)

    def _start_pause(self, kind: str, token_id: int) -> None:
        """Caller holds the lock. One ``kind`` request finished: the account rests before it starts the next."""
        if self._cooldown[kind][1] <= 0 and not self._crowded_now(kind):
            return
        ready = self._image_ready_at if kind == "image" else self._video_ready_at
        ready[token_id] = max(ready.get(token_id, 0.0), self._clock() + self._next_pause(kind))

    def _image_cooling_down(self, token_id: int) -> bool:
        """Caller holds the lock."""
        return self._image_ready_at.get(token_id, 0.0) > self._clock()

    def _video_cooling_down(self, token_id: int) -> bool:
        """Caller holds the lock."""
        return self._video_ready_at.get(token_id, 0.0) > self._clock()

    async def image_cooldown_remaining(self, token_id: int) -> float:
        """Seconds until the account may start another image (0 when it may now)."""
        async with self._lock:
            return max(0.0, self._image_ready_at.get(token_id, 0.0) - self._clock())

    async def video_cooldown_remaining(self, token_id: int) -> float:
        """Seconds until the account may start another video (0 when it may now)."""
        async with self._lock:
            return max(0.0, self._video_ready_at.get(token_id, 0.0) - self._clock())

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
            self._video_ready_at.clear()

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
            if self._video_cooling_down(token_id):
                return False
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
            if self._video_cooling_down(token_id):
                return False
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
            self._start_pause("image", token_id)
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
            self._start_pause("video", token_id)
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
            self._video_ready_at.pop(token_id, None)
            self._video_inflight.pop(token_id, None)
            debug_logger.log_info(f"Token {token_id} concurrency state removed")
