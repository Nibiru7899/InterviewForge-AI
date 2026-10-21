import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { LiveSession } from "./api";
import LiveInterview from "./LiveInterview";

vi.mock("./VoiceAnswer", () => ({ VoiceAnswer: () => null, QuestionPlayback: () => null }));
const live: LiveSession = {
  session_id: "isolated", role_name: "Backend Engineer", display_title: "Backend Engineer",
  status: "active", mode: "adaptive_role", project_name: null,
  generation_state: "standard_fallback", generation_message: "The AI question failed validation.",
  question_number: 2, question_budget: 8, elapsed_seconds: 20, time_budget_seconds: 900,
  can_resume: false, stopping_reason: null,
  turn: { id: "offline-2", sequence: 2, category: "API", question: "How would you test an ownership check?" },
};
beforeEach(() => sessionStorage.clear());
afterEach(cleanup);

it("requires explicit offline continuation per question and retains the choice on reload", () => {
  const action = vi.fn().mockResolvedValue(true);
  const props = { userId: "owner", live, busy: false, hostedEnabled: true,
    onEnableHosted: vi.fn(), onAction: action, onClarify: vi.fn() };
  const view = render(<LiveInterview {...props} />);
  expect(screen.queryByRole("textbox", { name: "Your answer" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Pause interview" }));
  expect(action).toHaveBeenCalledWith("pause");
  fireEvent.click(screen.getByRole("button", { name: "Continue with this offline question" }));
  expect(screen.getByRole("textbox", { name: "Your answer" })).toBeInTheDocument();
  expect(action).toHaveBeenCalledTimes(1);
  view.unmount();
  const restored = render(<LiveInterview {...props} />);
  expect(screen.getByRole("textbox", { name: "Your answer" })).toBeInTheDocument();
  restored.rerender(<LiveInterview {...props} live={{ ...live, turn: { ...live.turn!, id: "offline-3" } }} />);
  expect(screen.queryByRole("textbox", { name: "Your answer" })).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Continue with this offline question" })).toBeInTheDocument();
});

it("does not reuse another account's offline choice or imply enabling AI regenerates saved questions", () => {
  sessionStorage.setItem("interviewforge:offline-choice:other:isolated", "offline-2");
  const enable = vi.fn().mockResolvedValue(undefined);
  render(<LiveInterview userId="owner" live={live} busy={false} hostedEnabled={false}
    onEnableHosted={enable} onAction={vi.fn()} onClarify={vi.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "Enable AI for next questions" }));
  expect(enable).toHaveBeenCalledOnce();
  expect(screen.queryByRole("textbox", { name: "Your answer" })).not.toBeInTheDocument();
});

it("keeps accepted AI questions answerable and discloses unavailable previous evaluation", () => {
  render(<LiveInterview userId="owner" live={{ ...live, generation_state: "dynamic",
    generation_message: "Your previous answer could not be evaluated. No technical gap was inferred." }}
    busy={false} hostedEnabled onEnableHosted={vi.fn()} onAction={vi.fn()} onClarify={vi.fn()} />);
  expect(screen.getByRole("textbox", { name: "Your answer" })).toBeInTheDocument();
  expect(screen.getByRole("status")).toHaveTextContent("could not be evaluated");
  expect(screen.queryByRole("button", { name: "Continue with this offline question" })).not.toBeInTheDocument();
});
