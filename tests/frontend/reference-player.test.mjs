import assert from "node:assert/strict";
import test from "node:test";

import { ReferencePlayer } from "../../src/fitness_coach/web/reference-player.js";

class FakeElement extends EventTarget {
  constructor() { super(); this.attributes = new Map(); this.textContent = ""; }
  setAttribute(name, value) { this.attributes.set(name, String(value)); }
  getAttribute(name) { return this.attributes.get(name); }
}

class FakeVideo extends FakeElement {
  constructor() { super(); this.paused = true; this.currentTime = 0; this.duration = 4; this.playbackRate = 1; }
  load() { this.loaded = true; }
  async play() { this.paused = false; }
  pause() { this.paused = true; }
  removeAttribute(name) { this.attributes.delete(name); if (name === "src") this.src = ""; }
}

function player() {
  const video = new FakeVideo();
  const status = new FakeElement();
  const controls = { play: new FakeElement(), slower: new FakeElement(), normal: new FakeElement() };
  return { video, status, controls, player: new ReferencePlayer(video, status, controls) };
}

test("loads owned catalog media with accessible playback controls", async () => {
  const { player: reference, video, status, controls } = player();
  reference.load({ media_url: "/assets/media/squat_reference_v1.webm", poster_url: "/assets/media/squat_reference_poster.svg", accessibility_label: "Squat reference", transcript: "Sit down and stand tall." });
  assert.equal(video.src, "/assets/media/squat_reference_v1.webm");
  assert.equal(video.poster, "/assets/media/squat_reference_poster.svg");
  assert.equal(video.getAttribute("aria-label"), "Squat reference");
  assert.match(status.textContent, /Sit down/);
  await reference.play();
  assert.equal(video.paused, false);
  controls.slower.dispatchEvent(new Event("click"));
  assert.equal(video.playbackRate, 0.5);
  reference.setReducedMotion(true);
  assert.equal(video.paused, true);
});

test("fails closed to textual instruction and supports keyboard seeks", () => {
  const { player: reference, video, status } = player();
  reference.fail();
  assert.match(status.textContent, /could not load/);
  video.currentTime = 2;
  const left = new Event("keydown");
  Object.defineProperty(left, "key", { value: "ArrowLeft" });
  video.dispatchEvent(left);
  assert.equal(video.currentTime, 1);
});
