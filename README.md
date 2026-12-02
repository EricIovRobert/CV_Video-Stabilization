# Video stabilizer

Classical video stabilization in Python: feature tracking, camera path smoothing (moving average, Gaussian, FFT low-pass, Kalman + RTS), frame warping with automatic zoom, plus an evaluation and a web GUI.

## Setup

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd gui && npm install
```

Put video clips in `data/` (not in git).

## Tests

```
.venv/bin/python -m pytest
```

## Command-line scripts

| Command                                                                        | Output                                                  |
| ------------------------------------------------------------------------------ | ------------------------------------------------------- |
| `.venv/bin/python stabilize.py data/<clip> --filter fft_lowpass --cutoff-hz 2` | stabilized video + side-by-side comparison              |
| `.venv/bin/python evaluate.py data/<clip>`                                     | tables and charts comparing all filter settings         |
| `.venv/bin/python check_synthetic.py data/<clip>`                              | adds a known shake and checks that tracking recovers it |
| `.venv/bin/python plot_motion.py data/<clip>`                                  | camera path chart                                       |
| `.venv/bin/python plot_filters.py data/<clip>`                                 | raw path against the smoothed paths                     |
| `.venv/bin/python show_video_io.py data/<clip>`                                | video info and the first frame                          |

Results go to numbered folders in `output/`.

## GUI

Two terminals:

```
.venv/bin/uvicorn server:app --port 8000
cd gui && npm run dev
```

Open the address Vite prints (usually http://localhost:5173). Pick a clip and a filter, press Run. It shows the before/after video, the camera path, the spectrum and the metrics. Videos are saved in `output/9_gui/`.

You can also upload a video from the page, or add a known synthetic shake to the selected clip (it becomes a new clip and the page shows how well the tracker measured that shake). Uploaded and shaken clips are saved in `data/`.

## Code

| File                 | Job                                                              |
| -------------------- | ---------------------------------------------------------------- |
| `stab/video.py`      | read and write video                                             |
| `stab/tracking.py`   | motion between frames (Shi-Tomasi corners, Lucas-Kanade, RANSAC) |
| `stab/trajectory.py` | camera path from per-frame motion                                |
| `stab/filters.py`    | the four smoothing filters                                       |
| `stab/warp.py`       | corrections, frame warping, automatic zoom                       |
| `stab/pipeline.py`   | full stabilization and side-by-side video                        |
| `stab/synth.py`      | synthetic shake                                                  |
| `stab/metrics.py`    | quality numbers                                                  |
| `server.py`          | web API for the GUI                                              |
| `gui/`               | React + TypeScript front end                                     |
