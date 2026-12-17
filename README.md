# distrohop

Moving a ROS 2 workspace from Humble to Jazzy, Kilted or Lyrical usually goes like this: build, read a
wall of errors, search for each one, fix, build again. distrohop finds those problems before you build,
tells you which version breaks each one, and fixes the mechanical ones for you.

```
$ distrohop scan ~/ros2_ws/src --from humble --to lyrical

src/my_robot/CMakeLists.txt
  31:1 error ament_target_dependencies() warns in Kilted and is gone in Lyrical. Link the packages'
       CMake targets with target_link_libraries() instead. [fixable]
src/my_robot/src/driver.cpp
  2:1 error <tf2_geometry_msgs/tf2_geometry_msgs.h> was replaced by <tf2_geometry_msgs/tf2_geometry_msgs.hpp>. [fixable]
  38:22 error StaticSingleThreadedExecutor was removed in Lyrical. Use rclcpp::executors::SingleThreadedExecutor. [fixable]
src/my_robot/my_robot/monitor.py
  12:13 error declare_parameter('name') with no default raises TypeError in Lyrical. Give a default value, ...
  16:14 error Logger.warn() is gone from rclpy in Lyrical (AttributeError at run time). Use .warning(). [fixable]

humble -> lyrical: 24 errors, 13 warnings, 0 notes in 9 files; 25 can be fixed with `distrohop fix`.
```

It needs nothing from ROS itself. It reads C++, Python, CMake, `package.xml`, launch files, URDF/xacro,
Dockerfiles and CI files, so you can run it on a laptop without ROS or inside CI.

## Install

```
pip install git+https://github.com/imdsafi09/distrohop
```

Python 3.10 or newer. The only dependency is PyYAML.

## Use

```
distrohop scan  [paths] --from humble --to jazzy        # what breaks, what warns
distrohop fix   [paths] --from humble --to jazzy        # show the automatic fixes as a diff
distrohop fix   [paths] --from humble --to jazzy --write  # apply them
distrohop rules --from humble --to lyrical              # list the checks that apply
```

- `--to` takes `jazzy`, `kilted` or `lyrical`. Lyrical is the newest version it knows; Rolling
  moves too fast to pin version numbers to. Errors are things that stop the build or crash
  at run time on that version. Warnings are deprecations that still work there.
- `--ahead` also lists, as notes, what will break in versions after `--to`. That is handy if you are
  going to Jazzy now and want to avoid writing code that breaks in Lyrical.
- `fix` changes errors only, unless you add `--warnings`.
- `--rule ID` limits a run to some checks. A trailing `*` matches a prefix, e.g. `--rule 'header:*'`.
- `--format md|json|sarif` writes a report. SARIF shows up as code-scanning alerts on GitHub.
- `scan` exits 1 when it finds an error. Change that with `--fail-on warning|never`.

Comments and strings are skipped. A commented-out `ament_target_dependencies(...)` is not reported.

### In GitHub Actions

```yaml
- run: pip install git+https://github.com/imdsafi09/distrohop
- run: distrohop scan . --from humble --to lyrical --format sarif -o distrohop.sarif --fail-on never
- uses: github/codeql-action/upload-sarif@v3
  with:
    sarif_file: distrohop.sarif
```

## What it checks

227 checks. 184 of them are C++ headers that were renamed or removed, found by comparing the header
lists of 44 ROS 2 repositories at each version. The other 43 were written by hand:

| Area | Examples |
| --- | --- |
| CMake | `ament_target_dependencies` (gone in Lyrical), `rosidl_target_interfaces`, `ament_export_interfaces`, `ament_cmake_nose` |
| rclcpp | `StaticSingleThreadedExecutor`, `qos_event.hpp`, `GenericRate`, `get_typesupport_handle`, `rmw_qos_profile_t` overloads, non-const `SharedPtr` subscription callbacks, `spin_some()` free function, `ament_index_cpp` string API |
| Other C++ | tf2 error enum names, `message_filters` / `image_transport` QoS arguments, `rcpputils::fs`, tracetools macros, pluginlib |
| rclpy and launch | `logger.warn()`, `declare_parameter` without a default, `RMW_QOS_POLICY_*` names, `rclpy.qos_event`, `rclpy.topic_endpoint_info`, `PushRosNamespace`, `launch.some_actions_type` |
| Messages | `geometry_msgs/Pose2D`, `actionlib_msgs` |
| Environment and command line | `ROS_LOCALHOST_ONLY` (ignored from Kilted, so your nodes are on the network again), `FASTRTPS_DEFAULT_PROFILES_FILE`, `ros2 bag record -x` / `--exclude`, `--topics-regex` |
| Simulation | Gazebo Classic packages and plugins (not released for Jazzy and later) |

Every check links to the pull request, source file or release note it comes from. Run
`distrohop rules` to see them all.

### Where the version numbers come from

Each version in the rules was checked against the source code on that version's branch, not taken from
the release notes, because the notes are sometimes wrong. One example: the Jazzy notes say subscription
callbacks that take a non-const `SharedPtr` were removed. They were not. Humble warned about them,
Jazzy and Kilted dropped the warning, and Lyrical warns again
([rclcpp#2975](https://github.com/ros2/rclcpp/pull/2975)). They have never stopped compiling. The data
used to build the rules is in `research/`, and the scripts are in `tools/`.

Iron is skipped as a step in between. Its branch is missing some fixes that were backported to Humble,
so comparing Humble with Iron gives wrong answers.

## What `fix` changes

- Includes are switched to the new header, keeping `<>` or `""`.
- `ament_target_dependencies(t a b)` becomes `target_link_libraries(t ${a_TARGETS} ${b_TARGETS})`.
  The fixer expands `set()` lists. It also knows the usual system packages (Eigen3, OpenCV, Threads,
  yaml-cpp, Ceres and a few others). When it can't find a CMake target for a package, it falls back to `_INCLUDE_DIRS` and
  `_LIBRARIES` and tells you. It keeps the plain (no `PUBLIC`/`PRIVATE`) form that
  `ament_target_dependencies` used, because CMake refuses to mix the two forms on one target. If the
  target already uses keywords elsewhere, it uses `PUBLIC` instead.
- `rosidl_target_interfaces` becomes `rosidl_get_typesupport_target` plus `target_link_libraries`.
- `Msg::SharedPtr` callbacks become `Msg::ConstSharedPtr`. The declaration in the header and the
  definition in the `.cpp` change together. If the callback writes to the message or moves it, distrohop
  leaves it alone and tells you.
- Renames: `logger.warn` to `.warning`, `RMW_QOS_POLICY_*`, `PushRosNamespace`, environment variables,
  `ros2 bag` flags and so on.

Line endings are kept. Running `fix` twice changes nothing the second time.

Some problems have no safe automatic fix: a missing parameter default, Gazebo Classic, `spin_some()`
loops, `actionlib_msgs`. Those are reported only.

## Does it work on real code?

I ran it on five well-known projects, comparing their Humble branch with their newest branch, where
the maintainers have already done the upgrade by hand. A good tool should flag, on the old branch, the
lines the maintainers had to change, and should flag nothing that breaks on the new branch.

| Project | Errors on the Humble branch | Changed by the maintainers since | Errors on the newest branch |
| --- | --- | --- | --- |
| ros2/demos (lyrical) | 33 | 33 | 0 |
| ros2/examples (lyrical) | 44 | 43 | 1 (a real one, see below) |
| ros-perception/image_pipeline (rolling) | 72 | 72 | 0 |
| ros-perception/pointcloud_to_laserscan (rolling) | 2 | 2 | 0 |
| cra-ros-pkg/robot_localization (ros2) | 17 | 15, and the other 2 were in files that were deleted | 0 |

The one error left on ros2/examples' `lyrical` branch is real. `publisher_member_function_with_wait_for_all_acked.py`
calls `self.get_logger().warn(...)`, and rclpy in Lyrical no longer has `warn()`. That line raises
`AttributeError` when not all messages are acknowledged.

To be fair to the numbers: the first run on these projects showed two bad checks, and I fixed them
before making this table. The tracetools check was matching projects that define their own `TRACEPOINT`
macro. The Gazebo plugin check was an error even for URDFs that are never simulated; it is a warning now.
The script is `tools/evaluate.py`, and the output is in `research/eval_results.txt`.

CI also builds a small Humble-style workspace (`tests/ros/old_ws`) in the official `ros:jazzy`,
`ros:kilted` and `ros:lyrical` containers. It checks that the workspace fails to build there as written,
then runs `distrohop fix`. It then checks that the workspace builds with deprecation warnings turned into
errors, and that it runs.

## Limits

- It matches patterns. It does not compile your code. It can miss a problem written in an unusual way,
  for example behind a macro or a type alias. It can also flag a line that never gets built.
- It only knows what is in its rules. Something not listed there won't be found: many packages outside
  the core, for example, and changes in behaviour that don't change any code.
- `--from` assumes your code builds cleanly on that version today.
- Fixed code is meant for the `--to` version. Some new headers (for example `tf2/*.hpp`) don't exist on
  Humble, so if you need one branch that builds on both, check the diff with care.

## Adding a check

Checks live in `src/distrohop/data/rules.yaml`. A check is a regular expression plus the version where
the thing was deprecated, removed or changed, a message, an optional fix, and a link to the evidence.
`pytest` checks that every rule loads and has evidence. Pull requests with a new check are welcome;
please link the upstream change that proves the version.

## License

MIT
