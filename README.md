# Video stabilizer

Classical video stabilization in Python: feature tracking, camera path smoothing (moving average, Gaussian, FFT low-pass, Kalman + RTS), frame warping with automatic zoom, plus an evaluation and a web GUI.

## Setup

Needs Python 3 and Node.js 18 or newer (tested with Python 3.13 and Node 23). Run from the project root:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm --prefix gui install
mkdir -p data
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
| `.venv/bin/python plot_filters.py data/<clip>`                                 | raw path against three smoothed paths (no Kalman)       |
| `.venv/bin/python show_video_io.py data/<clip>`                                | video info and the first frame                          |
| `.venv/bin/python trim_clip.py data/<clip> --start 95 [--end 265]`             | `data/<clip>-trimmed.mp4`, frames start..end-1          |

Filters for `stabilize.py`: `moving_average --window`, `gaussian --sigma`, `fft_lowpass --cutoff-hz` (default), `kalman_rts --process-var --meas-var`.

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

The videos are not in git because of their size (available on request). Put them in `data/`.

### Steps

Run from the project root. `MPLBACKEND=Agg` saves the charts without opening windows.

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
7. Synthetic shake test: run every filter on the gimbal clips that were shaken in step 5, where the shake to remove is known:
   ```
   .venv/bin/python evaluate.py output/5_synthetic_shake/*-stabilized_shaken_amp4.0_seed0.mp4 --metric-cutoff-hz 2 --out output/10_synthetic_eval/cutoff_2hz
   .venv/bin/python evaluate.py output/5_synthetic_shake/*-stabilized_shaken_amp4.0_seed0.mp4 --metric-cutoff-hz 1 --out output/10_synthetic_eval/cutoff_1hz
   ```
8. Render the chosen settings as videos (`output/4_stabilized_video/`):
   ```
   .venv/bin/python stabilize.py data/runnning-unstabilized-trimmed.mp4 --filter fft_lowpass --cutoff-hz 1.5
   .venv/bin/python stabilize.py data/runnning-unstabilized-trimmed.mp4 --filter fft_lowpass --cutoff-hz 1
   .venv/bin/python stabilize.py data/walking-unstabilized-trimmed.mp4 --filter fft_lowpass --cutoff-hz 1
   .venv/bin/python stabilize.py data/stick-unstabilized-trimmed.mp4 --filter kalman_rts --process-var 0.1 --meas-var 1
   ```
9. GUI (see below):
   - Stabilize tab: the same clips and settings as step 8.
   - Compare tab: gimbal clip (A) against the trimmed gimbal-off clip (B), for each pair.
   - Compare tab: gimbal clip (A) against the stabilized video (B). Download the video in the Stabilize tab, then upload it in the Compare tab.

   The GUI always counts motion above 2 Hz as shake.

## GUI

Two terminals:

```
.venv/bin/uvicorn server:app --port 8000
npm --prefix gui run dev
```

Open the address Vite prints (usually http://localhost:5173). The page has three tabs:

- **Stabilize:** pick a clip and a filter, press Stabilize. It shows the before/after video, the camera path, the spectrum, the metrics and earlier runs. For Kalman, "Camera motion (Q)" is `process_var` and "Measurement noise (R)" is `meas_var`.
- **Shake:** add a known synthetic shake to a clip. It becomes a new clip, and the page shows how well the tracker measured that shake.
- **Compare:** two videos side by side with their numbers (sizes as % of the frame width).

Videos can also be uploaded from the page. Results are saved in `output/9_gui/`; uploaded and shaken clips in `data/`.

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
| `evaluate.py`        | runs every filter setting on a clip, writes tables and charts    |
| `server.py`          | web API for the GUI (FastAPI)                                    |
| `gui/`               | React + TypeScript front end                                     |
| `tests/`             | automated tests                                                  |

## Related work

This stabilizer follows the classic recipe: find the camera motion, smooth the path, move the frames. Three papers that solve problems it has:

| Paper | Approach | What it does that this project does not |
| --- | --- | --- |
| Grundmann, Kwatra, Essa. [Auto-directed video stabilization with robust L1 optimal camera paths](https://doi.org/10.1109/CVPR.2011.5995525), CVPR 2011 | same recipe, but the smooth path comes from an optimization that prefers still, constant-speed or gently accelerating motion | keeps the crop window inside the frame, so strong smoothing never needs more zoom than allowed |
| Liu, Yuan, Tan, Sun. [Bundled camera paths for video stabilization](https://doi.org/10.1145/2461912.2461995), ACM TOG 2013 | one camera path per cell of a grid, smoothed together | handles parallax: near and far parts of the scene move differently |
| Liu, Lai, Yang, Chuang, Huang. [Hybrid neural fusion for full-frame video stabilization](https://arxiv.org/abs/2102.06205), ICCV 2021 | a neural network builds each stabilized frame from neighbouring frames | keeps the full frame instead of cropping |

Methods used here:

| Method | Reference |
| --- | --- |
| Corner detection | Shi, Tomasi. [Good features to track](https://doi.org/10.1109/CVPR.1994.323794), CVPR 1994 |
| Optical flow | Lucas, Kanade. [An iterative image registration technique](https://www.ijcai.org/Proceedings/81-2/Papers/017.pdf), IJCAI 1981 |
| RANSAC | Fischler, Bolles. [Random sample consensus](https://doi.org/10.1145/358669.358692), CACM 1981 |
| FFT | Cooley, Tukey. [An algorithm for the machine calculation of complex Fourier series](https://doi.org/10.1090/S0025-5718-1965-0178586-1), 1965 |
| Kalman filter | Kalman. [A new approach to linear filtering and prediction problems](https://doi.org/10.1115/1.3662552), 1960 |
| RTS smoother | Rauch, Tung, Striebel. [Maximum likelihood estimates of linear dynamic systems](https://doi.org/10.2514/3.3166), 1965 |
| Power spectrum | Welch. [The use of fast Fourier transform for the estimation of power spectra](https://doi.org/10.1109/TAU.1967.1161901), 1967 |
