/** One layer drawn over a frame. Sizes are in cqw, a percent of the frame's width, as in the export. */
export default function LayerView({ layer, fonts, selected, onDown }) {
  const size = layer.size * 100;
  const wrap = {
    position: "absolute", left: `${layer.x * 100}%`, top: `${layer.y * 100}%`,
    transform: `translate(-50%, -50%) rotate(${layer.rotation}deg)`,
    pointerEvents: onDown ? "auto" : "none", cursor: onDown ? "move" : "default",
    outline: selected ? "2px dashed #e6399b" : "none", outlineOffset: "4px",
  };
  const events = onDown ? { onPointerDown: (event) => onDown(event, layer) } : {};

  if (layer.kind === "image") {
    return (
      <div style={wrap} {...events}>
        <img src={layer.url} alt="" draggable={false} style={{ width: `${size}cqw`, display: "block" }} />
      </div>
    );
  }
  if (layer.kind === "emoji") {
    return (
      <div style={{ ...wrap, fontSize: `${size * 0.85}cqw`, lineHeight: 1 }} {...events}>{layer.text}</div>
    );
  }
  const stroke = layer.outline * layer.size * 0.15 * 100;
  const pad = layer.background ? layer.size * 25 : 0;
  const style = {
    ...wrap,
    width: "max-content", maxWidth: "90cqw", textAlign: "center", whiteSpace: "pre-wrap",
    overflowWrap: "anywhere", lineHeight: 1.2, userSelect: "none",
    fontFamily: fonts.find((font) => font.id === layer.font)?.css, fontSize: `${size}cqw`,
    color: layer.color, fontWeight: 700,
    WebkitTextStroke: stroke ? `${stroke * 2}cqw ${layer.outlineColor}` : undefined,
    paintOrder: "stroke fill",
    textShadow: layer.shadow
      ? `0 ${0.12 * layer.shadow * size}cqw ${0.1 * layer.shadow * size}cqw rgba(0,0,0,.8)` : undefined,
    padding: `${pad}cqw`, borderRadius: `${pad}cqw`,
    background: layer.background ? hexAlpha(layer.background, layer.bgOpacity) : undefined,
  };
  return <div style={style} {...events}>{layer.text}</div>;
}

const hexAlpha = (hex, alpha) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return `rgba(${r},${g},${b},${alpha})`;
};
