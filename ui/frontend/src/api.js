import { trackData } from "@editor";
async function request(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "X-Studio": "1", ...options.headers },
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "Request failed.");
  }
  return body;
}

export const listTemplates = () => request("/api/templates");
export const listTransitions = () => request("/api/transitions");
export const listFonts = () => request("/api/fonts");
export const getTemplate = (id) => request(`/api/templates/${id}`);
export const audioUrl = (id) => `/api/templates/${id}/audio`;
export const titleUrl = (id, number) => `/api/templates/${id}/titles/${number}`;
export const frameUrl = (id, slot) => `/api/templates/${id}/frames/${slot}`;

const postJson = (path, data) =>
  request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

export const createTemplate = (url, name) => postJson("/api/templates", { url, name });
export const renameTemplate = (id, name) => postJson(`/api/templates/${id}/name`, { name });

export async function previewImage(file) {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch("/api/preview", {
    method: "POST",
    headers: { "X-Studio": "1" },
    body: form,
  });
  if (!response.ok) throw new Error("Could not make a preview.");
  return URL.createObjectURL(await response.blob());
}


export const deleteTemplate = (id) =>
  request(`/api/templates/${id}/delete`, { method: "POST" });

export function renderReel(id, media, layers, transitions, tracks, keepTitles, quality, plan) {
  const form = new FormData();
  Object.entries(media).forEach(([slot, item]) => form.append(`slot_${slot}`, item.file));
  Object.entries(layers).forEach(([slot, stack]) => {
    if (!media[slot] || !stack.length) return;
    // The picture of a sticker travels as its own file; the rest is plain data.
    form.append(`layers_${slot}`, JSON.stringify(stack.map(({ file, url, ...layer }) => layer)));
    stack.filter((layer) => layer.kind === "image").forEach((layer) => form.append(`sticker_${layer.id}`, layer.file));
  });
  Object.entries(media).forEach(([slot, item]) => {
    if (item.edit) form.append(`edit_${slot}`, JSON.stringify(item.edit));
  });
  Object.entries(transitions).forEach(([slot, blend]) => {
    if (media[slot] && blend.type !== "none") form.append(`transition_${slot}`, JSON.stringify(blend));
  });
  form.append("keep_titles", keepTitles.join(","));
  form.append("quality", String(quality));
  form.append("timeline", JSON.stringify(plan.map(({ id, type, length }) => ({ id: String(id), type, length }))));
  if (tracks.length) {
    form.append("audio_tracks", JSON.stringify(trackData(tracks)));
    tracks.filter((t) => t.kind !== "reel").forEach((t) => form.append(`track_${t.id}`, t.file));
  }
  return request(`/api/templates/${id}/render`, { method: "POST", body: form });
}
