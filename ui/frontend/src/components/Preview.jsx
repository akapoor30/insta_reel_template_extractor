import { useEffect, useRef, useState } from "react";
import { audioUrl, frameUrl, titleUrl } from "../api.js";

/** Phone-shaped preview. Play steps through the slots with the template's timing. */
export default function Preview({ templateId, template, media, titles, useAudio, kept, selected, onSelect }) {
  const [time, setTime] = useState(null); // null when not playing

  useEffect(() => {
    if (time === null) return;
    const started = performance.now() - time * 1000;
    const timer = setInterval(() => {
      const now = (performance.now() - started) / 1000;
      setTime(now >= template.duration ? null : now);
    }, 50);
    return () => clearInterval(timer);
  }, [time === null, template.duration]);

  const playing = time !== null;
  const sound = useRef(null);

  useEffect(() => {
    const audio = sound.current;
    if (!audio || !playing) return;
    audio.currentTime = 0;
    audio.play().catch(() => {}); // The preview still works without sound.
    return () => audio.pause();
  }, [playing, useAudio]);
  const slot = playing
    ? template.slots.find((s) => time >= s.start && time < s.end)
    : selected;
  const item = slot && media[slot.id];

  useEffect(() => {
    if (playing && slot?.type === "media") onSelect(slot.id);
  }, [slot?.id, playing]);

  let content = <div className="flash" />;
  if (slot?.type === "media") {
    if (item?.url && item.isVideo) {
      content = <video key={item.url} src={item.url} muted autoPlay loop playsInline />;
    } else if (item?.url) {
      content = <img src={item.url} alt={item.file.name} />;
    } else {
      content = (
        <>
          <img className={item ? "" : "reference"} src={frameUrl(templateId, slot.id)} alt="" />
          <span className="tag">{item ? item.file.name : "Original shot"}</span>
        </>
      );
    }
  }

  return (
    <section className="preview">
      <div className="phone">
        {content}
        {(template.titles ?? []).filter((title) => {
          // While stopped, show the titles that overlap the selected slot.
          const during = playing
            ? time >= title.start && time < title.end
            : slot && title.start < slot.end - 0.1 && title.end > slot.start + 0.1;
          return during && kept.includes(title.id);
        }).map((title) => (
          <img key={title.id} className="original" src={titleUrl(templateId, title.id)} alt="" />
        ))}
        {slot?.type === "media" && titles[slot.id] && (
          <p className="overlay">{titles[slot.id]}</p>
        )}
      </div>
      {useAudio && <audio ref={sound} src={audioUrl(templateId)} preload="auto" />}
      <button className="secondary" onClick={() => setTime(playing ? null : 0)}>
        {playing ? "■ Stop" : "▶ Play preview"}
      </button>
      <small>{(time ?? 0).toFixed(1)}s / {template.duration.toFixed(1)}s</small>
    </section>
  );
}
