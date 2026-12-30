// Show only the extra fields that match a <select>. Hidden fieldsets are
// disabled so their values are not sent.
function toggleBy(selectId, attribute) {
  const select = document.getElementById(selectId);
  if (!select) return;
  const update = () => {
    document.querySelectorAll(`[data-${attribute}]`).forEach((box) => {
      const active = box.dataset[attribute] === select.value;
      box.hidden = !active;
      box.disabled = !active;
    });
  };
  select.addEventListener("change", update);
  update();
}
toggleBy("degree_level", "level");
toggleBy("funding_type", "funding");
toggleBy("event_type", "event");
toggleBy("news_kind", "news");

// Ask before actions that cannot be undone.
document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});

// Mobile menu.
const menuButton = document.querySelector(".menu-button");
menuButton.addEventListener("click", () => {
  const open = document.getElementById("nav").classList.toggle("open");
  menuButton.setAttribute("aria-expanded", String(open));
});
