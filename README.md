# Vertical Jump Counter — OpenCV + MediaPipe Pose

> **Refactor status:** The implementation described below was not present in the
> original repository history. It is retained as the compatibility specification
> for a controlled reconstruction. See
> [`docs/day-01-repository-review.md`](docs/day-01-repository-review.md) for the
> recovery record and [`docs/development.md`](docs/development.md) for the new
> project bootstrap instructions.

A real-time webcam application that detects a person standing full-body in
frame, calibrates a standing baseline, then counts vertical jumps and scores
each one (1 = low, 2 = medium, 3 = high) on a clean HUD overlay.

---

## 1. Prerequisites & Installation

- Python **3.8 – 3.11** (MediaPipe wheels are most reliable in this range).
- A working webcam.
- [`uv`](https://docs.astral.sh/uv/) as the package manager.

```bash
# install uv (if needed)
curl -LsSf https://astral.sh/uv/install.sh | sh   # macOS/Linux
# Windows: powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# create the env + install all dependencies from pyproject.toml
uv sync
```

`uv sync` creates `.venv/`, pins a compatible interpreter, and installs
`opencv-python`, `mediapipe`, and `numpy`.

> If `mediapipe` has no wheel for your default Python, pin a supported one:
> `uv python install 3.11 && uv sync --python 3.11`.

**Pose model:** the app uses the MediaPipe **Tasks** `PoseLandmarker`. On first
run it auto-downloads `pose_landmarker_lite.task` (~5.6 MB) next to the script,
so the first launch needs an internet connection. The file is cached and reused
afterwards. Override the path/URL via `Config.model_path` / `Config.model_url`.

---

## 2. How to Run / Exit

```bash
uv run jump_counter.py
# or, via the installed script entry point:
uv run jump-counter
```

1. Stand back so your **whole body** (shoulders → ankles) is visible.
2. Hold still — the **Calibrating** bar fills and locks your standing baseline.
3. State flips to **Ready**. Jump. Each landing increments the counter and
   shows the score of the last jump.
4. Press **`q`** in the video window to quit. The camera and all OpenCV
   windows are released cleanly.

To use a different camera or resolution, edit the `Config` dataclass at the top
of `jump_counter.py` (e.g. `camera_index`, `process_width`).

---

## 3. How the Logic Works

### 3.1 Full-body gate
Eight landmarks are required visible above `visibility_threshold` (0.6):
both **shoulders, hips, knees, ankles**. If any drops below, the frame is
treated as "not full body" and feeds the tracking-loss logic — jump detection
never runs on a partial body.

### 3.2 Scale-invariant reference
Normalised MediaPipe coordinates change with distance from the camera, so raw
pixel/normalised displacement is not comparable between users or sessions.
Instead, every threshold is expressed as a fraction of **torso length**:

```
torso = | y_hip_mid − y_shoulder_mid |        (normalised units)
```

This makes detection and scoring roughly invariant to how far the user stands
from the camera.

### 3.3 Calibration (baseline)
While `CALIBRATING`, the hip-midpoint Y is buffered over
`calibration_frames` (30) frames. When the standard deviation of that buffer
is below `stability_tolerance` (0.02) — i.e. the user is standing still — the
mean is locked as `baseline_hip_y` and the mean torso length as the scale
reference. State → `READY`.

### 3.4 Jump state-machine
Image Y grows **downward**, so moving *up* makes hip-Y *smaller*. Upward
displacement ratio:

```
disp = (baseline_hip_y − hip_y_now) / torso_length
```

| From | Condition | To | Action |
|------|-----------|-----|--------|
| READY / LANDED | `disp ≥ takeoff_ratio` (0.08) | JUMPING | record takeoff time, reset peak |
| JUMPING | each frame | JUMPING | `peak = max(peak, disp)` |
| JUMPING | `disp ≤ landing_ratio` (0.04) **and** air-time ≥ `min_air_time` (0.10 s) | LANDED | **count++**, score the jump |

The `min_air_time` debounce rejects single-frame jitter from being counted as a
jump. `LANDED` behaves like `READY` for the next takeoff, so jumps chain.

### 3.5 Scoring
The score uses the **peak upward displacement** reached during the jump:

```
peak < score_low_max (0.18)  → 1  (Low)
peak < score_med_max (0.32)  → 2  (Medium)
otherwise                    → 3  (High)
```

Because `peak` is normalised by torso length, "high" means high relative to the
user's own body, not absolute pixels.

### 3.6 Robustness
If the pose is lost or the body is no longer fully visible for more than
`max_lost_frames` (15) consecutive frames, the tracker **keeps the jump count**
but resets to `CALIBRATING` to re-establish a clean baseline. Inference
exceptions are caught per-frame, and camera grab failures are skipped rather
than crashing the loop.

---

## 4. Performance Notes
- Inference runs on a frame **downscaled to `process_width`** (640 px); the HUD
  and skeleton draw on the full-resolution frame (normalised coords map to any
  size).
- Inference runs in `RunningMode.VIDEO` with the **lite** model, which keeps
  per-frame latency low; swap `model_path`/`model_url` to the `full`/`heavy`
  variants for more accuracy at lower FPS.
- A rolling 30-sample FPS estimate is shown top-left.

---

## 5. Tuning Cheatsheet (`Config`)
| Field | Effect |
|-------|--------|
| `takeoff_ratio` / `landing_ratio` | sensitivity of jump start/end |
| `score_low_max` / `score_med_max` | score band boundaries |
| `min_air_time` | jitter debounce |
| `stability_tolerance` | how still you must stand to calibrate |
| `process_width` | inference resolution: speed vs accuracy |
| `model_path` / `model_url` | swap lite/full/heavy pose model |
