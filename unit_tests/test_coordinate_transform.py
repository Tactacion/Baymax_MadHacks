"""Unit tests for modules/coordinate_transform.py (camera pixels <-> robot frame)."""
import pytest

from coordinate_transform import CameraToRobotTransform, pixel_to_angles_simple


@pytest.fixture
def t():
    return CameraToRobotTransform()


# --- pixel -> robot ------------------------------------------------------------------------

def test_image_centre_maps_to_camera_offset(t):
    assert t.pixel_to_robot_coords(320, 240) == pytest.approx((0.0, 0.0, 0.05))
    shifted = CameraToRobotTransform(camera_offset_x_mm=100, camera_offset_y_mm=-50)
    assert shifted.pixel_to_robot_coords(320, 240) == pytest.approx((0.1, -0.05, 0.05))


def test_axes_map_down_to_forward_and_right_to_minus_y(t):
    """Camera +y (down) -> robot +x; camera +x (right) -> robot -y."""
    x, y, _ = t.pixel_to_robot_coords(320, 340)
    assert x > 0 and y == pytest.approx(0)
    x, y, _ = t.pixel_to_robot_coords(420, 240)
    assert y < 0 and x == pytest.approx(0)


def test_perspective_scale_hand_computed(t):
    """100 px at a 50 mm target height: 1.25 mm/px / (450/500) = 1.3889 mm/px -> 138.9 mm."""
    x, _, _ = t.pixel_to_robot_coords(320, 340, target_height_mm=50)
    assert x == pytest.approx(0.1 * 1.25 / 0.9)


def test_target_at_or_above_camera_falls_back_to_flat_scale(t):
    x, _, z = t.pixel_to_robot_coords(320, 340, target_height_mm=600)
    assert x == pytest.approx(0.125) and z == pytest.approx(0.6)


# --- robot -> pixel ------------------------------------------------------------------------

@pytest.mark.parametrize("px, py", [(320, 240), (100, 50), (600, 400), (0, 0)])
def test_round_trip_is_within_one_pixel(t, px, py):
    """Pixel -> robot -> pixel returns the same pixel up to int truncation."""
    x, y, z = t.pixel_to_robot_coords(px, py)
    back = t.robot_to_pixel_coords(x, y, z)
    assert abs(back[0] - px) <= 1 and abs(back[1] - py) <= 1


def test_points_outside_the_view_are_clamped_to_the_image(t):
    assert t.robot_to_pixel_coords(5.0, 5.0, 0.05) == (0, 479)


def test_calibration_from_points_is_not_implemented(t):
    with pytest.raises(NotImplementedError):
        t.calibrate_from_points([(0, 0)], [(0, 0, 0)])


# --- pixel_to_angles_simple -------------------------------------------------------------------

def test_simple_angles_centre_and_corners():
    assert pixel_to_angles_simple(320, 240, 640, 480) == {f"j{i}": 0.0 for i in range(1, 7)}
    top_left = pixel_to_angles_simple(0, 0, 640, 480)
    assert (top_left["j1"], top_left["j2"]) == (-45.0, 30.0)
    bottom_right = pixel_to_angles_simple(640, 480, 640, 480, pan_range_deg=60, tilt_range_deg=40)
    assert (bottom_right["j1"], bottom_right["j2"]) == (30.0, -20.0)
