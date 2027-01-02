(() => {
  const root = document.documentElement;
  const stored = localStorage.getItem("coddcore-theme");
  root.dataset.theme = stored || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");

  const themeColor = document.querySelector('meta[name="theme-color"]');
  const syncThemeColor = () => {
    if (!themeColor) return;
    themeColor.setAttribute("content", document.documentElement.dataset.theme === "dark" ? "#071525" : "#0b1f3a");
  };
  syncThemeColor();


  document.querySelector("[data-theme-toggle]")?.addEventListener("click", () => {
    const theme = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = theme;
    localStorage.setItem("coddcore-theme", theme);
    syncThemeColor();
  });
})();
