(function () {
  try {
    var stored = localStorage.getItem("seatsync.theme");
    var dark = stored ? stored === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    if (dark) document.documentElement.classList.add("dark");
  } catch (e) {
    /* storage or matchMedia unavailable: stay on the light theme */
  }
})();
