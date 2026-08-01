import assert from "node:assert/strict";
import test from "node:test";

import { PoseReplayBuffer, replayFrameAt } from "../../src/fitness_coach/web/replay.js";

const landmarks = (offset = 0) => Array.from({ length: 33 }, (_, index) => ({
  x: index / 40,
  y: index / 50 + offset,
  visibility: 0.9,
  presence: 0.8,
}));

test("pose replay retains compact landmarks and evicts old frames", () => {
  const buffer = new PoseReplayBuffer(1000);
  buffer.record(0, landmarks());
  buffer.record(600, landmarks(0.1));
  buffer.record(1200, landmarks(0.2));
  assert.equal(buffer.frames.length, 2);
  assert.equal(buffer.frames[0].landmarks[0].confidence, 0.8);
  assert.equal("video" in buffer.frames[0], false);
});

test("clip filters frames and markers and selects the nearest frame", () => {
  const buffer = new PoseReplayBuffer();
  for (const timestamp of [100, 200, 300, 400]) buffer.record(timestamp, landmarks());
  const clip = buffer.clip(150, 350, [
    { timestampMs: 200, label: "marker" },
    { timestampMs: 400, label: "outside" },
  ]);
  assert.deepEqual(clip.frames.map((frame) => frame.timestampMs), [200, 300]);
  assert.equal(clip.markers.length, 1);
  assert.equal(clip.storageKind, "pose_landmarks_only");
  assert.equal(replayFrameAt(clip, 280).timestampMs, 300);
  assert.throws(() => buffer.clip(100, 100), /end must follow/);
  buffer.clear();
  assert.equal(buffer.frames.length, 0);
});
