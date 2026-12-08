import test from "node:test";
import assert from "node:assert/strict";
import { frames, project } from "../web/model.mjs";
const areas = { a: { name: "A" }, b: { name: "B" } };
const msg = (sent, areas, status = "active", expires = "9") => ({
  id: sent,
  sent,
  type: "Update",
  refs: [],
  info: [{ event: "wind", lang: "en", areas, status, expires }],
});
test("end retires the affected area only, expiry removes carried areas", () => {
  const f = frames(
    [
      msg("1", ["a", "b"], "active", "3"),
      msg("2", ["a"], "ended"),
      msg("3", ["a"]),
    ],
    areas,
    "wind",
  );
  assert.deepEqual(
    f.map((x) => x.active),
    [2, 1, 1],
  );
  assert.equal(f[1].shown.length, 2);
  assert.equal(f[2].shown.length, 1);
  assert.equal(f[2].changed[0].previous.info.status, "ended");
});
test("reference-only cancellation", () => {
  const f = frames(
    [
      msg("1", ["a"]),
      { sent: "2", id: "2", type: "Cancel", refs: ["sender,1,date"], info: [] },
    ],
    areas,
    "wind",
    "A",
  );
  assert.equal(f[1].active, 0);
});
test("north is up", () => {
  const p = project([
    [
      [-100, 50],
      [-99, 51],
    ],
  ]);
  assert(p([-100, 51])[1] < p([-100, 50])[1]);
});
