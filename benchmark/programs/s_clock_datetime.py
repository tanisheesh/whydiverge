"""Uses the microseconds of a timestamp."""
from datetime import datetime

stamp = datetime.now()  # CAUSE: clock
shard = stamp.microsecond % 11
print("shard", shard)
