/**
 * The reel's arrangement: an ordered list of slots, each { id, type, length, ref }.
 * `type` is "media" (a photo or video goes here) or "transition" (a white flash).
 * `ref` is the template slot whose reference picture the slot shows.
 * Every function returns a new plan and leaves the one you give it alone.
 */
export const MIN_LENGTH = 0.1;
export const MAX_LENGTH = 60;

const round = (n) => Math.round(n * 1000) / 1000;
const same = (a, b) => String(a) === String(b);
const clampLength = (n) => round(Math.min(MAX_LENGTH, Math.max(MIN_LENGTH, n)));

export const planFromTemplate = (slots) =>
  slots.map((slot) => ({
    id: slot.id, type: slot.type, length: round(slot.end - slot.start), ref: slot.id,
  }));

/** The plan with start and end times, the shape the preview and the export both read. */
export function layoutPlan(plan) {
  let clock = 0;
  return plan.map((item) => {
    const slot = { ...item, start: round(clock), end: round(clock + item.length) };
    clock += item.length;
    return slot;
  });
}

export const totalLength = (plan) => round(plan.reduce((sum, item) => sum + item.length, 0));

/** An id not yet used in the plan. */
export function freshId(plan) {
  const used = new Set(plan.map((item) => String(item.id)));
  let n = 1;
  while (used.has(`n${n}`)) n += 1;
  return `n${n}`;
}

export const indexOfSlot = (plan, id) => plan.findIndex((item) => same(item.id, id));

export function resize(plan, id, length) {
  return plan.map((item) => (same(item.id, id) ? { ...item, length: clampLength(length) } : item));
}

/** Cut a slot in two at `at` seconds from its start (halfway by default). Returns { plan, newId }. */
export function split(plan, id, at) {
  const index = indexOfSlot(plan, id);
  const item = plan[index];
  if (!item || item.length < MIN_LENGTH * 2) return { plan, newId: null };
  const first = clampLength(Math.min(Math.max(at ?? item.length / 2, MIN_LENGTH), item.length - MIN_LENGTH));
  const newId = freshId(plan);
  const next = [...plan];
  next.splice(index, 1, { ...item, length: first }, { ...item, id: newId, length: round(item.length - first) });
  return { plan: next, newId };
}

/** A copy of a slot straight after it. Returns { plan, newId }. */
export function duplicate(plan, id) {
  const index = indexOfSlot(plan, id);
  if (index < 0) return { plan, newId: null };
  const newId = freshId(plan);
  const next = [...plan];
  next.splice(index + 1, 0, { ...plan[index], id: newId });
  return { plan: next, newId };
}

/** Add an empty slot (or a flash) after `id`, or at the end. Returns { plan, newId }. */
export function insert(plan, id, type = "media", length = 0.5) {
  const index = id === undefined || id === null ? plan.length - 1 : indexOfSlot(plan, id);
  const newId = freshId(plan);
  const next = [...plan];
  next.splice(index + 1, 0, { id: newId, type, length: clampLength(length), ref: plan.find((i) => i.type === type)?.ref ?? 1 });
  return { plan: next, newId };
}

/** Remove a slot, unless it is the last photo or video slot. */
export function remove(plan, id) {
  const item = plan.find((i) => same(i.id, id));
  if (!item || (item.type === "media" && plan.filter((i) => i.type === "media").length === 1)) return plan;
  return plan.filter((i) => !same(i.id, id));
}

/** Move a slot to position `to` (0 is first). */
export function moveTo(plan, id, to) {
  const from = indexOfSlot(plan, id);
  if (from < 0) return plan;
  const next = [...plan];
  const [item] = next.splice(from, 1);
  next.splice(Math.max(0, Math.min(next.length, to)), 0, item);
  return next;
}

export const move = (plan, id, step) => moveTo(plan, id, indexOfSlot(plan, id) + step);

/** Whether the arrangement differs from the template's own. */
export function isChanged(plan, original) {
  return (
    plan.length !== original.length ||
    plan.some((item, i) => item.id !== original[i].id || Math.abs(item.length - original[i].length) > 0.0005)
  );
}
