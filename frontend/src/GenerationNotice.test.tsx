import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GenerationNotice } from "./GenerationNotice";

describe("reference question status", () => {
  afterEach(cleanup);
  it("shows a quality fallback without claiming the provider is unavailable", () => {
    render(<GenerationNotice message="The generated question did not pass quality checks. This is a reference question." enabled busy={false} onEnable={vi.fn()} />);
    expect(screen.getByRole("status")).toHaveTextContent("quality checks");
    expect(screen.queryByText(/unavailable/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
  it("offers explicit opt-in for future questions without changing the current answer", () => {
    const enable = vi.fn().mockResolvedValue(undefined);
    render(<GenerationNotice enabled={false} busy={false} onEnable={enable} />);
    fireEvent.click(screen.getByRole("button", { name: "Enable AI for next questions" }));
    expect(enable).toHaveBeenCalledOnce();
  });
});

it.each([
  "The AI provider is unavailable. Using a standard interview question.",
  "AI admission was denied by the budget policy. Using a standard interview question.",
  "The Evaluator evidence failed validation. No technical gap was inferred.",
  "Some criteria need more evidence. No gap was inferred from missing evidence.",
  "The AI question failed validation. This is a saved offline question, not a validated AI follow-up.",
])("preserves the distinct server warning: %s", (message) => {
  render(<GenerationNotice message={message} enabled busy={false} onEnable={vi.fn()} onContinueOffline={vi.fn()} />);
  expect(screen.getByText(message)).toBeInTheDocument();
  expect(screen.getByText(/Offline questions are not validated AI follow-ups/)).toBeInTheDocument();
  cleanup();
});
