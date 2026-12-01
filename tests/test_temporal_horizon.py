from mathgraph.discovery.temporal_horizon import DAY, horizon_lag


def test_horizon_requires_later_replay_and_includes_day_180():
    timeline = [0, 1, 1, 1 + 180 * DAY, 2 + 180 * DAY, 0]
    assert horizon_lag(1, 0, timeline) == (None, False)
    assert horizon_lag(1, 1, timeline) == (None, False)
    assert horizon_lag(1, 2, timeline) == (0, False)
    assert horizon_lag(1, 3, timeline) == (180 * DAY, False)
    assert horizon_lag(1, 4, timeline) == (None, True)
    assert horizon_lag(1, 5, timeline) == (None, False)
    assert horizon_lag(1, None, timeline) == (None, True)
