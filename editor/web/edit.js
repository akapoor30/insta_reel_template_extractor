export const NO_EDIT = {
  rotate: 0, flip: false, zoom: 1, panX: 0, panY: 0, trimStart: 0, trimEnd: null, speed: 1,
  brightness: 0, contrast: 1, saturation: 1, warmth: 0, blur: 0, sharpen: 0, vignette: 0,
  motion: "none", motionAmount: 0.2, volume: 0,
};

/** The colour settings. Kept apart so "Reset look" leaves the framing alone. */
export const LOOK = {
  brightness: 0, contrast: 1, saturation: 1, warmth: 0, blur: 0, sharpen: 0, vignette: 0,
};

/** Same mix as the export's colour_matrix, so the preview matches. */
export function colourMatrix(saturation, warmth) {
  const s = saturation;
  const rows = [
    [0.213 + 0.787 * s, 0.715 - 0.715 * s, 0.072 - 0.072 * s],
    [0.213 - 0.213 * s, 0.715 + 0.285 * s, 0.072 - 0.072 * s],
    [0.213 - 0.213 * s, 0.715 - 0.715 * s, 0.072 + 0.928 * s],
  ];
  const scale = [1 + 0.2 * warmth, 1, 1 - 0.2 * warmth];
  return rows.flatMap((row, r) => row.map((value) => value * scale[r]));
}

export const hasLook = (edit) => Object.entries(LOOK).some(([key, value]) => withEdit(edit)[key] !== value);

export const withEdit = (edit) => ({ ...NO_EDIT, ...edit });

export const isEdited = (edit) =>
  !!edit && Object.entries(NO_EDIT).some(([key, value]) => withEdit(edit)[key] !== value);

/**
 * Where the picture sits in a frame, as percentages of the frame. It follows the
 * same rules as the export: flip, rotate, fill the frame, zoom, then slide.
 * `ratio` is frame width over height, `size` the picture's own width and height.
 */
export function layout(edit, ratio, size) {
  const e = withEdit(edit);
  const turned = e.rotate % 180 !== 0;
  const aspect = turned ? size.height / size.width : size.width / size.height;
  const width = Math.max(1, aspect / ratio) * e.zoom; // in frame widths
  const height = width / aspect; // in frame widths
  const frameHeight = 1 / ratio;
  return {
    turned, aspect, e,
    left: ((1 - width) / 2 - (e.panX * (width - 1)) / 2) * 100,
    top: (((frameHeight - height) / 2 - (e.panY * (height - frameHeight)) / 2) / frameHeight) * 100,
    width: width * 100,
    height: (height / frameHeight) * 100,
    // How far a full pan (-1 to 1) moves, in frame widths and heights.
    roomX: (width - 1) / 2,
    roomY: (height - frameHeight) / 2 / frameHeight,
  };
}

export const MOTIONS = [
  { id: "none", label: "None" },
  { id: "zoom-in", label: "Zoom in" },
  { id: "zoom-out", label: "Zoom out" },
  { id: "pan-left", label: "Pan left" },
  { id: "pan-right", label: "Pan right" },
  { id: "pan-up", label: "Pan up" },
  { id: "pan-down", label: "Pan down" },
];

/**
 * The slow zoom or pan `progress` (0 to 1) of the way through a slot, as a CSS
 * transform on a frame-sized box. Follows the export's motion_filters.
 */
export function motionTransform(edit, progress) {
  const e = withEdit(edit);
  if (e.motion === "none") return undefined;
  const p = Math.min(1, Math.max(0, progress));
  const a = e.motionAmount;
  const zoom = { "zoom-in": 1 + a * p, "zoom-out": 1 + a * (1 - p) }[e.motion] ?? 1 + a;
  const across = { "pan-left": 1 - p, "pan-right": p }[e.motion] ?? 0.5;
  const down = { "pan-up": 1 - p, "pan-down": p }[e.motion] ?? 0.5;
  const reach = 1 - 1 / zoom;
  return `translate(${-zoom * reach * across * 100}%, ${-zoom * reach * down * 100}%) scale(${zoom})`;
}
