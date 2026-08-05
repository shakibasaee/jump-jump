export class ReferencePlayer {
  constructor(video, status, controls) {
    this.video = video;
    this.status = status;
    this.controls = controls;
    this.reducedMotion = false;
    this.video.addEventListener("loadstart", () => this.setStatus("Loading reference demonstration."));
    this.video.addEventListener("canplay", () => this.setStatus("Reference demonstration ready."));
    this.video.addEventListener("error", () => this.fail());
    controls.play.addEventListener("click", () => this.toggle());
    controls.slower.addEventListener("click", () => this.setRate(0.5));
    controls.normal.addEventListener("click", () => this.setRate(1));
    this.video.addEventListener("keydown", (event) => this.handleKeyboard(event));
  }
  load(asset) {
    this.asset = asset;
    this.video.poster = asset.poster_url;
    this.video.src = asset.media_url;
    this.video.setAttribute("aria-label", asset.accessibility_label);
    this.video.load();
    this.setRate(1);
    this.setStatus(asset.transcript);
    if (this.reducedMotion) this.pause();
  }
  setReducedMotion(enabled) { this.reducedMotion = enabled; if (enabled) this.pause(); }
  async toggle() { if (this.video.paused) await this.play(); else this.pause(); }
  async play() { if (this.reducedMotion) return; try { await this.video.play(); this.controls.play.textContent = "Pause reference"; this.controls.play.setAttribute("aria-pressed", "true"); } catch (_error) { this.fail(); } }
  pause() { this.video.pause(); this.controls.play.textContent = "Play reference"; this.controls.play.setAttribute("aria-pressed", "false"); }
  setRate(rate) { this.video.playbackRate = rate; this.controls.slower.setAttribute("aria-pressed", String(rate === 0.5)); this.controls.normal.setAttribute("aria-pressed", String(rate === 1)); }
  handleKeyboard(event) { if (event.key === " " || event.key.toLowerCase() === "k") { event.preventDefault(); this.toggle(); } if (event.key === "ArrowLeft") this.video.currentTime = Math.max(0, this.video.currentTime - 1); if (event.key === "ArrowRight") this.video.currentTime = Math.min(this.video.duration || Infinity, this.video.currentTime + 1); }
  fail() { this.pause(); this.video.removeAttribute("src"); this.video.load(); this.setStatus("Reference media could not load. Read the movement cues and camera instructions before starting."); }
  setStatus(message) { this.status.textContent = message; }
}
