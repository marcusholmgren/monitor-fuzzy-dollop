"""UUIDv7 (RFC 9562) generated from a caller-supplied timestamp.

Readings arrive out of order (years of backfill), so an id generated from the
insert time would say nothing about where a reading sits in the time series.
Deriving the id from ``recorded_at`` instead places every reading on the
timeline it belongs to.

Layout (RFC 9562 section 5.7, using section 6.2 "Method 3" for extra clock
precision)::

    48 bits  unix_ts_ms   milliseconds since the Unix epoch
     4 bits  ver          0b0111
    12 bits  rand_a       sub-millisecond fraction: floor(us_in_ms * 4096 / 1000)
     2 bits  var          0b10
    62 bits  rand_b       random

Because the 12-bit fraction is strictly increasing in the microsecond, ids
sort in exactly the same order as ``recorded_at`` (Postgres stores
microseconds); readings at the same microsecond are ordered by the random
bits. The database enforces the millisecond part with a CHECK constraint.
"""

import os
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from uuid import UUID

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_ONE_US = timedelta(microseconds=1)
_MAX_MS = (1 << 48) - 1


def uuid7_from_datetime(
    moment: datetime, random_bytes: Callable[[int], bytes] = os.urandom
) -> UUID:
    """Returns a UUIDv7 whose embedded time is ``moment``.

    ``moment`` must be timezone-aware and between 1970-01-01 and the end of the
    48-bit millisecond range (year 10889). Raises ValueError otherwise.
    """
    if moment.utcoffset() is None:
        raise ValueError("moment must be timezone-aware")

    total_us = (moment - _EPOCH) // _ONE_US
    if total_us < 0:
        raise ValueError("UUIDv7 cannot encode times before 1970-01-01T00:00:00Z")
    unix_ms, us_in_ms = divmod(total_us, 1000)
    if unix_ms > _MAX_MS:
        raise ValueError("moment is beyond the UUIDv7 timestamp range")

    sub_ms = (us_in_ms * 4096) // 1000  # 0..4091, strictly increasing in us_in_ms
    rand_b = int.from_bytes(random_bytes(8)) & ((1 << 62) - 1)

    value = (unix_ms << 80) | (0x7 << 76) | (sub_ms << 64) | (0b10 << 62) | rand_b
    return UUID(int=value)
