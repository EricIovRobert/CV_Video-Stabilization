"""Fake shake with known values, to test the stabilizer. Path columns: [x (px), y (px), angle (rad)]."""
import numpy as np

from stab.tracking import track_video
from stab.trajectory import to_trajectory
from stab.video import read_frames, video_info, write_video
from stab.warp import warp_frame


def generate_shake(
    frame_count: int,
    fps: float,
    seed: int,
    band_hz: tuple = (0.5, 8.0),
    amp_px: float = 4.0,
    max_rot_deg: float = 1.5,
) -> np.ndarray:
    """Random shake path (frame_count, 3). Same seed, same shake. Starts at zero."""
    random_generator = np.random.default_rng(seed)
    noise = random_generator.normal(size=(frame_count, 3))

    # Keep only frequencies inside band_hz
    spectrum = np.fft.rfft(noise, axis=0)
    frequencies = np.fft.rfftfreq(frame_count, d=1 / fps)
    spectrum[(frequencies < band_hz[0]) | (frequencies > band_hz[1])] = 0
    shake = np.fft.irfft(spectrum, n=frame_count, axis=0)

    shake = shake - shake[0]  # first frame at zero
    largest = np.abs(shake).max(axis=0)  # per column
    limits = np.array([amp_px, amp_px, np.deg2rad(max_rot_deg)])
    return shake / largest * limits  # biggest value of each column = its limit


def apply_shake(
    path: str, output_path: str, shake: np.ndarray, max_width: int = 720, codec: str = "mp4v"
) -> None:
    """Move every frame by the shake path and write the video."""
    fps = video_info(path)["fps"]

    def shaken_frames():
        # strict=True: error if the video and the shake have different lengths
        for frame, (dx, dy, angle) in zip(read_frames(path, max_width=max_width), shake, strict=True):
            yield warp_frame(frame, dx, dy, angle, zoom=1.0)

    write_video(output_path, shaken_frames(), fps, codec=codec)


def trajectory_rmse(estimated: np.ndarray, truth: np.ndarray) -> float:
    """RMS distance between two paths, ignoring a constant offset. Columns must share units."""
    difference = (estimated - estimated.mean(axis=0)) - (truth - truth.mean(axis=0))
    return float(np.sqrt((difference**2).mean()))


def shake_and_recover(
    path: str,
    output_path: str,
    amp_px: float,
    max_rot_deg: float,
    seed: int,
    cache_dir: str = "cache",
    codec: str = "mp4v",
) -> dict:
    """Add a known shake to a clip, track the result, and compare the recovered shake with the true one."""
    fps = video_info(path)["fps"]
    original_path = to_trajectory(track_video(path, cache_dir=cache_dir))
    shake = generate_shake(len(original_path), fps, seed=seed, amp_px=amp_px, max_rot_deg=max_rot_deg)
    apply_shake(path, output_path, shake, codec=codec)

    # The shaken video moves like (original + shake). Subtract the original to get the shake back.
    recovered = to_trajectory(track_video(output_path, cache_dir=cache_dir)) - original_path
    return {
        "shake": shake,
        "recovered": recovered,
        "error_xy_px": trajectory_rmse(recovered[:, :2], shake[:, :2]),
        # Same comparison per frame step: errors do not add up along the path
        "frame_error_xy_px": trajectory_rmse(np.diff(recovered[:, :2], axis=0), np.diff(shake[:, :2], axis=0)),
        "error_angle_rad": trajectory_rmse(recovered[:, 2:], shake[:, 2:]),
    }
