// A plug-in page follows the device's light or dark choice: the design system's tokens set dark with data-theme (one copy in _shared/).
if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
  document.documentElement.setAttribute("data-theme", "dark");
}
