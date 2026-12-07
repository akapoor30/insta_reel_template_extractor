import { useEffect, useState } from "react";
import * as api from "./api.js";
import { ACCEPT, byName, isHeic, toItem } from "./media.js";
import Preview from "./components/Preview.jsx";
import TemplatePicker from "./components/TemplatePicker.jsx";
import Timeline from "./components/Timeline.jsx";

export default function App() {
  const [saved, setSaved] = useState([]);
  const [template, setTemplate] = useState(null); // { id, slots, duration }
  const [media, setMedia] = useState({}); // slot id -> item
  const [selected, setSelected] = useState(0);
  const [titles, setTitles] = useState({}); // slot id -> text
  const [link, setLink] = useState("");
  const [newName, setNewName] = useState("");
  const [name, setName] = useState(""); // name of the open template
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [video, setVideo] = useState("");
  const [useAudio, setUseAudio] = useState(false);
  const [repeat, setRepeat] = useState(false); // reuse media for empty slots
  const [kept, setKept] = useState([]); // ids of original titles to keep

  const slots = template?.slots.filter((slot) => slot.type === "media") ?? [];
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
  }, []);

  async function open(id) {
    const data = await api.getTemplate(id);
    setTemplate({ ...data, id });
    setName(data.name ?? "");
    setMedia({});
    setTitles({});
    setSelected(0);
    setUseAudio(false);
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

  function retitle(next) {
    setTitles(next);
    setVideo("");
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

  function remove(slot) {
    const next = { ...media };
    delete next[slot.id];
    change(next);
  }

  // With "repeat" on, empty slots reuse your files in order, round and round.
  function mediaForExport() {
    const used = slots.map((slot) => media[slot.id]).filter(Boolean);
    if (!repeat || !used.length) return media;
    const all = {};
    slots.forEach((slot, index) => {
      all[slot.id] = media[slot.id] ?? used[index % used.length];
    });
    return all;
  }

  const exportReel = () =>
    run("Building your reel…", async () => {
      const result = await api.renderReel(template.id, mediaForExport(), titles, useAudio, kept);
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
          <Preview key={template.id} templateId={template.id} template={template}
            media={media} titles={titles} useAudio={useAudio} kept={kept} selected={slots[selected]} onSelect={(id) =>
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
                <label htmlFor="title">Title on slot {slots[selected].id} (optional)</label>
                <input id="title" type="text" maxLength={80} placeholder="Happy Birthday!"
                  disabled={!!busy} value={titles[slots[selected].id] ?? ""}
                  onChange={(e) =>
                    retitle({ ...titles, [slots[selected].id]: e.target.value })} />
                <button className="secondary" disabled={!!busy} onClick={() => {
                  const text = titles[slots[selected].id] ?? "";
                  retitle(Object.fromEntries(slots.map((slot) => [slot.id, text])));
                }}>Use on all slots</button>
              </div>
            )}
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
            {template.audio ? (
              <label className="toggle">
                <input type="checkbox" checked={useAudio} disabled={!!busy}
                  onChange={(e) => { setUseAudio(e.target.checked); setVideo(""); }} />
                <span>
                  Use the reel&apos;s audio
                  <small>It belongs to its creator. Instagram may mute it.</small>
                </span>
              </label>
            ) : (
              <p className="hint">No saved audio. Make the template again from its link.</p>
            )}
            <button disabled={!!busy || !filled || (filled < slots.length && !repeat)}
              onClick={exportReel}>Export reel</button>
            {video && (
              <div className="result">
                <video src={video} key={video} controls playsInline />
                <a className="button" href={`${video}/download`} download="reel.mp4">Download</a>
                <button type="button" className="secondary" disabled={!!busy}
                  onClick={() => run("Opening Finder…", () => api.revealRender(video))}>
                  Show in Finder
                </button>
                <p className="hint">
                  Saved on your Mac in <code>ui/backend/output/</code>. If Download does nothing,
                  use Show in Finder, or open this page in Chrome or Safari.
                </p>
                {!useAudio && <p className="hint">Silent video. Add music when you post.</p>}
              </div>
            )}
          </aside>

          <Timeline templateId={template.id} slots={slots} media={media} selected={selected}
            onSelect={setSelected} onFiles={addFiles} onSwap={swap} onRemove={remove} />
        </main>
      )}
    </div>
  );
}
