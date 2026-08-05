export const byId = (id) => document.getElementById(id);

export function renderCues(container, cues) {
  container.replaceChildren(...cues.map((cue, index) => {
    const item = document.createElement("p");
    const number = document.createElement("span");
    number.textContent = String(index + 1).padStart(2, "0");
    item.append(number, document.createTextNode(cue));
    return item;
  }));
}
