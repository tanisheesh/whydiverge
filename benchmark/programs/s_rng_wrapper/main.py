"""Gets a jittered delay from a helper module."""
from backoff import jitter

for attempt in range(3):
    delay = jitter(attempt)
    print("retry after", delay)
