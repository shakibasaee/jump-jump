const LANDMARK_NAMES = [
  "nose", "left_eye_inner", "left_eye", "left_eye_outer", "right_eye_inner", "right_eye", "right_eye_outer", "left_ear", "mouth_left", "mouth_right", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist", "left_pinky", "right_pinky", "left_index", "right_index", "left_thumb", "right_thumb", "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle", "left_heel", "right_heel", "left_foot_index", "right_foot_index"
];

export class SessionClient {
  async request(path, options = {}) {
    const response = await fetch(path, { ...options, headers: options.body ? { "Content-Type": "application/json", ...(options.headers || {}) } : options.headers });
    if (!response.ok) {
      let detail = `${response.status} ${response.statusText}`;
      try { detail = (await response.json()).detail || detail; } catch (_error) { /* status is useful */ }
      throw new Error(detail);
    }
    return response.status === 204 ? null : response.json();
  }
  catalog() { return this.request("/v1/exercises"); }
  startSession(exerciseId, sessionId) { return this.request(`/v1/exercises/${exerciseId}/sessions`, { method: "POST", body: JSON.stringify({ session_id: sessionId, started_at_ms: 0 }) }); }
  analyze(sessionId, timestampMs, landmarks, estimator) {
    const startedAt = performance.now();
    return this.request(`/v1/sessions/${sessionId}/frames`, { method: "POST", body: JSON.stringify({ timestamp_ms: timestampMs, coordinate_space: "normalized_image", track_id: "primary", estimator, landmarks: landmarks.map((landmark, index) => ({ name: LANDMARK_NAMES[index], x: landmark.x, y: landmark.y, z: landmark.z || 0, visibility: landmark.visibility ?? 1, presence: landmark.presence ?? 1 })) }) }).then((result) => ({ ...result, end_to_end_latency_ms: performance.now() - startedAt }));
  }
  finishSession(sessionId, endedAtMs) { return this.request(`/v1/sessions/${sessionId}/finish`, { method: "POST", body: JSON.stringify({ ended_at_ms: endedAtMs }) }); }
  abortSession(sessionId, keepalive = false) { return fetch(`/v1/sessions/${sessionId}`, { method: "DELETE", keepalive }); }
}
