import type { CSSProperties, FormEvent } from "react";
import { Icon } from "./Icon";
import { EvidenceDemo, HeroLoop } from "./HeroLoop";

type Props = {
  email: string; setEmail: (value: string) => void;
  password: string; setPassword: (value: string) => void;
  authMode: "login" | "register"; setAuthMode: (value: "login" | "register") => void;
  authenticate: (event: FormEvent) => Promise<void>; busy: boolean; notice: string;
};

export default function AuthView(props: Props) {
  const registering = props.authMode === "register";
  return <main className="auth-layout">
    <div className="auth-bg" aria-hidden="true"><span className="auth-grid" /><span className="auth-glow" /></div>
    <header className="auth-brand brand"><span className="brand-mark">IF</span>InterviewForge<span className="brand-description">Technical interview practice</span></header>
    <div className="auth-entry">
      <section className="auth-copy" aria-labelledby="auth-intro">
        <h1 id="auth-intro">{["Your", "experience."].map((w, i) => <span key={w} className="kinetic" style={{ "--w": i } as CSSProperties}>{w} </span>)}<br />{["A", "better", "conversation."].map((w, i) => <span key={w} className="kinetic" style={{ "--w": i + 2 } as CSSProperties}>{w} </span>)}</h1>
        <p>A focused workspace for the interview—and the work that comes after it.</p>
        <HeroLoop />
        <EvidenceDemo />
        <p className="auth-principle">Your claims set the context.<br /><strong>Your answers supply the evidence.</strong></p>
      </section>
      <section className="auth-card" aria-labelledby="auth-title">
        <h2 id="auth-title">{registering ? "Create your workspace" : "Welcome back"}</h2>
        <p className="muted">{registering ? "A private place to prepare, practice and improve." : "Sign in to pick up where you left off."}</p>
        {props.notice && <div className="notice" role="alert">{props.notice}</div>}
        <form onSubmit={props.authenticate}>
          <label>Email<input type="email" name="email" spellCheck={false} autoComplete="username" placeholder="you@example.com" value={props.email} onChange={(event) => props.setEmail(event.target.value)} required /></label>
          <label>Password<input type="password" name="password" autoComplete={registering ? "new-password" : "current-password"} minLength={12} aria-describedby={registering ? "password-help" : undefined} value={props.password} onChange={(event) => props.setPassword(event.target.value)} required /></label>
          {registering && <small id="password-help" className="password-help">Use at least 12 characters.</small>}
          <button className="primary" disabled={props.busy}>{props.busy ? "Please wait…" : registering ? "Create account" : "Sign in"}<Icon name="arrow" /></button>
        </form>
        <div className="auth-switch"><span>{registering ? "Already have an account?" : "New to InterviewForge?"}</span><button className="text-button" onClick={() => props.setAuthMode(registering ? "login" : "register")}>{registering ? "Sign in" : "Create an account"}</button></div>
        <p className="auth-data-note"><Icon name="shield" />External AI processing is controlled by your consent.</p>
      </section>
    </div>
    <footer className="auth-footer">Built around evidence. Designed for practice.</footer>
  </main>;
}
