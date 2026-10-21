import type { ReactNode } from "react";

/** Small presentational helpers shared by the polished pages. No behaviour lives here. */

export function BookmarkMark({ filled }: { filled: boolean }) {
  return <svg className="pl-bookmark" width="14" height="14" viewBox="0 0 24 24" fill={filled ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4V3Z" /></svg>;
}

export function Chip({ tone = "neutral", children }: { tone?: "neutral" | "accent" | "success" | "warning"; children: ReactNode }) {
  return <span className={`pl-chip pl-chip-${tone}`}>{children}</span>;
}
