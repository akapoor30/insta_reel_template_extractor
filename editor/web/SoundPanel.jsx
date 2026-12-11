import { useRef, useState } from "react";
import { KIND_LABEL, newMusic, newVoice, reelSound } from "./sounds.js";

/** Add and mix music, a voice-over and the original reel's audio. */
export default function SoundPanel({ tracks, onChange, reelUrl, disabled }) {
  const [recording, setRecording] = useState(false);
  const [problem, setProblem] = useState("");
  const recorder = useRef(null);
  const set = (id, part) => onChange(tracks.map((t) => (t.id === id ? { ...t, ...part } : t)));
  const hasReel = tracks.some((t) => t.kind === "reel");

  async function record() {
    setProblem("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const media = new MediaRecorder(stream);
      const chunks = [];
      media.ondataavailable = (e) => chunks.push(e.data);
      media.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const type = media.mimeType || "audio/webm";
        const ext = type.includes("mp4") ? "m4a" : type.includes("ogg") ? "ogg" : "webm";
        onChange((now) => [...now, newVoice(new File(chunks, `voice-over.${ext}`, { type }))]);
        setRecording(false);
      };
      media.start();
      recorder.current = media;
      setRecording(true);
    } catch {
      setProblem("The microphone is not available. Allow it in the browser, or add a recording as a file.");
    }
  }

  return (
    <fieldset className="sounds" disabled={disabled}>
      <legend>Sound</legend>
      <div className="row">
        <label className="button secondary">
          + Music
          <input type="file" accept="audio/*,.mp3,.m4a,.wav,.aac,.ogg,.flac" onChange={(e) => {
            if (e.target.files[0]) onChange([...tracks, newMusic(e.target.files[0])]);
            e.target.value = "";
          }} />
        </label>
        {recording ? (
          <button type="button" onClick={() => recorder.current?.stop()}>■ Stop</button>
        ) : (
          <button type="button" className="secondary" onClick={record}>● Voice-over</button>
        )}
        {reelUrl && !hasReel && (
          <button type="button" className="secondary" onClick={() => onChange([reelSound(reelUrl), ...tracks])}>
            + Reel audio
          </button>
        )}
      </div>
      {recording && <p className="hint recording">Recording… press Stop when you are done.</p>}
      {problem && <p className="hint" role="alert">{problem}</p>}
      {tracks.length === 0 && !recording && (
        <p className="hint">No sound yet, so the video is silent. Add music here or when you post.</p>
      )}
      {tracks.map((t) => (
        <div className="track" key={t.id}>
          <div className="track-head">
            <b>{KIND_LABEL[t.kind]}</b>
            <span title={t.name}>{t.name}</span>
            <button type="button" className="link" onClick={() => onChange(tracks.filter((x) => x.id !== t.id))}>Remove</button>
          </div>
          <audio src={t.url} controls preload="metadata" />
          <Slider label="Volume" max={2} step={0.05} value={t.volume} show={(v) => `${Math.round(v * 100)}%`}
            onChange={(volume) => set(t.id, { volume })} />
          <Slider label="Fade in" max={5} step={0.1} value={t.fadeIn} show={(v) => `${v.toFixed(1)}s`}
            onChange={(fadeIn) => set(t.id, { fadeIn })} />
          <Slider label="Fade out" max={5} step={0.1} value={t.fadeOut} show={(v) => `${v.toFixed(1)}s`}
            onChange={(fadeOut) => set(t.id, { fadeOut })} />
          <div className="row">
            <label className="num">Starts at
              <input type="number" min="0" step="0.1" value={t.start}
                onChange={(e) => set(t.id, { start: Math.max(0, Number(e.target.value) || 0) })} /> s
            </label>
            <label className="num">Skip first
              <input type="number" min="0" step="0.1" value={t.offset}
                onChange={(e) => set(t.id, { offset: Math.max(0, Number(e.target.value) || 0) })} /> s
            </label>
          </div>
          <label className="toggle">
            <input type="checkbox" checked={t.loop} onChange={(e) => set(t.id, { loop: e.target.checked })} />
            <span>Repeat to fill the reel</span>
          </label>
        </div>
      ))}
      {tracks.some((t) => t.volume > 1) && <p className="hint">Above 100% is only heard in the export.</p>}
      {tracks.some((t) => t.kind === "reel") && (
        <p className="hint">The reel's audio belongs to its creator. Instagram may mute it.</p>
      )}
    </fieldset>
  );
}

function Slider({ label, max, step, value, show, onChange }) {
  return (
    <label className="slider wide">
      <span>{label} <b>{show(value)}</b></span>
      <input type="range" min="0" max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
    </label>
  );
}
