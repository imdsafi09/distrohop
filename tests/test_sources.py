from distrohop.sources import classify, mask
from pathlib import Path


def test_classify():
    assert classify(Path("a/src/x.cpp")) == {"cpp"}
    assert classify(Path("pkg/launch/bringup.launch.py")) == {"python", "launch"}
    assert classify(Path("pkg/CMakeLists.txt")) == {"cmake"}
    assert classify(Path("pkg/package.xml")) == {"package_xml"}
    assert "env" in classify(Path("Dockerfile.jazzy"))
    assert "env" in classify(Path("repo/.github/workflows/ci.yml"))
    assert classify(Path("robot.urdf.xacro")) == {"urdf"}
    assert classify(Path("notes.txt")) == set()


def test_mask_c_keeps_offsets_and_strings():
    src = 'a(); // spin_some\n/* x\n y */ "keep // this"\n'
    out = mask(src, {"cpp"})
    assert len(out) == len(src) and out.count("\n") == src.count("\n")
    assert "spin_some" not in out and "x\n y" not in out
    assert '"keep // this"' in out


def test_mask_c_include_strings_survive():
    assert '#include "a/b.h"' in mask('#include "a/b.h"  // c\n', {"cpp"})


def test_mask_python():
    src = "x = '# not a comment'  # real comment\n"
    out = mask(src, {"python"})
    assert "'# not a comment'" in out and "real comment" not in out and len(out) == len(src)


def test_mask_cmake_and_xml():
    assert "dep" not in mask("# ament_target_dependencies(dep)\n", {"cmake"})
    assert 'set(A "a#b")' in mask('set(A "a#b") # c\n', {"cmake"})
    assert "gazebo" not in mask("<!-- <depend>gazebo_ros</depend> -->\n", {"package_xml"})
