import pytest

from telemetry_sim.rate_tracker import OK, STALE, WARN, RateTracker


def feed(tracker, hz, start, duration):
    t = start
    while t < start + duration:
        tracker.record(t, sent_s=t - 0.002)
        t += 1.0 / hz
    return t


def test_no_messages_is_stale():
    assert RateTracker(50).status(0.0).level == STALE


def test_steady_stream_is_ok_with_rate_and_latency():
    tr = RateTracker(50, window_s=2.0, stale_after_s=0.1)
    end = feed(tr, 50, 0.0, 2.0)
    st = tr.status(end)
    assert st.level == OK
    assert st.rate_hz == pytest.approx(50, rel=0.02)
    assert st.latency_ms == pytest.approx(2.0, abs=1e-6)


def test_slow_stream_warns():
    tr = RateTracker(50, window_s=2.0, stale_after_s=0.5, min_rate_ratio=0.8)
    end = feed(tr, 30, 0.0, 2.0)
    assert tr.status(end).level == WARN


def test_silence_becomes_stale_and_recovers():
    tr = RateTracker(50, window_s=2.0, stale_after_s=0.1)
    end = feed(tr, 50, 0.0, 2.0)
    assert tr.status(end + 0.5).level == STALE
    end = feed(tr, 50, end + 0.5, 2.0)
    assert tr.status(end).level == OK


def test_rejects_bad_config():
    with pytest.raises(ValueError):
        RateTracker(0)
