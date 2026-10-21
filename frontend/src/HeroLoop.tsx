import type { CSSProperties } from "react";
type Node = { label: string; sub: string; x: number; y: number };
const W = 108;
const H = 48;
const NODES: Node[] = [
  { label: "Profile", sub: "resume facts", x: 70, y: 52 },
  { label: "Planner", sub: "blueprint", x: 280, y: 52 },
  { label: "Interviewer", sub: "one question", x: 490, y: 52 },
  { label: "Evaluator", sub: "scored evidence", x: 490, y: 198 },
  { label: "Report", sub: "findings", x: 280, y: 198 },
  { label: "Learn", sub: "next steps", x: 70, y: 198 },
];
/* Each segment runs from one node edge to the next: start point, travel, and arrowhead. */
const SEGMENTS = [
  { x: 130, y: 52, dx: 90, dy: 0, head: "M214 47l7 5-7 5" },
  { x: 340, y: 52, dx: 90, dy: 0, head: "M424 47l7 5-7 5" },
  { x: 490, y: 82, dx: 0, dy: 86, head: "M485 162l5 7 5-7" },
  { x: 430, y: 198, dx: -90, dy: 0, head: "M336 193l-7 5 7 5" },
  { x: 220, y: 198, dx: -90, dy: 0, head: "M126 193l-7 5 7 5" },
  { x: 70, y: 168, dx: 0, dy: -86, head: "M65 88l5-7 5 7" },
];

export function HeroLoop() {
  return <figure className="hero-loop">
    <svg viewBox="0 0 560 250" role="img" aria-labelledby="loop-title loop-desc">
      <title id="loop-title">The evidence-driven adaptive loop</title>
      <desc id="loop-desc">Six steps repeat: Profile reads your confirmed resume facts, Planner builds an interview blueprint, Interviewer asks one question, Evaluator scores your answer against quoted evidence, Report explains the findings, and Learn plans your next steps before the loop begins again.</desc>
      {SEGMENTS.map((s, i) => <g key={i} className="loop-link">
        <line x1={s.x} y1={s.y} x2={s.x + s.dx} y2={s.y + s.dy} />
        <path d={s.head} />
      </g>)}
      {NODES.map((n, i) => <g key={n.label} className="loop-node" style={{ "--i": i } as CSSProperties}>
        <rect className="loop-box" x={n.x - W / 2} y={n.y - H / 2} width={W} height={H} rx="8" />
        <rect className="loop-lit" x={n.x - W / 2} y={n.y - H / 2} width={W} height={H} rx="8" />
        <text className="loop-name" x={n.x} y={n.y - 3} textAnchor="middle">{n.label}</text>
        <text className="loop-sub" x={n.x} y={n.y + 13} textAnchor="middle">{n.sub}</text>
      </g>)}
      {SEGMENTS.map((s, i) => <g key={i} className="loop-pulse" style={{ "--i": i, "--dx": `${s.dx}px`, "--dy": `${s.dy}px` } as CSSProperties}>
        <circle className="pulse-halo" cx={s.x} cy={s.y} r="8" />
        <circle className="pulse-core" cx={s.x} cy={s.y} r="3.5" />
      </g>)}
      <text className="loop-center" x="280" y="128" textAnchor="middle">EVIDENCE LOOP</text>
    </svg>
    <figcaption>Every question has a purpose. Every score has evidence.</figcaption>
  </figure>;
}

export function EvidenceDemo() {
  return <div className="hero-demo" aria-hidden="true">
    <div className="demo-row demo-q"><span className="demo-tag">Interviewer</span>How did you keep the service reliable under retries?</div>
    <div className="demo-row demo-a"><span className="demo-tag">Evidence</span>“…<span className="demo-quote"><span className="demo-hit" />added a retry budget and p99 dropped</span>…”</div>
    <div className="demo-row demo-m"><span className="demo-tag">Match</span><span className="demo-meter"><span /></span></div>
    <div className="demo-row demo-n"><span className="demo-tag">Next</span>Learn <i>→</i> Practice <i>→</i> Reassess <em>Illustrative example</em></div>
  </div>;
}
