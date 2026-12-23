"""Watches telemetry streams and reports stale topics, rate drops and latency."""
import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import BatteryState

from telemetry_sim.qos import LATCHED_STATE, SENSOR_STREAM
from telemetry_sim.rate_tracker import OK, STALE, WARN, RateTracker

LEVELS = {OK: DiagnosticStatus.OK, WARN: DiagnosticStatus.WARN, STALE: DiagnosticStatus.STALE}

# topic -> (type, qos, expected rate parameter)
STREAMS = {
    'odom': (Odometry, SENSOR_STREAM, 'odom_expected_hz'),
    'battery': (BatteryState, LATCHED_STATE, 'battery_expected_hz'),
}


class HealthMonitor(Node):
    def __init__(self, **kwargs):
        super().__init__('health_monitor', **kwargs)
        self.declare_parameter('odom_expected_hz', 50.0)
        self.declare_parameter('battery_expected_hz', 1.0)
        self.declare_parameter('check_rate_hz', 4.0)
        self.declare_parameter('min_rate_ratio', 0.8)
        # A stream is stale after this many missed periods.
        self.declare_parameter('stale_periods', 5.0)

        ratio = self.get_parameter('min_rate_ratio').value
        periods = self.get_parameter('stale_periods').value
        self._trackers = {}
        self._levels = {}
        for topic, (msg_type, qos, rate_param) in STREAMS.items():
            hz = self.get_parameter(rate_param).value
            self._trackers[topic] = RateTracker(
                expected_hz=hz, window_s=max(2.0, 3.0 / hz),
                stale_after_s=periods / hz, min_rate_ratio=ratio)
            self.create_subscription(msg_type, topic, self._make_callback(topic), qos)

        self._pub = self.create_publisher(DiagnosticArray, 'telemetry/health', 10)
        self.create_timer(1.0 / self.get_parameter('check_rate_hz').value, self._check)

    def _now_s(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def _make_callback(self, topic):
        tracker = self._trackers[topic]

        def callback(msg):
            sent = Time.from_msg(msg.header.stamp).nanoseconds * 1e-9
            tracker.record(self._now_s(), sent if sent > 0 else None)
        return callback

    def _check(self):
        now = self._now_s()
        out = DiagnosticArray()
        out.header.stamp = self.get_clock().now().to_msg()
        for topic, tracker in self._trackers.items():
            st = tracker.status(now)
            values = [KeyValue(key='rate_hz', value=f'{st.rate_hz:.2f}'),
                      KeyValue(key='expected_hz', value=f'{tracker.expected_hz:.2f}')]
            if st.age_s is not None:
                values.append(KeyValue(key='age_s', value=f'{st.age_s:.3f}'))
            if st.latency_ms is not None:
                values.append(KeyValue(key='latency_ms', value=f'{st.latency_ms:.2f}'))
            out.status.append(DiagnosticStatus(
                level=LEVELS[st.level], name=f'telemetry/{topic}',
                hardware_id='health_monitor', message=st.message, values=values))
            # Log transitions only, not every check. rclpy binds severity to the
            # call site, so each severity needs its own logging line.
            if self._levels.get(topic) != st.level:
                text = f'/{topic}: {st.level} ({st.message})'
                if st.level == OK:
                    self.get_logger().info(text)
                else:
                    self.get_logger().warning(text)
                self._levels[topic] = st.level
        self._pub.publish(out)


def main():
    rclpy.init()
    node = HealthMonitor()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
