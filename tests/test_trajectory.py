import numpy as np

from stab.trajectory import to_trajectory


def test_to_trajectory_shape_start_and_total():
    # columns: dx, dy, angle, scale, inlier_ratio
    motion = np.array(
        [
            [1.0, 2.0, 0.1, 1.0, 1.0],
            [3.0, -1.0, 0.2, 1.0, 1.0],
            [-2.0, 4.0, -0.1, 1.0, 1.0],
        ]
    )
    trajectory = to_trajectory(motion)

    assert trajectory.shape == (4, 3)
    np.testing.assert_array_equal(trajectory[0], [0, 0, 0])
    np.testing.assert_allclose(trajectory[-1], [2.0, 5.0, 0.2])


def test_to_trajectory_single_frame_video_has_one_point():
    # 1 frame -> 0 motions -> trajectory is just the start point
    trajectory = to_trajectory(np.empty((0, 5)))
    assert trajectory.shape == (1, 3)
