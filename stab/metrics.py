"""Numbers that say how good a stabilization is. Path: (N, 3) [x, y, angle]; motion: (N-1, 5) from tracking."""
import numpy as np
from scipy.signal import welch

from stab.trajectory import to_trajectory


def _path_columns(path: np.ndarray, angle_to_px: float) -> np.ndarray:
    """x, y in pixels, plus angle converted to pixels if angle_to_px > 0."""
    columns = [path[:, 0], path[:, 1]]
    if angle_to_px > 0:
        columns.append(path[:, 2] * angle_to_px)
    return np.stack(columns, axis=1)


def hf_rms(path: np.ndarray, fps: float, cutoff_hz: float = 2.0, angle_to_px: float = 0.0) -> float:
    """RMS size (px) of the shake above cutoff_hz. angle_to_px: use width / 2 to count rotation."""
    columns = _path_columns(path, angle_to_px)
    frame_count = len(columns)
    # Remove the straight line first/last, so the FFT sees no jump at the ends
    columns = columns - np.linspace(columns[0], columns[-1], frame_count)
    spectrum = np.fft.rfft(columns, axis=0)
    frequencies = np.fft.rfftfreq(frame_count, d=1 / fps)
    spectrum[frequencies <= cutoff_hz] = 0  # opposite of the filter: keep only the fast part = shake
    shake = np.fft.irfft(spectrum, n=frame_count, axis=0)

    trim = int(fps) if frame_count > 4 * int(fps) else 0  # skip FFT edge effects
    shake = shake[trim : frame_count - trim]
    # RMS: square (no +/- cancelling), mean over frames, root = typical shake in px
    return float(np.sqrt((shake**2).sum(axis=1).mean()))


def stability_score(path: np.ndarray, fps: float, cutoff_hz: float = 2.0, angle_to_px: float = 0.0) -> float:
    """Share (0 to 1) of the camera speed power below cutoff_hz. 1 = only slow, intended motion.

    Uses speed (frame-to-frame motion), not position: a big slow drift
    would otherwise hide the shake.
    """
    speed = np.diff(_path_columns(path, angle_to_px), axis=0)
    power = np.abs(np.fft.rfft(speed, axis=0)) ** 2
    frequencies = np.fft.rfftfreq(len(speed), d=1 / fps)
    power = power[1:]  # drop 0 Hz (steady drift)
    frequencies = frequencies[1:]
    total = power.sum()
    if total == 0:
        return 1.0
    return float(power[frequencies <= cutoff_hz].sum() / total)


def cropping_ratio(zoom: float) -> float:
    """Share of the frame that is kept."""
    return 1.0 / zoom


def distortion(motion: np.ndarray) -> float:
    """Mean per-frame scale change |scale - 1|. Only a proxy: our model has no shear or perspective."""
    return float(np.abs(motion[:, 3] - 1.0).mean())


def psd(path_column: np.ndarray, fps: float):
    """Power spectrum of one path column: (frequencies in Hz, power)."""
    return welch(path_column, fs=fps, nperseg=min(256, len(path_column)))


def score_motion(motion: np.ndarray, fps: float, width: int, cutoff_hz: float = 2.0) -> dict:
    """Stability, shake (px) and distortion of one video, from its tracked motion."""
    camera_path = to_trajectory(motion)
    angle_to_px = width / 2  # count rotation as pixels at the image edge
    return {
        "stability_score": stability_score(camera_path, fps, cutoff_hz, angle_to_px),
        "shake_rms_px": hf_rms(camera_path, fps, cutoff_hz, angle_to_px),
        "distortion": distortion(motion),
    }
