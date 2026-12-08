"""Smoothing filters for the camera path. Input and output: (N, 3) array, columns filtered separately."""
import numpy as np
from scipy.ndimage import gaussian_filter1d


def moving_average(trajectory: np.ndarray, window: int) -> np.ndarray:
    """Average of `window` neighbouring frames. Window is made odd and fitted to the length."""
    frame_count = len(trajectory)
    window = min(window, frame_count)
    if window % 2 == 0:  # odd window = same number of frames on each side
        window -= 1
    window = max(window, 1)

    half = window // 2
    padded = np.pad(trajectory, ((half, half), (0, 0)), mode="edge")  # repeat edge values
    kernel = np.ones(window) / window  # equal weights = plain average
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
    spectrum[frequencies > cutoff_hz] = 0  # delete fast waves (shake), keep slow ones (wanted motion)
    return np.fft.irfft(spectrum, n=frame_count, axis=0) + line  # back to a path, line added back


def kalman_rts(trajectory: np.ndarray, process_var: float, meas_var: float) -> np.ndarray:
    """Kalman filter + RTS smoother. Smaller process_var / meas_var = smoother path.

    Model: the true position is a random walk (moves by noise with variance process_var each
    frame); the measured path is that position plus noise with variance meas_var.
    """
    frame_count = len(trajectory)
    filtered = np.zeros_like(trajectory, dtype=np.float64)
    predicted = np.zeros_like(filtered)
    filtered_var = np.zeros(frame_count)  # same for all columns, so one number per frame
    predicted_var = np.zeros(frame_count)

    # Forward pass: use frames 0..t to estimate frame t
    filtered[0] = trajectory[0]
    filtered_var[0] = meas_var
    for t in range(1, frame_count):
        predicted[t] = filtered[t - 1]  # guess: camera stays where it was
        predicted_var[t] = filtered_var[t - 1] + process_var  # less sure after each step
        gain = predicted_var[t] / (predicted_var[t] + meas_var)  # trust in the new measurement
        filtered[t] = predicted[t] + gain * (trajectory[t] - predicted[t])  # move part of the way to the measurement
        filtered_var[t] = (1 - gain) * predicted_var[t]

    # Backward pass (Rauch-Tung-Striebel): also use the frames after t
    smoothed = filtered.copy()
    for t in range(frame_count - 2, -1, -1):
        backward_gain = filtered_var[t] / predicted_var[t + 1]
        # Correct frame t with what the next frame turned out to be
        smoothed[t] = filtered[t] + backward_gain * (smoothed[t + 1] - predicted[t + 1])
    return smoothed


# Pipeline calls FILTERS[name](trajectory, **parameters)
FILTERS = {
    "moving_average": moving_average,
    "gaussian": gaussian,
    "fft_lowpass": fft_lowpass,
    "kalman_rts": kalman_rts,
}
