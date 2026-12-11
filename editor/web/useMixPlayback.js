import { useEffect, useRef } from "react";
import { levelAt } from "./sounds.js";

/**
 * Plays the sounds in step with the preview clock. `time` is seconds into the reel
 * (null when stopped). Volumes above 100% are only heard in the export.
 */
export default function useMixPlayback(tracks, time, total) {
  const players = useRef(new Map());
  const playing = time !== null;

  useEffect(() => {
    const all = players.current;
    const wanted = new Set(tracks.map((t) => t.id));
    for (const [id, audio] of all) {
      if (!wanted.has(id) || audio.dataset.url !== tracks.find((t) => t.id === id)?.url) {
        audio.pause();
        all.delete(id);
      }
    }
    for (const t of tracks) {
      if (!all.has(t.id)) {
        const audio = new Audio(t.url);
        audio.preload = "auto";
        audio.dataset.url = t.url;
        all.set(t.id, audio);
      }
    }
  }, [tracks]);

  useEffect(() => {
    const all = players.current;
    if (!playing) {
      for (const audio of all.values()) audio.pause();
      return;
    }
    for (const t of tracks) {
      const audio = all.get(t.id);
      if (!audio) continue;
      const local = time - t.start;
      if (local < 0) {
        audio.pause();
        continue;
      }
      const room = total - t.start;
      const own = Number.isFinite(audio.duration) ? audio.duration - t.offset : room;
      const length = t.loop ? room : Math.min(room, own);
      if (local >= length) {
        audio.pause();
        continue;
      }
      audio.loop = t.loop;
      audio.volume = levelAt(t, local, length);
      let at = t.offset + local;
      if (t.loop && own > 0) at = t.offset + (local % own);
      if (audio.paused || Math.abs(audio.currentTime - at) > 0.35) {
        audio.currentTime = at;
        audio.play().catch(() => {}); // The preview still runs without sound.
      }
    }
  }, [time, playing, tracks, total]);

  useEffect(() => () => {
    for (const audio of players.current.values()) audio.pause();
  }, []);
}
