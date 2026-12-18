import random
from datetime import datetime, timedelta, timezone

import pytest

from monitor_fuzzy_dollop.core.uuid7 import uuid7_from_datetime

UTC = timezone.utc


def _embedded_ms(u) -> int:
    return u.int >> 80


def test_version_and_variant():
    u = uuid7_from_datetime(datetime(2024, 6, 20, 14, 10, tzinfo=UTC))
    assert u.version == 7
    assert (u.int >> 62) & 0b11 == 0b10  # RFC 9562 variant


def test_embeds_recorded_at_milliseconds():
    moment = datetime(2018, 5, 14, 12, 0, 0, 123456, tzinfo=UTC)
    u = uuid7_from_datetime(moment)
    assert _embedded_ms(u) == int(moment.timestamp() * 1000)


def test_offset_does_not_change_the_instant():
    utc = datetime(2025, 1, 1, 11, 0, tzinfo=UTC)
    cet = datetime(2025, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=1)))
    assert _embedded_ms(uuid7_from_datetime(utc)) == _embedded_ms(uuid7_from_datetime(cet))


def test_ids_sort_like_recorded_at_down_to_the_microsecond():
    rng = random.Random(7)
    base = datetime(2016, 1, 1, tzinfo=UTC)
    moments = [base + timedelta(microseconds=rng.randrange(10**15)) for _ in range(5_000)]
    # Neighbouring microseconds inside one millisecond are the hard case.
    moments += [base + timedelta(microseconds=us) for us in range(0, 1000)]
    pairs = [(m, uuid7_from_datetime(m)) for m in moments]
    by_time = sorted(pairs, key=lambda p: p[0])
    by_id = sorted(pairs, key=lambda p: p[1])
    assert [p[0] for p in by_id] == [p[0] for p in by_time]


def test_same_microsecond_gives_distinct_ids():
    moment = datetime(2024, 1, 1, tzinfo=UTC)
    assert len({uuid7_from_datetime(moment) for _ in range(1_000)}) == 1_000


def test_random_source_is_injectable():
    moment = datetime(2024, 1, 1, tzinfo=UTC)
    zeros = lambda n: bytes(n)  # noqa: E731
    assert uuid7_from_datetime(moment, zeros) == uuid7_from_datetime(moment, zeros)


def test_rejects_naive_datetime():
    with pytest.raises(ValueError, match="timezone-aware"):
        uuid7_from_datetime(datetime(2024, 1, 1))


def test_rejects_pre_epoch():
    with pytest.raises(ValueError, match="before 1970"):
        uuid7_from_datetime(datetime(1969, 12, 31, 23, 59, 59, tzinfo=UTC))


def test_accepts_epoch():
    assert _embedded_ms(uuid7_from_datetime(datetime(1970, 1, 1, tzinfo=UTC))) == 0
