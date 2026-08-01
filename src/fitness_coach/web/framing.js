export const FRAMING_LANDMARKS = [0, 11, 12, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32];

export function framingStatus(landmarks) {
  if (!landmarks) return { ready: false, message: "Step into the camera view" };
  const visible = FRAMING_LANDMARKS.every((index) =>
    landmarks[index]
    && (landmarks[index].visibility ?? 1) >= 0.6
    && (landmarks[index].presence ?? 1) >= 0.6
  );
  if (!visible) return { ready: false, message: "Step back · Show head, hands, and feet" };

  const points = FRAMING_LANDMARKS.map((index) => landmarks[index]);
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const left = Math.min(...xs);
  const right = Math.max(...xs);
  const top = Math.min(...ys);
  const bottom = Math.max(...ys);
  const bodyHeight = bottom - top;
  const centerX = (left + right) / 2;
  if (left < 0.03 || right > 0.97 || top < 0.03 || bottom > 0.97 || bodyHeight > 0.9) {
    return { ready: false, message: "Move farther back · Keep your whole body inside the guide" };
  }
  if (bodyHeight < 0.45) {
    return { ready: false, message: "Move closer · Fill more of the guide" };
  }
  if (centerX < 0.3 || centerX > 0.7) {
    return { ready: false, message: "Move toward the center" };
  }
  return { ready: true, message: "Hold position" };
}
