# Baymax_MadHacks

## Running the tests

```bash
pip install numpy pytest
python -m pytest unit_tests
```

Run `unit_tests/` explicitly. `tests/` and the root-level `test_*.py` files are manual hardware scripts (webcam, Viam
robot, audio), not unit tests, and plain `pytest` would try to collect them.

**Covered:**
- `modules/kinematics.py`: `fk(ik(p)) == p` for several targets and wrist angles; `ik(fk(q)) == q` on the elbow-up
  branch; unreachable and too-close targets raise; workspace max reach; DH ↔ mechanical angle conversions; the
  speed-limited controller.
- `modules/coordinate_transform.py`: centre and offset, axis mapping, perspective scale, the pixel round trip within one
  pixel, clamping, `pixel_to_angles_simple`.
- `validate_urdf.py`: valid and malformed files.
- `hsv_calibration.json`: values are within OpenCV HSV ranges.

**Known bug, pinned as strict `xfail`:** `get_workspace_limits()["radius_min"]` (L3 + L4 + L5 − L1 ≈ 0.375 m) is larger than
the radius of targets IK actually reaches.

**Not covered:** the code defines no joint limits, so there are none to enforce or test. Also not covered: anything that
drives the robot, camera or microphone (`robot_control`, `vision`, `audio`, the brains, `HSVCalibrator`, which opens the
webcam in `__init__`).
