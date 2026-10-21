import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import Dashboard from "./Dashboard";
import type { Session } from "./api";

afterEach(cleanup);
const sessions = [
  { id: "active", display_title: "Backend Engineer", status: "active", mode: "adaptive_role", created_at: "2026-10-04T10:00:00Z" },
  { id: "complete", display_title: "Atlas", status: "completed", mode: "project_deep_dive", created_at: "2026-09-18T10:00:00Z" },
] as Session[];

it("makes the active session the primary action without changing its identity", () => {
  const open = vi.fn().mockResolvedValue(undefined);
  render(<Dashboard setupProgress={2} resume={null} sessions={sessions} onResume={vi.fn()} onRole={vi.fn()} onSession={open} />);
  fireEvent.click(screen.getByRole("button", { name: "Continue interview" }));
  expect(open).toHaveBeenCalledWith(sessions[0]);
  expect(screen.queryByText(/mastery|uncertainty|rubric/i)).not.toBeInTheDocument();
});

it("filters history without hiding the active-session recovery action", () => {
  render(<Dashboard setupProgress={2} resume={null} sessions={sessions} onResume={vi.fn()} onRole={vi.fn()} onSession={vi.fn()} />);
  fireEvent.change(screen.getByRole("combobox", { name: "Filter interview history" }), { target: { value: "completed" } });
  expect(screen.getByRole("button", { name: /Atlas.*View report/ })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Backend Engineer.*Oct/ })).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Continue interview" })).toBeInTheDocument();
});

it("searches interview titles and preserves every active session's recovery action", () => {
  render(<Dashboard setupProgress={2} resume={null} sessions={sessions} onResume={vi.fn()} onRole={vi.fn()} onSession={vi.fn()} />);
  fireEvent.change(screen.getByRole("searchbox", { name: "Search interview history" }), { target: { value: "atlas" } });
  expect(screen.getByRole("button", { name: /Atlas.*View report/ })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Backend Engineer.*Oct/ })).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Continue interview" })).toBeInTheDocument();
  fireEvent.change(screen.getByRole("searchbox", { name: "Search interview history" }), { target: { value: "no matching session" } });
  expect(screen.getByText("No interviews match this view")).toBeInTheDocument();
});

it("deletes one interview or every unfinished one only after confirmation", () => {
  history.replaceState(null, "", "/");
  const onDelete = vi.fn().mockResolvedValue(undefined);
  render(<Dashboard setupProgress={2} resume={null} sessions={sessions} onResume={vi.fn()} onRole={vi.fn()} onSession={vi.fn()} onDelete={onDelete} />);
  fireEvent.click(screen.getAllByRole("button", { name: "Delete" })[0]);
  expect(onDelete).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Delete interview" }));
  expect(onDelete).toHaveBeenCalledWith(["active"]);
  fireEvent.click(screen.getByRole("button", { name: "Delete 1 unfinished" }));
  fireEvent.click(screen.getByRole("button", { name: "Delete unfinished" }));
  expect(onDelete).toHaveBeenLastCalledWith(["active"]);
});
