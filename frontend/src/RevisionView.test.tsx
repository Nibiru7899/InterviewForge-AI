import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import RevisionView from "./RevisionView";
import { api, type RevisionQuestion } from "./api";

const question: RevisionQuestion = {
  turn_id: "turn-1", session_id: "session-1", display_title: "Backend Engineer",
  role_id: "backend-engineer", project_id: null, topic: "API contracts",
  question: "How would you validate a changing API contract?", answer: "Original answer",
  asked_at: "2026-10-03T00:00:00Z", bookmarked: false,
  evaluation_status: "insufficient_evidence", feedback: [], attempts: [], can_practice: true,
};

function setup(item = question) {
  vi.spyOn(api, "revisionQuestions").mockResolvedValue([item]);
  vi.spyOn(api, "revisionQuestion").mockResolvedValue(item);
  return render(<RevisionView token="test" sessions={[]} roles={[]} projects={[]} />);
}

describe("Revision history", () => {
  afterEach(() => { cleanup(); sessionStorage.clear(); history.replaceState({}, "", "/"); vi.restoreAllMocks(); });

  it("restores history and saves bookmarks without exposing hidden assessment state", async () => {
    const bookmark = vi.spyOn(api, "bookmarkRevision").mockResolvedValue({ ...question, bookmarked: true });
    const view = setup();
    fireEvent.click(await screen.findByRole("button", { name: /how would you validate/i }));
    fireEvent.click(await screen.findByRole("button", { name: "Bookmark question" }));
    expect(await screen.findByRole("button", { name: "Remove bookmark" })).toBeInTheDocument();
    expect(bookmark).toHaveBeenCalledWith("test", "turn-1", true);
    expect(screen.queryByText(/mastery|uncertainty|rubric|utility/i)).not.toBeInTheDocument();
    view.unmount();
    setup({ ...question, bookmarked: true });
    expect(await screen.findByRole("button", { name: /bookmarked/i })).toBeInTheDocument();
  });

  it("keeps drafts after failed submissions and retries the same idempotency key", async () => {
    const attempt = vi.spyOn(api, "revisionAttempt")
      .mockRejectedValueOnce(new Error("Connection lost"))
      .mockResolvedValueOnce({ ...question, attempts: [{ id: "attempt-1", answer: "Better answer", created_at: question.asked_at }] });
    setup();
    fireEvent.click(await screen.findByRole("button", { name: /how would you validate/i }));
    const input = await screen.findByLabelText("Try your answer again");
    fireEvent.change(input, { target: { value: "Better answer" } });
    fireEvent.click(screen.getByRole("button", { name: "Save practice answer" }));
    expect(await screen.findByText(/your draft is still here/i)).toBeInTheDocument();
    expect(input).toHaveValue("Better answer");
    expect(sessionStorage.getItem("interviewforge:revision:turn-1")).toBe("Better answer");
    fireEvent.click(screen.getByRole("button", { name: "Save practice answer" }));
    expect(await screen.findByText("Practice attempt 1")).toBeInTheDocument();
    expect(attempt.mock.calls[0][3]).toBe(attempt.mock.calls[1][3]);
    expect(screen.getByText("Original answer")).toBeInTheDocument();
  });

  it("restores a typed draft after refresh and sends topic and bookmark filters", async () => {
    sessionStorage.setItem("interviewforge:revision:turn-1", "Draft after refresh");
    setup();
    fireEvent.click(await screen.findByRole("button", { name: /how would you validate/i }));
    expect(await screen.findByLabelText("Try your answer again")).toHaveValue("Draft after refresh");
    fireEvent.change(screen.getByLabelText("Topic"), { target: { value: "contract" } });
    fireEvent.click(screen.getByLabelText("Bookmarked only"));
    await waitFor(() => expect(api.revisionQuestions).toHaveBeenLastCalledWith("test", "topic=contract&bookmarked=true&offset=0"));
    expect(screen.queryByLabelText("Try your answer again")).not.toBeInTheDocument();
  });

  it("withholds evidence and practice actions while an interview is active", async () => {
    setup({ ...question, can_practice: false, evaluation_status: "available_after_completion" });
    fireEvent.click(await screen.findByRole("button", { name: /how would you validate/i }));
    expect(await screen.findByText(/only after the interview finishes/i)).toBeInTheDocument();
    expect(screen.queryByLabelText("Try your answer again")).not.toBeInTheDocument();
  });

  it("offers historical project filters even when the current resume has changed", async () => {
    setup({ ...question, project_id: "older-project", role_id: null, display_title: "Older Atlas" });
    expect(await screen.findByRole("option", { name: "Older Atlas" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Project"), { target: { value: "older-project" } });
    await waitFor(() => expect(api.revisionQuestions).toHaveBeenLastCalledWith("test", "project_id=older-project&offset=0"));
  });

  it("distinguishes filtered empty history and resets every filter in one action", async () => {
    setup();
    await screen.findByRole("button", { name: /how would you validate/i });
    vi.mocked(api.revisionQuestions).mockResolvedValue([]);
    fireEvent.change(screen.getByLabelText("Topic"), { target: { value: "missing" } });
    await screen.findByText(/No questions match your filters/);
    vi.mocked(api.revisionQuestions).mockResolvedValue([question]);
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    await screen.findByRole("button", { name: /how would you validate/i });
    expect(screen.getByLabelText("Topic")).toHaveValue("");
    expect(api.revisionQuestions).toHaveBeenLastCalledWith("test", "offset=0");
  });

  it("rejects late details after a newer question is selected", async () => {
    const second = { ...question, turn_id: "turn-2", question: "How would you diagnose a database timeout?", answer: "Second original answer" };
    setup(); vi.mocked(api.revisionQuestions).mockResolvedValue([question, second]);
    let resolve!: (value: RevisionQuestion) => void;
    vi.mocked(api.revisionQuestion).mockImplementation((_token, id) => id === "turn-1" ? new Promise((done) => { resolve = done; }) : Promise.resolve(second));
    fireEvent.change(screen.getByLabelText("Topic"), { target: { value: "all" } });
    fireEvent.click(await screen.findByRole("button", { name: /how would you validate/i }));
    fireEvent.click(await screen.findByRole("button", { name: /how would you diagnose/i }));
    await screen.findByText("Second original answer");
    resolve(question);
    await waitFor(() => expect(screen.queryByText("Original answer")).not.toBeInTheDocument());
  });
});
