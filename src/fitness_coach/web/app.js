import { framingStatus } from "/assets/framing.js";
import { PoseReplayBuffer, drawReplayFrame, replayFrameAt } from "/assets/replay.js";
import { CatalogClient, renderCameraProtocol, renderExerciseCards } from "/assets/catalog.js";
import { MEDIAPIPE_VERSION, PoseCamera as BrowserPoseCamera, REQUIRED_LANDMARKS } from "/assets/camera.js";
import { byId as $, renderCues } from "/assets/presentation.js";
import { ReferencePlayer } from "/assets/reference-player.js";
import { SessionClient } from "/assets/session.js";

const REQUIRED_READY_FRAMES = 12;

class WorkoutApp {
  constructor() {
    this.api = new SessionClient();
    this.catalogClient = new CatalogClient();
    this.catalog = [];
    this.exerciseById = new Map();
    this.poseCamera = new BrowserPoseCamera($("camera"), $("pose-canvas"), this.handlePose);
    this.exerciseId = null;
    this.state = "setup";
    this.sessionId = null;
    this.sessionStartedAt = 0;
    this.pauseStartedAt = 0;
    this.pausedDuration = 0;
    this.readyFrames = 0;
    this.lastSentAt = 0;
    this.pendingAnalysis = null;
    this.repetitions = 0;
    this.repScores = [];
    this.repReplays = new Map();
    this.replayBuffer = new PoseReplayBuffer();
    this.replayAnimation = null;
    this.latestFormScore = null;
    this.targetCelebrated = false;
    this.audioContext = null;
    this.voiceEnabled = true;
    this.mirrorEnabled = true;
    this.timerHandle = null;
    this.settings = this.loadSettings();
    this.referencePlayer = new ReferencePlayer(
      $("exercise-media"),
      $("reference-status"),
      {
        play: $("reference-play"),
        slower: $("reference-slower"),
        normal: $("reference-normal"),
      },
    );
    this.bindEvents();
    this.applySettings();
    this.loadCatalog();
  }

  bindEvents() {
    $("exercise-grid").addEventListener("click", (event) => {
      const card = event.target.closest(".exercise-card");
      if (card) this.selectExercise(card.dataset.exercise);
    });
    $("prepare-button").addEventListener("click", () => this.prepareCamera());
    $("start-button").addEventListener("click", () => this.beginSession());
    $("pause-button").addEventListener("click", () => this.togglePause());
    $("reset-button").addEventListener("click", () => this.resetSession());
    $("finish-button").addEventListener("click", () => this.finishSession());
    $("back-button").addEventListener("click", () => this.returnToSetup());
    $("again-button").addEventListener("click", () => this.returnToSetup());
    $("demo-toggle").addEventListener("click", () => this.toggleDemo());
    $("sound-toggle").addEventListener("click", () => this.setVoice(!this.voiceEnabled));
    $("theme-button").addEventListener("click", () => this.toggleTheme());
    $("settings-button").addEventListener("click", () => this.openSettings());
    $("settings-close").addEventListener("click", () => this.closeSettings());
    $("drawer-backdrop").addEventListener("click", () => this.closeSettings());
    $("mirror-switch").addEventListener("click", () => this.toggleSwitch("mirror"));
    $("voice-switch").addEventListener("click", () => this.toggleSwitch("voice"));
    $("motion-switch").addEventListener("click", () => this.toggleSwitch("motion"));
    $("difficulty-select").addEventListener("change", () => this.updateDifficulty());
    $("target-input").addEventListener("change", () => this.saveSettings());
    $("weight-input").addEventListener("change", () => this.saveSettings());
    $("camera-select").addEventListener("change", () => this.changeCamera());
    $("replay-close").addEventListener("click", () => this.closeReplay());
    document.addEventListener("keydown", (event) => this.handleKeyboard(event));
    window.addEventListener("beforeunload", () => {
      if (this.sessionId) this.api.abortSession(this.sessionId, true);
    });
  }

  async loadCatalog() {
    try {
      this.catalog = await this.catalogClient.load();
      this.exerciseById = new Map(this.catalog.map((item) => [item.exercise_id, item]));
      renderExerciseCards($("exercise-grid"), this.catalog, this.catalog[0].exercise_id);
      $("exercise-count").textContent = `${this.catalog.length} movements`;
      $("prepare-button").disabled = false;
      this.selectExercise(this.catalog[0].exercise_id);
    } catch (error) {
      $("exercise-grid").textContent = "Exercise catalog could not load.";
      $("prepare-button").disabled = true;
      this.toast("Catalog unavailable", error.message, "error");
    }
  }

  loadSettings() {
    const fallback = { theme: "system", mirror: true, voice: true, motion: false, target: 10, weight: "", difficulty: "standard", camera: "" };
    try {
      return { ...fallback, ...JSON.parse(localStorage.getItem("jump-jump-settings") || "{}") };
    } catch (_error) {
      return fallback;
    }
  }

  saveSettings() {
    this.settings.target = Math.min(100, Math.max(1, Number($("target-input").value) || 10));
    this.settings.weight = $("weight-input").value;
    this.settings.difficulty = $("difficulty-select").value;
    this.settings.camera = $("camera-select").value;
    localStorage.setItem("jump-jump-settings", JSON.stringify(this.settings));
    this.updateProgress();
    this.updateEnergy();
  }

  applySettings() {
    const systemDark = matchMedia("(prefers-color-scheme: dark)").matches;
    const dark = this.settings.theme === "dark" || (this.settings.theme === "system" && systemDark);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    this.mirrorEnabled = this.settings.mirror;
    this.voiceEnabled = this.settings.voice;
    $("target-input").value = this.settings.target;
    $("weight-input").value = this.settings.weight;
    $("difficulty-select").value = this.settings.difficulty;
    this.setSwitch($("mirror-switch"), this.settings.mirror);
    this.setSwitch($("voice-switch"), this.settings.voice);
    this.setSwitch($("motion-switch"), this.settings.motion);
    $("camera-stage").classList.toggle("mirrored", this.settings.mirror);
    document.body.classList.toggle("reduce-motion", this.settings.motion);
    this.referencePlayer?.setReducedMotion(this.settings.motion);
    this.setVoice(this.settings.voice, false);
  }

  selectExercise(exerciseId) {
    const exercise = this.exerciseById.get(exerciseId);
    if (!exercise) return;
    this.exerciseId = exerciseId;
    document.querySelectorAll(".exercise-card").forEach((card) => {
      const selected = card.dataset.exercise === exerciseId;
      card.classList.toggle("selected", selected);
      card.setAttribute("aria-checked", String(selected));
    });
    const content = exercise.content;
    $("studio-title").textContent = content.title;
    $("demo-title").textContent = `${content.title} reference`;
    $("motion-caption").textContent = content.setup_summary;
    $("movement-demo").setAttribute(
      "aria-label", content.demonstrations[0].accessibility_label,
    );
    renderCues($("cue-list"), content.cues);
    renderCameraProtocol($("camera-protocol"), content.camera);
    this.referencePlayer.load(content.demonstrations[0]);
  }

  async prepareCamera() {
    if (!navigator.mediaDevices?.getUserMedia) {
      this.toast("Camera unavailable", "This browser does not support webcam access.", "error");
      return;
    }
    this.state = "loading";
    $("setup-view").classList.add("hidden");
    $("summary-view").classList.add("hidden");
    $("studio-view").classList.remove("hidden");
    this.setCameraMessage("Preparing your movement coach", "Loading private, on-device pose detection…", true);
    try {
      await this.poseCamera.initialize();
    } catch (error) {
      this.state = "error";
      const copy = navigator.onLine
        ? `Pose detection could not load: ${error.message || "model download failed"}. Try a hard refresh or temporarily disable the VPN.`
        : "You appear to be offline. Connect to the internet for the first pose-model load, then try again.";
      this.setCameraMessage("Pose model could not load", copy, false, true, true);
      this.toast("Pose model could not load", copy, "error");
      return;
    }

    try {
      await this.poseCamera.start(this.settings.camera);
      await this.populateCameras();
      this.state = "preview";
      this.readyFrames = 0;
      this.setCameraMessage("Camera ready", "Select Start workout, then move into the guide.", false, false);
      $("start-button").disabled = false;
      $("start-button").textContent = "Start workout";
      $("live-status").innerHTML = "<span></span>Camera ready";
      this.toast("Camera ready", "Start positioning whenever you are ready.");
    } catch (error) {
      this.state = "error";
      const denied = error?.name === "NotAllowedError";
      const unavailable = error?.name === "NotFoundError";
      const busy = error?.name === "NotReadableError";
      const title = denied
        ? "Camera permission is blocked"
        : unavailable
          ? "No camera was found"
          : busy
            ? "Camera is busy"
            : "Camera could not start";
      const copy = denied
        ? "Allow camera access for 127.0.0.1 in your browser settings, then try again."
        : unavailable
          ? "Connect or enable a webcam, then try again."
          : busy
            ? "Close apps such as Zoom, Discord, or Windows Camera, then try again."
            : `${error.message || "The browser could not open the selected camera."}`;
      this.setCameraMessage(title, copy, false, true, true);
      this.toast(title, copy, "error");
    }
  }

  async populateCameras() {
    const cameras = await this.poseCamera.devices();
    const select = $("camera-select");
    select.innerHTML = cameras.length
      ? cameras.map((camera, index) => `<option value="${camera.deviceId}">${this.escape(camera.label || `Camera ${index + 1}`)}</option>`).join("")
      : '<option value="">Default camera</option>';
    const activeDevice = this.poseCamera.stream?.getVideoTracks()[0]?.getSettings().deviceId;
    if (activeDevice) select.value = activeDevice;
  }

  handlePose = (landmarks, fps) => {
    $("fps-value").textContent = fps ? String(fps) : "—";
    const reliable = landmarks && REQUIRED_LANDMARKS.every((index) =>
      (landmarks[index].visibility ?? 1) >= 0.6 && (landmarks[index].presence ?? 1) >= 0.6
    );

    if (this.state === "preview") {
      $("pose-confidence").textContent = reliable
        ? "Camera ready · Select Start workout"
        : "Camera ready · Positioning comes next";
      return;
    }

    if (this.state === "positioning") {
      const framing = framingStatus(landmarks);
      this.readyFrames = framing.ready
        ? Math.min(REQUIRED_READY_FRAMES, this.readyFrames + 1)
        : 0;
      const percent = Math.round((this.readyFrames / REQUIRED_READY_FRAMES) * 100);
      $("pose-confidence").textContent = framing.ready
        ? `Hold position · ${percent}%`
        : framing.message;
      if (this.readyFrames >= REQUIRED_READY_FRAMES) {
        this.state = "starting";
        $("pose-confidence").textContent = "Position confirmed";
        void this.startActiveSession();
      }
      return;
    }

    if ((this.state !== "active" && this.state !== "paused") || !landmarks) return;
    $("pose-confidence").textContent = reliable ? "Tracking stable" : "Tracking weak · Show full body";
    if (this.state === "active" && reliable) {
      this.replayBuffer.record(this.activeElapsed(), landmarks);
      this.sendFrame(landmarks);
    }
  };

  beginSession() {
    if (this.state !== "preview") return;
    this.ensureAudio();
    this.state = "positioning";
    this.readyFrames = 0;
    $("start-button").disabled = true;
    $("start-button").textContent = "Positioning…";
    $("camera-message").classList.add("hidden");
    $("live-status").className = "live-status";
    $("live-status").innerHTML = "<span></span>Positioning";
    $("pose-confidence").textContent = "Step into view · Show your full body";
    this.speak("Step into view and position your full body inside the guide");
  }

  async startActiveSession() {
    this.sessionId = crypto.randomUUID?.() || `session-${Date.now()}`;
    $("start-button").textContent = "Starting…";
    try {
      await this.api.startSession(this.exerciseId, this.sessionId);
      this.state = "active";
      this.sessionStartedAt = performance.now();
      this.pausedDuration = 0;
      this.lastSentAt = 0;
      this.repetitions = 0;
      this.repScores = [];
      this.repReplays.clear();
      this.replayBuffer.clear();
      this.latestFormScore = null;
      this.targetCelebrated = false;
      this.resetLiveUi();
      $("camera-message").classList.add("hidden");
      $("start-button").classList.add("hidden");
      $("pause-button").classList.remove("hidden");
      $("reset-button").classList.remove("hidden");
      $("finish-button").classList.remove("hidden");
      $("live-panel").classList.remove("hidden");
      $("camera-rep-badge").classList.remove("hidden");
      $("demo-panel").classList.add("hidden");
      $("demo-toggle").textContent = "Show demo";
      $("demo-toggle").setAttribute("aria-expanded", "false");
      $("live-status").className = "live-status active";
      $("live-status").innerHTML = "<span></span>Analyzing live";
      $("camera-select").disabled = true;
      this.timerHandle = window.setInterval(() => this.updateTimer(), 250);
      this.speak("Workout started");
      this.toast("Workout started", "Your position is set and analysis is active.");
    } catch (error) {
      this.sessionId = null;
      this.state = "preview";
      $("start-button").disabled = false;
      $("start-button").textContent = "Try positioning again";
      $("live-status").innerHTML = "<span></span>Camera ready";
      this.toast("Could not start workout", error.message, "error");
    }
  }

  sendFrame(landmarks) {
    const timestamp = this.activeElapsed();
    if (timestamp - this.lastSentAt < 100 || this.pendingAnalysis) return;
    this.lastSentAt = timestamp;
    const estimator = {
      model_name: "MediaPipe Pose Landmarker Lite",
      model_version: MEDIAPIPE_VERSION,
      model_checksum: null,
      coordinate_space: "normalized_image",
      image_width: this.poseCamera.video.videoWidth,
      image_height: this.poseCamera.video.videoHeight,
      mirrored: this.mirrorEnabled,
      inference_device: this.poseCamera.inferenceDevice,
      landmark_schema_version: "mediapipe-pose-33-v1",
    };
    this.pendingAnalysis = this.api.analyze(
      this.sessionId,
      Math.max(1, timestamp),
      landmarks,
      estimator,
    )
      .then((result) => this.handleAnalysis(result))
      .catch((error) => {
        this.setFeedback("Analysis interrupted", error.message, "error");
      })
      .finally(() => { this.pendingAnalysis = null; });
  }

  handleAnalysis(result) {
    if (typeof result.end_to_end_latency_ms === "number") {
      $("latency-value").textContent = `${Math.round(result.end_to_end_latency_ms)} ms`;
    }
    if (result.phase?.phase_id) $("phase-value").textContent = this.humanize(result.phase.phase_id);
    const metrics = Object.fromEntries(result.metrics.map((metric) => [metric.name, metric.value]));
    if (typeof metrics.knee_symmetry_score === "number") this.latestFormScore = Math.round(metrics.knee_symmetry_score);
    if (typeof metrics.heuristic_form_score === "number") {
      this.latestFormScore = Math.round((metrics.heuristic_form_score / 3) * 100);
    }
    $("form-score").textContent = this.latestFormScore === null ? "—" : `${this.latestFormScore}%`;

    const feedbackMarkers = result.events
      .filter((event) => event.event_type === "feedback")
      .map((event) => ({
        timestampMs: event.timestamp_ms,
        label: event.message,
        confidence: event.confidence,
        supportingMetric: event.context,
      }));
    for (const event of result.events) {
      if (event.event_type === "repetition") {
        this.repetitions = event.repetition_index;
        const score = Math.max(1, Math.min(3, Math.round(event.heuristic_form_score || 1)));
        const quality = this.qualityLabel(score);
        this.repScores.push(score);
        const replay = this.replayBuffer.clip(
          Math.max(0, event.timestamp_ms - Math.max(1, event.duration_ms)),
          event.timestamp_ms,
          feedbackMarkers,
        );
        this.repReplays.set(event.repetition_index, replay);
        this.addRepReplay(event.repetition_index, quality, replay);
        $("rep-count").textContent = String(this.repetitions);
        $("camera-rep-count").textContent = String(this.repetitions);
        $("rep-rating").textContent = `${score} · ${quality.title}`;
        const badge = $("camera-rep-badge");
        badge.classList.remove("score-1", "score-2", "score-3", "celebrate");
        badge.classList.add(`score-${score}`, "celebrate");
        window.setTimeout(() => badge.classList.remove("celebrate"), 700);
        this.latestFormScore = Math.round((score / 3) * 100);
        $("form-score").textContent = `${this.latestFormScore}%`;
        this.setFeedback(`Rep ${this.repetitions}: ${quality.title}`, quality.copy, quality.kind);
        this.speak(`Rep ${this.repetitions}. ${quality.title}`);
        this.updateProgress();
      } else if (event.event_type === "feedback") {
        const kind = event.severity === "warning" ? "warning" : "info";
        this.setFeedback("Form cue", event.message, kind);
        this.speak(event.message);
      }
    }
  }

  togglePause() {
    if (this.state === "active") {
      this.state = "paused";
      this.pauseStartedAt = performance.now();
      $("pause-button").textContent = "Resume";
      $("live-status").className = "live-status paused";
      $("live-status").innerHTML = "<span></span>Paused";
      this.setCameraMessage("Workout paused", "Your camera can stay on. Resume when you are ready.", false);
      this.setFeedback("Take your time", "The workout timer and analysis are paused.");
      this.speak("Workout paused");
    } else if (this.state === "paused") {
      this.pausedDuration += performance.now() - this.pauseStartedAt;
      this.state = "active";
      $("pause-button").textContent = "Pause";
      $("live-status").className = "live-status active";
      $("live-status").innerHTML = "<span></span>Analyzing live";
      $("camera-message").classList.add("hidden");
      this.speak("Workout resumed");
    }
  }

  async resetSession() {
    if (!this.sessionId || !["active", "paused"].includes(this.state)) return;
    const oldSession = this.sessionId;
    this.state = "resetting";
    $("pause-button").disabled = true;
    $("reset-button").disabled = true;
    try {
      await this.api.abortSession(oldSession);
      this.sessionId = null;
      this.state = "preview";
      this.readyFrames = 12;
      clearInterval(this.timerHandle);
      $("pause-button").disabled = false;
      $("reset-button").disabled = false;
      $("pause-button").textContent = "Pause";
      $("start-button").classList.remove("hidden");
      $("start-button").disabled = false;
      $("start-button").textContent = "Start live workout";
      $("pause-button").classList.add("hidden");
      $("reset-button").classList.add("hidden");
      $("finish-button").classList.add("hidden");
      $("live-panel").classList.add("hidden");
      $("demo-panel").classList.remove("hidden");
      $("live-status").className = "live-status";
      $("live-status").innerHTML = "<span></span>Ready to restart";
      this.resetLiveUi();
      this.toast("Session reset", "Previous reps were cleared. Start when ready.");
    } catch (error) {
      this.state = "active";
      $("pause-button").disabled = false;
      $("reset-button").disabled = false;
      this.toast("Reset failed", error.message, "error");
    }
  }

  async finishSession() {
    if (!this.sessionId || !["active", "paused"].includes(this.state)) return;
    if (this.state === "paused") this.pausedDuration += performance.now() - this.pauseStartedAt;
    this.state = "finishing";
    $("finish-button").disabled = true;
    $("finish-button").textContent = "Finishing…";
    try {
      if (this.pendingAnalysis) await this.pendingAnalysis;
      const record = await this.api.finishSession(this.sessionId, Math.max(1, this.activeElapsed()));
      this.sessionId = null;
      clearInterval(this.timerHandle);
      this.poseCamera.stopStream();
      this.showSummary(record.summary);
      this.playChime();
      this.speak("Congratulations. Workout complete");
    } catch (error) {
      this.state = "active";
      $("finish-button").disabled = false;
      $("finish-button").textContent = "Finish workout";
      this.toast("Could not finish workout", error.message, "error");
    }
  }

  showSummary(summary) {
    this.state = "summary";
    $("studio-view").classList.add("hidden");
    $("summary-view").classList.remove("hidden");
    $("summary-reps").textContent = String(summary.repetitions);
    $("summary-duration").textContent = this.formatTime(summary.duration_ms || 0);
    $("summary-sets").textContent = String(summary.sets);
    const averageScore = summary.values.find((value) => value.name === "average_heuristic_form_score")?.value
      ?? (this.repScores.length ? this.repScores.reduce((total, score) => total + score, 0) / this.repScores.length : null);
    $("summary-score").textContent = averageScore === null ? "—" : `${averageScore.toFixed(1)} / 3`;
    $("summary-subtitle").textContent = `${this.exerciseById.get(this.exerciseId).content.title} session · ${summary.repetitions} repetitions completed.`;
    $("finish-button").disabled = false;
    $("finish-button").textContent = "Finish workout";
    $("camera-rep-badge").classList.add("hidden");
  }

  async returnToSetup() {
    if (this.sessionId) {
      try { await this.api.abortSession(this.sessionId); } catch (_error) { /* Best-effort cleanup. */ }
      this.sessionId = null;
    }
    clearInterval(this.timerHandle);
    this.poseCamera.stopStream();
    this.state = "setup";
    $("studio-view").classList.add("hidden");
    $("summary-view").classList.add("hidden");
    $("setup-view").classList.remove("hidden");
    $("start-button").classList.remove("hidden");
    $("start-button").disabled = true;
    $("start-button").textContent = "Stand in frame";
    $("pause-button").classList.add("hidden");
    $("reset-button").classList.add("hidden");
    $("finish-button").classList.add("hidden");
    $("demo-panel").classList.remove("hidden");
    $("live-panel").classList.add("hidden");
    $("camera-rep-badge").classList.add("hidden");
    $("camera-select").disabled = false;
  }

  activeElapsed() {
    if (!this.sessionStartedAt) return 0;
    const currentPause = this.state === "paused" ? performance.now() - this.pauseStartedAt : 0;
    return Math.max(0, Math.round(performance.now() - this.sessionStartedAt - this.pausedDuration - currentPause));
  }

  updateTimer() {
    const elapsed = this.activeElapsed();
    const formatted = this.formatTime(elapsed);
    $("elapsed-time").textContent = formatted;
    $("metric-time").textContent = formatted;
    this.updateEnergy();
  }

  updateEnergy() {
    const weight = Number($("weight-input").value);
    if (!weight || this.state === "setup") {
      $("calories-value").textContent = "—";
      return;
    }
    const minutes = this.activeElapsed() / 60000;
    const estimate = this.exerciseById.get(this.exerciseId).content.energy_met * 3.5 * weight / 200 * minutes;
    $("calories-value").textContent = `${estimate.toFixed(1)} kcal`;
  }

  updateProgress() {
    const target = Math.min(100, Math.max(1, Number($("target-input").value) || 10));
    const progress = Math.min(100, (this.repetitions / target) * 100);
    $("progress-copy").textContent = `${this.repetitions} / ${target} reps`;
    $("progress-fill").style.width = `${progress}%`;
    if (this.repetitions >= target && !this.targetCelebrated) {
      this.targetCelebrated = true;
      this.setFeedback("Set complete!", `Congratulations—you reached your target of ${target} repetitions.`);
      this.toast("Set complete!", `Congratulations—you completed ${target} repetitions.`);
      this.playChime();
      this.speak("Congratulations. Set complete");
    }
  }

  resetLiveUi() {
    this.repetitions = 0;
    this.repScores = [];
    this.repReplays.clear();
    this.replayBuffer.clear();
    this.targetCelebrated = false;
    $("rep-count").textContent = "0";
    $("camera-rep-count").textContent = "0";
    $("rep-rating").textContent = "Ready";
    $("camera-rep-badge").classList.remove("score-1", "score-2", "score-3");
    $("phase-value").textContent = this.exerciseId === "vertical_jump" ? "Calibrating" : "Getting ready";
    $("form-score").textContent = "—";
    $("calories-value").textContent = "—";
    $("elapsed-time").textContent = "00:00";
    $("metric-time").textContent = "00:00";
    $("latency-value").textContent = "—";
    $("rep-list").innerHTML = "<p>Complete your first repetition to see a pose replay.</p>";
    this.updateProgress();
    this.setFeedback("You’re in frame", this.exerciseId === "vertical_jump" ? "Stand still while the jump baseline calibrates." : "Begin when you feel ready.");
  }

  setFeedback(title, copy, kind = "success") {
    const card = $("feedback-card");
    card.className = `feedback-card ${kind === "info" ? "" : kind}`.trim();
    $("feedback-title").textContent = title;
    $("feedback-copy").textContent = copy;
    $("feedback-card").querySelector(".feedback-icon").textContent = kind === "error" ? "!" : kind === "warning" ? "↗" : "✓";
  }

  addRepReplay(index, quality, replay) {
    const list = $("rep-list");
    if (index === 1) list.innerHTML = "";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "rep-rating replay-button";
    button.innerHTML = `<span>Rep ${index}</span><div><strong>${this.escape(quality.title)}</strong><small>${replay.frames.length} pose snapshots</small></div><span class="replay-action">Replay</span>`;
    button.addEventListener("click", () => this.openReplay(index));
    list.prepend(button);
  }

  openReplay(index) {
    const clip = this.repReplays.get(index);
    if (!clip?.frames.length) {
      this.toast("Replay unavailable", "No sufficiently confident pose snapshots were retained for this repetition.");
      return;
    }
    const dialog = $("replay-dialog");
    $("replay-title").textContent = `Rep ${index} pose replay`;
    $("replay-privacy").textContent = "Pose landmarks only · no camera video retained";
    dialog.showModal();
    const canvas = $("replay-canvas");
    const started = performance.now();
    const duration = clip.endedAtMs - clip.startedAtMs;
    const render = (now) => {
      if (!dialog.open) return;
      const timestamp = clip.startedAtMs + ((now - started) % duration);
      const frame = replayFrameAt(clip, timestamp);
      const markers = clip.markers.filter((marker) => Math.abs(marker.timestampMs - timestamp) < 120);
      drawReplayFrame(canvas, frame, markers);
      const marker = markers[0];
      $("replay-marker").textContent = marker
        ? `${marker.label} · ${Math.round((marker.confidence ?? 0) * 100)}% confidence`
        : "No observation at this moment";
      this.replayAnimation = requestAnimationFrame(render);
    };
    this.replayAnimation = requestAnimationFrame(render);
  }

  closeReplay() {
    if (this.replayAnimation) cancelAnimationFrame(this.replayAnimation);
    this.replayAnimation = null;
    $("replay-dialog").close();
  }

  setCameraMessage(title, copy, loading = false, show = true, retry = false) {
    const message = $("camera-message");
    message.classList.toggle("hidden", !show);
    message.classList.toggle("ready", !loading && !retry && ["preview", "paused"].includes(this.state));
    message.innerHTML = `${loading ? '<div class="loader" aria-hidden="true"></div>' : ""}<strong>${this.escape(title)}</strong><span>${this.escape(copy)}</span>${retry ? '<button class="retry-button" type="button">Try again</button>' : ""}`;
    if (retry) message.querySelector("button").addEventListener("click", () => this.prepareCamera());
  }

  toggleDemo() {
    const panel = $("demo-panel");
    const show = panel.classList.contains("hidden");
    panel.classList.toggle("hidden", !show);
    $("demo-toggle").textContent = show ? "Hide demo" : "Show demo";
    $("demo-toggle").setAttribute("aria-expanded", String(show));
  }

  setVoice(enabled, persist = true) {
    this.voiceEnabled = enabled;
    this.settings.voice = enabled;
    this.setSwitch($("voice-switch"), enabled);
    $("sound-toggle").textContent = enabled ? "Sound on" : "Sound off";
    $("sound-toggle").setAttribute("aria-pressed", String(enabled));
    if (!enabled) window.speechSynthesis?.cancel();
    if (persist) this.saveSettings();
  }

  speak(message) {
    if (!this.voiceEnabled || !window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(message);
    utterance.rate = 1.05;
    window.speechSynthesis.speak(utterance);
  }

  ensureAudio() {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return;
    this.audioContext ||= new AudioContext();
    if (this.audioContext.state === "suspended") this.audioContext.resume();
  }

  playChime() {
    if (!this.voiceEnabled) return;
    this.ensureAudio();
    if (!this.audioContext) return;
    const now = this.audioContext.currentTime;
    [
      { delay: 0, frequency: 880 },
      { delay: 0.2, frequency: 1174.66 },
    ].forEach(({ delay, frequency }) => {
      const oscillator = this.audioContext.createOscillator();
      const gain = this.audioContext.createGain();
      oscillator.type = "sine";
      oscillator.frequency.value = frequency;
      gain.gain.setValueAtTime(0.0001, now + delay);
      gain.gain.exponentialRampToValueAtTime(0.16, now + delay + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + delay + 0.36);
      oscillator.connect(gain).connect(this.audioContext.destination);
      oscillator.start(now + delay);
      oscillator.stop(now + delay + 0.38);
    });
  }

  qualityLabel(score) {
    if (score === 3) return { title: "Great rep", copy: "Strong range and controlled alignment.", kind: "success" };
    if (score === 2) return { title: "Solid rep", copy: "Good work—keep the movement controlled and even.", kind: "info" };
    return { title: "Keep practicing", copy: "That rep counted. Focus on range, symmetry, and a tall chest.", kind: "warning" };
  }

  openSettings() {
    $("settings-drawer").classList.add("open");
    $("settings-drawer").setAttribute("aria-hidden", "false");
    $("drawer-backdrop").classList.remove("hidden");
    document.body.style.overflow = "hidden";
    $("settings-close").focus();
  }

  closeSettings() {
    $("settings-drawer").classList.remove("open");
    $("settings-drawer").setAttribute("aria-hidden", "true");
    $("drawer-backdrop").classList.add("hidden");
    document.body.style.overflow = "";
    $("settings-button").focus();
  }

  toggleTheme() {
    const dark = document.documentElement.dataset.theme === "dark";
    this.settings.theme = dark ? "light" : "dark";
    document.documentElement.dataset.theme = dark ? "light" : "dark";
    this.saveSettings();
  }

  toggleSwitch(name) {
    if (name === "mirror") {
      this.settings.mirror = !this.settings.mirror;
      this.mirrorEnabled = this.settings.mirror;
      this.setSwitch($("mirror-switch"), this.settings.mirror);
      $("camera-stage").classList.toggle("mirrored", this.settings.mirror);
    } else if (name === "voice") {
      this.setVoice(!this.voiceEnabled, false);
    } else {
      this.settings.motion = !this.settings.motion;
      this.setSwitch($("motion-switch"), this.settings.motion);
      document.body.classList.toggle("reduce-motion", this.settings.motion);
      this.referencePlayer.setReducedMotion(this.settings.motion);
    }
    this.saveSettings();
  }

  setSwitch(element, active) {
    element.classList.toggle("active", active);
    element.setAttribute("aria-checked", String(active));
  }

  updateDifficulty() {
    const targets = { beginner: 6, standard: 10, challenge: 15 };
    $("target-input").value = targets[$("difficulty-select").value];
    this.saveSettings();
  }

  async changeCamera() {
    this.saveSettings();
    if (!["preview", "error"].includes(this.state)) {
      this.toast("Finish or reset first", "Camera cannot change during an active workout.", "error");
      return;
    }
    this.setCameraMessage("Switching camera", "The preview will return in a moment…", true);
    try {
      await this.poseCamera.start($("camera-select").value);
      this.state = "preview";
      this.readyFrames = 0;
      this.setCameraMessage("Step into the guide", "Keep your shoulders, hips, knees and feet visible.", false, false);
      $("start-button").disabled = false;
      $("start-button").textContent = "Start workout";
    } catch (error) {
      this.toast("Camera switch failed", error.message, "error");
    }
  }

  handleKeyboard(event) {
    if (event.key === "Escape" && $("settings-drawer").classList.contains("open")) this.closeSettings();
    const interactive = ["INPUT", "SELECT", "BUTTON", "A"].includes(document.activeElement?.tagName);
    if (event.code === "Space" && !interactive && ["active", "paused"].includes(this.state)) {
      event.preventDefault();
      this.togglePause();
    }
  }

  toast(title, copy, kind = "success") {
    const toast = document.createElement("div");
    toast.className = `toast ${kind}`;
    toast.innerHTML = `<i>${kind === "error" ? "!" : "✓"}</i><div><strong>${this.escape(title)}</strong><p>${this.escape(copy)}</p></div>`;
    $("toast-region").appendChild(toast);
    window.setTimeout(() => {
      toast.classList.add("leaving");
      toast.addEventListener("animationend", () => toast.remove(), { once: true });
    }, 4200);
  }

  humanize(value) {
    return value.replaceAll("_", " ");
  }

  formatTime(milliseconds) {
    const totalSeconds = Math.floor(milliseconds / 1000);
    const minutes = Math.floor(totalSeconds / 60).toString().padStart(2, "0");
    const seconds = (totalSeconds % 60).toString().padStart(2, "0");
    return `${minutes}:${seconds}`;
  }

  escape(value) {
    const element = document.createElement("span");
    element.textContent = String(value);
    return element.innerHTML;
  }
}

new WorkoutApp();
