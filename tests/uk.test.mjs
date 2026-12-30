import test from "node:test";
import assert from "node:assert/strict";
import {archive,byMonth,filter,differences,folderHint} from "../web/uk-model.mjs";
const key="670abcfd-37eb-4a49-857a-cae0982468cf";
const sample=archive({years:{2027:{rows:[
  ["NSWWS_"+key+"_20270104_1042_A_Ic","Amber",["Ice"],["Wales"]],
  ["NSWWS_"+key+"_20261231_1512_Y_Sn","Yellow",["Snow"],["Wales","England"]],
]}}});
test("versions follow identifiers across months",()=>{
  assert.equal(sample[0].family,sample[1].family);
  assert.deepEqual(byMonth(sample),[["2026-12",1],["2027-01",1]]);
  assert.ok(differences(...sample).includes("Yellow → Amber"));
  assert.ok(differences(...sample).some(s=>s.includes("removed · England")));
});
test("type, places, dates and free terms intersect",()=>{
  assert.equal(filter(sample,{q:"snow england",place:"Wales",to:"2026-12-31"}).length,1);
  assert.deepEqual(filter(sample,{q:"Snow",type:"Ice"}),[]);
});
test("a Met Office PDF filename identifies one version and preserves filters",()=>{
  const q="Wales "+sample[1].id+".PDF";
  assert.deepEqual(filter(sample,{q}),[sample[1]]);
  assert.deepEqual(filter(sample,{q,type:"Snow"}),[]);
  assert.deepEqual(filter(sample,{q:key}),sample);
});
test("folder hints use the earliest indexed date and avoid conflicting index years",()=>{
  assert.equal(folderHint([{...sample[0],year:"2026"},sample[1]]),"20261231");
  assert.equal(folderHint(sample),"");
});
