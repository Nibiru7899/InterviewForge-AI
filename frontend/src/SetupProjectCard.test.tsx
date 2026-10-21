import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import SetupProjectCard from "./SetupProjectCard";
import type { Project } from "./api";

const project = { id: "project", name: "Atlas", description: "An API", contribution: "Ownership checks", architecture: "PostgreSQL", technologies: ["Python"], is_confirmed: true } as Project;
afterEach(() => { cleanup(); sessionStorage.clear(); localStorage.clear(); });
it("exposes selection and restores scoped corrections after refresh or mode switch", () => {
  localStorage.setItem("interviewforge_token", "synthetic-owner");
  const props = { project, selected: true, busy: false, onSelect: vi.fn(), onSave: vi.fn() };
  const view = render(<SetupProjectCard {...props} />);
  expect(screen.getByRole("button", { name: /Atlas/ })).toHaveAttribute("aria-pressed", "true");
  fireEvent.change(screen.getByLabelText("Description"), { target: { value: "My unsaved API design" } });
  expect(props.onSelect).toHaveBeenCalledWith({ ...project, is_confirmed: false });
  view.unmount(); render(<SetupProjectCard {...props} />);
  expect(screen.getByLabelText("Description")).toHaveValue("My unsaved API design");
  expect(screen.getByRole("status")).toHaveTextContent("restored");
});
it("keeps corrections after failure and clears them only after successful confirmation", async () => {
  const save = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
  render(<SetupProjectCard project={project} selected={false} busy={false} onSelect={vi.fn()} onSave={save} />);
  fireEvent.change(screen.getByLabelText("Architecture"), { target: { value: "Separate ownership boundary" } });
  fireEvent.click(screen.getByRole("button", { name: "Save and confirm facts" }));
  await screen.findByText(/Could not confirm/);
  expect(sessionStorage.length).toBe(1);
  fireEvent.click(screen.getByRole("button", { name: "Save and confirm facts" }));
  await screen.findByText("Project facts saved and confirmed.");
  expect(sessionStorage.length).toBe(0);
});
it("does not restore another account's correction and offers explicit discard", () => {
  sessionStorage.setItem("interviewforge:setup-project:another-owner:project", JSON.stringify({ ...project, name: "Other account" }));
  render(<SetupProjectCard project={project} selected={false} busy={false} onSelect={vi.fn()} onSave={vi.fn()} />);
  expect(screen.getByLabelText("Project name")).toHaveValue("Atlas");
  fireEvent.change(screen.getByLabelText("Project name"), { target: { value: "Correction" } });
  fireEvent.click(screen.getByRole("button", { name: "Discard corrections" }));
  expect(screen.getByLabelText("Project name")).toHaveValue("Atlas");
});

it("ignores server confirmation metadata when deciding whether facts are unsaved", () => {
  const props = { project, selected: false, busy: false, onSelect: vi.fn(), onSave: vi.fn() };
  const view = render(<SetupProjectCard {...props} />);
  view.rerender(<SetupProjectCard {...props} project={{ ...project, source_span_ids: ["new-server-provenance"] }} />);
  expect(screen.getByRole("button", { name: /Atlas.*Confirmed/ })).toBeEnabled();
  expect(screen.queryByText("Unsaved corrections")).not.toBeInTheDocument();
});

it("supports historical project payloads without a technologies field", () => {
  render(<SetupProjectCard project={{ ...project, technologies: undefined }} selected={false} busy={false} onSelect={vi.fn()} onSave={vi.fn()} />);
  expect(screen.getByRole("button", { name: /Atlas.*Confirmed/ })).toBeEnabled();
});
