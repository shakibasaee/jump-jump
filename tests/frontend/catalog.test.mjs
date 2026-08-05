import assert from "node:assert/strict";
import test from "node:test";

import { renderExerciseCards } from "../../src/fitness_coach/web/catalog.js";

class FakeElement {
  constructor() { this.children = []; this.dataset = {}; this.attributes = new Map(); this.classList = { values: new Set(), add: (value) => this.classList.values.add(value), toggle: (value, enabled) => enabled ? this.classList.values.add(value) : this.classList.values.delete(value) }; }
  append(...children) { this.children.push(...children); }
  setAttribute(name, value) { this.attributes.set(name, String(value)); }
  querySelector() { return new FakeElement(); }
}

test("renders exercise choices exclusively from catalog records", () => {
  global.document = { createElement: () => new FakeElement(), createTextNode: (value) => value };
  const container = new FakeElement();
  container.replaceChildren = (...children) => { container.children = children; };
  renderExerciseCards(container, [
    { exercise_id: "squat", content: { display_order: 1, category: "Strength", title: "Squat", short_description: "Controlled depth." } },
    { exercise_id: "vertical_jump", content: { display_order: 2, category: "Power", title: "Vertical jump", short_description: "Soft landing." } },
  ], "squat");
  assert.equal(container.children.length, 2);
  assert.equal(container.children[0].dataset.exercise, "squat");
  assert.equal(container.children[0].attributes.get("aria-checked"), "true");
  assert.equal(container.children[1].attributes.get("aria-checked"), "false");
});
