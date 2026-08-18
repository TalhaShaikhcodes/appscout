import time
from collections import deque
from dataclasses import dataclass


@dataclass
class UsageEvent:
    timestamp: float
    input_tokens: int


class RateLimiter:
    """
    Conservative Gemini rate limiter.

    Project limits observed from the user's Gemini dashboard:
        RPM = 15
        TPM = 250,000
        RPD = 500

    We deliberately operate below those limits.
    """

    def __init__(
        self,
        max_rpm: int = 8,
        max_tpm: int = 175_000,
        max_rpd: int = 450,
    ):
        self.max_rpm = max_rpm
        self.max_tpm = max_tpm
        self.max_rpd = max_rpd

        self.minute_events = deque()
        self.daily_requests = 0

    def _cleanup_minute(self):
        now = time.time()

        while self.minute_events:
            age = now - self.minute_events[0].timestamp

            if age < 60:
                break

            self.minute_events.popleft()

    def can_run(
        self,
        estimated_input_tokens: int = 0,
    ) -> bool:
        self._cleanup_minute()

        requests_this_minute = len(self.minute_events)

        tokens_this_minute = sum(
            event.input_tokens
            for event in self.minute_events
        )

        if self.daily_requests >= self.max_rpd:
            return False

        if requests_this_minute >= self.max_rpm:
            return False

        if (
            tokens_this_minute
            + estimated_input_tokens
            > self.max_tpm
        ):
            return False

        return True

    def wait_until_safe(
        self,
        estimated_input_tokens: int = 0,
    ):
        while not self.can_run(
            estimated_input_tokens
        ):
            self._cleanup_minute()

            if not self.minute_events:
                break

            oldest = self.minute_events[0]

            wait_seconds = max(
                1,
                60 - (
                    time.time()
                    - oldest.timestamp
                ),
            )

            print(
                f"Rate limiter waiting "
                f"{wait_seconds:.1f}s..."
            )

            time.sleep(wait_seconds)

    def record_request(
        self,
        input_tokens: int,
    ):
        self._cleanup_minute()

        self.minute_events.append(
            UsageEvent(
                timestamp=time.time(),
                input_tokens=input_tokens,
            )
        )

        self.daily_requests += 1

    def status(self) -> dict:
        self._cleanup_minute()

        return {
            "requests_this_minute": len(
                self.minute_events
            ),
            "input_tokens_this_minute": sum(
                event.input_tokens
                for event in self.minute_events
            ),
            "requests_today": self.daily_requests,
            "limits": {
                "rpm": self.max_rpm,
                "tpm": self.max_tpm,
                "rpd": self.max_rpd,
            },
        }