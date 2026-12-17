from distrohop import cmake


def _one(text, name):
    calls = list(cmake.calls(text, name))
    assert len(calls) == 1
    return calls[0]


def test_calls_multiline_and_quotes():
    t = 'ament_target_dependencies(node\n  rclcpp\n  "std_msgs"  # c\n)\n'
    c = _one(t, "ament_target_dependencies")
    assert [a[0] for a in c.args] == ["node", "rclcpp", '"std_msgs"', "#", "c"] or [a[0] for a in c.args][:3] == ["node", "rclcpp", '"std_msgs"']
    assert t[c.end - 1] == ")"


def test_fix_plain_signature_by_default():
    t = "ament_target_dependencies(node rclcpp std_msgs)\n"
    c = _one(t, "ament_target_dependencies")
    text, note = cmake.fix_ament_target_dependencies(t, c)
    assert text.startswith("target_link_libraries(node\n") and "PUBLIC" not in text
    assert "${rclcpp_TARGETS}" in text and "${std_msgs_TARGETS}" in text and note is None


def test_fix_uses_keyword_when_target_already_does():
    t = "target_link_libraries(node PRIVATE foo)\nament_target_dependencies(node rclcpp)\n"
    c = _one(t, "ament_target_dependencies")
    text, _ = cmake.fix_ament_target_dependencies(t, c)
    assert text == "target_link_libraries(node PUBLIC ${rclcpp_TARGETS})"


def test_fix_keeps_explicit_keyword_and_system_packages():
    t = "ament_target_dependencies(lib INTERFACE Eigen3 OpenCV)\n"
    c = _one(t, "ament_target_dependencies")
    text, _ = cmake.fix_ament_target_dependencies(t, c)
    assert "INTERFACE" in text and "Eigen3::Eigen" in text and "${OpenCV_LIBS}" in text


def test_fix_expands_set_lists_and_refuses_unknown_vars():
    t = "set(deps rclcpp tf2_ros)\nament_target_dependencies(n ${deps})\n"
    text, _ = cmake.fix_ament_target_dependencies(t, _one(t, "ament_target_dependencies"))
    assert "${tf2_ros_TARGETS}" in text
    t2 = "ament_target_dependencies(n ${deps_from_elsewhere})\n"
    text2, why = cmake.fix_ament_target_dependencies(t2, _one(t2, "ament_target_dependencies"))
    assert text2 is None and "could not be resolved" in why


def test_unknown_cmake_package_falls_back_to_variables():
    t = "ament_target_dependencies(n PCL)\n"
    text, note = cmake.fix_ament_target_dependencies(t, _one(t, "ament_target_dependencies"))
    assert "${PCL_INCLUDE_DIRS}" in text and "${PCL_LIBRARIES}" in text and "PCL" in note


def test_rosidl_target_interfaces():
    t = 'rosidl_target_interfaces(node ${PROJECT_NAME} "rosidl_typesupport_cpp")\n'
    text, _ = cmake.fix_rosidl_target_interfaces(t, _one(t, "rosidl_target_interfaces"))
    assert text.splitlines() == [
        "rosidl_get_typesupport_target(cpp_typesupport_target ${PROJECT_NAME} rosidl_typesupport_cpp)",
        'target_link_libraries(node "${cpp_typesupport_target}")']
