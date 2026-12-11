import { useEffect, useState } from "react";
import { Framed, useMixPlayback } from "@editor";
import { frameUrl, titleUrl } from "../api.js";
import Icon from "./Icons.jsx";

/** Phone-shaped preview. Play steps through the slots with the template's timing. */
export default function Preview({ templateId, template, media, layers, fonts, tracks, kept, selected, onSelect }) {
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

  const ratio = template.width / template.height;
  const playing = time !== null;
  useMixPlayback(tracks, time, template.duration);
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
      content = <Framed item={item} edit={item.edit} ratio={ratio} layers={layers[slot.id]} fonts={fonts}
        progress={playing ? (time - slot.start) / (slot.end - slot.start) : 0} />;
    } else if (item?.url) {
      content = <Framed item={item} edit={item.edit} ratio={ratio} alt={item.file.name} layers={layers[slot.id]} fonts={fonts}
        progress={playing ? (time - slot.start) / (slot.end - slot.start) : 0} />;
    } else {
      content = (
        <>
          <img className={item ? "" : "reference"} src={frameUrl(templateId, slot.ref ?? slot.id)} alt="" />
          <span className="tag">{item ? item.file.name : "Original shot"}</span>
        </>
      );
    }
  }

  return (
    <section className="preview">
      <div className="phone" style={{ aspectRatio: ratio }}>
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
      </div>
      <div className="transport">
        <button type="button" onClick={() => setTime(playing ? null : 0)} aria-label={playing ? "Stop" : "Play preview"}
          title={playing ? "Stop" : "Play preview"}>
          <Icon name={playing ? "stop" : "play"} size={16} />
        </button>
        <span className="clock"><b>{(time ?? 0).toFixed(1)}s</b> / {template.duration.toFixed(1)}s</span>
        {slot && <span className="chip">Slot {slot.id}</span>}
      </div>
    </section>
  );
}
