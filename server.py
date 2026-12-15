"""Web API for the GUI. Run: .venv/bin/uvicorn server:app --port 8000
Only wraps the functions in stab/; no stabilization logic here."""
import json
import math
import os
import re
import tempfile
import warnings

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from datetime import datetime

from pydantic import BaseModel

from stab.metrics import cropping_ratio, psd, score_motion
from stab.pipeline import side_by_side, stabilize
from stab.synth import shake_and_recover
from stab.tracking import track_video
from stab.trajectory import to_trajectory
from stab.video import read_frames, video_info
from stab.warp import auto_zoom, corrections

VIDEO_EXTENSIONS = (".mp4", ".mov", ".m4v", ".avi")
BROWSER_CODEC = "avc1"  # H.264, plays in browsers
METRIC_CUTOFF_HZ = 2.0

# Parameters the GUI shows for each filter
FILTER_PARAMETERS = {
    "moving_average": [
        {"name": "window", "default": 9, "min": 1, "max": 61, "step": 2, "unit": "frames"},
    ],
    "gaussian": [
        {"name": "sigma", "default": 3.0, "min": 0.5, "max": 30.0, "step": 0.5, "unit": "frames"},
    ],
    "fft_lowpass": [
        {"name": "cutoff_hz", "default": 2.0, "min": 0.1, "max": 10.0, "step": 0.1, "unit": "Hz"},
    ],
    "kalman_rts": [
        {"name": "process_var", "default": 1.0, "min": 0.001, "max": 100.0, "step": 0.1, "unit": ""},
        {"name": "meas_var", "default": 1.0, "min": 0.001, "max": 100.0, "step": 0.1, "unit": ""},
    ],
}
INTEGER_PARAMETERS = {"window"}


# Allowed range for the synthetic shake settings
SHAKE_LIMITS = {"amp_px": (0.5, 50.0), "max_rot_deg": (0.0, 10.0), "seed": (0, 9999)}


class ShakeRequest(BaseModel):
    clip: str
    amp_px: float
    max_rot_deg: float
    seed: int


class CompareRequest(BaseModel):
    clip_a: str
    clip_b: str


class StabilizeRequest(BaseModel):
    clip: str
    filter: str
    parameters: dict[str, float]


def _rounded(values: np.ndarray, digits: int = 4) -> list:
    return [round(float(value), digits) for value in values]


def _path_json(path: np.ndarray) -> dict:
    return {"x": _rounded(path[:, 0], 2), "y": _rounded(path[:, 1], 2), "angle": _rounded(path[:, 2], 5)}


def _check_parameters(filter_name: str, parameters: dict) -> dict:
    """Unknown names or values out of range -> HTTP 400. Returns the cleaned parameters."""
    if filter_name not in FILTER_PARAMETERS:
        raise HTTPException(400, f"unknown filter {filter_name}")
    allowed = {parameter["name"]: parameter for parameter in FILTER_PARAMETERS[filter_name]}
    cleaned = {}
    for name, value in parameters.items():
        if name not in allowed:
            raise HTTPException(400, f"{filter_name} has no parameter {name}")
        if not allowed[name]["min"] <= value <= allowed[name]["max"]:
            raise HTTPException(400, f"{name} must be between {allowed[name]['min']} and {allowed[name]['max']}")
        cleaned[name] = int(value) if name in INTEGER_PARAMETERS else value
    for name, parameter in allowed.items():
        cleaned.setdefault(name, parameter["default"])
    return cleaned


def _safe_upload_name(name: str, existing: list) -> str:
    """Plain file name in the data folder: no folders, only safe characters, never overwrites."""
    stem, extension = os.path.splitext(os.path.basename(name.replace("\\", "/")))
    if extension.lower() not in VIDEO_EXTENSIONS:
        raise HTTPException(400, f"only video files can be uploaded ({', '.join(VIDEO_EXTENSIONS)})")
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "upload"
    candidate, number = f"{stem}{extension.lower()}", 2
    while candidate in existing:
        candidate, number = f"{stem}_{number}{extension.lower()}", number + 1
    return candidate


def _video_summary(clip_path: str, cache_folder: str) -> dict:
    """Numbers and charts for one video. Sizes as % of frame width, so different videos compare."""
    info = video_info(clip_path)
    processed_width = next(read_frames(clip_path)).shape[1]  # tracking runs on this width
    motion = track_video(clip_path, cache_dir=cache_folder)
    camera_path = to_trajectory(motion)
    metrics = score_motion(motion, info["fps"], processed_width, METRIC_CUTOFF_HZ)
    metrics["shake_percent_width"] = metrics["shake_rms_px"] / processed_width * 100
    frequencies, power = psd(np.diff(camera_path[:, 0]) / processed_width * 100, info["fps"])
    return {
        "fps": round(info["fps"], 2),
        "width": info["width"],
        "height": info["height"],
        "frames": len(camera_path),
        "metrics": metrics,
        "path": {
            "seconds": _rounded(np.arange(len(camera_path)) / info["fps"], 3),
            "x_percent": _rounded(camera_path[:, 0] / processed_width * 100, 3),
            "y_percent": _rounded(camera_path[:, 1] / processed_width * 100, 3),
            "angle": _rounded(camera_path[:, 2], 5),
        },
        "spectrum": {"frequency": _rounded(frequencies, 3), "power": _rounded(power, 8)},
    }


def create_app(data_folder: str = "data", output_folder: str = "output/9_gui", cache_folder: str = "cache") -> FastAPI:
    app = FastAPI(title="Video stabilizer")
    os.makedirs(data_folder, exist_ok=True)  # not in git, so missing on a fresh clone
    os.makedirs(output_folder, exist_ok=True)

    def clip_names() -> list:
        return sorted(name for name in os.listdir(data_folder) if name.lower().endswith(VIDEO_EXTENSIONS))

    @app.get("/api/clips")
    def list_clips():
        clips = []
        for name in clip_names():
            info = video_info(os.path.join(data_folder, name))
            clips.append({"name": name, "width": info["width"], "height": info["height"],
                          "fps": round(info["fps"], 2), "frames": info["n_frames"]})
        return clips

    @app.post("/api/upload")
    async def upload_clip(request: Request, name: str):
        file_name = _safe_upload_name(name, os.listdir(data_folder))
        target_path = os.path.join(data_folder, file_name)
        with open(target_path, "wb") as target_file:
            async for chunk in request.stream():
                target_file.write(chunk)
        if video_info(target_path)["n_frames"] < 2:
            os.remove(target_path)
            raise HTTPException(400, f"{name} is not a readable video")
        return {"name": file_name}

    @app.post("/api/shake")
    def add_shake(request: ShakeRequest):
        if request.clip not in clip_names():
            raise HTTPException(404, f"no clip {request.clip}")
        for field, (lowest, highest) in SHAKE_LIMITS.items():
            if not lowest <= getattr(request, field) <= highest:
                raise HTTPException(400, f"{field} must be between {lowest} and {highest}")

        clip_name = os.path.splitext(request.clip)[0]
        shaken_name = f"{clip_name}_shaken_amp{request.amp_px}_rot{request.max_rot_deg}_seed{request.seed}.mp4"
        result = shake_and_recover(
            os.path.join(data_folder, request.clip), os.path.join(data_folder, shaken_name),
            request.amp_px, request.max_rot_deg, request.seed, cache_dir=cache_folder, codec=BROWSER_CODEC,
        )
        comparison_name = os.path.splitext(shaken_name)[0] + "_comparison.mp4"
        side_by_side(os.path.join(data_folder, request.clip), os.path.join(data_folder, shaken_name),
                     os.path.join(output_folder, comparison_name), codec=BROWSER_CODEC, right_label="shaken")
        return {
            "clip": shaken_name,
            "comparison_url": f"/media/{comparison_name}",
            "shaken_url": f"/clips/{shaken_name}",
            "error_xy_px": result["error_xy_px"],
            "frame_error_xy_px": result["frame_error_xy_px"],
            "error_angle_deg": math.degrees(result["error_angle_rad"]),
            "shake": _path_json(result["shake"]),
            "recovered": _path_json(result["recovered"]),
        }

    @app.get("/api/filters")
    def list_filters():
        return FILTER_PARAMETERS

    @app.post("/api/stabilize")
    def run_stabilize(request: StabilizeRequest):
        if request.clip not in clip_names():  # also blocks paths like ../file
            raise HTTPException(404, f"no clip {request.clip}")
        parameters = _check_parameters(request.filter, request.parameters)

        clip_path = os.path.join(data_folder, request.clip)
        clip_name = os.path.splitext(request.clip)[0]
        fps = video_info(clip_path)["fps"]
        height, width = next(read_frames(clip_path)).shape[:2]
        parameter_text = "_".join(f"{name}{value}" for name, value in parameters.items())
        file_name = f"{clip_name}_{request.filter}_{parameter_text}"
        stabilized_path = os.path.join(output_folder, file_name + ".mp4")
        comparison_path = os.path.join(output_folder, file_name + "_comparison.mp4")

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)  # zoom cap: reported as borders_show
            result = stabilize(clip_path, stabilized_path, request.filter, dict(parameters),
                               cache_dir=cache_folder, codec=BROWSER_CODEC)
        side_by_side(clip_path, stabilized_path, comparison_path, codec=BROWSER_CODEC)

        # Measure the result by tracking the stabilized video again
        raw_motion = track_video(clip_path, cache_dir=cache_folder)
        with tempfile.TemporaryDirectory() as temporary_cache:
            stabilized_motion = track_video(stabilized_path, cache_dir=temporary_cache)

        zoom_needed = auto_zoom(corrections(result["trajectory"], result["smooth"]), width, height, cap=np.inf)
        frequencies, raw_power = psd(np.diff(to_trajectory(raw_motion)[:, 0]), fps)
        _, stabilized_power = psd(np.diff(to_trajectory(stabilized_motion)[:, 0]), fps)

        summary = {
            "clip": request.clip,
            "filter": request.filter,
            "parameters": parameters,
            "created": datetime.now().isoformat(timespec="seconds"),
            "stabilized_url": f"/media/{file_name}.mp4",
            "comparison_url": f"/media/{file_name}_comparison.mp4",
            "metrics": {
                "raw": score_motion(raw_motion, fps, width, METRIC_CUTOFF_HZ),
                "stabilized": score_motion(stabilized_motion, fps, width, METRIC_CUTOFF_HZ),
                "zoom_used": result["zoom"],
                "zoom_needed": zoom_needed,
                "crop_kept": cropping_ratio(zoom_needed),
                "borders_show": bool(zoom_needed > result["zoom"] + 1e-9),
            },
        }
        # Saved next to the video so the Clip page can list every run, also after a restart
        with open(os.path.join(output_folder, file_name + ".json"), "w") as summary_file:
            json.dump(summary, summary_file)
        return {
            **summary,
            "fps": fps,
            "path": {"raw": _path_json(result["trajectory"]), "smooth": _path_json(result["smooth"])},
            "spectrum": {"frequency": _rounded(frequencies, 3), "raw": _rounded(raw_power, 6),
                         "stabilized": _rounded(stabilized_power, 6)},
        }

    @app.post("/api/compare")
    def compare(request: CompareRequest):
        for clip in (request.clip_a, request.clip_b):
            if clip not in clip_names():
                raise HTTPException(404, f"no clip {clip}")
        path_a = os.path.join(data_folder, request.clip_a)
        path_b = os.path.join(data_folder, request.clip_b)
        comparison_name = f"compare_{os.path.splitext(request.clip_a)[0]}__{os.path.splitext(request.clip_b)[0]}.mp4"
        side_by_side(path_a, path_b, os.path.join(output_folder, comparison_name),
                     codec=BROWSER_CODEC, left_label="A", right_label="B")
        return {
            "comparison_url": f"/media/{comparison_name}",
            "a": {"clip": request.clip_a, **_video_summary(path_a, cache_folder)},
            "b": {"clip": request.clip_b, **_video_summary(path_b, cache_folder)},
        }

    @app.get("/api/results")
    def list_results(clip: str):
        results = []
        for name in os.listdir(output_folder):
            if name.endswith(".json"):
                with open(os.path.join(output_folder, name)) as summary_file:
                    summary = json.load(summary_file)
                if summary["clip"] == clip:
                    results.append(summary)
        return sorted(results, key=lambda summary: summary["created"], reverse=True)

    app.mount("/media", StaticFiles(directory=output_folder), name="media")
    app.mount("/clips", StaticFiles(directory=data_folder), name="clips")  # lets the GUI download shaken clips
    return app


app = create_app()
