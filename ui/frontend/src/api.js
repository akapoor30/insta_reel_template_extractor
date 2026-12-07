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

export const revealRender = (video) => request(`${video}/reveal`, { method: "POST" });

export const deleteTemplate = (id) =>
  request(`/api/templates/${id}/delete`, { method: "POST" });

export function renderReel(id, media, titles, useAudio, keepTitles) {
  const form = new FormData();
  Object.entries(media).forEach(([slot, item]) => form.append(`slot_${slot}`, item.file));
  Object.entries(titles).forEach(([slot, text]) => form.append(`text_${slot}`, text));
  form.append("keep_titles", keepTitles.join(","));
  if (useAudio) form.append("use_audio", "1");
  return request(`/api/templates/${id}/render`, { method: "POST", body: form });
}
