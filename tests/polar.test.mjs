import {test} from "node:test";
import assert from "node:assert/strict";
import {timeline, compare} from "../web/polar-model.mjs";

const rows = [
  {at:"2026-12-11T23:15:00Z", sent:["2026-12-11T20:00:00Z"]},
  {at:"2026-12-11T23:49:00Z", sent:[]},
  {at:"2026-12-13T00:01:00Z", sent:[]}
];
const doc = {status:"ok", count:0, samples:rows, checked:rows.at(-1).at, last_attempt:rows.at(-1).at};

test("multiple checks and the entire missing day survive", () => {
  const t = timeline(doc);
  assert.deepEqual(t.days, ["2026-12-13","2026-12-12","2026-12-11"]);
  assert.deepEqual(t.byHour("2026-12-11T23"),[0,1]);
  assert.equal(t.cells("2026-12-11")[23].count,0);
  assert.equal(t.cells("2026-12-12").length,24);
  assert.ok(t.cells("2026-12-12").every(c => c.count === null));
  assert.deepEqual(t.adjacent("2026-12-12T12",-1),[1,2]);
  assert.deepEqual(t.adjacent("2026-12-11T22",-1),[-1,0]);
  assert.match(compare(rows,1),/Lower.*34 minutes/);
  assert.match(compare(rows,-1),/unknown/);
});
test("new observations extend the archive without disturbing earlier checks", () => {
  const at = "2026-12-14T22:22:22Z";
  const t = timeline({...doc, samples:[...rows,{at,sent:[at]}],checked:at,last_attempt:at,count:1});
  assert.equal(t.days.length,4);
  assert.equal(t.cells("2026-12-14")[22].count,1);
  assert.equal(t.cells("2026-12-13")[0].count,0);
});
test("missing checks stay distinct from successful zeroes", () => {
  assert.deepEqual(timeline({status:"rejected",checked:null,count:null,samples:[],last_attempt:doc.checked}).days,[]);
  assert.equal(timeline({...doc,status:"upstream",last_attempt:"2026-12-13T01:00:00Z"}).rows.length,3);
  assert.throws(() => timeline({...doc,count:5}));
  assert.throws(() => timeline({...doc,samples:[rows[1],...rows]}));
  assert.throws(() => timeline({...doc,checked:null}));
});
