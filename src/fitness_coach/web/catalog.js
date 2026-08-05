export class CatalogClient {
  async load() {
    const response = await fetch("/v1/exercises", { headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error(`Exercise catalog unavailable (${response.status})`);
    const catalog = await response.json();
    if (!Array.isArray(catalog) || !catalog.length) throw new Error("Exercise catalog is empty");
    return catalog.sort((left, right) => left.content.display_order - right.content.display_order);
  }
}

export function renderExerciseCards(container, catalog, selectedId) {
  container.replaceChildren(...catalog.map((exercise, index) => card(exercise, index, selectedId)));
}

function card(exercise, index, selectedId) {
  const { content } = exercise;
  const button = document.createElement("button");
  button.className = "exercise-card";
  button.dataset.exercise = exercise.exercise_id;
  button.setAttribute("role", "radio");
  button.setAttribute("aria-checked", String(exercise.exercise_id === selectedId));
  button.classList.toggle("selected", exercise.exercise_id === selectedId);
  const topline = document.createElement("span");
  topline.className = "card-topline";
  topline.innerHTML = `<span class="exercise-number">${String(index + 1).padStart(2, "0")}</span><span class="pill"></span>`;
  topline.querySelector(".pill").textContent = content.category;
  const title = document.createElement("strong");
  title.textContent = content.title;
  const description = document.createElement("small");
  description.textContent = content.short_description;
  button.append(topline, title, description);
  return button;
}

export function renderCameraProtocol(container, camera) {
  container.replaceChildren();
  const instructions = [
    ["Camera height", camera.camera_height_instruction],
    ["Distance", camera.distance_instruction],
    ["Framing", camera.framing_instruction],
  ];
  for (const [index, [title, copy]] of instructions.entries()) {
    const item = document.createElement("div");
    const marker = document.createElement("span");
    marker.setAttribute("aria-hidden", "true");
    marker.textContent = String(index + 1).padStart(2, "0");
    const text = document.createElement("p");
    const strong = document.createElement("strong");
    const small = document.createElement("small");
    strong.textContent = title;
    small.textContent = copy;
    text.append(strong, small);
    item.append(marker, text);
    container.append(item);
  }
}
