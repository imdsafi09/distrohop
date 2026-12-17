import json

from distrohop import fixes, report
from distrohop.cli import main
from distrohop.scan import scan


def ids(findings):
    return {(f.source.rel, f.line, f.rule.id, f.severity) for f in findings}


def test_humble_to_lyrical_expected_findings(ws):
    found, _ = scan([ws], "humble", "lyrical")
    got = ids(found)
    expect = {
        ("src/demo_cpp/CMakeLists.txt", 31, "ament-target-dependencies", "error"),
        ("src/demo_cpp/CMakeLists.txt", 32, "rosidl-target-interfaces", "error"),
        ("src/demo_cpp/src/listener.cpp", 2, "header:tf2_geometry_msgs/tf2_geometry_msgs.h", "error"),
        ("src/demo_cpp/src/listener.cpp", 4, "rclcpp-qos-event-header", "error"),
        ("src/demo_cpp/src/listener.cpp", 41, "rclcpp-spin-some-free-function", "warning"),
        ("src/demo_cpp/src/sync_node.cpp", 13, "message-filters-rmw-qos", "error"),
        ("src/demo_py/demo_py/talker.py", 12, "rclpy-declare-parameter-name-only", "error"),
        ("src/demo_py/demo_py/talker.py", 16, "rclpy-logger-warn", "error"),
        ("src/demo_py/launch/demo.launch.py", 8, "env-ros-localhost-only", "error"),
        ("Dockerfile", 2, "env-ros-localhost-only", "error"),
        ("src/demo_description/urdf/robot.urdf.xacro", 4, "gazebo-classic-plugin", "warning"),
    }
    assert expect <= got, expect - got


def test_comments_strings_and_python_warnings_are_ignored(ws):
    found, _ = scan([ws], "humble", "lyrical")
    lines = {(f.source.rel, f.line) for f in found}
    assert ("src/demo_cpp/CMakeLists.txt", 37) not in lines      # commented-out call
    assert ("src/demo_cpp/src/listener.cpp", 13) not in lines    # spin_some in a comment
    assert ("src/demo_cpp/src/listener.cpp", 19) not in lines    # spin_some in a string
    assert ("src/demo_py/demo_py/talker.py", 17) not in lines    # warnings.warn is not a logger
    assert ("src/demo_py/demo_py/talker.py", 18) not in lines    # commented out
    assert not any(f.rule.id == "gazebo-classic" and f.source.rel.endswith("package.xml") for f in found)


def test_jazzy_target_is_narrower(ws):
    found, _ = scan([ws], "humble", "jazzy")
    rule_ids = {f.rule.id for f in found}
    assert "header:cv_bridge/cv_bridge.h" in rule_ids
    assert "ament-target-dependencies" not in rule_ids            # only warns from kilted
    assert "header:message_filters/subscriber.h" not in rule_ids  # deprecated in kilted
    assert "rclcpp-sharedptr-callback" not in rule_ids            # no warning in jazzy


def test_ahead_lists_later_breakage_as_notes(ws):
    found, _ = scan([ws], "humble", "jazzy", ahead=True)
    notes = {f.rule.id for f in found if f.severity == "note"}
    assert "ament-target-dependencies" in notes


def test_mutating_callback_is_not_fixed_anywhere(ws):
    found, _ = scan([ws], "humble", "lyrical")
    cb = [f for f in found if f.rule.id == "rclcpp-sharedptr-callback" and "on_count" in f.snippet]
    assert len(cb) == 2 and not any(f.fixable for f in cb)
    on_msg = [f for f in found if f.rule.id == "rclcpp-sharedptr-callback" and "on_msg" in f.snippet]
    assert len(on_msg) == 2 and all(f.fixable for f in on_msg)


def test_fix_removes_fixable_findings_and_is_idempotent(ws):
    found, _ = scan([ws], "humble", "lyrical")
    before = [f for f in found if f.fixable]
    assert len(before) > 20
    fixes.write(found)
    again, _ = scan([ws], "humble", "lyrical")
    assert not [f for f in again if f.fixable]
    left = {f.rule.id for f in again}
    assert "rclpy-declare-parameter-name-only" in left  # needs a human
    assert fixes.diff(again) == ""


def test_fix_keeps_crlf(ws):
    p = ws / "src" / "demo_cpp" / "src" / "sync_node.cpp"
    p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    found, _ = scan([ws], "humble", "lyrical")
    fixes.write(found)
    data = p.read_bytes()
    assert b"subscriber.hpp" in data and data.count(b"\r\n") == data.count(b"\n")


def test_reports(ws):
    found, _ = scan([ws], "humble", "lyrical")
    doc = json.loads(report.sarif(found, "humble", "lyrical"))
    assert doc["version"] == "2.1.0" and len(doc["runs"][0]["results"]) == len(found)
    j = json.loads(report.as_json(found, "humble", "lyrical"))
    assert j["summary"]["error"] > 0
    assert report.markdown(found, "humble", "lyrical").startswith("# ROS 2 upgrade check")


def test_cli_exit_codes(ws, capsys):
    assert main(["scan", str(ws), "--from", "humble", "--to", "lyrical"]) == 1
    assert main(["scan", str(ws), "--to", "lyrical", "--fail-on", "never"]) == 0
    assert main(["scan", str(ws / "src" / "demo_description"), "--to", "jazzy", "--rule", "msg-*"]) == 0
    capsys.readouterr()
