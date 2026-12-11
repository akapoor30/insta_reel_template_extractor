/** One-tap looks. Each one just sets the sliders, which can be adjusted afterwards. */
export const PRESETS = [
  { name: "Original", look: {} },
  { name: "Vivid", look: { contrast: 1.2, saturation: 1.6, sharpen: 0.4 } },
  { name: "Warm", look: { warmth: 0.6, brightness: 0.03, saturation: 1.1 } },
  { name: "Cool", look: { warmth: -0.6, contrast: 1.05 } },
  { name: "Fade", look: { contrast: 0.8, brightness: 0.08, saturation: 0.8 } },
  { name: "B&W", look: { saturation: 0, contrast: 1.1 } },
  { name: "Noir", look: { saturation: 0, contrast: 1.5, brightness: -0.05, vignette: 0.6 } },
  { name: "Vintage", look: { warmth: 0.5, saturation: 0.7, contrast: 0.9, brightness: 0.04, vignette: 0.4 } },
];

/** The sliders in the Look tab: key, label, range, and how to show the value. */
export const SLIDERS = [
  { key: "brightness", label: "Brightness", min: -0.5, max: 0.5, step: 0.01, show: (v) => Math.round(v * 200) },
  { key: "contrast", label: "Contrast", min: 0.5, max: 2, step: 0.01, show: (v) => Math.round((v - 1) * 100) },
  { key: "saturation", label: "Saturation", min: 0, max: 3, step: 0.01, show: (v) => Math.round((v - 1) * 100) },
  { key: "warmth", label: "Warmth", min: -1, max: 1, step: 0.01, show: (v) => Math.round(v * 100) },
  { key: "sharpen", label: "Sharpen", min: 0, max: 2, step: 0.01, show: (v) => Math.round(v * 50) },
  { key: "blur", label: "Blur", min: 0, max: 1, step: 0.01, show: (v) => Math.round(v * 100) },
  { key: "vignette", label: "Vignette", min: 0, max: 1, step: 0.01, show: (v) => Math.round(v * 100) },
];
