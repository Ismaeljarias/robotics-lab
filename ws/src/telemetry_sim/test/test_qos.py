import pytest
from rclpy.qos import DurabilityPolicy, ReliabilityPolicy

from telemetry_sim.qos import LATCHED_STATE, SENSOR_STREAM, make_qos


def test_named_profiles():
    assert SENSOR_STREAM.reliability == ReliabilityPolicy.BEST_EFFORT
    assert SENSOR_STREAM.depth == 1
    assert LATCHED_STATE.reliability == ReliabilityPolicy.RELIABLE
    assert LATCHED_STATE.durability == DurabilityPolicy.TRANSIENT_LOCAL


@pytest.mark.parametrize('kwargs', [{'reliability': 'maybe'}, {'durability': 'forever'}, {'depth': 0}])
def test_rejects_unknown_values(kwargs):
    with pytest.raises(ValueError):
        make_qos(**kwargs)
