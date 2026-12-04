"""Unit tests for validate_urdf.validate_urdf and the committed HSV calibration file.

HSVCalibrator itself opens the webcam in __init__, so it is not unit-tested.
"""
import json
from pathlib import Path

import pytest

from validate_urdf import validate_urdf

ROOT = Path(__file__).resolve().parents[1]

GOOD = """<robot name="arm">
  <material name="grey"><color rgba="0.5 0.5 0.5 1"/></material>
  <link name="base"><visual><geometry><box size="1 1 1"/></geometry></visual></link>
  <link name="upper"><visual><geometry><cylinder radius="0.1" length="1"/></geometry></visual></link>
  <joint name="j1" type="revolute"><parent link="base"/><child link="upper"/><axis xyz="0 0 1"/></joint>
</robot>"""


def write(tmp_path, text):
    p = tmp_path / "arm.urdf"
    p.write_text(text)
    return str(p)


# --- validate_urdf ------------------------------------------------------------------------

def test_valid_urdf_passes(tmp_path):
    assert validate_urdf(write(tmp_path, GOOD)) is True


def test_wrong_joint_count_only_warns(tmp_path, capsys):
    """The 5-joint expectation is a warning, not a failure (the example has 1 joint)."""
    assert validate_urdf(write(tmp_path, GOOD)) is True
    assert "Expected 5 joints, found 1" in capsys.readouterr().out


@pytest.mark.parametrize("text", [
    "<robot name='a'><link name='x'>",                                     # malformed XML
    "<model name='a'/>",                                                   # wrong root
    "<robot/>",                                                            # no robot name
    "<robot name='a'><link/></robot>",                                     # unnamed link
    "<robot name='a'><link name='x'><visual/></link></robot>",             # visual without geometry
    "<robot name='a'><joint type='fixed'><parent link='x'/></joint></robot>",            # unnamed joint
    "<robot name='a'><joint name='j' type='fixed'><parent link='x'/></joint></robot>",   # no child
])
def test_malformed_urdf_fails(tmp_path, text):
    assert validate_urdf(write(tmp_path, text)) is False


def test_missing_file_fails(tmp_path):
    assert validate_urdf(str(tmp_path / "nope.urdf")) is False


# --- hsv_calibration.json --------------------------------------------------------------------

def test_hsv_thresholds_are_valid_opencv_ranges():
    """OpenCV HSV: H in [0, 179], S and V in [0, 255], and each lower bound <= upper bound."""
    cal = json.loads((ROOT / "hsv_calibration.json").read_text())
    assert cal
    for colour, bounds in cal.items():
        lo, hi = bounds["lower"], bounds["upper"]
        assert len(lo) == len(hi) == 3, colour
        assert all(a <= b for a, b in zip(lo, hi)), colour
        for (h, s, v) in (lo, hi):
            assert 0 <= h <= 179 and 0 <= s <= 255 and 0 <= v <= 255, colour
