import { useEffect, useRef, useState } from "react";
import { frameUrl } from "../api.js";

/** Saved-template menu. A native select cannot be styled to match the app. */
export default function TemplatePicker({ saved, current, disabled, onPick, onDelete }) {
  const [open, setOpen] = useState(false);
  const root = useRef(null);
  const active = saved.find((item) => item.id === current);

  useEffect(() => {
    if (!open) return;
    const outside = (e) => !root.current.contains(e.target) && setOpen(false);
    const escape = (e) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      root.current.querySelector("button").focus();
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);

  return (
    <div className="picker" ref={root}>
      <button type="button" className="secondary trigger" aria-expanded={open}
        disabled={disabled} onClick={() => setOpen(!open)}>
        <span>{active ? active.name || active.id : "Saved templates"}</span>
        <span aria-hidden="true">▾</span>
      </button>
      {open && (
        <ul className="menu">
          {!saved.length && <li className="hint">No templates yet</li>}
          {saved.map((item) => (
            <li key={item.id}>
              <button type="button" className="pick" aria-current={item.id === current}
                onClick={() => { setOpen(false); onPick(item.id); }}>
                <img src={frameUrl(item.id, 1)} alt="" />
                <span>{item.name || item.id}</span>
                {item.id === current && <span aria-hidden="true">✓</span>}
              </button>
              <button type="button" className="delete"
                aria-label={`Delete ${item.name || item.id}`} title="Delete"
                onClick={() => { setOpen(false); onDelete(item); }}>
                ✕
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
