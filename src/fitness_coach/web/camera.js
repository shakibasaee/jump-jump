export const MEDIAPIPE_VERSION = "0.10.35";
const SOURCES = [
  { module: `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MEDIAPIPE_VERSION}/vision_bundle.mjs`, wasm: `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MEDIAPIPE_VERSION}/wasm` },
  { module: `https://unpkg.com/@mediapipe/tasks-vision@${MEDIAPIPE_VERSION}/vision_bundle.mjs`, wasm: `https://unpkg.com/@mediapipe/tasks-vision@${MEDIAPIPE_VERSION}/wasm` },
];
const MODEL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task";
export const REQUIRED_LANDMARKS = [11, 12, 23, 24, 25, 26, 27, 28];
const CONNECTIONS = [[11,12],[11,13],[13,15],[12,14],[14,16],[11,23],[12,24],[23,24],[23,25],[25,27],[27,29],[29,31],[24,26],[26,28],[28,30],[30,32]];

export class PoseCamera {
  constructor(video, canvas, onPose) { this.video = video; this.canvas = canvas; this.context = canvas.getContext("2d"); this.onPose = onPose; this.landmarker = null; this.stream = null; this.animationFrame = null; this.lastVideoTime = -1; this.lastDetectionAt = 0; this.frameTimes = []; this.inferenceDevice = "unknown"; }
  async initialize() {
    if (this.landmarker) return;
    let lastError = new Error("No MediaPipe source was available");
    for (const source of SOURCES) {
      try {
        const visionModule = await import(source.module); const vision = await visionModule.FilesetResolver.forVisionTasks(source.wasm);
        const options = { baseOptions: { modelAssetPath: MODEL, delegate: "GPU" }, runningMode: "VIDEO", numPoses: 1, minPoseDetectionConfidence: .55, minPosePresenceConfidence: .55, minTrackingConfidence: .55 };
        try { this.landmarker = await visionModule.PoseLandmarker.createFromOptions(vision, options); this.inferenceDevice = "webgl"; }
        catch (_gpuError) { options.baseOptions = { modelAssetPath: MODEL, delegate: "CPU" }; this.landmarker = await visionModule.PoseLandmarker.createFromOptions(vision, options); this.inferenceDevice = "cpu"; }
        return;
      } catch (error) { lastError = error instanceof Error ? error : new Error(String(error)); this.landmarker?.close(); this.landmarker = null; }
    } throw lastError;
  }
  async start(deviceId = "") { this.stopStream(); const video = deviceId ? { deviceId: { exact: deviceId } } : { facingMode: "user" }; this.stream = await navigator.mediaDevices.getUserMedia({ video: { ...video, width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30 } }, audio: false }); this.video.srcObject = this.stream; await this.video.play(); this.lastVideoTime = -1; this.loop(); }
  loop = () => { if (!this.landmarker || !this.stream) return; const now = performance.now(); if (this.video.readyState >= 2 && this.video.currentTime !== this.lastVideoTime && now - this.lastDetectionAt >= 50) { this.lastVideoTime = this.video.currentTime; this.lastDetectionAt = now; const landmarks = this.landmarker.detectForVideo(this.video, now).landmarks?.[0] || null; this.draw(landmarks); this.frameTimes.push(now); while (this.frameTimes.length && this.frameTimes[0] < now - 1000) this.frameTimes.shift(); this.onPose(landmarks, this.frameTimes.length); } this.animationFrame = requestAnimationFrame(this.loop); };
  draw(landmarks) { const stage = this.canvas.parentElement; const width = Math.max(1, Math.round(stage.clientWidth)); const height = Math.max(1, Math.round(stage.clientHeight)); if (this.canvas.width !== width || this.canvas.height !== height) { this.canvas.width = width; this.canvas.height = height; } this.context.clearRect(0, 0, width, height); if (!landmarks || !this.video.videoWidth) return; const scale = Math.max(width / this.video.videoWidth, height / this.video.videoHeight); const renderedWidth = this.video.videoWidth * scale; const renderedHeight = this.video.videoHeight * scale; const offsetX = (width - renderedWidth) / 2; const offsetY = (height - renderedHeight) / 2; const point = (item) => ({ x: offsetX + item.x * renderedWidth, y: offsetY + item.y * renderedHeight }); this.context.lineCap = "round"; this.context.lineJoin = "round"; this.context.lineWidth = Math.max(3, width / 260); this.context.strokeStyle = "rgba(200, 240, 61, 0.9)"; for (const [from, to] of CONNECTIONS) { if ((landmarks[from].visibility ?? 1) < .5 || (landmarks[to].visibility ?? 1) < .5) continue; const a = point(landmarks[from]); const b = point(landmarks[to]); this.context.beginPath(); this.context.moveTo(a.x, a.y); this.context.lineTo(b.x, b.y); this.context.stroke(); } this.context.fillStyle = "#f7ffe1"; for (const index of REQUIRED_LANDMARKS) { if ((landmarks[index].visibility ?? 1) < .5) continue; const p = point(landmarks[index]); this.context.beginPath(); this.context.arc(p.x, p.y, Math.max(4, width / 180), 0, Math.PI * 2); this.context.fill(); } }
  async devices() { return (await navigator.mediaDevices.enumerateDevices()).filter((device) => device.kind === "videoinput"); }
  stopStream() { if (this.animationFrame) cancelAnimationFrame(this.animationFrame); this.animationFrame = null; if (this.stream) this.stream.getTracks().forEach((track) => track.stop()); this.stream = null; this.video.srcObject = null; this.context.clearRect(0, 0, this.canvas.width, this.canvas.height); }
  close() { this.stopStream(); this.landmarker?.close(); this.landmarker = null; }
}
