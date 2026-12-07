import { frameUrl } from "../api.js";
import { ACCEPT } from "../media.js";

export default function Timeline(props) {
  const { templateId, slots, media, selected, onSelect, onFiles, onSwap, onRemove } = props;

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
        return (
          <li key={slot.id} draggable={!!item}
            className={`${item ? "filled" : ""} ${index === selected ? "selected" : ""}`}
            onClick={() => onSelect(index)}
            onDragStart={(e) => e.dataTransfer.setData("text/slot", index)}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => drop(e, index)}>
            <button className="thumb" aria-label={`Show slot ${slot.id}`}>
              {item?.url && item.isVideo && <video src={item.url} muted />}
              {item?.url && !item.isVideo && <img src={item.url} alt="" />}
              {!item?.url && (
                <img className={item ? "" : "reference"} src={frameUrl(templateId, slot.id)} alt="" />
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
            {item && <button className="link" onClick={() => onRemove(slot)}>Remove</button>}
          </li>
        );
      })}
    </ol>
  );
}
