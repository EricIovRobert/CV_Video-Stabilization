"""Web API for the GUI. Run: .venv/bin/uvicorn server:app --port 8000
Only wraps the functions in stab/; no stabilization logic here."""
import os
import tempfile
import warnings

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from stab.metrics import cropping_ratio, psd, score_motion
from stab.pipeline import side_by_side, stabilize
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


def create_app(data_folder: str = "data", output_folder: str = "output/9_gui", cache_folder: str = "cache") -> FastAPI:
    app = FastAPI(title="Video stabilizer")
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

        return {
            "comparison_url": f"/media/{file_name}_comparison.mp4",
            "fps": fps,
            "path": {"raw": _path_json(result["trajectory"]), "smooth": _path_json(result["smooth"])},
            "spectrum": {"frequency": _rounded(frequencies, 3), "raw": _rounded(raw_power, 6),
                         "stabilized": _rounded(stabilized_power, 6)},
            "metrics": {
                "raw": score_motion(raw_motion, fps, width, METRIC_CUTOFF_HZ),
                "stabilized": score_motion(stabilized_motion, fps, width, METRIC_CUTOFF_HZ),
                "zoom_used": result["zoom"],
                "zoom_needed": zoom_needed,
                "crop_kept": cropping_ratio(zoom_needed),
                "borders_show": bool(zoom_needed > result["zoom"] + 1e-9),
            },
        }

    app.mount("/media", StaticFiles(directory=output_folder), name="media")
    return app


app = create_app()
