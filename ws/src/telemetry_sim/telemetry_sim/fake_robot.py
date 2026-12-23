"""Publishes fake robot state: odometry, battery and diagnostics."""
import math

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import SetParametersResult
from rclpy.node import Node
from sensor_msgs.msg import BatteryState
from tf2_ros import TransformBroadcaster

from telemetry_sim.qos import LATCHED_STATE, SENSOR_STREAM


class FakeRobot(Node):
    def __init__(self, **kwargs):
        super().__init__('fake_robot', **kwargs)
        self.declare_parameter('odom_rate_hz', 50.0)
        self.declare_parameter('battery_rate_hz', 1.0)
        self.declare_parameter('radius_m', 1.0)
        self.declare_parameter('speed_mps', 0.5)
        self.declare_parameter('battery_drain_per_s', 0.001)
        # Fault injection for the monitor: drop odometry while true.
        self.declare_parameter('pause_odom', False)

        self._odom_pub = self.create_publisher(Odometry, 'odom', SENSOR_STREAM)
        self._battery_pub = self.create_publisher(BatteryState, 'battery', LATCHED_STATE)
        self._diag_pub = self.create_publisher(DiagnosticArray, 'diagnostics', 10)
        # The odometry source owns the odom -> base_link transform (REP 105).
        self._tf = TransformBroadcaster(self)

        self._start = self.get_clock().now()
        self._charge = 1.0
        self._odom_timer = self.create_timer(1.0 / self._p('odom_rate_hz'), self._publish_odom)
        self._battery_timer = self.create_timer(1.0 / self._p('battery_rate_hz'), self._publish_battery)
        self.add_on_set_parameters_callback(self._on_params)

    def _p(self, name):
        return self.get_parameter(name).value

    def _on_params(self, params):
        for p in params:
            if p.name.endswith('_rate_hz') and p.value <= 0:
                return SetParametersResult(successful=False, reason=f'{p.name} must be > 0')
            if p.name in ('radius_m', 'speed_mps') and p.value <= 0:
                return SetParametersResult(successful=False, reason=f'{p.name} must be > 0')
        for p in params:
            if p.name == 'odom_rate_hz':
                self._odom_timer.timer_period_ns = int(1e9 / p.value)
                self._odom_timer.reset()
            elif p.name == 'battery_rate_hz':
                self._battery_timer.timer_period_ns = int(1e9 / p.value)
                self._battery_timer.reset()
        return SetParametersResult(successful=True)

    def _publish_odom(self):
        if self._p('pause_odom'):
            return
        now = self.get_clock().now()
        t = (now - self._start).nanoseconds * 1e-9
        r, v = self._p('radius_m'), self._p('speed_mps')
        w = v / r
        yaw = w * t + math.pi / 2

        msg = Odometry()
        msg.header.stamp = now.to_msg()
        msg.header.frame_id = 'odom'
        msg.child_frame_id = 'base_link'
        msg.pose.pose.position.x = r * math.cos(w * t)
        msg.pose.pose.position.y = r * math.sin(w * t)
        msg.pose.pose.orientation.z = math.sin(yaw / 2)
        msg.pose.pose.orientation.w = math.cos(yaw / 2)
        # Twist is expressed in child_frame_id: constant forward speed and yaw rate.
        msg.twist.twist.linear.x = v
        msg.twist.twist.angular.z = w
        self._odom_pub.publish(msg)

        tf = TransformStamped()
        tf.header = msg.header
        tf.child_frame_id = msg.child_frame_id
        tf.transform.translation.x = msg.pose.pose.position.x
        tf.transform.translation.y = msg.pose.pose.position.y
        tf.transform.rotation = msg.pose.pose.orientation
        self._tf.sendTransform(tf)

    def _publish_battery(self):
        now = self.get_clock().now()
        period = 1.0 / self._p('battery_rate_hz')
        self._charge = max(0.0, self._charge - self._p('battery_drain_per_s') * period)

        msg = BatteryState()
        msg.header.stamp = now.to_msg()
        msg.header.frame_id = 'base_link'
        msg.voltage = 22.2 + 3.0 * self._charge
        msg.percentage = self._charge
        msg.present = True
        msg.power_supply_status = BatteryState.POWER_SUPPLY_STATUS_DISCHARGING
        self._battery_pub.publish(msg)

        level = DiagnosticStatus.OK if self._charge > 0.2 else DiagnosticStatus.WARN
        diag = DiagnosticArray()
        diag.header.stamp = msg.header.stamp
        diag.status.append(DiagnosticStatus(
            level=level, name='fake_robot/battery', hardware_id='fake_robot',
            message='ok' if level == DiagnosticStatus.OK else 'low battery',
            values=[KeyValue(key='percentage', value=f'{self._charge:.3f}')]))
        self._diag_pub.publish(diag)


def main():
    rclpy.init()
    node = FakeRobot()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
