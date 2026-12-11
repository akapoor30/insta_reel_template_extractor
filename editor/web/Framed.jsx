import { useEffect, useId, useRef, useState } from "react";
import { colourMatrix, layout, motionTransform } from "./edit.js";
import LayerView from "./LayerView.jsx";

/** A photo or video drawn the way the export will frame it. Fills its parent. */
export default function Framed({
  item, edit, ratio, alt = "", onInfo, layers = [], fonts = [], selectedLayer, onLayerDown, progress = 0,
}) {
  const [size, setSize] = useState(null);
  const video = useRef(null);
  const filter = useId().replace(/:/g, "");
  const place = size && layout(edit, ratio, size);
  const e = place?.e;

  const media = {
    position: "absolute", left: "50%", top: "50%", objectFit: "fill",
    width: place?.turned ? `${100 / place.aspect}%` : "100%",
    height: place?.turned ? `${100 * place?.aspect}%` : "100%",
    transform: `translate(-50%, -50%) rotate(${e?.rotate ?? 0}deg) scaleX(${e?.flip ? -1 : 1})`,
  };

  useEffect(() => {
    if (video.current) video.current.playbackRate = e?.speed ?? 1;
  }, [e?.speed, size]);

  function loop(event) {
    const video = event.currentTarget;
    const end = e.trimEnd ?? video.duration;
    if (video.currentTime >= end || video.currentTime < e.trimStart - 0.1) video.currentTime = e.trimStart;
  }

  const look = e && {
    curve: e.contrast !== 1 || e.brightness !== 0,
    slope: e.contrast,
    intercept: 0.5 - 0.5 * e.contrast + e.brightness,
    matrix: colourMatrix(e.saturation, e.warmth),
  };
  const m = look?.matrix ?? [];
  const colour = `${m[0]} ${m[1]} ${m[2]} 0 0  ${m[3]} ${m[4]} ${m[5]} 0 0  ${m[6]} ${m[7]} ${m[8]} 0 0  0 0 0 1 0`;
  const a = e?.sharpen ?? 0;
  const css = [
    look && `url(#${filter})`,
    e?.blur ? `blur(${e.blur * 2}cqw)` : null,
  ].filter(Boolean).join(" ");

  return (
    <div className="framed" style={{ position: "absolute", inset: 0, overflow: "hidden", containerType: "inline-size" }}>
      {look && (
        <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
          <filter id={filter} colorInterpolationFilters="sRGB">
            <feComponentTransfer>
              <feFuncR type="linear" slope={look.slope} intercept={look.intercept} />
              <feFuncG type="linear" slope={look.slope} intercept={look.intercept} />
              <feFuncB type="linear" slope={look.slope} intercept={look.intercept} />
            </feComponentTransfer>
            <feColorMatrix type="matrix" values={colour} />
            {a > 0 && (
              <feConvolveMatrix order="3" preserveAlpha="true" divisor="1"
                kernelMatrix={`0 ${-a} 0  ${-a} ${1 + 4 * a} ${-a}  0 ${-a} 0`} />
            )}
          </filter>
        </svg>
      )}
      <div style={{ position: "absolute", inset: 0, filter: css || undefined }}>
       <div style={{ position: "absolute", inset: 0, transformOrigin: "0 0", transform: motionTransform(e, progress) }}>
        <div style={{
          position: "absolute", visibility: place ? "visible" : "hidden",
          left: `${place?.left}%`, top: `${place?.top}%`, width: `${place?.width}%`, height: `${place?.height}%`,
        }}>
          {item.isVideo ? (
            <video ref={video} key={item.url} src={item.url} style={media} muted autoPlay loop playsInline
              onLoadedMetadata={(v) => {
                const info = { width: v.currentTarget.videoWidth, height: v.currentTarget.videoHeight };
                setSize(info);
                onInfo?.({ ...info, duration: v.currentTarget.duration });
              }}
              onTimeUpdate={e ? loop : undefined} />
          ) : (
            <img key={item.url} src={item.url} alt={alt} style={media}
              onLoad={(v) => {
                const info = { width: v.currentTarget.naturalWidth, height: v.currentTarget.naturalHeight };
                setSize(info);
                onInfo?.(info);
              }} />
          )}
        </div>
       </div>
      </div>
      {e?.vignette > 0 && (
        <div style={{
          position: "absolute", inset: 0, pointerEvents: "none",
          background: `radial-gradient(ellipse at center, transparent ${60 - 25 * e.vignette}%, rgba(0,0,0,${0.85 * e.vignette}) 130%)`,
        }} />
      )}
      {layers.map((layer) => (
        <LayerView key={layer.id} layer={layer} fonts={fonts} selected={layer.id === selectedLayer} onDown={onLayerDown} />
      ))}
    </div>
  );
}
