type IconName = "home" | "resume" | "plus" | "progress" | "revision" | "settings" | "collapse" | "expand" | "arrow" | "conversation" | "shield" | "project" | "check";

const paths: Record<IconName, string> = {
  arrow: "M5 12h14m-5-5 5 5-5 5",
  conversation: "M5 4h14v12H9l-4 4V4Zm4 4h6m-6 4h4",
  shield: "M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6l-8-3Zm-4 9 3 3 5-6",
  project: "M3 7h7l2-3h9v16H3V7Zm0 4h18",
  check: "m5 12 4 4L19 6",
  home: "M3 10 12 3l9 7v10H3V10Zm6 10v-7h6v7",
  resume: "M6 3h9l3 3v15H6V3Zm9 0v4h3M9 11h6M9 15h6",
  plus: "M12 5v14M5 12h14",
  progress: "M4 18V6M4 18h16M8 14l4-5 4 3 4-7",
  revision: "M4 10a8 8 0 1 1 1 8M4 4v6h6M12 8v5l3 2",
  settings: "M4 7h16M4 17h16M9 4v6M15 14v6",
  collapse: "M14 6l-6 6 6 6",
  expand: "M9 6l6 6-6 6",
};

export function Icon({ name }: { name: IconName }) {
  return <svg className="nav-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]} /></svg>;
}
