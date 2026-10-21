import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "./api";
import ResumeWorkspace from "./ResumeWorkspace";
import type { CandidateResume, ResumeItem } from "./generated/api";
import type { Project } from "./api";

afterEach(() => { cleanup(); vi.restoreAllMocks(); sessionStorage.clear(); history.replaceState({}, "", "/"); });
function fixture(): CandidateResume {
  const item = (name: string, explicitly_listed: boolean): ResumeItem => ({ id: name, displayed_name: name, raw_text: name, normalized_name: name.toLowerCase(), canonical_id: name.toLowerCase(), category: "SKILLS", source_type: "RESUME_EXTRACTED", source_span_ids: [name], explicitly_listed, project_derived: !explicitly_listed, confidence: 0.7, confirmed: false });
  return { schema_version: "resume.v1", source_version: "version", revision: 0, parser: "synthetic", warnings: [], sections: {}, items: [item("Python", true), item("LoRA", false)], blocks: [{ id: "LoRA", text: "Fine-tuned Whisper using LoRA", page: null, kind: "paragraph", start_offset: 0, end_offset: 28, original_source_id: null }] };
}
it("restores a source deep link and follows browser selection history", async () => {
  history.replaceState({}, "", "/profile/skills?item=LoRA");
  vi.spyOn(api, "resumeStructure").mockResolvedValue(fixture()); vi.spyOn(api, "projects").mockResolvedValue([]);
  render(<ResumeWorkspace token="test" resumeId="resume" section="skills" />);
  await screen.findByRole("heading", { name: "LoRA · source" });
  history.replaceState({}, "", "/profile/skills?item=Python");
  fireEvent.popState(window);
  expect(screen.getByRole("heading", { name: "Python · source" })).toBeInTheDocument();
  expect(screen.getByLabelText("Edit LoRA")).toHaveValue("LoRA");
});
it("restores the resume tab on Back even when the parent section prop has not changed", async () => {
  history.replaceState({}, "", "/profile/resume");
  vi.spyOn(api, "resumeStructure").mockResolvedValue(fixture()); vi.spyOn(api, "projects").mockResolvedValue([]);
  render(<ResumeWorkspace token="test" resumeId="resume" section="resume" />);
  await screen.findByText(/Extraction completed/);
  fireEvent.click(screen.getByRole("button", { name: "Skills" }));
  expect(screen.getByLabelText("Edit Python")).toBeInTheDocument();
  history.replaceState({}, "", "/profile/resume"); fireEvent.popState(window);
  expect(screen.getByRole("article", { name: "Redacted resume document" })).toBeInTheDocument();
});
it("separates explicit and project skills and exposes their source without scores", async () => {
  vi.spyOn(api, "resumeStructure").mockResolvedValue(fixture()); vi.spyOn(api, "projects").mockResolvedValue([]);
  render(<ResumeWorkspace token="test" resumeId="resume" />);
  await screen.findByText(/Extraction completed/);
  fireEvent.click(screen.getByRole("button", { name: "Skills" }));
  expect(screen.getByText("Explicit skills")).toBeInTheDocument();
  expect(screen.getByText("Project-derived technologies")).toBeInTheDocument();
  fireEvent.click(screen.getAllByRole("button", { name: "Source" })[1]);
  expect(within(screen.getByRole("complementary", { name: "Source and review inspector" })).getByText("Fine-tuned Whisper using LoRA")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "LoRA · source" })).toBeInTheDocument();
  expect(screen.queryByText(/mastery score|uncertainty|utility|model ID/i)).not.toBeInTheDocument();
});
it("preserves corrections when saving fails and lets the candidate retry", async () => {
  vi.spyOn(api, "resumeStructure").mockResolvedValue(fixture()); vi.spyOn(api, "projects").mockResolvedValue([]);
  const save = vi.spyOn(api, "reviewResumeStructure").mockRejectedValueOnce(new Error("Connection lost"));
  render(<ResumeWorkspace token="test" resumeId="resume" />); await screen.findByText(/Extraction completed/);
  fireEvent.click(screen.getByRole("button", { name: "Skills" }));
  fireEvent.change(screen.getByLabelText("Edit Python"), { target: { value: "Python development" } });
  fireEvent.click(screen.getByRole("button", { name: "Save review" }));
  await screen.findByText("Connection lost");
  expect(screen.getByLabelText("Edit Python development")).toHaveValue("Python development");
  save.mockImplementation(async (_token, _id, data) => ({ ...data, revision: 1 }));
  fireEvent.click(screen.getByRole("button", { name: "Save review" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
});
it("loads an error state without fabricating extracted data", async () => {
  vi.spyOn(api, "resumeStructure").mockRejectedValue(new Error("Resume not found")); vi.spyOn(api, "projects").mockResolvedValue([]);
  render(<ResumeWorkspace token="test" resumeId="resume" />);
  await screen.findByText("Resume not found");
  expect(screen.queryByText(/Extraction completed/)).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Retry extraction view" })).toBeInTheDocument();
});
it("shows review progress separately from interview scores and opens the required review section", async () => {
  vi.spyOn(api, "resumeStructure").mockResolvedValue(fixture()); vi.spyOn(api, "projects").mockResolvedValue([]);
  render(<ResumeWorkspace token="test" resumeId="resume" />);
  await screen.findByText(/Extraction completed/);
  expect(screen.getByRole("progressbar", { name: "Extraction review progress" })).toHaveAttribute("value", "0");
  expect(screen.getByText("0 of 2 items confirmed")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Review extracted skills/ }));
  expect(screen.getByLabelText("Edit Python")).toBeInTheDocument();
});
it("restores unsaved review edits after refresh without changing saved provenance", async () => {
  vi.spyOn(api, "resumeStructure").mockResolvedValue(fixture()); vi.spyOn(api, "projects").mockResolvedValue([]);
  const first = render(<ResumeWorkspace token="test" resumeId="resume" />);
  await screen.findByText(/Extraction completed/);
  fireEvent.click(screen.getByRole("button", { name: "Skills" }));
  fireEvent.change(screen.getByLabelText("Edit Python"), { target: { value: "Reviewed Python" } });
  first.unmount();
  render(<ResumeWorkspace token="test" resumeId="resume" />);
  await screen.findByText(/Extraction completed/);
  fireEvent.click(screen.getByRole("button", { name: "Skills" }));
  expect(screen.getByLabelText("Edit Reviewed Python")).toHaveValue("Reviewed Python");
});
it("restores a project correction after refresh and clears it only on discard", async () => {
  const project = { id: "project", name: "Atlas", description: "API", contribution: "", architecture: "", technologies: [], outcomes: [], metrics: [], uncertainties: [], source_span_ids: [], is_confirmed: false } as Project;
  vi.spyOn(api, "resumeStructure").mockResolvedValue(fixture()); vi.spyOn(api, "projects").mockResolvedValue([project]);
  const first = render(<ResumeWorkspace token="candidate-token" resumeId="resume" />);
  await screen.findByText(/Extraction completed/);
  fireEvent.click(screen.getByRole("button", { name: "Projects" }));
  fireEvent.click(screen.getByRole("button", { name: "Edit project" }));
  fireEvent.change(screen.getByLabelText("Your contribution"), { target: { value: "I fine-tuned the adapter" } });
  first.unmount();
  render(<ResumeWorkspace token="candidate-token" resumeId="resume" />);
  await screen.findByText("Your unsaved project correction was restored.");
  expect(screen.getByLabelText("Your contribution")).toHaveValue("I fine-tuned the adapter");
  fireEvent.click(screen.getByRole("button", { name: "Discard changes" }));
  expect(sessionStorage.getItem("interviewforge:project-review:candidate-token:resume")).toBeNull();
});

