/** Text, emoji and sticker layers over a slot. The numbers follow reel_editor/layers.py. */
export const ANIMATIONS = [
  { id: "none", label: "None" },
  { id: "fade", label: "Fade in" },
  { id: "pop", label: "Pop" },
  { id: "slide-up", label: "Slide up" },
  { id: "slide-left", label: "Slide in" },
];

export const EMOJIS = [
  "❤️", "🔥", "✨", "🎉", "🎂", "🥳", "😍", "😂", "🥹", "😭", "😎", "🤩", "👑", "💖", "💕", "🌹",
  "🌸", "🌈", "☀️", "🌙", "⭐", "💫", "🎈", "🎁", "🍰", "🥂", "📸", "🎶", "💃", "🙌", "👏", "💯",
  "😊", "🥰", "😘", "💙", "💜", "🧿", "🙏", "🕉️",
];

let counter = 0;
const newId = () => `l${Date.now().toString(36)}${(counter++).toString(36)}`;

const BASE = {
  font: "classic", color: "#ffffff", size: 0.07, x: 0.5, y: 0.15, rotation: 0,
  outline: 0.5, outlineColor: "#000000", shadow: 0, background: null, bgOpacity: 0.6,
  animation: "none",
};

export const newText = () => ({ ...BASE, id: newId(), kind: "text", text: "Your text" });
export const newEmoji = (text) => ({ ...BASE, id: newId(), kind: "emoji", text, size: 0.16, y: 0.5 });
export const newSticker = (file) => ({
  ...BASE, id: newId(), kind: "image", text: "", size: 0.3, y: 0.5, file, url: URL.createObjectURL(file),
});

/** Same layers with new ids, for copying to other slots. */
export const copyLayers = (layers) => layers.map((layer) => ({ ...layer, id: newId() }));

export const labelOf = (layer) =>
  layer.kind === "image" ? "🖼 Sticker" : layer.text.split("\n")[0].slice(0, 14) || "(empty)";
