import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useAppearance } from "./appearance";

afterEach(() => { cleanup(); localStorage.clear(); vi.restoreAllMocks(); });
it("follows system changes until an explicit preference is selected", () => {
  let change = () => {};
  const media = { matches: false, addEventListener: vi.fn((_name: string, listener: () => void) => { change = listener; }), removeEventListener: vi.fn() };
  vi.stubGlobal("matchMedia", () => media);
  const { result, unmount } = renderHook(useAppearance);
  expect(document.documentElement.dataset.theme).toBe("light");
  act(() => { media.matches = true; change(); });
  expect(document.documentElement.dataset.theme).toBe("dark");
  act(() => result.current.setAppearance("light"));
  act(() => change());
  expect(document.documentElement.dataset.theme).toBe("light");
  expect(localStorage.getItem("interviewforge:appearance")).toBe("light");
  unmount();
  expect(media.removeEventListener).toHaveBeenCalled();
  vi.unstubAllGlobals();
});

