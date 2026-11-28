/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* The list editor (D-0170) works without this file: it only sends the form again when a field, an operator or a
   relative date changes, so the inputs that follow match the choice. */
document.addEventListener("change", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLSelectElement) || !target.hasAttribute("data-refresh")) return;
  const button = target.form && target.form.querySelector("button[name='do'][value='redraw']");
  if (button) button.click();
});
