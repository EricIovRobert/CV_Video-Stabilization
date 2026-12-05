import csv

import numpy as np
import pytest

from evaluate import evaluate_clip, write_report
from stab.synth import apply_shake, generate_shake

SMALL_GRID = {"gaussian": [{"sigma": 3.0}], "fft_lowpass": [{"cutoff_hz": 2.0}]}
METRIC_KEYS = ["zoom_needed", "crop_kept", "stability_score", "shake_rms_px", "distortion"]


@pytest.fixture
def shaky_clip(tmp_video, tmp_path):
    path = str(tmp_path / "shaky.mp4")
    apply_shake(tmp_video(60), path, generate_shake(60, 25.0, seed=0))
    return path


def test_evaluate_clip_gives_raw_row_plus_one_row_per_setting(shaky_clip, tmp_path):
    rows = evaluate_clip(shaky_clip, SMALL_GRID, cache_dir=str(tmp_path / "cache"))

    assert [row["filter"] for row in rows] == ["raw", "gaussian", "fft_lowpass"]
    for row in rows:
        assert row["clip"] == "shaky"
        assert all(np.isfinite(row[key]) for key in METRIC_KEYS)


def test_evaluate_clip_filtered_rows_beat_raw(shaky_clip, tmp_path):
    raw, *filtered = evaluate_clip(shaky_clip, SMALL_GRID, cache_dir=str(tmp_path / "cache"))

    for row in filtered:
        assert row["stability_score"] >= raw["stability_score"]
        assert row["shake_rms_px"] < raw["shake_rms_px"]


def test_write_report_creates_tables_and_plots(shaky_clip, tmp_path):
    paths_for_spectrum = {}
    rows = evaluate_clip(
        shaky_clip, SMALL_GRID, cache_dir=str(tmp_path / "cache"), camera_paths=paths_for_spectrum
    )
    output_folder = tmp_path / "report"

    write_report(rows, paths_for_spectrum, gimbal_path=None, fps=25.0, width=64,
                 output_folder=str(output_folder))

    for file_name in ["tradeoff_shaky.csv", "tradeoff_shaky.png", "psd_shaky.png"]:
        assert (output_folder / file_name).stat().st_size > 0
    with open(output_folder / "tradeoff_shaky.csv") as table_file:
        assert len(list(csv.DictReader(table_file))) == 3
