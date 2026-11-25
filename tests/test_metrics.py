import numpy as np
import pytest

from stab.metrics import cropping_ratio, distortion, hf_rms, psd, stability_score

FRAMES_PER_SECOND = 30.0
FRAME_COUNT = 300  # 10 seconds


def sine_path(frequency_hz, amplitude, column=0):
    """Path (N, 3) where one column is a sine wave and the others are zero."""
    seconds = np.arange(FRAME_COUNT) / FRAMES_PER_SECOND
    path = np.zeros((FRAME_COUNT, 3))
    path[:, column] = amplitude * np.sin(2 * np.pi * frequency_hz * seconds)
    return path


def test_stability_score_slow_motion_is_near_one():
    assert stability_score(sine_path(0.5, 10), FRAMES_PER_SECOND) > 0.95


def test_stability_score_fast_shake_is_near_zero():
    assert stability_score(sine_path(8.0, 10), FRAMES_PER_SECOND) < 0.05


def test_stability_score_not_hidden_by_big_slow_drift():
    # Big slow drift + small fast shake. A score based on position would give 0.9999 here.
    path = sine_path(0.5, 500) + sine_path(8.0, 5)
    assert stability_score(path, FRAMES_PER_SECOND) < 0.99


def test_hf_rms_of_constant_path_is_zero():
    path = np.full((FRAME_COUNT, 3), 7.0)
    assert hf_rms(path, FRAMES_PER_SECOND) == pytest.approx(0.0, abs=1e-6)


def test_hf_rms_measures_shake_above_cutoff():
    # 5 Hz sine, amplitude 10 px: RMS = 10 / sqrt(2)
    assert hf_rms(sine_path(5.0, 10), FRAMES_PER_SECOND, cutoff_hz=2.0) == pytest.approx(
        10 / np.sqrt(2), abs=0.5
    )


def test_hf_rms_ignores_motion_below_cutoff():
    assert hf_rms(sine_path(0.5, 100), FRAMES_PER_SECOND, cutoff_hz=2.0) < 1.0


def test_hf_rms_angle_counts_only_when_converted_to_pixels():
    angle_shake = sine_path(5.0, 0.01, column=2)  # 0.01 rad
    assert hf_rms(angle_shake, FRAMES_PER_SECOND) == pytest.approx(0.0, abs=1e-6)
    # at 360 px from center: amplitude 3.6 px, RMS 3.6 / sqrt(2)
    assert hf_rms(angle_shake, FRAMES_PER_SECOND, angle_to_px=360) == pytest.approx(
        3.6 / np.sqrt(2), abs=0.3
    )


def test_hf_rms_very_short_path_does_not_crash():
    assert np.isfinite(hf_rms(np.random.default_rng(0).normal(size=(5, 3)), FRAMES_PER_SECOND))


def test_cropping_ratio():
    assert cropping_ratio(1.25) == pytest.approx(0.8)


def test_distortion_is_mean_scale_drift():
    motion = np.array([[0, 0, 0, 1.00, 1], [0, 0, 0, 1.02, 1], [0, 0, 0, 0.98, 1]])
    assert distortion(motion) == pytest.approx(0.04 / 3)


def test_psd_peak_is_at_the_signal_frequency():
    frequencies, power = psd(sine_path(3.0, 10)[:, 0], FRAMES_PER_SECOND)
    assert frequencies[np.argmax(power)] == pytest.approx(3.0, abs=0.2)
