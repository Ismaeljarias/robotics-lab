# robotics-lab

16-week path to Robotics Software & Simulation Engineer, zero hardware. ROS 2 Jazzy in Docker on Apple Silicon. One tag per week.

## Run

```bash
docker compose build
docker compose up -d dev
docker compose exec dev bash          # then: colcon build --symlink-install && source install/setup.bash
```

Everything ROS runs inside containers on the `ros` Compose network. The macOS host never joins DDS discovery.
Note: `osrf/ros:*-desktop` images are amd64-only, so the image builds from multi-arch `ros:jazzy-ros-base`.

## Week 1 — `telemetry_sim`

| Node | Publishes | QoS |
|---|---|---|
| `fake_robot` | `/odom` (`nav_msgs/Odometry`, 50 Hz, `odom` → `base_link`) | best effort, volatile, depth 1 |
| | `/battery` (`sensor_msgs/BatteryState`, 1 Hz) | reliable, transient local, depth 1 |
| | `/diagnostics` | default |
| `health_monitor` | `/telemetry/health` (`DiagnosticArray`: rate, age, latency per stream) | default |

The monitor flags a stream **stale** after 5 missed periods and **warn** below 80 % of the expected rate. Stream logic lives in `rate_tracker.py`, free of ROS, so it is unit-tested without a graph. All time comes from the node clock, so it keeps working with `use_sim_time`.

```bash
ros2 launch telemetry_sim telemetry.launch.py record:=true     # MCAP bag in ws/bags/
ros2 param set /fake_robot pause_odom true                      # fault injection: monitor goes stale
ros2 topic echo /telemetry/health
```

Open `ws/bags/telemetry` in [Lichtblick](https://lichtblick-suite.github.io/lichtblick/) to plot it.

### Measured (Docker Desktop, M-series Mac)

- `/odom` across containers: 49.9 Hz average, 15–24 ms between messages.
- A `reliable` subscriber on the `best_effort` `/odom` receives nothing, with no error.
- A subscriber joining late still gets the last `/battery` (transient local).

### QoS compatibility matrix

To fill from your own runs (`ros2 topic info -v`):

| Publisher \ Subscriber | reliable | best effort |
|---|---|---|
| reliable | | |
| best effort | ✗ (measured) | |

### Lessons

- rclpy binds a log call site to one severity: `log = info if ok else warn; log(...)` raises `ValueError` on the second call. Each severity needs its own logging line.

## Tests

```bash
colcon test && colcon test-result --verbose    # 12 tests: tracker, QoS profiles, in-process graph
```
