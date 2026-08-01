import assert from "node:assert/strict";
import test from "node:test";

import { FRAMING_LANDMARKS, framingStatus } from "../../src/fitness_coach/web/framing.js";

function pose({ left = 0.35, right = 0.65, top = 0.15, bottom = 0.85 } = {}) {
  const landmarks = Array.from({ length: 33 }, () => ({
    x: 0.5,
    y: 0.5,
    visibility: 1,
    presence: 1,
  }));
  FRAMING_LANDMARKS.forEach((index, offset) => {
    const ratio = offset / (FRAMING_LANDMARKS.length - 1);
    landmarks[index] = {
      x: offset % 2 ? right : left,
      y: top + (bottom - top) * ratio,
      visibility: 1,
      presence: 1,
    };
  });
  return landmarks;
}

test("accepts a centered full body at a usable distance", () => {
  assert.equal(framingStatus(pose()).ready, true);
});

test("guides a subject who is too close or too far", () => {
  assert.match(framingStatus(pose({ top: 0.01, bottom: 0.96 })).message, /farther/);
  assert.match(framingStatus(pose({ top: 0.35, bottom: 0.65 })).message, /closer/);
});

test("requires visible landmarks and horizontal centering", () => {
  const hidden = pose();
  hidden[0].visibility = 0.1;
  assert.equal(framingStatus(hidden).ready, false);
  assert.match(framingStatus(pose({ left: 0.05, right: 0.25 })).message, /center/);
  assert.equal(framingStatus(null).ready, false);
});
