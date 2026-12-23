"""Named QoS profiles shared by publishers and subscribers.

Keeping them in one place is what prevents silent QoS mismatches:
an incompatible pair never connects and ROS raises no error.
"""
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy

RELIABILITY = {
    'reliable': ReliabilityPolicy.RELIABLE,
    'best_effort': ReliabilityPolicy.BEST_EFFORT,
}
DURABILITY = {
    'volatile': DurabilityPolicy.VOLATILE,
    'transient_local': DurabilityPolicy.TRANSIENT_LOCAL,
}


def make_qos(reliability: str = 'reliable', durability: str = 'volatile', depth: int = 10) -> QoSProfile:
    if reliability not in RELIABILITY:
        raise ValueError(f'reliability must be one of {sorted(RELIABILITY)}, got {reliability!r}')
    if durability not in DURABILITY:
        raise ValueError(f'durability must be one of {sorted(DURABILITY)}, got {durability!r}')
    if depth < 1:
        raise ValueError(f'depth must be >= 1, got {depth}')
    return QoSProfile(
        history=HistoryPolicy.KEEP_LAST,
        depth=depth,
        reliability=RELIABILITY[reliability],
        durability=DURABILITY[durability],
    )


# High-rate state: losing one sample is fine, queuing old ones is not.
SENSOR_STREAM = make_qos('best_effort', 'volatile', depth=1)
# Low-rate state that late joiners must still see (like an MQTT retained message).
LATCHED_STATE = make_qos('reliable', 'transient_local', depth=1)
