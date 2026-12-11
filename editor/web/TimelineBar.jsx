import { useRef, useState } from "react";
import { MIN_LENGTH } from "./plan.js";

/**
 * The whole reel along a time ruler. Blocks are as wide as their slots: drag a block's right edge to
 * change its length, drag a block onto another to reorder, and use the buttons for the selected slot.
 */
export default function TimelineBar({
  slots, media, selectedId, total, changed, disabled,
  onSelect, onResize, onMove, onSplit, onDuplicate, onDelete, onInsert, onReset,
}) {
  const [zoom, setZoom] = useState(40); // pixels per second
  const resizing = useRef(null);
  const selected = slots.find((slot) => slot.id === selectedId);
  const index = slots.findIndex((slot) => slot.id === selectedId);
  const width = (slot) => Math.max(8, slot.length * zoom);
  const step = zoom >= 40 ? 1 : zoom >= 12 ? 5 : 10;
  const ticks = Array.from({ length: Math.floor(total / step) + 1 }, (_, n) => n * step);

  function startResize(event, slot) {
    event.stopPropagation();
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    resizing.current = { id: slot.id, x: event.clientX, length: slot.length };
    onSelect(slot.id);
  }

  function moveResize(event) {
    const r = resizing.current;
    if (!r) return;
    const length = Math.round((r.length + (event.clientX - r.x) / zoom) * 20) / 20;
    onResize(r.id, Math.max(MIN_LENGTH, length));
  }

  return (
    <section className="reel-bar" aria-label="Reel timeline">
      <div className="bar-head">
        <span className="bar-info"><b>{total.toFixed(1)}s</b> · {slots.length} slots</span>
        <label className="zoom">Zoom
          <input type="range" min="4" max="400" step="1" value={zoom} aria-label="Timeline zoom"
            onChange={(e) => setZoom(Number(e.target.value))} />
        </label>
      </div>

      <div className="bar-scroll">
        <div className="ruler" style={{ width: total * zoom }}>
          {ticks.map((t) => <span key={t} style={{ left: t * zoom }}>{t}s</span>)}
        </div>
        <div className="blocks">
          {slots.map((slot, i) => {
            const item = media[slot.id];
            return (
              <div key={slot.id} role="button" tabIndex={0} aria-label={`Slot ${slot.id}, ${slot.length} seconds`}
                className={`block ${slot.type} ${slot.id === selectedId ? "on" : ""} ${item ? "full" : ""}`}
                style={{ width: width(slot), backgroundImage: item?.url && !item.isVideo ? `url(${item.url})` : undefined }}
                onClick={() => onSelect(slot.id)}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onSelect(slot.id)}
                draggable={!disabled}
                onDragStart={(e) => e.dataTransfer.setData("text/plan", String(slot.id))}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  const from = e.dataTransfer.getData("text/plan");
                  if (from !== "") {
                    e.preventDefault();
                    e.stopPropagation();
                    onMove(from, i);
                  }
                }}>
                <span className="tag">{slot.type === "transition" ? "⚡" : slot.id}{width(slot) > 46 ? ` ${slot.length.toFixed(1)}s` : ""}</span>
                <i className="edge" role="separator" aria-label="Drag to change the length"
                  onPointerDown={(e) => startResize(e, slot)} onPointerMove={moveResize}
                  onPointerUp={() => (resizing.current = null)} />
              </div>
            );
          })}
        </div>
      </div>

      <div className="bar-tools">
        {selected ? (
          <>
            <b>Slot {selected.id}</b>
            <label className="num">Length
              <input type="number" min={MIN_LENGTH} max="60" step="0.1" value={selected.length}
                aria-label="Slot length in seconds" disabled={disabled}
                onChange={(e) => onResize(selected.id, Math.max(MIN_LENGTH, Number(e.target.value) || MIN_LENGTH))} /> s
            </label>
            <button type="button" className="secondary" disabled={disabled || selected.length < MIN_LENGTH * 2}
              onClick={() => onSplit(selected.id)}>✂ Split</button>
            <button type="button" className="secondary" disabled={disabled} onClick={() => onDuplicate(selected.id)}>⧉ Duplicate</button>
            <button type="button" className="secondary" disabled={disabled || index === 0}
              onClick={() => onMove(selected.id, index - 1)}>◀ Move</button>
            <button type="button" className="secondary" disabled={disabled || index === slots.length - 1}
              onClick={() => onMove(selected.id, index + 1)}>Move ▶</button>
            <button type="button" className="secondary" disabled={disabled} onClick={() => onDelete(selected.id)}>🗑 Delete</button>
          </>
        ) : (
          <span className="hint">Click a block to select a slot.</span>
        )}
        <span className="spacer" />
        <button type="button" className="secondary" disabled={disabled} onClick={() => onInsert(selectedId, "media")}>+ Slot</button>
        <button type="button" className="secondary" disabled={disabled} onClick={() => onInsert(selectedId, "transition")}>+ Flash</button>
        <button type="button" className="secondary" disabled={disabled || !changed} onClick={onReset}>Reset to template</button>
      </div>
    </section>
  );
}
