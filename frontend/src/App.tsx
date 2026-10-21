import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type Consent, type LiveSession, type Progress, type Project, type Report, type Resume, type Role, type Session, type InterviewMode } from "./api";
import { describeFailure, executeOperation, recoverOperation } from "./interviewOperations";
import LiveInterview from "./LiveInterview";
import RevisionView from "./RevisionView";
import { Icon } from "./Icon";
import ResumeWorkspace from "./ResumeWorkspace";
import ResumeUploadView from "./ResumeIntake";
import ReportView from "./ReportWorkspace";
import PrivacySettings from "./PrivacySettings";
import RoleView from "./AssessmentSetup";
import AuthView from "./AuthView";
import Dashboard from "./Dashboard";
import ProductShell from "./ProductShell";
import { useAppearance } from "./appearance";
import SettingsWorkspace from "./SettingsWorkspace";
import ProgressView from "./ProgressWorkspace";
import LearningWorkspace from "./LearningWorkspace";
import { LocalVoiceConsent } from "./VoiceAnswer";
import { clearVoiceDrafts } from "./voiceDrafts";
import { LearningReturnLink } from "./LearningExecution";

type Screen = "auth" | "dashboard" | "resume" | "role" | "ready" | "live" | "report" | "progress" | "settings" | "revision" | "assessments";

function route(): { screen: Screen; id?: string } {
  const match = location.pathname.match(/^\/sessions\/([^/]+)(?:\/(report))?$/);
  if (match) return { screen: match[2] ? "report" : "live", id: match[1] };
  if (location.pathname.startsWith("/profile/")) return { screen: "resume" };
  if (location.pathname === "/assessments") return { screen: "assessments" };
  if (location.pathname === "/practice") return { screen: "revision" };
  if (location.pathname === "/settings/account" || location.pathname === "/settings/appearance") return { screen: "settings" };
  if (location.pathname === "/resume") return { screen: "resume" };
  if (location.pathname === "/assessments/new") return { screen: "role" };
  if (location.pathname === "/progress" || location.pathname === "/coach") return { screen: "progress" };
  if (location.pathname === "/revision") return { screen: "revision" };
  if (location.pathname === "/settings/privacy") return { screen: "settings" };
  return { screen: localStorage.getItem("interviewforge_token") ? "dashboard" : "auth" };
}

const screenTitles: Record<Screen, string> = { auth: "Welcome", dashboard: "Home", resume: "Profile", role: "New interview", ready: "Interview setup", live: "Interview", report: "Assessment report", progress: "Coach", settings: "Settings", revision: "Practice", assessments: "Assessments" };

function App() {
  const { appearance, setAppearance } = useAppearance();
  const [token, setToken] = useState(() => localStorage.getItem("interviewforge_token") ?? "");
  const initial = route();
  const [screen, setScreen] = useState<Screen>(initial.screen);
  const [email, setEmail] = useState("");
  const [userId, setUserId] = useState("");
  const [password, setPassword] = useState("");
  const [authMode, setAuthMode] = useState<"login" | "register">("register");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [processing, setProcessing] = useState("");
  const [resume, setResume] = useState<Resume | null>(null);
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [selectedRole, setSelectedRole] = useState<Role | null>(null);
  const [jobDescription, setJobDescription] = useState("");
  const [jobTargetDigest, setJobTargetDigest] = useState("");
  const [withoutResume, setWithoutResume] = useState(false);
  const [mode, setMode] = useState<InterviewMode>("adaptive_role");
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProject, setSelectedProject] = useState<Project | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [live, setLive] = useState<LiveSession | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [progress, setProgress] = useState<Progress[]>([]);
  const [consent, setConsent] = useState<Consent | null>(null);

  const navigationEpoch = useRef(0);
  const activeToken = useRef(token);
  activeToken.current = token;
  const sessionList = useRef(sessions);
  sessionList.current = sessions;
  const [routeRevision, setRouteRevision] = useState(0);
  const [workspaceReady, setWorkspaceReady] = useState(false);
  useEffect(() => { document.title = `${screenTitles[screen]} · InterviewForge`; }, [screen]);
  const [routeLoading, setRouteLoading] = useState(Boolean(initial.id) || initial.screen === "settings");
  const [routeError, setRouteError] = useState("");
  const syncRoute = useCallback(() => {
    navigationEpoch.current += 1;
    const current = route();
    setScreen(current.screen); setRouteRevision((value) => value + 1);
    setSession(null); setLive(null); setReport(null); setProgress([]);
    setBusy(false); setProcessing(""); setNotice(""); setRouteError("");
    setRouteLoading(Boolean(current.id) || current.screen === "progress" || current.screen === "settings");
  }, []);

  function routeGuard() {
    const epoch = navigationEpoch.current, path = location.pathname, requestToken = token;
    return () => navigationEpoch.current === epoch && location.pathname === path && activeToken.current === requestToken;
  }

  function navigatePath(path: string) { history.pushState({}, "", path); syncRoute(); }

  function navigate(next: Screen, id?: string) {
    const path = next === "dashboard" ? "/" : next === "role" ? "/assessments/new" : next === "settings" ? "/settings/privacy" : next === "report" ? `/sessions/${id}/report` : next === "live" ? `/sessions/${id}` : `/${next}`;
    history.pushState({}, "", path); syncRoute();
  }

  const loadWorkspace = useCallback(async (activeToken = token) => {
    const [me, roleData, resumeData, sessionData, consentData] = await Promise.all([
      api.me(activeToken), api.roles(activeToken), api.resumes(activeToken), api.sessions(activeToken), api.consent(activeToken),
    ]);
    const selectedResumeKey = `interviewforge:selected-resume:${me.email}`;
    const savedResumeId = localStorage.getItem(selectedResumeKey);
    const activeResume = resumeData.find((item) => item.id === savedResumeId) ?? resumeData[0] ?? null;
    const projectData = activeResume?.is_confirmed ? await api.projects(activeToken, activeResume.id) : [];
    if (localStorage.getItem("interviewforge_token") !== activeToken) return;
    if (savedResumeId && activeResume?.id !== savedResumeId) setNotice("The previously selected resume is no longer available. Showing your latest resume.");
    if (activeResume) localStorage.setItem(selectedResumeKey, activeResume.id);
    if (sessionStorage.getItem("interviewforge:voice-owner") !== me.id) clearVoiceDrafts();
    sessionStorage.setItem("interviewforge:voice-owner", me.id);
    setUserId(me.id); setEmail(me.email); setRoles(roleData); setResumes(resumeData); setResume(activeResume); setSessions(sessionData); setConsent(consentData);
    setProjects(projectData); setWorkspaceReady(true);
  }, [token]);

  useEffect(() => {
    setWorkspaceReady(false);
    setSessions([]); setResumes([]); setResume(null); setProjects([]); setConsent(null);
    if (!token) return;
    loadWorkspace().catch((error: Error) => {
      if (localStorage.getItem("interviewforge_token") === token) {
        setNotice(error.message); setRouteLoading(false);
        if (route().id || route().screen === "settings") setRouteError(error.message);
      }
    });
    const unauthorized = () => { localStorage.removeItem("interviewforge_token"); clearVoiceDrafts(); activeToken.current = ""; setToken(""); syncRoute(); setScreen("auth"); setAuthMode("login"); setNotice("Your session expired. Please sign in again."); };
    const pop = () => syncRoute();
    window.addEventListener("interviewforge:unauthorized", unauthorized); window.addEventListener("popstate", pop);
    return () => { window.removeEventListener("interviewforge:unauthorized", unauthorized); window.removeEventListener("popstate", pop); };
  }, [token, loadWorkspace, syncRoute]);

  useEffect(() => {
    if (!token || !workspaceReady) return;
    const current = route(), path = location.pathname, epoch = navigationEpoch.current;
    let active = true;
    const valid = () => active && navigationEpoch.current === epoch && location.pathname === path && activeToken.current === token;
    const status = (value: string) => { if (valid()) setProcessing(value); };
    async function loadRoute() {
      if (current.id) {
        const id = current.id;
        setRouteLoading(true);
        const found = sessionList.current.find((item) => item.id === id) ?? await api.session(token, id);
        if (!valid()) return;
        if (current.screen === "report") {
          const loaded = await api.report(token, id);
          if (!valid()) return;
          if (loaded.session_id !== id) throw new Error("The report did not match this session. Retry loading.");
          setSession(found); setReport(loaded);
        } else {
          const operation = await api.currentOperation(token, id);
          if (!valid()) return;
          if (found.status === "ready" && !operation) { setSession(found); setScreen("ready"); }
          else {
            const restored = await recoverOperation(token, id, status);
            if (!valid()) return;
            if (restored.session_id !== id) throw new Error("The interview did not match this session. Retry loading.");
            if (restored.status === "completed") { history.replaceState({}, "", `/sessions/${id}/report`); syncRoute(); return; }
            setSession(found); setLive(restored); setScreen("live");
          }
        }
      } else if (current.screen === "settings") {
        const loaded = await api.consent(token);
        if (valid()) setConsent(loaded);
      } else if (current.screen === "progress") {
        const loaded = await api.progress(token);
        if (valid()) setProgress(loaded);
      }
    }
    loadRoute().catch((error: Error) => { if (valid()) setRouteError(error.message); }).finally(() => {
      if (valid()) { setRouteLoading(false); setProcessing(""); }
    });
    return () => { active = false; };
  }, [token, workspaceReady, routeRevision, syncRoute]);

  async function retryRoute() {
    syncRoute();
    if (workspaceReady) return;
    const valid = routeGuard();
    try { await loadWorkspace(); }
    catch (error) { if (valid()) { setRouteLoading(false); setRouteError(error instanceof Error ? error.message : "Unable to load workspace"); } }
  }

  const setupProgress = useMemo(() => resume?.is_confirmed ? 2 : resume ? 1 : 0, [resume]);
  function openAssessment() { navigate("role"); }

  async function authenticate(event: FormEvent) { event.preventDefault(); setBusy(true); setNotice(""); try { const result = await api.login(email, password, authMode === "register"); localStorage.setItem("interviewforge_token", result.access_token); setToken(result.access_token); history.replaceState({}, "", "/"); setScreen("dashboard"); } catch (error) { setNotice(error instanceof Error ? error.message : "Unable to sign in"); } finally { setBusy(false); } }
  async function upload(file?: File) {
    if (!file) return;
    // A completed request must not publish the previous account's data after sign-out.
    const valid = routeGuard(); setBusy(true);
    try {
      const created = await api.uploadResume(token, file);
      if (!valid()) return;
      localStorage.setItem(`interviewforge:selected-resume:${email}`, created.id);
      setResume(created); setResumes((items) => [created, ...items]); setProjects([]); setSelectedProject(null);
      setNotice("New resume uploaded. Review and confirm it before starting an interview.");
    } catch (error) { if (valid()) setNotice(error instanceof Error ? error.message : "Upload failed"); }
    finally { if (valid()) setBusy(false); }
  }
  async function chooseResume(item: Resume) {
    const valid = routeGuard();
    localStorage.setItem(`interviewforge:selected-resume:${email}`, item.id); setResume(item); setSelectedProject(null);
    try {
      const projectData = item.is_confirmed ? await api.projects(token, item.id) : [];
      if (valid()) setProjects(projectData);
    } catch (error) { if (valid()) setNotice(error instanceof Error ? error.message : "Unable to load projects"); }
  }
  async function confirm() {
    if (!resume) return;
    const valid = routeGuard(); setBusy(true);
    try {
      await api.confirmResume(token, resume.id, resume.redacted_text);
      if (!valid()) return;
      const projectData = await api.projects(token, resume.id);
      if (!valid()) return;
      const confirmed = { ...resume, is_confirmed: true };
      setResume(confirmed); setResumes((items) => items.map((item) => item.id === confirmed.id ? confirmed : item));
      setProjects(projectData); setNotice("Resume confirmed. Review a project if you want a project deep dive.");
    } catch (error) { if (valid()) setNotice(error instanceof Error ? error.message : "Confirmation failed"); }
    finally { if (valid()) setBusy(false); }
  }
  async function saveProject(project: Project) {
    if (!resume) return false;
    const valid = routeGuard(); setBusy(true);
    try {
      const updated = await api.updateProject(token, resume.id, project);
      if (!valid()) return false;
      const confirmed = await api.confirmProject(token, resume.id, updated.id);
      if (!valid()) return false;
      setProjects((items) => items.map((item) => item.id === confirmed.id ? confirmed : item));
      setSelectedProject(confirmed); setNotice("Project facts confirmed for interview grounding."); return true;
    } catch (error) { if (valid()) setNotice(error instanceof Error ? error.message : "Unable to confirm project"); return false; }
    finally { if (valid()) setBusy(false); }
  }
  async function extractProjects() {
    if (!resume?.is_confirmed) return;
    const valid = routeGuard(); setBusy(true);
    try {
      const extracted = await api.extractProjects(token, resume.id);
      if (!valid()) return;
      setProjects(extracted); setSelectedProject((current) => extracted.find((item) => item.id === current?.id) ?? null);
      setNotice(extracted.length ? "Project candidates refreshed. Review and confirm the one you want to discuss." : "No grounded projects were found. Check that your resume has a clear Projects section.");
    } catch (error) { if (valid()) setNotice(error instanceof Error ? error.message : "Project extraction failed"); }
    finally { if (valid()) setBusy(false); }
  }
  async function createSession() {
    const roleId = mode !== "project_deep_dive" ? selectedRole?.id : undefined;
    if ((!withoutResume && !resume?.is_confirmed) || (withoutResume && mode !== "adaptive_role") || (mode !== "project_deep_dive" && !roleId) || (mode !== "adaptive_role" && !selectedProject?.is_confirmed)) return;
    const valid = routeGuard(); setBusy(true);
    try {
      const created = await api.createSession(token, roleId, withoutResume ? undefined : resume?.id, mode, mode !== "adaptive_role" ? selectedProject?.id : undefined, mode !== "project_deep_dive" ? jobDescription : undefined, mode !== "project_deep_dive" ? jobTargetDigest || undefined : undefined);
      if (!valid()) return;
      setSessions((items) => [created, ...items]); navigate("live", created.id);
    } catch (error) { if (valid()) setNotice(error instanceof Error ? error.message : "Session creation failed"); }
    finally { if (valid()) setBusy(false); }
  }
  async function begin() { await liveAction("resume"); }
  async function deleteSessions(ids: string[]) {
    const valid = routeGuard(); let removed = 0; let failure = "";
    for (const id of ids) {
      try { await api.deleteSession(token, id); removed += 1; if (valid()) setSessions((items) => items.filter((item) => item.id !== id)); }
      catch (error) { failure = error instanceof Error ? error.message : "Could not delete an interview."; }
    }
    if (valid()) setNotice(failure ? `${removed} deleted. ${failure}` : `${removed} interview${removed === 1 ? "" : "s"} deleted.`);
  }
  async function openSession(item: Session) { navigate(item.status === "completed" ? "report" : "live", item.id); }
  async function liveAction(action: "answer" | "pause" | "resume" | "finish", answer = "", key: string = crypto.randomUUID()) {
    const id = route().id;
    if (!id || session?.id !== id) return false;
    const valid = routeGuard(); setBusy(true); setNotice("");
    const status = (value: string) => { if (valid()) setProcessing(value); };
    try {
      const next = action === "pause" ? await api.pauseInterview(token, id) : await executeOperation(token, id, action === "resume" ? "start" : action, action === "answer" ? answer : undefined, key, status);
      if (!valid()) return false;
      if (next.session_id !== id) throw new Error("The interview did not match this session. Reconnect to retry.");
      if (next.status === "completed") navigate("report", id);
      else { setLive(next); setScreen("live"); }
      return true;
    } catch (error) {
      if (valid()) { const reason = describeFailure(error, "Unable to update interview"); setNotice(action === "answer" ? `${reason}. Your answer is still here.` : `${reason}.`); }
      return false;
    } finally { if (valid()) { setBusy(false); setProcessing(""); } }
  }

  async function reconnect() {
    const id = route().id;
    if (!id || session?.id !== id) return;
    const valid = routeGuard();
    setBusy(true); setNotice("");
    try {
      const restored = await recoverOperation(token, id, (value) => { if (valid()) setProcessing(value); }, true);
      if (!valid()) return;
      if (restored.session_id !== id) throw new Error("The interview did not match this session. Retry loading.");
      setLive(restored);
      if (restored.status === "completed") navigate("report", id);
      else setScreen("live");
    } catch (error) { if (valid()) setNotice(`${describeFailure(error, "Unable to reconnect")}.`); }
    finally { if (valid()) { setBusy(false); setProcessing(""); } }
  }

  async function practiceGap(competencyId: string) {
    const id = route().id;
    if (!id || report?.session_id !== id) return;
    const valid = routeGuard(); setBusy(true);
    try {
      const created = await api.practiceGap(token, id, competencyId);
      if (valid()) { setSessions((items) => [created, ...items]); navigate("live", created.id); }
    } catch (error) { if (valid()) setNotice(error instanceof Error ? error.message : "Unable to start practice"); }
    finally { if (valid()) setBusy(false); }
  }

  async function clarifyQuestion(text: string) {
    const id = route().id;
    if (!id || session?.id !== id) return { clarification: "" };
    const valid = routeGuard();
    const result = await api.clarify(token, id, text);
    return valid() ? result : { clarification: "" };
  }

  if (!token) return <AuthView {...{ email, setEmail, password, setPassword, authMode, setAuthMode: (value) => { setAuthMode(value); setNotice(""); }, authenticate, busy, notice }} />;
  const enableHosted = async () => { if (!consent) return; setBusy(true); try { setConsent(await api.updateConsent(token, true, consent.long_term_memory, consent.revision)); setNotice("AI question generation and evidence evaluation are enabled."); } catch (error) { setNotice(error instanceof Error ? error.message : "Unable to enable AI evaluation"); } finally { setBusy(false); } };
  const operationStatus = <div className="operation-status">{processing && <p role="status">{processing} Your place is saved.</p>}{session && (screen === "ready" || screen === "live") && <button className="text-button" disabled={busy} onClick={reconnect}>Reconnect / retry processing</button>}</div>;
  return <ProductShell screen={screen} title={screenTitles[screen]} email={email} onPath={navigatePath} onSignOut={() => { localStorage.removeItem("interviewforge_token"); clearVoiceDrafts(); activeToken.current = ""; setToken(""); navigate("auth"); }} commands={[{ label: "Home", action: () => navigate("dashboard") }, { label: "Profile", action: () => navigatePath("/profile/resume") }, { label: "Resume", action: () => navigatePath("/profile/resume") }, { label: "Skills", action: () => navigatePath("/profile/skills") }, { label: "Projects", action: () => navigatePath("/profile/projects") }, { label: "New interview", action: openAssessment }, { label: "Assessments", action: () => navigate("assessments") }, { label: "Coach", action: () => navigate("progress") }, { label: "Practice", action: () => navigate("revision") }, { label: "Privacy", action: () => navigate("settings") }]} >{notice && <div className="notice" role="status">{notice}</div>}{routeLoading ? <p role="status">{screen === "settings" ? "Loading privacy preferences…" : "Loading session…"}</p> : routeError ? <section role="alert"><p>{routeError}</p><button className="secondary" onClick={retryRoute}>Retry loading</button></section> : <>{operationStatus}{(screen === "dashboard" || screen === "assessments") && <Dashboard key={routeRevision} view={screen === "dashboard" ? "home" : "history"} projects={projects} hosted={Boolean(consent?.hosted_processing)} onHistory={() => navigate("assessments")} setupProgress={setupProgress} resume={resume} sessions={sessions} onResume={() => navigate("resume")} onRole={openAssessment} onSession={openSession} onDelete={deleteSessions} />}{screen === "resume" && <ResumeView section={location.pathname.split("/")[2]} onProjects={setProjects} resume={resume} resumes={resumes} busy={busy} onSelect={chooseResume} onUpload={upload} onConfirm={confirm} onText={(text) => resume && setResume({ ...resume, redacted_text: text })} onContinue={openAssessment} />}{screen === "role" && <RoleView resumes={resumes} resume={resume} onResume={chooseResume} roles={roles} jobDescription={jobDescription} onJobDescription={(text) => { setJobDescription(text); setJobTargetDigest(""); }} jobTargetDigest={jobTargetDigest} onJobConfirm={setJobTargetDigest} withoutResume={withoutResume} onWithoutResume={setWithoutResume} selected={selectedRole} mode={mode} projects={projects} selectedProject={selectedProject} busy={busy} hostedEnabled={Boolean(consent?.hosted_processing)} onEnableHosted={enableHosted} onSelect={(role) => { setSelectedRole(role); setJobTargetDigest(""); }} onMode={(next) => { setMode(next); if (next !== "adaptive_role") setWithoutResume(false); if (next === "project_deep_dive") setSelectedRole(null); }} onProject={setSelectedProject} onSaveProject={saveProject} onExtract={extractProjects} onCreate={createSession} />}{screen === "ready" && session && <ReadyView token={token} session={session} busy={busy} hostedEnabled={Boolean(consent?.hosted_processing)} onEnableHosted={enableHosted} onBegin={begin} />}{screen === "live" && live && session && <LiveInterview userId={userId} hostedEnabled={Boolean(consent?.hosted_processing)} onEnableHosted={enableHosted} key={`${live.session_id}:${live.turn?.id ?? "pending"}`} live={live} busy={busy} onAction={liveAction} onClarify={clarifyQuestion} />}{screen === "report" && report && <LearningReturnLink token={token} sessionId={report.session_id} />}{screen === "report" && report && <ReportView report={report} onPractice={practiceGap} />}{screen === "progress" && <LearningWorkspace token={token} roles={roles} sessions={sessions} onNavigate={navigatePath} onStartInterview={openAssessment} />}{screen === "progress" && <ProgressView roles={roles} items={progress} memoryEnabled={Boolean(consent?.long_term_memory)} onPrivacy={() => navigate("settings")} onPractice={openAssessment} />}{screen === "revision" && /[?&](plan|journey)=/.test(location.search) && <LearningWorkspace token={token} roles={roles} sessions={sessions} onNavigate={navigatePath} onStartInterview={openAssessment} />}{screen === "revision" && <RevisionView key={routeRevision} token={token} sessions={sessions} roles={roles} projects={projects} />}{screen === "settings" && consent && <SettingsWorkspace email={email} appearance={appearance} onAppearance={setAppearance} onPath={navigatePath}><PrivacySettings consent={consent} busy={busy} onSave={async (hosted, memory, revision) => { const valid = routeGuard(); const saved = await api.updateConsent(token, hosted, memory, revision); if (valid()) setConsent(saved); return saved; }} onReload={async () => { const valid = routeGuard(); const saved = await api.consent(token); if (valid()) setConsent(saved); return saved; }} onExport={async () => downloadExport(await api.exportData(token))} onDelete={async (value) => { await api.deleteAccount(token, value); localStorage.removeItem("interviewforge_token"); clearVoiceDrafts(); setToken(""); }} /><LocalVoiceConsent /></SettingsWorkspace>}</>}</ProductShell>;
}

function ResumeView(props: Parameters<typeof ResumeUploadView>[0]) {
  const { resume, resumes, busy, onSelect, onUpload } = props;
  if (!resume?.is_confirmed) return <ResumeUploadView {...props} />;
  return <section>
    <div className="resume-toolbar">
      <div className="resume-title"><Icon name="resume" /><div><h2>{resume.original_filename}</h2><span className="resume-confirmed"><Icon name="check" />Resume text confirmed</span></div></div>
      {resumes.length > 1 && <label>Choose resume<select value={resume.id} onChange={(event) => { const selected = resumes.find((item) => item.id === event.target.value); if (selected) onSelect(selected); }}>{resumes.map((item) => <option value={item.id} key={item.id}>{item.original_filename}{item.is_confirmed ? "" : " · needs review"}</option>)}</select></label>}
      <label className="secondary resume-upload-button">Upload a newer resume<input aria-label="Upload resume" type="file" accept=".pdf,.docx" disabled={busy} onChange={(event) => { onUpload(event.target.files?.[0]); event.currentTarget.value = ""; }} /></label>
      <button className="secondary" aria-label="Continue to interview setup" disabled={props.busy} onClick={props.onContinue}>Interview setup<Icon name="arrow" /></button>
    </div>
    <ResumeWorkspace section={props.section} onProjectsChange={props.onProjects} key={resume.id} token={localStorage.getItem("interviewforge_token") ?? ""} resumeId={resume.id} />
  </section>;
}
function ReadyView({ token, session, busy, hostedEnabled, onEnableHosted, onBegin }: { token: string; session: Session; busy: boolean; hostedEnabled: boolean; onEnableHosted: () => Promise<void>; onBegin: () => Promise<void> }) { const [learningPurpose, setLearningPurpose] = useState(""); useEffect(() => { let valid = true; api.learningOrigin(token, session.id).then((origin) => { if (valid) setLearningPurpose(origin?.purpose ?? ""); }).catch(() => {}); return () => { valid = false; }; }, [token, session.id]); const project = session.mode === "project_deep_dive"; const focused = session.mode === "skill_gap_focus"; const combined = session.mode === "combined_adaptive"; return <section className="ready-card"><div className="ready-icon">✓</div><p className="context-label">{learningPurpose ? learningPurpose.replaceAll("_", " ").toUpperCase() : focused ? "FOCUSED SKILL PRACTICE" : project ? "PROJECT DEEP DIVE" : combined ? "COMBINED ADAPTIVE INTERVIEW" : "ADAPTIVE ROLE INTERVIEW"}</p><h2>{session.display_title}</h2><p>{learningPurpose ? "Up to 4" : project ? "4–7" : `Up to ${focused ? 5 : 12}`} questions · {learningPurpose ? 12 : focused ? 20 : project ? 25 : 45} active minutes · each follow-up responds to validated evidence</p>{!hostedEnabled && <div className="notice" role="alert"><strong>AI evaluation is off.</strong> Without it, answers cannot produce evidence or skill-gap results.<button className="secondary" disabled={busy} onClick={onEnableHosted}>Enable AI evaluation</button></div>}<button className="primary begin-button" disabled={busy || !hostedEnabled} onClick={onBegin}>Begin interview</button></section>; }
function downloadExport(data: Record<string, unknown>) { const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" })); const anchor = document.createElement("a"); anchor.href = url; anchor.download = "interviewforge-export.json"; anchor.click(); URL.revokeObjectURL(url); }

export default App;

