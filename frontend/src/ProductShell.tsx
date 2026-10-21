import { useRef, type MouseEvent, type ReactNode } from "react";
import CommandMenu, { type PageCommand } from "./CommandMenu";

const destinations = [["Home", "/"], ["Profile", "/profile/resume"], ["Assessments", "/assessments"], ["Practice", "/practice"], ["Progress", "/progress"]] as const;

export default function ProductShell({ screen, title, email, commands, onPath, onSignOut, children }: {
  screen: string; title: string; email: string; commands: PageCommand[]; onPath: (path: string) => void; onSignOut: () => void; children: ReactNode;
}) {
  const menu = useRef<HTMLDialogElement>(null);
  const focused = screen === "live" || screen === "ready";
  const active = screen === "resume" ? "Profile" : ["role", "report", "assessments"].includes(screen) ? "Assessments" : screen === "revision" ? "Practice" : screen === "progress" ? "Progress" : screen === "settings" ? "Settings" : "Home";
  function follow(event: MouseEvent<HTMLAnchorElement>, path: string) {
    if (event.button || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
    event.preventDefault(); menu.current?.close(); onPath(path);
  }
  const links = destinations.map(([name, path]) => <a key={name} href={path} aria-current={active === name ? "page" : undefined} onClick={(event) => follow(event, path)}>{name}</a>);
  return <div className={focused ? "product-app focus-app" : "product-app"}>
    <a className="skip-link" href="#workspace">Skip to content</a>
    <header className="product-header"><a className="product-brand" href="/" onClick={(event) => follow(event, "/")} aria-label="InterviewForge home"><span className="forge-symbol" aria-hidden="true">IF</span>InterviewForge</a>
      {focused ? <span className="focus-location">Interview workspace</span> : <nav className="product-navigation" aria-label="Main navigation">{links}</nav>}
      <div className="product-tools">{!focused && <CommandMenu commands={commands} />}<a href="/settings/account" className="account-button" aria-label="Account and settings" onClick={(event) => follow(event, "/settings/account")} title={email}>{email.slice(0, 1).toUpperCase() || "A"}</a><button className="secondary mobile-menu-button" onClick={() => menu.current?.showModal()}>Menu</button></div>
    </header>
    <dialog ref={menu} className="mobile-menu" aria-label="Workspace navigation"><div className="panel-heading"><h2>Workspace</h2><button className="text-button" onClick={() => menu.current?.close()}>Close</button></div><nav aria-label="Mobile navigation">{links}<a href="/settings/privacy" onClick={(event) => follow(event, "/settings/privacy")}>Settings and privacy</a></nav><button className="text-button" onClick={onSignOut}>Sign out</button></dialog>
    <div className="workspace-toolbar"><span>{title}</span>{focused ? <a href="/assessments" onClick={(event) => follow(event, "/assessments")}>Back to assessments</a> : <div><span className="workspace-email">{email}</span><a href="/settings/privacy" onClick={(event) => follow(event, "/settings/privacy")}>Privacy</a><button className="text-button" onClick={onSignOut}>Sign out</button></div>}</div>
    <main id="workspace" tabIndex={-1} className={`product-main screen-${screen}`}>{children}</main>
  </div>;
}
