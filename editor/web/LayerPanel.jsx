import { useState } from "react";
import { ANIMATIONS, EMOJIS, labelOf, newEmoji, newSticker, newText } from "./layers.js";

/** The "Text" tab: add, pick and style text, emoji and sticker layers. */
export default function LayerPanel({ layers, selected, onSelect, onChange, fonts, onApplyAll }) {
  const [emojis, setEmojis] = useState(false);
  const layer = layers.find((l) => l.id === selected);
  const set = (part) => onChange(layers.map((l) => (l.id === selected ? { ...l, ...part } : l)));
  const add = (made) => {
    onChange([...layers, made]);
    onSelect(made.id);
  };

  return (
    <>
      <div className="row">
        <button type="button" onClick={() => add(newText())}>+ Text</button>
        <button type="button" className="secondary" onClick={() => setEmojis(!emojis)}>+ Emoji</button>
        <label className="button secondary">
          + Sticker
          <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => {
            if (e.target.files[0]) add(newSticker(e.target.files[0]));
            e.target.value = "";
          }} />
        </label>
      </div>

      {emojis && (
        <div className="emojis">
          {EMOJIS.map((emoji) => (
            <button key={emoji} type="button" className="secondary" aria-label={`Add ${emoji}`}
              onClick={() => { add(newEmoji(emoji)); setEmojis(false); }}>{emoji}</button>
          ))}
        </div>
      )}

      {layers.length === 0 ? (
        <p className="hint">Add text, an emoji or a picture. Drag it on the frame to place it.</p>
      ) : (
        <div className="chips">
          {layers.map((l) => (
            <button key={l.id} type="button" className={l.id === selected ? "" : "secondary"}
              onClick={() => onSelect(l.id)}>{labelOf(l)}</button>
          ))}
        </div>
      )}

      {layer && (
        <fieldset className="layer">
          <legend>{layer.kind === "text" ? "Text" : layer.kind === "emoji" ? "Emoji" : "Sticker"}</legend>
          {layer.kind === "text" && (
            <>
              <textarea rows={2} maxLength={200} value={layer.text} aria-label="Text"
                onChange={(e) => set({ text: e.target.value })} />
              <div className="row">
                <select aria-label="Font" value={layer.font}
                  style={{ fontFamily: fonts.find((f) => f.id === layer.font)?.css }}
                  onChange={(e) => set({ font: e.target.value })}>
                  {fonts.map((f) => <option key={f.id} value={f.id} style={{ fontFamily: f.css }}>{f.label}</option>)}
                </select>
                <input type="color" className="swatch" aria-label="Text colour" value={layer.color}
                  onChange={(e) => set({ color: e.target.value })} />
              </div>
            </>
          )}
          <Slider label="Size" min={0.02} max={layer.kind === "text" ? 0.3 : 1} step={0.005} value={layer.size}
            show={(v) => Math.round(v * 100)} onChange={(size) => set({ size })} />
          <Slider label="Rotate" min={-180} max={180} step={1} value={layer.rotation}
            show={(v) => `${Math.round(v)}°`} onChange={(rotation) => set({ rotation })} />
          {layer.kind === "text" && (
            <>
              <div className="row spread">
                <Slider label="Outline" min={0} max={1} step={0.01} value={layer.outline}
                  show={(v) => Math.round(v * 100)} onChange={(outline) => set({ outline })} />
                <input type="color" className="swatch" aria-label="Outline colour" value={layer.outlineColor}
                  onChange={(e) => set({ outlineColor: e.target.value })} />
              </div>
              <Slider label="Shadow" min={0} max={1} step={0.01} value={layer.shadow}
                show={(v) => Math.round(v * 100)} onChange={(shadow) => set({ shadow })} />
              <div className="row spread">
                <label className="toggle">
                  <input type="checkbox" checked={layer.background !== null}
                    onChange={(e) => set({ background: e.target.checked ? "#000000" : null })} />
                  <span>Background box</span>
                </label>
                {layer.background !== null && (
                  <input type="color" className="swatch" aria-label="Background colour" value={layer.background}
                    onChange={(e) => set({ background: e.target.value })} />
                )}
              </div>
              {layer.background !== null && (
                <Slider label="Box strength" min={0.1} max={1} step={0.01} value={layer.bgOpacity}
                  show={(v) => Math.round(v * 100)} onChange={(bgOpacity) => set({ bgOpacity })} />
              )}
            </>
          )}
          <label className="slider wide">
            <span>Animation <b>(shown in the export)</b></span>
            <select value={layer.animation} onChange={(e) => set({ animation: e.target.value })}>
              {ANIMATIONS.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}
            </select>
          </label>
          <div className="row">
            <button type="button" className="secondary"
              onClick={() => set({ x: 0.5 })}>Centre across</button>
            <button type="button" className="secondary"
              onClick={() => add({ ...layer, id: `${layer.id}c`, x: Math.min(1, layer.x + 0.05), y: Math.min(1, layer.y + 0.05) })}>
              Duplicate
            </button>
            <button type="button" className="secondary" onClick={() => {
              const rest = layers.filter((l) => l.id !== layer.id);
              onChange(rest);
              onSelect(rest.at(-1)?.id ?? null);
            }}>Delete</button>
          </div>
        </fieldset>
      )}

      {layers.length > 0 && (
        <button type="button" className="secondary" onClick={onApplyAll}>Use these on all slots</button>
      )}
    </>
  );
}

function Slider({ label, min, max, step, value, show, onChange }) {
  return (
    <label className="slider wide">
      <span>{label} <b>{show(value)}</b></span>
      <input type="range" min={min} max={max} step={step} value={value}
        onChange={(e) => onChange(Number(e.target.value))} />
    </label>
  );
}
