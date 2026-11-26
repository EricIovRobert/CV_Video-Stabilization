"""Usage: python evaluate.py                      (all clips in data/)
       python evaluate.py data/video_city.mp4  (only these clips)
Runs every filter setting in GRID and writes tables and plots to output/8_evaluation/."""
import argparse
import csv
import glob
import os
import tempfile
import warnings

import matplotlib

matplotlib.use("Agg")  # only save plots, no windows
import matplotlib.pyplot as plt
import numpy as np

from stab.metrics import cropping_ratio, distortion, hf_rms, psd, stability_score
from stab.pipeline import stabilize
from stab.tracking import track_video
from stab.trajectory import to_trajectory
from stab.video import read_frames, video_info
from stab.warp import auto_zoom, corrections

# Settings to compare. Edit here.
GRID = {
    "moving_average": [{"window": 3}, {"window": 5}, {"window": 9}, {"window": 15}, {"window": 31}],
    "gaussian": [{"sigma": 1.0}, {"sigma": 2.0}, {"sigma": 3.0}, {"sigma": 8.0}, {"sigma": 15.0}],
    "fft_lowpass": [{"cutoff_hz": 1.0}, {"cutoff_hz": 2.0}, {"cutoff_hz": 3.0}],
    "kalman_rts": [
        {"process_var": 0.1, "meas_var": 1.0},
        {"process_var": 1.0, "meas_var": 1.0},
        {"process_var": 5.0, "meas_var": 1.0},
    ],
}
METRIC_CUTOFF_HZ = 2.0  # motion above this counts as shake, same for every filter


def _score(motion: np.ndarray, fps: float, width: int) -> dict:
    """Metrics of one video, from its tracked motion."""
    camera_path = to_trajectory(motion)
    angle_to_px = width / 2  # count rotation as pixels at the image edge
    return {
        "stability_score": stability_score(camera_path, fps, METRIC_CUTOFF_HZ, angle_to_px),
        "shake_rms_px": hf_rms(camera_path, fps, METRIC_CUTOFF_HZ, angle_to_px),
        "distortion": distortion(motion),
    }


def evaluate_clip(path: str, grid: dict, cache_dir: str = "cache", camera_paths: dict = None) -> list:
    """One row for the raw clip and one per filter setting.

    Pass a dict as camera_paths to also get the measured path of each video (for spectrum plots).
    """
    clip_name = os.path.splitext(os.path.basename(path))[0]
    fps = video_info(path)["fps"]
    height, width = next(read_frames(path)).shape[:2]
    raw_motion = track_video(path, cache_dir=cache_dir)

    raw_row = {"clip": clip_name, "filter": "raw", "setting": "", "zoom_needed": 1.0,
               "borders_show": False, "crop_kept": 1.0, **_score(raw_motion, fps, width)}
    rows = [raw_row]
    if camera_paths is not None:
        camera_paths[("raw", "")] = to_trajectory(raw_motion)

    for filter_name, settings in grid.items():
        for parameters in settings:
            setting_text = " ".join(f"{name}={value}" for name, value in parameters.items())
            print(f"  {clip_name}: {filter_name} {setting_text}", flush=True)

            # Render the stabilized video, track it again, then delete it
            with tempfile.TemporaryDirectory() as temporary_folder:
                output_path = os.path.join(temporary_folder, "stabilized.mp4")
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)  # recorded as borders_show
                    result = stabilize(path, output_path, filter_name, dict(parameters), cache_dir=cache_dir)
                output_motion = track_video(output_path, cache_dir=temporary_folder)

            correction_path = corrections(result["trajectory"], result["smooth"])
            zoom_needed = auto_zoom(correction_path, width, height, cap=np.inf)
            rows.append({"clip": clip_name, "filter": filter_name, "setting": setting_text,
                         "zoom_needed": zoom_needed,
                         "borders_show": bool(zoom_needed > result["zoom"] + 1e-9),
                         "crop_kept": cropping_ratio(zoom_needed),
                         **_score(output_motion, fps, width)})
            if camera_paths is not None:
                camera_paths[(filter_name, setting_text)] = to_trajectory(output_motion)
    return rows


def _write_csv(file_path: str, rows: list) -> None:
    with open(file_path, "w", newline="") as table_file:
        writer = csv.DictWriter(table_file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _plot_tradeoff(rows: list, file_path: str) -> None:
    """How much of the frame we keep (x) against how good the result is (y)."""
    figure, axes = plt.subplots(1, 2, figsize=(13, 5))
    panels = [("stability_score", "stability score (higher is better)"),
              ("shake_rms_px", "shake left above 2 Hz, px (lower is better)")]
    raw_row = rows[0]
    for axis, (key, label) in zip(axes, panels):
        for filter_name in dict.fromkeys(row["filter"] for row in rows[1:]):
            selected = sorted((row for row in rows if row["filter"] == filter_name),
                              key=lambda row: row["crop_kept"])
            axis.plot([row["crop_kept"] for row in selected], [row[key] for row in selected],
                      marker="o", label=filter_name)
        axis.axhline(raw_row[key], color="gray", linestyle="--", label="raw")
        axis.axvline(1 / 1.3, color="red", linestyle=":", label="zoom cap 1.3")
        axis.set_xlabel("part of frame kept (1 / zoom needed)")
        axis.set_ylabel(label)
    axes[0].legend(fontsize=8)
    figure.suptitle(f"{raw_row['clip']}: quality against crop")
    figure.tight_layout()
    figure.savefig(file_path, dpi=90)
    plt.close(figure)


def _plot_spectrum(clip_name: str, camera_paths: dict, fps: float, file_path: str) -> None:
    """Spectrum of x motion: raw against the middle setting of each filter."""
    settings_by_filter = {}
    for filter_name, setting_text in camera_paths:
        settings_by_filter.setdefault(filter_name, []).append(setting_text)

    figure, axis = plt.subplots(figsize=(11, 5))
    for filter_name, setting_texts in settings_by_filter.items():
        setting_text = setting_texts[len(setting_texts) // 2]
        speed = np.diff(camera_paths[(filter_name, setting_text)][:, 0])  # speed: drift does not hide shake
        frequencies, power = psd(speed, fps)
        axis.semilogy(frequencies, power, label=f"{filter_name} {setting_text}",
                      linewidth=3 if filter_name == "raw" else 1.2,
                      color="lightgray" if filter_name == "raw" else None)
    axis.axvline(METRIC_CUTOFF_HZ, color="black", linestyle=":")
    axis.set_xlim(0, min(12, fps / 2))
    axis.set_xlabel("frequency (Hz)")
    axis.set_ylabel("power of x speed")
    axis.set_title(f"{clip_name}: spectrum before and after")
    axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(file_path, dpi=90)
    plt.close(figure)


def write_report(rows: list, camera_paths: dict, fps: float, output_folder: str) -> None:
    """Table and two plots for one clip."""
    os.makedirs(output_folder, exist_ok=True)
    clip_name = rows[0]["clip"]
    _write_csv(os.path.join(output_folder, f"tradeoff_{clip_name}.csv"), rows)
    _plot_tradeoff(rows, os.path.join(output_folder, f"tradeoff_{clip_name}.png"))
    _plot_spectrum(clip_name, camera_paths, fps, os.path.join(output_folder, f"psd_{clip_name}.png"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clips", nargs="*", help="video files; default: everything in data/")
    parser.add_argument("--out", default="output/8_evaluation")
    arguments = parser.parse_args()
    clips = arguments.clips or sorted(glob.glob("data/*"))

    for number, path in enumerate(clips, start=1):
        print(f"[{number}/{len(clips)}] {path}", flush=True)
        camera_paths = {}
        rows = evaluate_clip(path, GRID, camera_paths=camera_paths)
        write_report(rows, camera_paths, video_info(path)["fps"], arguments.out)

    # results.csv = all per-clip tables together, also from earlier runs
    all_rows = []
    for table_path in sorted(glob.glob(os.path.join(arguments.out, "tradeoff_*.csv"))):
        with open(table_path) as table_file:
            all_rows.extend(csv.DictReader(table_file))
    _write_csv(os.path.join(arguments.out, "results.csv"), all_rows)
    print("saved", os.path.join(arguments.out, "results.csv"))


if __name__ == "__main__":
    main()
