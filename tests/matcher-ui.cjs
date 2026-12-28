const assert = require("node:assert/strict");
const html = require("node:fs").readFileSync(process.argv[2] || "index.html","utf8");
const nodes = {};
const get = id => nodes[id] ||= {value:"",appendChild(){}};
const document = {getElementById:get, createElement:()=>({querySelector:()=>({addEventListener(){}})})};
const logic = html.slice(html.indexOf("const FLANGE_DATA"),html.indexOf('document.getElementById("f_chord").addEventListener'));
const ctx = {document};
require("node:vm").runInNewContext(logic,ctx);
for (const [key,v] of Object.entries({dn:"100",od:"220",pcd:"180",bolts:"8",hole:"18"})) get("f_"+key).value=v;
function check(od,expected,disabled){
  get("f_od").value=od;
  ctx.runMatch();
  const message=get("rfq-out").textContent;
  assert.match(message,expected);
  assert.equal(get("btn-export-dxf").disabled,disabled);
  assert.equal(new URL(get("rfq-wa").href).searchParams.get("text"),message);
  assert.equal(new URL(get("rfq-mail").href).searchParams.get("body"),message);
  return message;
}
const tied=check("220",/2 dimensional candidates/,true);
assert.match(tied,/EN 1092-1/);
assert.match(tied,/HG\/T 20592/);
check("215",/One dimensional candidate/,false);
check("215.01",/No exact match/,true);
assert.doesNotMatch(check("-1",/Invalid or incomplete/,true),/GOST/);
console.log("4 matcher and RFQ cases passed");

ctx.applyPreset("en100");
assert.match(get("match-status").textContent,/2 dimensional candidates/);
assert.equal(get("btn-export-dxf").disabled,true);
