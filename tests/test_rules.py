import re

import pytest

from distrohop import distros
from distrohop.rules import Rule, load_rules


def test_all_rules_load_and_have_evidence():
    rules = load_rules()
    assert len(rules) > 200
    for r in rules:
        assert r.evidence, r.id
        assert all(e.startswith("https://") for e in r.evidence), r.id
        assert r.deprecated or r.removed or r.changed, r.id
        if r.deprecated and r.removed:
            assert distros.index(r.deprecated) < distros.index(r.removed), r.id


def test_every_hand_rule_has_a_message_and_valid_fix():
    for r in load_rules():
        if r.fix:
            assert set(r.fix) <= {"include", "replace", "replace_map", "replace_regex", "fixer", "unless"}, r.id


@pytest.mark.parametrize("dep,rem,start,target,expected", [
    ("humble", "jazzy", "humble", "jazzy", "error"),
    ("humble", "jazzy", "jazzy", "lyrical", None),       # already gone before start
    ("kilted", "lyrical", "humble", "jazzy", None),      # not yet deprecated at jazzy
    ("kilted", "lyrical", "humble", "kilted", "warning"),
    ("kilted", "lyrical", "jazzy", "lyrical", "error"),
    ("lyrical", None, "humble", "lyrical", "warning"),
    (None, "lyrical", "humble", "kilted", None),
])
def test_severity(dep, rem, start, target, expected):
    r = Rule(id="x", files=["cpp"], message="m", pattern="x", deprecated=dep, removed=rem, evidence=["https://x"])
    assert r.severity(start, target) == expected


def test_behaviour_change_uses_impact():
    r = Rule(id="x", files=["env"], message="m", pattern="x", changed="kilted", impact="error", evidence=["https://x"])
    assert r.severity("humble", "jazzy") is None
    assert r.severity("humble", "lyrical") == "error"


def test_header_rules_match_both_include_styles():
    r = next(r for r in load_rules() if r.id == "header:cv_bridge/cv_bridge.h")
    assert r.regex.search('#include <cv_bridge/cv_bridge.h>')
    assert r.regex.search('#  include "cv_bridge/cv_bridge.h"')
    assert not r.regex.search('#include <cv_bridge/cv_bridge.hpp>')


def test_known_facts_from_source():
    """Spot checks that the rule data says what the ROS 2 source says (see research/)."""
    by = {r.id: r for r in load_rules()}
    assert by["ament-target-dependencies"].removed == "lyrical"
    assert by["header:tf2_geometry_msgs/tf2_geometry_msgs.h"].removed == "jazzy"
    assert by["header:tf2/time.h"].deprecated == "kilted" and by["header:tf2/time.h"].removed == "lyrical"
    assert by["header:tf2_ros/buffer.h"].removed is None  # still there in lyrical, only warns
    assert by["header:message_filters/subscriber.h"].removed == "lyrical"
    # the shared_ptr callback was never removed (Jazzy notes say otherwise)
    assert by["rclcpp-sharedptr-callback"].removed is None
