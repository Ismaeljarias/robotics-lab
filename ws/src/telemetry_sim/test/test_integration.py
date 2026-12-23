"""Runs both nodes in one process on a real ROS graph."""
import time

import pytest
import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from rclpy.executors import SingleThreadedExecutor
from rclpy.parameter import Parameter
from sensor_msgs.msg import BatteryState

from telemetry_sim.fake_robot import FakeRobot
from telemetry_sim.health_monitor import HealthMonitor
from telemetry_sim.qos import LATCHED_STATE


@pytest.fixture
def graph():
    rclpy.init()
    robot, monitor = FakeRobot(), HealthMonitor()
    probe = rclpy.create_node('probe')
    executor = SingleThreadedExecutor()
    for n in (robot, monitor, probe):
        executor.add_node(n)
    yield robot, probe, executor
    executor.shutdown()
    for n in (robot, monitor, probe):
        n.destroy_node()
    rclpy.shutdown()


def spin_until(executor, predicate, timeout_s):
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        executor.spin_once(timeout_sec=0.05)
        if predicate():
            return True
    return False


def odom_level(last):
    msg = last.get('msg')
    if msg is None:
        return None
    return next(s.level for s in msg.status if s.name == 'telemetry/odom')


def test_monitor_flags_paused_odom_then_recovers(graph):
    robot, probe, executor = graph
    last = {}
    probe.create_subscription(DiagnosticArray, 'telemetry/health', lambda m: last.update(msg=m), 10)

    assert spin_until(executor, lambda: odom_level(last) == DiagnosticStatus.OK, 5.0)

    robot.set_parameters([Parameter('pause_odom', value=True)])
    assert spin_until(executor, lambda: odom_level(last) == DiagnosticStatus.STALE, 3.0)

    robot.set_parameters([Parameter('pause_odom', value=False)])
    assert spin_until(executor, lambda: odom_level(last) == DiagnosticStatus.OK, 5.0)


def test_late_joiner_gets_latched_battery(graph):
    _, probe, executor = graph
    spin_until(executor, lambda: False, 1.5)  # battery already published before we subscribe
    got = []
    probe.create_subscription(BatteryState,
                              'battery', got.append, LATCHED_STATE)
    assert spin_until(executor, lambda: bool(got), 0.5)
    assert 0.0 < got[0].percentage <= 1.0


def test_rejects_invalid_rate(graph):
    robot, _, _ = graph
    result = robot.set_parameters([Parameter('odom_rate_hz', value=-1.0)])[0]
    assert not result.successful
