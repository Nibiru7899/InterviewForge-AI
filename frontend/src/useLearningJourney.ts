import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { ActivityRequest, ActivityView, JourneyView, PlanResponse, TaskView } from "./generated/api";

export type Kind = ActivityRequest["kind"];

export function useLearningJourney(token: string, plan: PlanResponse, onPlan: (p: PlanResponse) => void) {
  const [journey, setJourney] = useState<JourneyView | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [history, setHistory] = useState<ActivityView[]>([]);
  const keys = useRef(new Map<string, string>());
  const alive = useRef(true);
  const generation = useRef(0);
  const polls = useRef(0);
  const key = (body: object) => { const id = JSON.stringify(body); if (!keys.current.has(id)) keys.current.set(id, crypto.randomUUID()); return keys.current.get(id)!; };
  const adopt = useCallback((value: JourneyView) => {
    setJourney(value);
    onPlan(value.plan);
  }, [onPlan]);
  const current = useRef<JourneyView | null>(null);
  current.current = journey;
  useEffect(() => {
    alive.current = true;
    // Our own adopted replan arrives as a new plan id; the journey is already in hand.
    if (current.current?.plan.id === plan.id) return () => { alive.current = false; };
    generation.current++;
    setBusy(false);
    setLoaded(false);
    let valid = true;
    api.learningJourneys(token, plan.id).then((values) => {
      if (valid) { setJourney(values.find((j) => j.plan_history.includes(plan.id)) ?? null); setLoaded(true); }
    }).catch((error: Error) => { if (valid) { setNotice(error.message); setLoaded(true); } });
    return () => { valid = false; alive.current = false; };
  }, [token, plan.id]);
  useEffect(() => {
    if (!journey?.pending_replans || polls.current >= 5) return;
    const timer = setTimeout(() => {
      polls.current++;
      api.learningJourney(token, journey.id).then((value) => { if (alive.current) adopt(value); })
        .catch((error: Error) => { if (alive.current) setNotice(error.message); });
    }, 1500);
    return () => clearTimeout(timer);
  }, [journey, token, adopt]);
  async function perform(run: () => Promise<JourneyView>): Promise<JourneyView | null> {
    const currentGeneration = generation.current;
    setBusy(true); setNotice("");
    try { const result = await run(); if (alive.current && currentGeneration === generation.current) { adopt(result); return result; } return null; }
    catch (error) { if (alive.current && currentGeneration === generation.current) setNotice((error as Error).message); return null; }
    finally { if (alive.current && currentGeneration === generation.current) setBusy(false); }
  }
  async function activate(newWeek = false) {
    const body = { plan: plan.id, new_week: newWeek };
    return perform(() => api.activateLearning(token, plan.id, { new_week: newWeek, idempotency_key: key(body) }));
  }
  function record(task: TaskView, kind: Kind, minutes?: number, notes = "") {
    const body = { task: task.id, kind, minutes, notes, expected_revision: task.revision };
    return perform(() => api.recordLearning(token, task.id, { kind, minutes, notes,
      expected_revision: task.revision, idempotency_key: key(body) }));
  }
  async function assess(task: TaskView) {
    const body = { task: task.id, expected_revision: task.revision, purpose: "assessment" };
    return perform(() => api.assessLearning(token, task.id, { expected_revision: task.revision, idempotency_key: key(body) }));
  }
  async function attachAssessment(sessionId: string) {
    return perform(() => api.attachLearningAssessment(token, journey!.id, { session_id: sessionId, idempotency_key: key({ journey: journey!.id, attach: sessionId }) }));
  }
  async function refresh() { if (journey) return perform(() => api.learningJourney(token, journey.id)); return null; }
  async function loadActivity(more = false) {
    if (!journey) return;
    try { const rows = await api.learningActivity(token, journey.id, more ? history.length : 0); if (alive.current) setHistory(more ? [...history, ...rows] : rows); }
    catch (error) { setNotice((error as Error).message); }
  }
  return { journey, loaded, notice, busy, history, activate, record, assess, attachAssessment, refresh, loadActivity };
}

