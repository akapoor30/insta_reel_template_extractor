export const ACCEPT = "image/*,video/*,.heic,.heif";

export const isHeic = (file) => /\.hei[cf]$/i.test(file.name);

export function toItem(file) {
  // Most browsers cannot display HEIC. Its preview comes from the server later.
  return {
    file,
    url: isHeic(file) ? null : URL.createObjectURL(file),
    isVideo: file.type.startsWith("video/"),
  };
}

export const byName = (a, b) => a.name.localeCompare(b.name, undefined, { numeric: true });
