import { expect, it } from "vitest";
import { countStates, headline, humanizeId } from "./coachModel";

it("humanizes ids and never counts untested topics as mistakes", () => {
  expect(humanizeId("ml.python.arrays")).toBe("Python · Arrays");
  const k = (topic_id: string, state: "demonstrated" | "insufficient_evidence" | "not_assessed" | "supported_weakness") => ({ topic_id, state, source_status: "" });
  const c = countStates([k("a.b.c", "demonstrated"), k("a.b.d", "insufficient_evidence"), k("a.b.e", "not_assessed"), k("a.b.f", "supported_weakness")]);
  expect(c).toMatchObject({ demonstrated: 1, needsWork: 1, untested: 2 });
  expect(headline(c)).toBe("1 demonstrated · 1 needs work · 2 not yet tested");
});
