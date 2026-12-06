// SPDX-License-Identifier: AGPL-3.0-or-later
// Keeps a colour picker and its hex text box in step (#161). Without this script the text box still works alone.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".oams-colour").forEach((box) => {
    const text = box.querySelector("input[type=text]");
    const picker = box.querySelector("input[type=color]");
    if (!text || !picker) return;
    text.addEventListener("input", () => {
      if (/^#[0-9a-fA-F]{6}$/.test(text.value)) picker.value = text.value.toLowerCase();
    });
    picker.addEventListener("input", () => {
      text.value = picker.value;
    });
  });
});
