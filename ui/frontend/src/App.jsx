import { useEffect, useState } from "react";
import * as api from "./api.js";
import { ACCEPT, byName, isHeic, toItem } from "./media.js";
import Preview from "./components/Preview.jsx";
import TemplatePicker from "./components/TemplatePicker.jsx";
import Timeline from "./components/Timeline.jsx";
import {
  ClipEditor, SoundPanel, TimelineBar, copyLayers, duplicate, insert, isChanged, layoutPlan, moveTo,
  planFromTemplate, remove, resize, split, totalLength,
} from "@editor";

const QUALITIES = [480, 720, 1080, 1440];
const sizeAt = (template, q) => {
  const short = Math.min(template.width, template.height);
  const even = (n) => Math.round((n * q) / short / 2) * 2;
  return `${even(template.width)}×${even(template.height)}`;
};

export default function App() {
  const [saved, setSaved] = useState([]);
  const [template, setTemplate] = useState(null); // as saved: { id, slots, duration }
  const [plan, setPlan] = useState([]); // the reel as arranged: slots in order, with their lengths
  const [barSel, setBarSel] = useState(null); // id of the slot chosen on the timeline bar
  const [media, setMedia] = useState({}); // slot id -> item
  const [selected, setSelected] = useState(0);
  const [layers, setLayers] = useState({}); // slot id -> text, emoji and sticker layers
  const [link, setLink] = useState("");
  const [newName, setNewName] = useState("");
  const [name, setName] = useState(""); // name of the open template
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [video, setVideo] = useState("");
  const [tracks, setTracks] = useState([]); // music, voice-over and the reel's audio
  const [repeat, setRepeat] = useState(false); // reuse media for empty slots
  const [kept, setKept] = useState([]); // ids of original titles to keep
  const [editing, setEditing] = useState(null); // { item, slotIndex | null }: the clip in the editor
  const [fonts, setFonts] = useState([]);
  const [transitions, setTransitions] = useState({}); // slot id -> { type, duration } into that slot
  const [moves, setMoves] = useState([]); // the kinds of transition the server offers
  const [joint, setJoint] = useState(null); // index of the slot whose transition panel is open
  const [quality, setQuality] = useState(1080); // short side of the exported video, in pixels
  const [copies, setCopies] = useState(1); // how many more slots get the chosen photo
  const [gap, setGap] = useState(1); // 1 = next slots, 2 = every other slot, ...

  // The template with the arrangement applied. Everything below reads this, not the saved template.
  const arranged = layoutPlan(plan);
  const view = template && { ...template, slots: arranged, duration: totalLength(plan) };
  const slots = arranged.filter((slot) => slot.type === "media");
  const changed = !!template && isChanged(plan, planFromTemplate(template.slots));
  const filled = slots.filter((slot) => media[slot.id]).length;

  async function run(message, work) {
    setBusy(message);
    setError("");
    try {
      await work();
    } catch (problem) {
      setError(problem.message);
    } finally {
      setBusy("");
    }
  }

  useEffect(() => {
    run("Loading…", async () => setSaved(await api.listTemplates()));
    api.listFonts().then(setFonts).catch(() => {});
    api.listTransitions().then(setMoves).catch(() => {});
  }, []);

  async function open(id) {
    const data = await api.getTemplate(id);
    setTemplate({ ...data, id });
    setPlan(planFromTemplate(data.slots));
    setBarSel(null);
    setName(data.name ?? "");
    setMedia({});
    setLayers({});
    setTransitions({});
    setJoint(null);
    setSelected(0);
    setTracks([]);
    setKept([]);
    setRepeat(false);
    setVideo("");
  }

  function create(event) {
    event.preventDefault();
    run("Reading the reel…", async () => {
      const { id } = await api.createTemplate(link, newName);
      await open(id);
      setSaved(await api.listTemplates());
      setLink("");
      setNewName("");
    });
  }

  function rename(event) {
    event.preventDefault();
    run("Saving name…", async () => {
      const result = await api.renameTemplate(template.id, name);
      setTemplate({ ...template, name: result.name }); // keeps chosen media
      setName(result.name);
      setSaved(await api.listTemplates());
    });
  }

  function destroy(item) {
    const label = item.name || item.id;
    if (!window.confirm(`Delete the template "${label}"? This cannot be undone.`)) return;
    run("Deleting…", async () => {
      await api.deleteTemplate(item.id);
      if (template?.id === item.id) setTemplate(null);
      setSaved(await api.listTemplates());
    });
  }

  function change(next) {
    setMedia(next);
    setVideo(""); // The exported video no longer matches.
  }

  // Ask the server for pictures of HEIC photos, one at a time.
  async function previewHeic(added) {
    for (const { slot, file } of added) {
      try {
        const url = await api.previewImage(file);
        // Skip if this slot was changed while the preview was being made.
        setMedia((now) => (now[slot.id]?.file === file ? { ...now, [slot.id]: { ...now[slot.id], url } } : now));
      } catch {
        // The photo still exports; only its preview is missing.
      }
    }
  }

  // Fill from the chosen slot onwards, one file per slot.
  function addFiles(fileList, from) {
    const added = [];
    const items = {};
    [...fileList].sort(byName).slice(0, slots.length - from).forEach((file, offset) => {
      const slot = slots[from + offset];
      items[slot.id] = toItem(file);
      if (isHeic(file)) added.push({ slot, file });
    });
    setMedia((now) => ({ ...now, ...items })); // always builds on the latest state
    setVideo("");
    setSelected(from);
    previewHeic(added);
  }

  function swap(a, b) {
    const next = { ...media, [slots[a].id]: media[slots[b].id], [slots[b].id]: media[slots[a].id] };
    if (!next[slots[a].id]) delete next[slots[a].id];
    if (!next[slots[b].id]) delete next[slots[b].id];
    change(next);
    setSelected(b);
  }

  // Put the selected slot's photo into the next slots, so it only has to be chosen once.
  function copyForward() {
    const item = media[slots[selected]?.id];
    if (!item) return;
    const next = { ...media };
    for (let n = 1; n <= copies; n++) {
      const slot = slots[selected + n * gap];
      if (slot) next[slot.id] = item;
    }
    change(next);
  }

  // --- The arrangement: lengths, order, split, copy, delete ---
  const rearrange = (next) => {
    setPlan(next);
    setVideo("");
  };

  // Keep the chosen slot chosen after slots move around.
  const reselect = (next, id) => {
    const index = layoutPlan(next).filter((s) => s.type === "media").findIndex((s) => String(s.id) === String(id));
    if (index >= 0) setSelected(index);
  };

  function pickOnBar(id) {
    setBarSel(id);
    const index = slots.findIndex((slot) => String(slot.id) === String(id));
    if (index >= 0) setSelected(index);
  }

  // A new slot starts with the same photo, title layers and look as the one it came from.
  function copyContent(from, to) {
    setMedia((now) => (now[from] ? { ...now, [to]: now[from] } : now));
    setLayers((now) => (now[from]?.length ? { ...now, [to]: copyLayers(now[from]) } : now));
  }

  function cutSlot(id) {
    const { plan: next, newId } = split(plan, id);
    if (!newId) return;
    copyContent(id, newId);
    rearrange(next);
  }

  function copySlot(id) {
    const { plan: next, newId } = duplicate(plan, id);
    if (!newId) return;
    copyContent(id, newId);
    rearrange(next);
    pickOnBar(newId);
  }

  function addSlot(after, type) {
    const { plan: next, newId } = insert(plan, after ?? undefined, type, type === "transition" ? 0.2 : 0.5);
    rearrange(next);
    setBarSel(newId);
    if (type === "media") reselect(next, newId);
  }

  function deleteSlot(id) {
    const next = remove(plan, id);
    if (next === plan) {
      setError("A reel needs at least one photo or video slot.");
      return;
    }
    const drop = (now) => Object.fromEntries(Object.entries(now).filter(([key]) => key !== String(id)));
    setMedia(drop);
    setLayers(drop);
    setTransitions(drop);
    rearrange(next);
    setBarSel(null);
    setSelected((now) => Math.max(0, Math.min(now, layoutPlan(next).filter((s) => s.type === "media").length - 1)));
  }

  function moveSlot(id, to) {
    const next = moveTo(plan, id, to);
    rearrange(next);
    reselect(next, slots[selected]?.id);
  }

  // Open the editor on a clip already in a slot.
  const editSlot = (index, startTab = "frame") => {
    const item = media[slots[index]?.id];
    if (item?.url) setEditing({ item, slotIndex: index, startTab });
  };

  // Edit a file first. It goes into the selected slot if that is empty, else the first empty one.
  async function editFirst(file) {
    const item = toItem(file);
    if (isHeic(file)) {
      try {
        item.url = await api.previewImage(file);
      } catch (problem) {
        setError(problem.message);
        return;
      }
    }
    const empty = slots.findIndex((slot) => !media[slot.id]);
    const target = media[slots[selected]?.id] ? Math.max(empty, selected) : selected;
    setEditing({ item, slotIndex: null, target });
  }

  function saveEdit(edit, stack) {
    const { item, slotIndex, target } = editing;
    const index = slotIndex ?? target;
    const next = { ...item, edit };
    if (!edit) delete next.edit;
    setMedia((now) => ({ ...now, [slots[index].id]: next }));
    setLayers((now) => ({ ...now, [slots[index].id]: stack }));
    setVideo("");
    setSelected(index);
    setEditing(null);
  }

  function removeMedia(slot) {
    const next = { ...media };
    delete next[slot.id];
    change(next);
  }

  // With "repeat" on, empty slots reuse your files in order, round and round.
  function mediaForExport() {
    const used = slots.map((slot) => media[slot.id]).filter(Boolean);
    if (!repeat || !used.length) {
      return Object.fromEntries(slots.filter((slot) => media[slot.id]).map((slot) => [slot.id, media[slot.id]]));
    }
    const all = {};
    slots.forEach((slot, index) => {
      all[slot.id] = media[slot.id] ?? used[index % used.length];
    });
    return all;
  }

  const exportReel = () =>
    run("Building your reel…", async () => {
      const result = await api.renderReel(template.id, mediaForExport(), layers, transitions, tracks, kept, quality, plan);
      setVideo(result.video);
    });

  return (
    <div className="app">
      <header>
        <h1><span>●</span> Reel Studio</h1>
        <form onSubmit={create}>
          <input type="url" required value={link} placeholder="Paste an Instagram reel link"
            onChange={(e) => setLink(e.target.value)} />
          <input type="text" className="name" maxLength={60} value={newName}
            aria-label="Template name" placeholder="Name (optional)"
            onChange={(e) => setNewName(e.target.value)} />
          <button disabled={!!busy}>Make template</button>
        </form>
        <TemplatePicker saved={saved} current={template?.id} disabled={!!busy}
          onPick={(id) => run("Loading…", () => open(id))} onDelete={destroy} />
      </header>

      {error && <p className="notice error" role="alert">{error}</p>}
      {busy && <p className="notice" role="status">{busy}</p>}

      {!template ? (
        <div className="empty">
          <h2>Turn any reel into your template</h2>
          <p>Paste a reel link or choose a saved template to start.</p>
        </div>
      ) : (
        <main>
          <Preview key={template.id} templateId={template.id} template={view}
            media={media} layers={layers} fonts={fonts} tracks={tracks} kept={kept} selected={slots[selected]} onSelect={(id) =>
              setSelected(slots.findIndex((slot) => slot.id === id))} />

          <aside>
            <form className="title-box" onSubmit={rename}>
              <label htmlFor="template-name">Template name</label>
              <input id="template-name" type="text" maxLength={60} value={name}
                placeholder="Birthday reel" onChange={(e) => setName(e.target.value)} />
              <button className="secondary" disabled={!!busy || name === (template.name ?? "")}>
                Save name
              </button>
            </form>
            <h2>{filled} of {slots.length} slots filled</h2>
            <progress max={slots.length || 1} value={filled} />
            {slots[selected] && (
              <div className="title-box">
                <button className="secondary" disabled={!media[slots[selected].id]?.url}
                  onClick={() => editSlot(selected, "text")}>
                  Aa Text &amp; stickers on slot {slots[selected].id}
                  {layers[slots[selected].id]?.length ? ` (${layers[slots[selected].id].length})` : ""}
                </button>
                {!media[slots[selected].id]?.url && <small>Add a photo or video to this slot first.</small>}
              </div>
            )}
            {joint !== null && slots[joint] && (
              <div className="title-box">
                <label htmlFor="blend">Transition into slot {slots[joint].id}</label>
                <select id="blend" value={transitions[slots[joint].id]?.type ?? "none"}
                  onChange={(e) => {
                    setTransitions({ ...transitions, [slots[joint].id]: {
                      duration: 0.4, ...transitions[slots[joint].id], type: e.target.value } });
                    setVideo("");
                  }}>
                  {moves.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
                </select>
                {(transitions[slots[joint].id]?.type ?? "none") !== "none" && (
                  <>
                    <label className="slider wide">
                      <span>Length <b>{(transitions[slots[joint].id]?.duration ?? 0.4).toFixed(1)}s</b></span>
                      <input type="range" min="0.1" max="1.5" step="0.05"
                        value={transitions[slots[joint].id]?.duration ?? 0.4}
                        onChange={(e) => {
                          setTransitions({ ...transitions, [slots[joint].id]: {
                            ...transitions[slots[joint].id], duration: Number(e.target.value) } });
                          setVideo("");
                        }} />
                    </label>
                    <button className="secondary" onClick={() => {
                      const blend = transitions[slots[joint].id];
                      setTransitions(Object.fromEntries(slots.slice(1).map((slot) => [slot.id, blend])));
                      setVideo("");
                    }}>Use for all cuts</button>
                  </>
                )}
                <small>Blends the end of the slot before into this one. Shown in the export, not the preview.
                  Very short slots shorten the blend.</small>
              </div>
            )}
            {media[slots[selected]?.id] && selected < slots.length - 1 && (
              <div className="title-box">
                <label>Use slot {slots[selected].id}&apos;s photo again</label>
                <div className="row">
                  <span>in the next</span>
                  <input type="number" min="1" max={slots.length} value={copies} aria-label="Number of slots"
                    onChange={(e) => setCopies(Math.max(1, Number(e.target.value) || 1))} />
                  <span>slots,</span>
                  <select value={gap} aria-label="Spacing" onChange={(e) => setGap(Number(e.target.value))}>
                    <option value={1}>one after another</option>
                    <option value={2}>every other slot</option>
                    <option value={3}>every third slot</option>
                  </select>
                </div>
                <button className="secondary" disabled={!!busy} onClick={copyForward}>Copy photo</button>
                <small>Replaces what is in those slots. Use &quot;every other&quot; to alternate two photos.</small>
              </div>
            )}
            <div className="row">
              <button className="secondary" disabled={!media[slots[selected]?.id]?.url}
                onClick={() => editSlot(selected)}>✎ Edit slot {slots[selected]?.id}</button>
              <label className="button secondary">
                ✎ Edit a file first
                <input type="file" accept={ACCEPT} onChange={(e) => {
                  if (e.target.files[0]) editFirst(e.target.files[0]);
                  e.target.value = "";
                }} />
              </label>
            </div>
            <label className="button secondary">
              Add photos or videos
              <input type="file" multiple accept={ACCEPT} onChange={(e) => {
                const empty = slots.findIndex((slot) => !media[slot.id]);
                addFiles(e.target.files, Math.max(empty, 0));
                e.target.value = "";
              }} />
            </label>
            {filled > 0 && filled < slots.length && (
              <label className="toggle">
                <input type="checkbox" checked={repeat} disabled={!!busy}
                  onChange={(e) => { setRepeat(e.target.checked); setVideo(""); }} />
                <span>
                  Reuse my photos for the empty slots
                  <small>{slots.length - filled} slots left. Files repeat in order.</small>
                </span>
              </label>
            )}
            {template.titles?.length > 0 ? (
              <fieldset className="originals" disabled={!!busy}>
                <legend>Keep the reel&apos;s titles?</legend>
                {changed && <small>You changed the timeline. These titles keep their original times.</small>}
                <button type="button" className="secondary" onClick={() => {
                  setKept(kept.length === template.titles.length
                    ? [] : template.titles.map((t) => t.id));
                  setVideo("");
                }}>
                  {kept.length === template.titles.length ? "Remove all" : "Keep all"}
                </button>
                {template.titles.map((title) => (
                  <label className="toggle" key={title.id}>
                    <input type="checkbox" checked={kept.includes(title.id)} onChange={(e) => {
                      setKept(e.target.checked
                        ? [...kept, title.id] : kept.filter((id) => id !== title.id));
                      setVideo("");
                    }} />
                    <span>
                      {title.text}
                      <small>{title.start.toFixed(1)}s – {title.end.toFixed(1)}s</small>
                    </span>
                  </label>
                ))}
              </fieldset>
            ) : (
              <p className="hint">
                {template.titles
                  ? "No titles found in this reel."
                  : "To find this reel's titles, make the template again from its link."}
              </p>
            )}
            <SoundPanel tracks={tracks} disabled={!!busy}
              reelUrl={template.audio ? api.audioUrl(template.id) : null}
              onChange={(next) => { setTracks(next); setVideo(""); }} />
            <div className="title-box">
              <label htmlFor="quality">Resolution</label>
              <select id="quality" value={quality} disabled={!!busy}
                onChange={(e) => { setQuality(Number(e.target.value)); setVideo(""); }}>
                {QUALITIES.map((q) => (
                  <option key={q} value={q}>{q}p · {sizeAt(template, q)}</option>
                ))}
              </select>
            </div>
            <button disabled={!!busy || !filled || (filled < slots.length && !repeat)}
              onClick={exportReel}>Export reel</button>
            {video && (
              <div className="result">
                <video src={video} key={video} controls playsInline />
                <a className="button" href={`${video}/download`} download="reel.mp4">Download</a>
                <p className="hint">Saved only when you press Download.</p>
                {!tracks.length && <p className="hint">Silent video. Add music when you post.</p>}
              </div>
            )}
          </aside>

          <TimelineBar slots={arranged} media={media} selectedId={barSel} total={totalLength(plan)}
            changed={changed} disabled={!!busy} onSelect={pickOnBar}
            onResize={(id, length) => rearrange(resize(plan, id, length))} onMove={moveSlot}
            onSplit={cutSlot} onDuplicate={copySlot} onDelete={deleteSlot} onInsert={addSlot}
            onReset={() => { rearrange(planFromTemplate(template.slots)); setBarSel(null); setSelected(0); }} />

          <Timeline templateId={template.id} slots={slots} media={media} selected={selected}
            onSelect={setSelected} onFiles={addFiles} onSwap={swap} onRemove={removeMedia} onEdit={editSlot} layers={layers} fonts={fonts}
            transitions={transitions} joint={joint} onJoint={(i) => setJoint(joint === i ? null : i)}
            ratio={template.width / template.height} />
        </main>
      )}
      {editing && (
        <ClipEditor item={editing.item} edit={editing.item.edit} fonts={fonts} startTab={editing.startTab}
          layers={layers[slots[editing.slotIndex ?? editing.target]?.id] ?? []}
          onApplyAll={(stack) => {
            setLayers(Object.fromEntries(slots.map((slot) => [slot.id, copyLayers(stack)])));
            setVideo("");
          }}
          ratio={template.width / template.height}
          confirm={editing.slotIndex === null ? `Add to slot ${slots[editing.target]?.id}` : "Apply"}
          onSave={saveEdit} onCancel={() => setEditing(null)} />
      )}
    </div>
  );
}
