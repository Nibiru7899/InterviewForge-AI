import { useEffect, useRef, useState } from "react";
import { Icon } from "./Icon";

export type PageCommand = { label: string; action: () => void };

export default function CommandMenu({ commands }: { commands: PageCommand[] }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(0);
  const matches = commands.filter((command) => command.label.toLowerCase().includes(query.toLowerCase()));
  function open() { setQuery(""); setSelected(0); dialog.current?.showModal(); input.current?.focus(); }
  function run(command: PageCommand) { dialog.current?.close(); command.action(); }
  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (dialog.current?.open) dialog.current.close(); else open();
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  return <><button className="command-trigger" onClick={open}><Icon name="expand" /><span>Commands</span><kbd>Ctrl K</kbd></button>
    <dialog className="command-menu" aria-label="Navigate workspace" ref={dialog} onClick={(event) => { if (event.target === dialog.current) dialog.current?.close(); }}>
      <div className="command-input"><input ref={input} role="combobox" aria-label="Find a page" aria-expanded="true" aria-controls="page-commands" aria-autocomplete="list" aria-activedescendant={matches[selected] ? `page-command-${selected}` : undefined} placeholder="Go to a page…" value={query} onChange={(event) => { setQuery(event.target.value); setSelected(0); }} onKeyDown={(event) => {
        if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); setSelected((current) => matches.length ? (current + (event.key === "ArrowDown" ? 1 : -1) + matches.length) % matches.length : 0); }
        if (event.key === "Enter" && matches[selected]) { event.preventDefault(); run(matches[selected]); }
      }} /><button className="text-button" aria-label="Close commands" onClick={() => dialog.current?.close()}>Esc</button></div>
      <div id="page-commands" role="listbox" aria-label="Pages">{matches.map((command, index) => <button key={command.label} id={`page-command-${index}`} role="option" aria-selected={selected === index} onClick={() => run(command)}>{command.label}<Icon name="arrow" /></button>)}{!matches.length && <p className="muted">No pages match your search.</p>}</div>
      <footer><span>↑ ↓ to navigate</span><span>Enter to open · Esc to close</span></footer>
    </dialog></>;
}
