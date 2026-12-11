import { Fragment } from "react";
import { frameUrl } from "../api.js";
import { ACCEPT } from "../media.js";
import { Framed, isEdited } from "@editor";

export default function Timeline(props) {
  const { templateId, slots, media, selected, onSelect, onFiles, onSwap, onRemove, onEdit, ratio, layers = {}, fonts = [], transitions = {}, joint, onJoint } = props;

  function drop(event, index) {
    event.preventDefault();
    const from = event.dataTransfer.getData("text/slot");
    if (event.dataTransfer.files.length) onFiles(event.dataTransfer.files, index);
    else if (from !== "") onSwap(Number(from), index);
  }

  return (
    <ol className="timeline">
      {slots.map((slot, index) => {
        const item = media[slot.id];
        const blend = transitions[slot.id]?.type ?? "none";
        return (
          <Fragment key={slot.id}>
            {index > 0 && (
              <li className="joint" draggable={false}>
                <button type="button" title="Transition into this slot" aria-label={`Transition into slot ${slot.id}`}
                  className={`${blend !== "none" ? "on" : ""} ${joint === index ? "open" : ""}`}
                  onClick={() => onJoint(index)}>{blend !== "none" ? "⇄" : "|"}</button>
              </li>
            )}
          <li draggable={!!item}
            className={`${item ? "filled" : ""} ${index === selected ? "selected" : ""}`}
            onClick={() => onSelect(index)}
            onDragStart={(e) => e.dataTransfer.setData("text/slot", index)}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => drop(e, index)}>
            <button className="thumb" aria-label={`Show slot ${slot.id}`} style={{ aspectRatio: ratio }}>
              {item?.url && <Framed item={item} edit={item.edit} ratio={ratio} layers={layers[slot.id]} fonts={fonts} />}
              {isEdited(item?.edit) && <span className="badge">edited</span>}
              {!item?.url && (
                <img className={item ? "" : "reference"} src={frameUrl(templateId, slot.ref ?? slot.id)} alt="" />
              )}
            </button>
            <span>{slot.id} · {(slot.end - slot.start).toFixed(1)}s</span>
            <label className="link">
              {item ? "Replace" : "+ Add"}
              <input type="file" accept={ACCEPT} onChange={(e) => {
                if (e.target.files.length) onFiles(e.target.files, index);
                e.target.value = "";
              }} />
            </label>
            {item?.url && <button className="link" onClick={() => onEdit(index)}>Edit</button>}
            {item && <button className="link" onClick={() => onRemove(slot)}>Remove</button>}
          </li>
          </Fragment>
        );
      })}
    </ol>
  );
}
