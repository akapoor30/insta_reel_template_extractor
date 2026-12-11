// Run with: node --test editor/web/plan.test.js
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  duplicate, freshId, insert, isChanged, layoutPlan, move, moveTo, planFromTemplate, remove, resize, split, totalLength,
} from "./plan.js";

const template = [
  { id: 1, type: "media", start: 0, end: 2 },
  { id: 2, type: "transition", start: 2, end: 2.2 },
  { id: 3, type: "media", start: 2.2, end: 3 },
];
const plan = planFromTemplate(template);

test("a plan follows the template and lays out times", () => {
  assert.deepEqual(plan.map((s) => s.length), [2, 0.2, 0.8]);
  assert.deepEqual(layoutPlan(plan).map((s) => [s.start, s.end]), [[0, 2], [2, 2.2], [2.2, 3]]);
  assert.equal(totalLength(plan), 3);
  assert.equal(isChanged(plan, plan), false);
});

test("resize clamps and does not touch the old plan", () => {
  const longer = resize(plan, 1, 5);
  assert.equal(longer[0].length, 5);
  assert.equal(plan[0].length, 2);
  assert.equal(resize(plan, 1, 0).at(0).length, 0.1);
  assert.equal(resize(plan, 1, 999)[0].length, 60);
  assert.equal(isChanged(longer, plan), true);
});

test("split keeps the total and gives the second half a new id", () => {
  const { plan: next, newId } = split(plan, 1, 0.5);
  assert.equal(next.length, 4);
  assert.equal(next[0].length, 0.5);
  assert.equal(next[1].id, newId);
  assert.equal(next[1].ref, 1);
  assert.equal(totalLength(next), totalLength(plan));
  assert.equal(split(resize(plan, 2, 0.15), 2).newId, null); // too short to cut
  assert.equal(split(plan, 2).plan.length, 4); // 0.2s halves into two 0.1s
  assert.equal(split(plan, 1, 99).plan[0].length, 1.9); // cut stays inside the slot
});

test("duplicate, insert and remove", () => {
  const { plan: copy, newId } = duplicate(plan, 3);
  assert.equal(copy.at(-1).id, newId);
  assert.equal(copy.length, 4);
  const added = insert(plan, 1, "transition", 0.3).plan;
  assert.equal(added[1].type, "transition");
  assert.equal(insert(plan).plan.at(-1).type, "media");
  assert.equal(remove(plan, 2).length, 2);
  assert.equal(remove(remove(plan, 2), 3).length, 1);
  assert.equal(remove(remove(remove(plan, 2), 3), 1).length, 1); // the last media slot stays
});

test("moving reorders slots with their lengths", () => {
  assert.deepEqual(moveTo(plan, 3, 0).map((s) => s.id), [3, 1, 2]);
  assert.deepEqual(move(plan, 1, 1).map((s) => s.id), [2, 1, 3]);
  assert.deepEqual(move(plan, 1, -1).map((s) => s.id), [1, 2, 3]);
  assert.deepEqual(move(plan, 3, 5).map((s) => s.id), [1, 2, 3]);
});

test("fresh ids never repeat", () => {
  const a = duplicate(plan, 1);
  const b = duplicate(a.plan, 1);
  assert.notEqual(a.newId, b.newId);
  assert.equal(freshId(plan), "n1");
});
