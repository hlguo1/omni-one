// Use the Portal preference even when these pages are opened directly.
(function () {
  const root = document.documentElement;
  const key = "omni_showcase_theme";
  const previousCloseKey = "close_theme";
  try {
    const saved = localStorage.getItem(key) || localStorage.getItem(previousCloseKey);
    root.dataset.theme = saved === "dark" ? "dark" : "light";
    localStorage.setItem(key, root.dataset.theme);
  } catch (_) {
    root.dataset.theme = "light";
  }

  document.addEventListener("DOMContentLoaded", () => {
    const button = document.getElementById("themeBtn");
    function updateLabel() {
      button.setAttribute("aria-label", root.dataset.theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
    }
    updateLabel();
    button.addEventListener("click", () => {
      root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
      updateLabel();
      try { localStorage.setItem(key, root.dataset.theme); } catch (_) {}
    });
  });
})();
