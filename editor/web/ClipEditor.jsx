import { useEffect, useRef, useState } from "react";
import { hasLook, layout, LOOK, MOTIONS, NO_EDIT, isEdited, withEdit } from "./edit.js";
import { PRESETS, SLIDERS } from "./looks.js";
import "./editor.css";
import Framed from "./Framed.jsx";
import LayerPanel from "./LayerPanel.jsx";

const clamp = (n, low, high) => Math.min(high, Math.max(low, n));

/** Full-screen editor for one photo or video: frame, rotate, flip, trim and speed. */
export default function ClipEditor({
  item, ratio, edit, layers = [], fonts = [], startTab = "frame", confirm, onSave, onCancel, onApplyAll,
}) {
  const [draft, setDraft] = useState(withEdit(edit));
  const [info, setInfo] = useState(null);
  const [tab, setTab] = useState(startTab);
  const [stack, setStack] = useState(layers);
  const [picked, setPicked] = useState(layers.at(-1)?.id ?? null);
  const moving = useRef(null);
  const [progress, setProgress] = useState(0);
  const [playing, setPlaying] = useState(false);
  const frame = useRef(null);
  const drag = useRef(null);
  const change = (part) => setDraft((now) => ({ ...now, ...part }));
  const room = info && layout(draft, ratio, info);
  const length = info?.duration;

  useEffect(() => {
    const close = (event) => event.key === "Escape" && onCancel();
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onCancel]);

  // Play the motion over two seconds, so you can see where it goes.
  useEffect(() => {
    if (!playing) return;
    const started = performance.now();
    let frame;
    const tick = (now) => {
      const p = (now - started) / 2000;
      if (p >= 1) {
        setProgress(1);
        setPlaying(false);
        return;
      }
      setProgress(p);
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing]);

  function grabLayer(event, layer) {
    event.stopPropagation();
    const box = frame.current.getBoundingClientRect();
    frame.current.setPointerCapture(event.pointerId);
    moving.current = {
      id: layer.id,
      dx: (event.clientX - box.left) / box.width - layer.x,
      dy: (event.clientY - box.top) / box.height - layer.y,
    };
    setPicked(layer.id);
  }

  function grab(event) {
    if (tab !== "frame") return;
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { x: event.clientX, y: event.clientY, panX: draft.panX, panY: draft.panY };
  }

  function move(event) {
    if (moving.current) {
      const box = frame.current.getBoundingClientRect();
      const { id, dx, dy } = moving.current;
      const x = clamp((event.clientX - box.left) / box.width - dx, 0, 1);
      const y = clamp((event.clientY - box.top) / box.height - dy, 0, 1);
      setStack((now) => now.map((layer) => (layer.id === id ? { ...layer, x, y } : layer)));
      return;
    }
    if (!drag.current || !room) return;
    const box = frame.current.getBoundingClientRect();
    const dx = (event.clientX - drag.current.x) / box.width;
    const dy = (event.clientY - drag.current.y) / box.height;
    change({
      panX: room.roomX > 0.001 ? clamp(drag.current.panX - dx / room.roomX, -1, 1) : 0,
      panY: room.roomY > 0.001 ? clamp(drag.current.panY - dy / room.roomY, -1, 1) : 0,
    });
  }

  const start = draft.trimStart;
  const end = draft.trimEnd ?? length ?? 0;

  return (
    <div className="modal" role="dialog" aria-label="Edit clip" onClick={onCancel}>
      <div className="editor" onClick={(e) => e.stopPropagation()}>
        <div className="stage">
          <div ref={frame} className="frame" style={{ aspectRatio: ratio }}
            onPointerDown={grab} onPointerMove={move} onPointerUp={() => { drag.current = null; moving.current = null; }}>
            <Framed item={item} edit={draft} ratio={ratio} onInfo={setInfo} layers={stack} fonts={fonts}
              progress={tab === "motion" ? progress : 0} selectedLayer={tab === "text" ? picked : null} onLayerDown={tab === "text" ? grabLayer : undefined} />
          </div>
          <small>{tab === "text" ? "Drag a layer to place it." : "Drag the picture to move it inside the frame."}</small>
        </div>

        <div className="controls">
          <h2>Edit {item.isVideo ? "video" : "photo"}</h2>
          <p className="hint">{item.file.name}</p>

          <div className="tabs" role="tablist">
            <button type="button" role="tab" aria-selected={tab === "frame"} className={tab === "frame" ? "" : "secondary"}
              onClick={() => setTab("frame")}>Frame</button>
            <button type="button" role="tab" aria-selected={tab === "look"} className={tab === "look" ? "" : "secondary"}
              onClick={() => setTab("look")}>Look{hasLook(draft) ? " •" : ""}</button>
            <button type="button" role="tab" aria-selected={tab === "text"} className={tab === "text" ? "" : "secondary"}
              onClick={() => setTab("text")}>Text{stack.length ? ` (${stack.length})` : ""}</button>
            <button type="button" role="tab" aria-selected={tab === "motion"} className={tab === "motion" ? "" : "secondary"}
              onClick={() => { setTab("motion"); setProgress(0); }}>Motion{draft.motion !== "none" ? " •" : ""}</button>
          </div>
          {tab === "motion" && (
            <>
              <div className="presets">
                {MOTIONS.map((m) => (
                  <button key={m.id} type="button" className={draft.motion === m.id ? "" : "secondary"}
                    onClick={() => { change({ motion: m.id }); setProgress(0); setPlaying(m.id !== "none"); }}>{m.label}</button>
                ))}
              </div>
              {draft.motion !== "none" && (
                <>
                  <label className="slider wide">
                    <span>Strength <b>{Math.round(draft.motionAmount * 100)}</b></span>
                    <input type="range" min="0.05" max="1" step="0.01" value={draft.motionAmount}
                      onChange={(e) => change({ motionAmount: Number(e.target.value) })} />
                  </label>
                  <div className="row">
                    <button type="button" className="secondary"
                      onClick={() => { setProgress(0); setPlaying(true); }}>▶ Play motion</button>
                  </div>
                </>
              )}
              <p className="hint">The movement runs across the whole slot. It works on photos and videos.</p>
            </>
          )}
          {tab === "text" && (
            <LayerPanel layers={stack} selected={picked} onSelect={setPicked} onChange={setStack}
              fonts={fonts} onApplyAll={() => onApplyAll?.(stack)} />
          )}
          {tab === "frame" && (
            <>
          <fieldset>
            <legend>Orientation</legend>
            <div className="row">
              <button type="button" className="secondary" onClick={() => change({ rotate: (draft.rotate + 270) % 360 })}>⟲ Left</button>
              <button type="button" className="secondary" onClick={() => change({ rotate: (draft.rotate + 90) % 360 })}>⟳ Right</button>
              <button type="button" className="secondary" onClick={() => change({ flip: !draft.flip })}>⇋ Flip</button>
            </div>
          </fieldset>

          <fieldset>
            <legend>Zoom · {draft.zoom.toFixed(2)}×</legend>
            <input type="range" min="1" max="5" step="0.05" value={draft.zoom}
              onChange={(e) => {
                const zoom = Number(e.target.value);
                change({ zoom, ...(zoom === 1 ? { panX: 0, panY: 0 } : {}) });
              }} />
            <div className="row">
              <button type="button" className="secondary" onClick={() => change({ panX: 0, panY: 0 })}>Centre</button>
            </div>
          </fieldset>

          {item.isVideo && length && (
            <>
              <fieldset>
                <legend>The video's own sound · {draft.volume === 0 ? "muted" : `${Math.round(draft.volume * 100)}%`}</legend>
                <input type="range" min="0" max="2" step="0.05" value={draft.volume}
                  onChange={(e) => change({ volume: Number(e.target.value) })} />
                <p className="hint">Muted by default. It plays during this slot, on top of any music.</p>
              </fieldset>
              <fieldset>
                <legend>Trim · {start.toFixed(1)}s to {end.toFixed(1)}s of {length.toFixed(1)}s</legend>
                <label className="slider">Start
                  <input type="range" min="0" max={length} step="0.1" value={start}
                    onChange={(e) => change({ trimStart: Math.min(Number(e.target.value), end - 0.2) })} />
                </label>
                <label className="slider">End
                  <input type="range" min="0" max={length} step="0.1" value={end}
                    onChange={(e) => {
                      const value = Math.max(Number(e.target.value), start + 0.2);
                      change({ trimEnd: value >= length - 0.05 ? null : value });
                    }} />
                </label>
              </fieldset>
              <fieldset>
                <legend>Speed · {draft.speed}×</legend>
                <div className="row">
                  {[0.5, 1, 1.5, 2, 3].map((speed) => (
                    <button key={speed} type="button" className={draft.speed === speed ? "" : "secondary"}
                      onClick={() => change({ speed })}>{speed}×</button>
                  ))}
                </div>
              </fieldset>
              <p className="hint">The reel's slot decides how long the clip plays. A shorter clip repeats.</p>
            </>
          )}

            </>
          )}
          {tab === "look" && (
            <>
          <div className="presets">
            {PRESETS.map((preset) => (
              <button key={preset.name} type="button" className="secondary"
                onClick={() => change({ ...LOOK, ...preset.look })}>{preset.name}</button>
            ))}
          </div>
          {SLIDERS.map((slider) => (
            <label className="slider wide" key={slider.key}>
              <span>{slider.label} <b>{slider.show(draft[slider.key])}</b></span>
              <input type="range" min={slider.min} max={slider.max} step={slider.step} value={draft[slider.key]}
                onChange={(e) => change({ [slider.key]: Number(e.target.value) })}
                onDoubleClick={() => change({ [slider.key]: LOOK[slider.key] })} />
            </label>
          ))}
          <div className="row">
            <button type="button" className="secondary" disabled={!hasLook(draft)}
              onClick={() => change({ ...LOOK })}>Reset look</button>
          </div>
          <p className="hint">Double-click a slider to reset it. The preview is close to the export; vignette is approximate.</p>
            </>
          )}

          <div className="row actions">
            <button type="button" className="secondary" disabled={!isEdited(draft)}
              onClick={() => setDraft({ ...NO_EDIT })}>Reset</button>
            <button type="button" className="secondary" onClick={onCancel}>Cancel</button>
            <button type="button" onClick={() => onSave(isEdited(draft) ? draft : null, stack)}>{confirm}</button>
          </div>
        </div>
      </div>
    </div>
  );
}
