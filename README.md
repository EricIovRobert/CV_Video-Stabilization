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
| `.venv/bin/python trim_clip.py data/<clip> --start 95 [--end 265]`             | `data/<clip>-trimmed.mp4`, frames start..end-1          |

`evaluate.py` options: `--metric-cutoff-hz 1` counts motion above 1 Hz as shake (default 2), `--raw-only` scores the clips without running any filter, `--out <folder>` picks the output folder.

Results go to numbered folders in `output/`.

## Gimbal experiment

Question: how close does software stabilization get to a gimbal?

### Data

Three pairs filmed with the same DJI camera, once with the gimbal on and once with it off (two separate takes of the same activity). All are 1920x1080 at about 24 fps.

| Pair       | Gimbal on                 | Gimbal off                  | Content                                           |
| ---------- | ------------------------- | --------------------------- | ------------------------------------------------- |
| `runnning` | `runnning-stabilized.MOV` | `runnning-unstabilized.MOV` | running in a forest                               |
| `walking`  | `walking-stabilized.MOV`  | `walking-unstabilized.MOV`  | walking with turns                                |
| `stick`    | `stick-stabilized.MOV`    | `stick-unstabilized.MOV`    | throwing a stick and following it with the camera |

The videos are not in git. Get them from: **[TODO: link or location]** and put them in `data/`.

### Steps

Run from the `stabilizer` folder. `MPLBACKEND=Agg` saves the charts without opening windows.

1. Tests:
   ```
   .venv/bin/python -m pytest -q
   ```
2. Video info (size, fps, length):
   ```
   for clip in data/*stabilized.MOV; do .venv/bin/python show_video_io.py "$clip"; done
   ```
3. Track every clip and plot its camera path (`output/2_camera_motion_tracking/`):
   ```
   for clip in data/*stabilized.MOV; do MPLBACKEND=Agg .venv/bin/python plot_motion.py "$clip"; done
   ```
4. Cut the setup at the start of the gimbal-off clips. The start frames were read from the step 3 charts, where the setup is the flat part before the activity begins:
   ```
   .venv/bin/python trim_clip.py data/runnning-unstabilized.MOV --start 95
   .venv/bin/python trim_clip.py data/stick-unstabilized.MOV --start 78
   .venv/bin/python trim_clip.py data/walking-unstabilized.MOV --start 45
   for clip in data/*-trimmed.mp4; do MPLBACKEND=Agg .venv/bin/python plot_motion.py "$clip"; done
   ```
5. Optional tracker check: add a known shake and measure it again. On these clips the error was 1 to 2.5 px over the whole path.
   ```
   for clip in data/*-stabilized.MOV data/*-trimmed.mp4; do MPLBACKEND=Agg .venv/bin/python check_synthetic.py "$clip"; done
   ```
6. Evaluate. The gimbal clips are only measured (`--raw-only`); the trimmed gimbal-off clips are run through every filter setting. Each run is done twice: once counting motion above 2 Hz as shake, once above 1 Hz (the running sway is about 1.2 Hz, so the 2 Hz measure does not see it):
   ```
   .venv/bin/python evaluate.py data/*-stabilized.MOV --raw-only --metric-cutoff-hz 2 --out output/8_evaluation/cutoff_2hz
   .venv/bin/python evaluate.py data/*-trimmed.mp4 --metric-cutoff-hz 2 --out output/8_evaluation/cutoff_2hz
   .venv/bin/python evaluate.py data/*-stabilized.MOV --raw-only --metric-cutoff-hz 1 --out output/8_evaluation/cutoff_1hz
   .venv/bin/python evaluate.py data/*-trimmed.mp4 --metric-cutoff-hz 1 --out output/8_evaluation/cutoff_1hz
   ```
   Each folder has `results.csv` (all numbers), and per gimbal-off clip a trade-off chart and a spectrum chart with the gimbal clip on the left and each filter on the right.
7. Render the chosen settings as videos (`output/4_stabilized_video/`):
   ```
   .venv/bin/python stabilize.py data/runnning-unstabilized-trimmed.mp4 --filter fft_lowpass --cutoff-hz 1.5
   .venv/bin/python stabilize.py data/runnning-unstabilized-trimmed.mp4 --filter fft_lowpass --cutoff-hz 1
   .venv/bin/python stabilize.py data/walking-unstabilized-trimmed.mp4 --filter fft_lowpass --cutoff-hz 1
   .venv/bin/python stabilize.py data/stick-unstabilized-trimmed.mp4 --filter gaussian --sigma 3
   ```
8. GUI (see below):
   - Stabilize tab: the same clips and settings as step 7.
   - Compare tab: gimbal clip (A) against the trimmed gimbal-off clip (B), for each pair.
   - Compare tab: gimbal clip (A) against the stabilized video (B). Download the video in the Stabilize tab, then upload it in the Compare tab.

   The GUI always counts motion above 2 Hz as shake and gives sizes as % of the frame width.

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
