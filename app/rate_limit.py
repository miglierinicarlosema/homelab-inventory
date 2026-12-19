from collections import deque
from math import ceil
from threading import Lock
from time import monotonic


class LoginRateLimiter:
    def __init__(
        self,
        window=60,
        per_user=5,
        per_ip=20,
        global_limit=60,
        clock=monotonic,
    ):
        self.window = window
        self.per_user = per_user
        self.per_ip = per_ip
        self.global_limit = global_limit

        self.clock = clock
        self.attempts = deque()
        self.lock = Lock()

    def consume(self, username: str, ip: str) -> int:
        with self.lock:
            now = self.clock()
            cutoff = now - self.window

            while self.attempts and self.attempts[0][0] <= cutoff:
                self.attempts.popleft()

            user_hits = [
                timestamp
                for timestamp, user, address in self.attempts
                if user == username
            ]

            ip_hits = [
                timestamp
                for timestamp, user, address in self.attempts
                if address == ip
            ]

            global_hits = [
                timestamp
                for timestamp, _, _ in self.attempts
            ]

            retry_after = 0

            for hits, limit in (
                (user_hits, self.per_user),
                (ip_hits, self.per_ip),
                (global_hits, self.global_limit),
            ):
                if len(hits) >= limit:
                    remaining = hits[-limit] + self.window - now

                    retry_after = max(
                        retry_after,
                        ceil(remaining),
                    )

            if retry_after > 0:
                return retry_after

            self.attempts.append((now, username, ip))

            return 0
