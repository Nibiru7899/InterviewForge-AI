import { useEffect, useState } from "react";

export type Appearance = "system" | "light" | "dark";
const key = "interviewforge:appearance";
export function useAppearance() {
  const [appearance, setAppearance] = useState<Appearance>(() => {
    const saved = localStorage.getItem(key);
    return saved === "light" || saved === "dark" ? saved : "system";
  });
  useEffect(() => {
    const media = matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      const resolved = appearance === "system" ? media.matches ? "dark" : "light" : appearance;
      document.documentElement.dataset.theme = resolved;
      document.documentElement.style.colorScheme = resolved;
      document.querySelector('meta[name="theme-color"]')?.setAttribute("content", resolved === "dark" ? "#15181d" : "#f6f7f9");
    };
    apply(); localStorage.setItem(key, appearance);
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [appearance]);
  return { appearance, setAppearance };
}
