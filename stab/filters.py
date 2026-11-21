"""Smoothing filters for the camera path. Input and output: (N, 3) array, columns filtered separately."""
import numpy as np
from scipy.ndimage import gaussian_filter1d


def moving_average(trajectory: np.ndarray, window: int) -> np.ndarray:
    """Average of `window` neighbouring frames. Window is made odd and fitted to the length."""
    frame_count = len(trajectory)
    window = min(window, frame_count)
    if window % 2 == 0:
        window -= 1
    window = max(window, 1)

    half = window // 2
    padded = np.pad(trajectory, ((half, half), (0, 0)), mode="edge")  # repeat edge values
    kernel = np.ones(window) / window
    return np.stack(
        [np.convolve(padded[:, column], kernel, mode="valid") for column in range(trajectory.shape[1])],
        axis=1,
    )


def gaussian(trajectory: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian-weighted average. sigma is in frames."""
    return gaussian_filter1d(trajectory, sigma=sigma, axis=0, mode="nearest")


def fft_lowpass(trajectory: np.ndarray, fps: float, cutoff_hz: float) -> np.ndarray:
    """Remove all frequencies above cutoff_hz using the FFT."""
    frame_count = len(trajectory)
    # Subtract the straight line from first to last value, so the signal starts and ends
    # at 0 (the FFT assumes it repeats; a jump at the ends would cause ringing)
    line = np.linspace(trajectory[0], trajectory[-1], frame_count)
    spectrum = np.fft.rfft(trajectory - line, axis=0)
    frequencies = np.fft.rfftfreq(frame_count, d=1 / fps)
    spectrum[frequencies > cutoff_hz] = 0
    return np.fft.irfft(spectrum, n=frame_count, axis=0) + line


# Pipeline calls FILTERS[name](trajectory, **parameters)
FILTERS = {
    "moving_average": moving_average,
    "gaussian": gaussian,
    "fft_lowpass": fft_lowpass,
}
