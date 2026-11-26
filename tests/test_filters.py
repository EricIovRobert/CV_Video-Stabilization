import numpy as np
import pytest

from stab.filters import FILTERS, fft_lowpass, gaussian, kalman_rts, moving_average

FRAMES_PER_SECOND = 30.0

# Every filter with parameters that smooth a little
FILTER_CALLS = {
    "moving_average": lambda trajectory: moving_average(trajectory, window=5),
    "gaussian": lambda trajectory: gaussian(trajectory, sigma=2.0),
    "fft_lowpass": lambda trajectory: fft_lowpass(
        trajectory, fps=FRAMES_PER_SECOND, cutoff_hz=2.0
    ),
    "kalman_rts": lambda trajectory: kalman_rts(trajectory, process_var=0.05, meas_var=1.0),
}


def make_two_sines(frame_count=300):
    """0.5 Hz (slow, wanted) + 8 Hz (fast, shake) sine waves, 3 columns."""
    seconds = np.arange(frame_count) / FRAMES_PER_SECOND
    slow = np.sin(2 * np.pi * 0.5 * seconds)
    fast = np.sin(2 * np.pi * 8.0 * seconds)
    return np.stack([slow + fast] * 3, axis=1), slow, fast


def amplitude_at(signal, frequency_hz):
    """Amplitude of one frequency in a 1D signal, via FFT."""
    spectrum = np.fft.rfft(signal)
    frequencies = np.fft.rfftfreq(len(signal), d=1 / FRAMES_PER_SECOND)
    bin_index = np.argmin(np.abs(frequencies - frequency_hz))
    return np.abs(spectrum[bin_index]) / (len(signal) / 2)


def test_registry_has_all_filters():
    assert set(FILTERS) == {"moving_average", "gaussian", "fft_lowpass", "kalman_rts"}


@pytest.mark.parametrize("filter_name", FILTER_CALLS)
def test_constant_signal_unchanged(filter_name):
    trajectory = np.tile([3.0, -2.0, 0.5], (100, 1))
    smoothed = FILTER_CALLS[filter_name](trajectory)
    np.testing.assert_allclose(smoothed, trajectory, atol=1e-6)


@pytest.mark.parametrize("filter_name", FILTER_CALLS)
def test_output_has_same_shape(filter_name):
    trajectory = np.random.default_rng(0).normal(size=(50, 3))
    assert FILTER_CALLS[filter_name](trajectory).shape == (50, 3)


@pytest.mark.parametrize("frame_count", [1, 3])
@pytest.mark.parametrize("filter_name", FILTER_CALLS)
def test_very_short_input_does_not_crash(filter_name, frame_count):
    trajectory = np.random.default_rng(0).normal(size=(frame_count, 3))
    smoothed = FILTER_CALLS[filter_name](trajectory)
    assert smoothed.shape == (frame_count, 3)
    assert not np.any(np.isnan(smoothed))


def test_fft_lowpass_removes_fast_keeps_slow():
    trajectory, _, _ = make_two_sines()
    smoothed = fft_lowpass(trajectory, fps=FRAMES_PER_SECOND, cutoff_hz=2.0)
    assert amplitude_at(smoothed[:, 0], 8.0) < 0.05
    assert amplitude_at(smoothed[:, 0], 0.5) > 0.95


def test_gaussian_reduces_fast_more_than_slow():
    trajectory, _, _ = make_two_sines()
    smoothed = gaussian(trajectory, sigma=5.0)
    assert amplitude_at(smoothed[:, 0], 8.0) < 0.05
    assert amplitude_at(smoothed[:, 0], 0.5) > 0.7


def test_kalman_reduces_noise():
    seconds = np.arange(300) / FRAMES_PER_SECOND
    clean = np.stack([10 * np.sin(2 * np.pi * 0.25 * seconds)] * 3, axis=1)
    noisy = clean + np.random.default_rng(0).normal(0, 1.0, clean.shape)

    # Gentle settings: strong smoothing would also flatten the sine itself
    smoothed = kalman_rts(noisy, process_var=0.1, meas_var=1.0)

    noisy_error = np.sqrt(((noisy - clean) ** 2).mean())
    smoothed_error = np.sqrt(((smoothed - clean) ** 2).mean())
    assert smoothed_error < 0.6 * noisy_error


def test_kalman_rts_has_no_lag_on_a_ramp():
    # A forward-only filter would trail behind a ramp by several pixels
    ramp = np.stack([0.5 * np.arange(200)] * 3, axis=1)
    smoothed = kalman_rts(ramp, process_var=0.05, meas_var=1.0)
    middle = slice(30, 170)  # skip the edges
    assert np.abs(smoothed[middle] - ramp[middle]).max() < 0.1


def test_kalman_smaller_process_var_smooths_more():
    noisy = np.random.default_rng(0).normal(size=(200, 3))
    strong = kalman_rts(noisy, process_var=0.01, meas_var=1.0)
    weak = kalman_rts(noisy, process_var=1.0, meas_var=1.0)
    assert np.abs(np.diff(strong, axis=0)).mean() < np.abs(np.diff(weak, axis=0)).mean()


def test_moving_average_reduces_fast_more_than_slow():
    trajectory, _, _ = make_two_sines()
    smoothed = moving_average(trajectory, window=15)
    assert amplitude_at(smoothed[:, 0], 8.0) < 0.1
    assert amplitude_at(smoothed[:, 0], 0.5) > 0.7
