"""Unit tests for modules/kinematics.py (pure numpy; no robot needed)."""
import numpy as np
import pytest

import kinematics as k

REACHABLE = [(0.17, 0.0, 0.15), (0.2, 0.05, 0.1), (0.15, -0.1, 0.12), (0.12, 0.12, 0.2)]


# --- IK / FK round trip ------------------------------------------------------------------

@pytest.mark.parametrize("target", REACHABLE)
def test_forward_kinematics_reproduces_the_ik_target(target):
    """fk(ik(p)) == p: the two solvers agree on the arm's geometry."""
    angles = k.compute_inverse_kinematics(*target)
    assert np.allclose(k.compute_forward_kinematics(angles), target, atol=1e-9)


@pytest.mark.parametrize("wrist_angle", [0.0, np.pi / 6, np.pi / 3, np.pi / 2])
def test_round_trip_holds_for_any_wrist_approach_angle(wrist_angle):
    angles = k.compute_inverse_kinematics(0.17, 0.0, 0.15, wrist_angle=wrist_angle)
    assert np.allclose(k.compute_forward_kinematics(angles), (0.17, 0.0, 0.15), atol=1e-9)


@pytest.mark.parametrize("seed", range(5))
def test_ik_recovers_joint_angles_of_an_elbow_up_pose(seed):
    """ik(fk(q)) == q for poses in the elbow-up branch that IK chooses (j3 < 0),
    with the wrist constraint j2 + j3 + j4 = wrist_angle - pi/2."""
    rng = np.random.default_rng(seed)
    j1, j2, j3 = rng.uniform(-0.8, 0.8), rng.uniform(0.2, 1.2), rng.uniform(-2.0, -0.3)
    wrist = np.pi / 2
    q = np.array([j1, j2, j3, wrist - np.pi / 2 - (j2 + j3), 0.0, 0.0])
    p = k.compute_forward_kinematics(q)
    assert np.allclose(k.compute_inverse_kinematics(*p, wrist_angle=wrist), q, atol=1e-7)


def test_ik_returns_four_or_six_joints():
    assert k.compute_inverse_kinematics(0.17, 0, 0.15).shape == (6,)
    assert k.compute_inverse_kinematics(0.17, 0, 0.15, include_gripper=False).shape == (4,)


def test_base_rotation_points_at_the_target():
    assert k.compute_inverse_kinematics(0.12, 0.12, 0.2)[0] == pytest.approx(np.pi / 4)


# --- reachability ---------------------------------------------------------------------------

@pytest.mark.parametrize("target", [(0.6, 0.0, 0.1), (0.0, 0.0, 0.6)])
def test_targets_beyond_upper_arm_plus_forearm_raise(target):
    with pytest.raises(ValueError, match="unreachable"):
        k.compute_inverse_kinematics(*target)


def test_wrist_point_on_the_shoulder_is_too_close():
    """With a level wrist (wrist_angle=0) the wrist sits L5 behind the tip; placing it exactly
    on the shoulder (L1 forward, L2 up) is inside the |L3 - L4| dead zone."""
    with pytest.raises(ValueError, match="too close"):
        k.compute_inverse_kinematics(k.L1 + k.L5, 0.0, k.L2, wrist_angle=0.0)


def test_is_position_reachable_agrees_with_ik():
    assert k.is_position_reachable(0.2, 0.0, 0.1) is True
    assert k.is_position_reachable(0.5, 0.0, 0.1) is False


def test_workspace_max_reach_is_sum_of_links():
    lim = k.get_workspace_limits()
    assert lim["radius_max"] == pytest.approx(k.L1 + k.L3 + k.L4 + k.L5)
    assert lim["y_min"] == -lim["y_max"]


@pytest.mark.xfail(strict=True, reason="BUG: radius_min = L3 + L4 + L5 - L1 (~0.375 m) is larger than "
                   "the radius of targets IK reaches, e.g. 0.17 m straight ahead")
def test_reachable_targets_lie_within_reported_workspace_radius():
    lim = k.get_workspace_limits()
    for x, y, z in REACHABLE:
        assert lim["radius_min"] <= np.hypot(x, y) <= lim["radius_max"]


# --- angle conventions ----------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(3))
def test_dh_and_mechanical_angle_conversions_are_inverses(seed):
    q = np.random.default_rng(seed).uniform(-np.pi, np.pi, 6)
    assert np.allclose(k.mechanical_to_dh_angles(k.dh_to_mechanical_angles(q)), q)
    assert np.allclose(k.dh_to_mechanical_angles(k.mechanical_to_dh_angles(q)), q)


def test_wrist_roll_uses_the_gear_ratio():
    q = np.zeros(6)
    q[4] = 1.6028533
    assert k.dh_to_mechanical_angles(q)[4] == pytest.approx(-1.0)


# --- speed-limited controller --------------------------------------------------------------

def test_close_to_target_threshold_is_inclusive():
    assert k.is_close_to_target(np.zeros(3), np.array([0.01, 0, 0]))
    assert not k.is_close_to_target(np.zeros(3), np.array([0.0101, 0, 0]))


def test_controller_step_is_limited_by_speed_and_points_at_target():
    """0.4 m/s for 0.033 s = 13.2 mm along the line to the target (the docstring's example)."""
    cur, tgt = np.array([0.15, 0.0, 0.1]), np.array([0.25, 0.0, 0.15])
    nxt = k.get_instantaneous_controller_target(cur, tgt, 0.4, 0.033)
    assert np.linalg.norm(nxt - cur) == pytest.approx(0.0132)
    direction = (tgt - cur) / np.linalg.norm(tgt - cur)
    assert np.allclose((nxt - cur) / np.linalg.norm(nxt - cur), direction)


def test_controller_snaps_to_target_when_close_or_within_one_step():
    cur = np.array([0.15, 0.0, 0.1])
    assert np.array_equal(k.get_instantaneous_controller_target(cur, cur + [0.005, 0, 0], 0.4, 0.033), cur + [0.005, 0, 0])
    assert np.array_equal(k.get_instantaneous_controller_target(cur, cur + [0.05, 0, 0], 10.0, 0.1), cur + [0.05, 0, 0])
