/** Sounds laid under the reel: music, voice-over and the original reel's audio. */
let counter = 0;
const newId = () => `s${Date.now().toString(36)}${(counter++).toString(36)}`;

const BASE = { start: 0, offset: 0, volume: 1, fadeIn: 0, fadeOut: 0, loop: false };

export const newMusic = (file) => ({
  ...BASE, id: newId(), kind: "music", name: file.name, file, url: URL.createObjectURL(file), loop: true, fadeOut: 1,
});
export const newVoice = (file) => ({
  ...BASE, id: newId(), kind: "voice", name: "Voice-over", file, url: URL.createObjectURL(file),
});
export const reelSound = (url) => ({ ...BASE, id: "reel", kind: "reel", name: "The reel's original audio", url });

export const KIND_LABEL = { music: "♪ Music", voice: "🎙 Voice-over", reel: "◉ Reel audio" };

/** The tracks as plain data for the server; the files go alongside as `track_<id>`. */
export const trackData = (tracks) => tracks.map(({ file, url, name, ...rest }) => rest);

/** Volume of a track at `local` seconds into it, with its fades. `length` is how long it plays. */
export function levelAt(track, local, length) {
  let level = Math.min(1, track.volume);
  if (track.fadeIn > 0) level *= Math.min(1, local / track.fadeIn);
  if (track.fadeOut > 0 && length > 0) level *= Math.min(1, Math.max(0, (length - local) / track.fadeOut));
  return Math.max(0, Math.min(1, level));
}
