const DEFAULT_CONNECTIONS = [
  [11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24],
  [23, 24], [23, 25], [25, 27], [24, 26], [26, 28],
];

export class PoseReplayBuffer {
  constructor(maxDurationMs = 20000) {
    if (maxDurationMs <= 0) throw new Error("maxDurationMs must be positive");
    this.maxDurationMs = maxDurationMs;
    this.frames = [];
  }

  record(timestampMs, landmarks) {
    if (!Number.isFinite(timestampMs) || timestampMs < 0 || !landmarks) return;
    const compact = landmarks.map((point) => ({
      x: point.x,
      y: point.y,
      confidence: Math.min(point.visibility ?? 1, point.presence ?? 1),
    }));
    this.frames.push({ timestampMs, landmarks: compact });
    const cutoff = timestampMs - this.maxDurationMs;
    while (this.frames.length && this.frames[0].timestampMs < cutoff) this.frames.shift();
  }

  clip(startedAtMs, endedAtMs, markers = []) {
    if (endedAtMs <= startedAtMs) throw new Error("replay end must follow its start");
    return {
      startedAtMs,
      endedAtMs,
      storageKind: "pose_landmarks_only",
      frames: this.frames.filter((frame) => (
        frame.timestampMs >= startedAtMs && frame.timestampMs <= endedAtMs
      )),
      markers: markers.filter((marker) => (
        marker.timestampMs >= startedAtMs && marker.timestampMs <= endedAtMs
      )),
    };
  }

  clear() {
    this.frames.length = 0;
  }
}

export function replayFrameAt(clip, timestampMs) {
  if (!clip.frames.length) return null;
  return clip.frames.reduce((nearest, frame) => (
    Math.abs(frame.timestampMs - timestampMs) < Math.abs(nearest.timestampMs - timestampMs)
      ? frame
      : nearest
  ));
}

export function drawReplayFrame(canvas, frame, markers = [], connections = DEFAULT_CONNECTIONS) {
  const context = canvas.getContext("2d");
  const width = canvas.width;
  const height = canvas.height;
  context.clearRect(0, 0, width, height);
  context.fillStyle = "#0b1210";
  context.fillRect(0, 0, width, height);
  if (!frame) return;
  const point = (landmark) => ({ x: landmark.x * width, y: landmark.y * height });
  context.strokeStyle = "#c8f03d";
  context.lineWidth = Math.max(2, width / 180);
  context.lineCap = "round";
  for (const [from, to] of connections) {
    const first = frame.landmarks[from];
    const second = frame.landmarks[to];
    if (!first || !second || first.confidence < 0.5 || second.confidence < 0.5) continue;
    const a = point(first);
    const b = point(second);
    context.beginPath();
    context.moveTo(a.x, a.y);
    context.lineTo(b.x, b.y);
    context.stroke();
  }
  if (markers.length) {
    context.fillStyle = "#ff9d86";
    context.beginPath();
    context.arc(width - 22, 22, 8, 0, Math.PI * 2);
    context.fill();
  }
}
