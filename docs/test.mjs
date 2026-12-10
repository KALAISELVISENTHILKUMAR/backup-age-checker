import test from "node:test";
import assert from "node:assert/strict";
import {classify} from "./core.mjs";
test("an actual timestamp stays fresh at the boundary then goes stale",()=>{
  const modified=1_700_000_000_000;
  assert.deepEqual(classify(modified,modified+60000,1), {state:"fresh",expires:modified+60000});
  assert.equal(classify(modified,modified+60001,1).state,"stale");
  assert.equal(classify(modified+60000,modified+60001,1).state,"fresh");
});
test("invalid, future and unavailable data are not marked fresh",()=>{
  assert.equal(classify(100,95,1).state,"future");
  assert.equal(classify(undefined,100,1).state,"unavailable");
  for (const n of [0,1.2,525601,NaN]) assert.equal(classify(100,100,n).state,"invalid");
});
