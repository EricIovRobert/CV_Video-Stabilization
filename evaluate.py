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

from stab.metrics import cropping_ratio, psd, score_motion
from stab.pipeline import stabilize
from stab.tracking import track_video
from stab.trajectory import to_trajectory
from stab.video import read_frames, video_info
from stab.warp import auto_zoom, corrections

# Settings to compare. Edit here.
GRID = {
    "moving_average": [{"window": 3}, {"window": 5}, {"window": 9}, {"window": 15}, {"window": 31}],
    "gaussian": [{"sigma": 1.0}, {"sigma": 2.0}, {"sigma": 3.0}, {"sigma": 8.0}, {"sigma": 15.0}],
    "fft_lowpass": [{"cutoff_hz": 1.0}, {"cutoff_hz": 1.5}, {"cutoff_hz": 2.0}, {"cutoff_hz": 3.0}],
    "kalman_rts": [
        {"process_var": 0.1, "meas_var": 1.0},
        {"process_var": 1.0, "meas_var": 1.0},
        {"process_var": 5.0, "meas_var": 1.0},
    ],
}
METRIC_CUTOFF_HZ = 2.0  # motion above this counts as shake, same for every filter


def evaluate_clip(path: str, grid: dict, cache_dir: str = "cache", camera_paths: dict = None) -> list:
    """One row for the raw clip and one per filter setting.

    Pass a dict as camera_paths to also get the measured path of each video (for spectrum plots).
    """
    clip_name = os.path.splitext(os.path.basename(path))[0]
    fps = video_info(path)["fps"]
    height, width = next(read_frames(path)).shape[:2]
    raw_motion = track_video(path, cache_dir=cache_dir)

    raw_row = {"clip": clip_name, "filter": "raw", "setting": "", "zoom_needed": 1.0,
               "borders_show": False, "crop_kept": 1.0, **score_motion(raw_motion, fps, width, METRIC_CUTOFF_HZ)}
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
                         **score_motion(output_motion, fps, width, METRIC_CUTOFF_HZ)})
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
              ("shake_rms_px", f"shake left above {METRIC_CUTOFF_HZ} Hz, px (lower is better)")]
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


def _speed_spectrum(camera_path: np.ndarray, fps: float, width: int):
    """Power of the camera speed: x, y and rotation (as px at the image edge) added up."""
    columns = np.column_stack([camera_path[:, 0], camera_path[:, 1], camera_path[:, 2] * width / 2])
    speed = np.diff(columns, axis=0)  # speed: drift does not hide shake
    spectra = [psd(speed[:, column], fps) for column in range(3)]
    return spectra[0][0], sum(power for _, power in spectra)


def _plot_spectrum(clip_name: str, camera_paths: dict, gimbal_path, fps: float, width: int, file_path: str) -> None:
    """One row per filter. Left: gimbal clip. Right: raw clip and every setting of that filter. Same y-axis."""
    settings_by_filter = {}
    for filter_name, setting_text in camera_paths:
        if filter_name != "raw":
            settings_by_filter.setdefault(filter_name, []).append(setting_text)

    row_count = len(settings_by_filter)
    figure, axes = plt.subplots(row_count, 2, figsize=(13, 3.2 * row_count), sharex=True, sharey=True, squeeze=False)
    for (filter_name, setting_texts), (gimbal_axis, filter_axis) in zip(settings_by_filter.items(), axes):
        if gimbal_path is not None:
            gimbal_axis.semilogy(*_speed_spectrum(gimbal_path, fps, width), color="black")
            gimbal_axis.set_title("gimbal ON")
        else:
            gimbal_axis.set_title("gimbal ON: no clip found")

        filter_axis.semilogy(*_speed_spectrum(camera_paths[("raw", "")], fps, width),
                             color="lightgray", linewidth=3, label="raw")
        for setting_text in setting_texts:
            filter_axis.semilogy(*_speed_spectrum(camera_paths[(filter_name, setting_text)], fps, width),
                                 label=setting_text)
        filter_axis.set_title(f"gimbal OFF + {filter_name}")
        filter_axis.legend(fontsize=7)

        for axis in (gimbal_axis, filter_axis):
            axis.axvline(METRIC_CUTOFF_HZ, color="black", linestyle=":")
            axis.set_ylabel("power of camera speed")
    for axis in axes[-1]:
        axis.set_xlim(0, min(12, fps / 2))
        axis.set_xlabel("frequency (Hz)")
    figure.suptitle(f"{clip_name}: spectrum, gimbal against each filter (dotted: {METRIC_CUTOFF_HZ} Hz)")
    figure.tight_layout()
    figure.savefig(file_path, dpi=90)
    plt.close(figure)


def _find_gimbal_clip(clip_path: str):
    """data/x-unstabilized-trimmed.mp4 -> data/x-stabilized.<any extension>, or None."""
    clip_name = os.path.splitext(os.path.basename(clip_path))[0]
    if "-unstabilized" not in clip_name:
        return None
    gimbal_name = clip_name.split("-unstabilized")[0] + "-stabilized"
    matches = glob.glob(os.path.join(os.path.dirname(clip_path), gimbal_name + ".*"))
    return matches[0] if matches else None


def write_report(rows: list, camera_paths: dict, gimbal_path, fps: float, width: int, output_folder: str) -> None:
    """Table for one clip, plus two plots if filters were run."""
    os.makedirs(output_folder, exist_ok=True)
    clip_name = rows[0]["clip"]
    _write_csv(os.path.join(output_folder, f"tradeoff_{clip_name}.csv"), rows)
    if len(rows) == 1:  # --raw-only: nothing to plot
        return
    _plot_tradeoff(rows, os.path.join(output_folder, f"tradeoff_{clip_name}.png"))
    _plot_spectrum(clip_name, camera_paths, gimbal_path, fps, width,
                   os.path.join(output_folder, f"psd_{clip_name}.png"))


def main() -> None:
    global METRIC_CUTOFF_HZ  # the option below replaces the default for this run
    parser = argparse.ArgumentParser()
    parser.add_argument("clips", nargs="*", help="video files; default: everything in data/")
    parser.add_argument("--out", default="output/8_evaluation")
    parser.add_argument("--metric-cutoff-hz", type=float, default=METRIC_CUTOFF_HZ)
    parser.add_argument("--raw-only", action="store_true", help="score the clips as they are, no filters")
    arguments = parser.parse_args()
    METRIC_CUTOFF_HZ = arguments.metric_cutoff_hz
    grid = {} if arguments.raw_only else GRID
    clips = arguments.clips or sorted(glob.glob("data/*"))

    for number, path in enumerate(clips, start=1):
        print(f"[{number}/{len(clips)}] {path}", flush=True)
        camera_paths = {}
        rows = evaluate_clip(path, grid, camera_paths=camera_paths)
        gimbal_clip = _find_gimbal_clip(path)
        gimbal_path = to_trajectory(track_video(gimbal_clip)) if gimbal_clip else None
        width = next(read_frames(path)).shape[1]
        write_report(rows, camera_paths, gimbal_path, video_info(path)["fps"], width, arguments.out)

    # results.csv = all per-clip tables together, also from earlier runs
    all_rows = []
    for table_path in sorted(glob.glob(os.path.join(arguments.out, "tradeoff_*.csv"))):
        with open(table_path) as table_file:
            all_rows.extend(csv.DictReader(table_file))
    _write_csv(os.path.join(arguments.out, "results.csv"), all_rows)
    print("saved", os.path.join(arguments.out, "results.csv"))


if __name__ == "__main__":
    main()
