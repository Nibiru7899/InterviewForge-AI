try {
  var p = localStorage.getItem("interviewforge:appearance");
  var t = p === "dark" || p === "light" ? p : matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  document.documentElement.dataset.theme = t;
  document.documentElement.style.colorScheme = t;
} catch { /* Storage or appearance detection may be unavailable. */ }
