/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* The report editor (D-0171) works without this file: it only filters the field tree as you type. */
document.addEventListener("input", (event) => {
  const box = event.target;
  if (!(box instanceof HTMLInputElement) || !box.hasAttribute("data-field-search")) return;
  const words = box.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const tree = box.closest(".oams-field-tree");
  for (const group of tree.querySelectorAll("[data-field-group]")) {
    let shown = 0;
    for (const item of group.querySelectorAll("[data-field-label]")) {
      const label = item.getAttribute("data-field-label");
      const match = words.every((word) => label.includes(word));
      item.hidden = !match;
      if (match) shown += 1;
    }
    group.hidden = shown === 0;
    if (words.length) group.open = shown > 0;
  }
});
/* Enter in the search box filters; it does not send the form. */
document.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && event.target instanceof HTMLInputElement && event.target.hasAttribute("data-field-search")) {
    event.preventDefault();
  }
});
