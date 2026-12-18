/* Tema, ilk boyamadan önce uygulanır (yanıp sönmeyi önler). */
(function () {
  var t = localStorage.getItem("ss-theme") || "system";
  var dark = t === "dark" || (t === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
})();
