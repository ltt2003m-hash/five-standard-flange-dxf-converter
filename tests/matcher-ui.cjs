const assert = require("node:assert/strict");
const html = require("node:fs").readFileSync(process.argv[2] || "index.html","utf8");
const nodes = {};
const downloads = [];
function node() {
  const controls = {};
  return {
    children: [], value: "", checked: false, disabled: false, listeners: {},
    set innerHTML(v) { this.markup = v; this.children = []; },
    appendChild(n) { this.children.push(n); },
    querySelector(selector) {
      if (!controls[selector]) {
        controls[selector] = node();
        const attr = selector === "button" ? /<button[^>]* disabled/ : /type="checkbox" disabled/;
        controls[selector].disabled = selector !== "input[type=radio]" && attr.test(this.markup);
      }
      return controls[selector];
    },
    addEventListener(event, fn) { this.listeners[event] = fn; },
    fire(event) { this.listeners[event]?.(); },
    click() { if (this.download) downloads.push(this.download); },
    remove() {}, focus() {}
  };
}
const get = id => nodes[id] ||= node();
const document = {getElementById:get, createElement:node, body:node()};
const logic = html.slice(html.indexOf("const FLANGE_DATA"),html.indexOf('document.getElementById("f_chord").addEventListener'));
const ctx = {document, URL, Blob};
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

const rows = () => get("match-tbody").children;
const select = (tr, kind, value=true) => {
  const field = tr.querySelector("input[type=" + kind + "]");
  field.checked = value;
  field.fire("change");
};
const button = tr => tr.querySelector("button");
const first = rows()[0], second = rows()[1];
ctx.downloadDxf();
assert.equal(button(first).disabled, true);
assert.equal(button(second).disabled, true);
select(first, "radio");
button(first).fire("click");
assert.deepEqual(downloads, []);
select(first, "checkbox");
assert.equal(button(first).disabled, false);
assert.equal(get("btn-export-dxf").disabled,true);
button(first).fire("click");
assert.match(downloads.pop(), /-reference-r12\.dxf$/);
select(second, "radio");
assert.equal(button(first).disabled,true);
button(first).fire("click");
button(second).fire("click");
assert.deepEqual(downloads, []);
select(second, "checkbox");
button(second).fire("click");
assert.match(downloads.pop(), /-reference-r12\.dxf$/);
select(second, "checkbox", false);
button(second).fire("click");
select(second, "checkbox");
get("f_hole").value = "19"; // no input event
button(second).fire("click");
ctx.downloadDxf();
for (const row of rows()) button(row).fire("click");
assert.deepEqual(downloads, []);
ctx.applyPreset("gost100");
button(second).fire("click"); // detached, previously verified row
ctx.downloadDxf({standard:"GOST 33259-2015"});
assert.deepEqual(downloads, []);
ctx.downloadDxf();
assert.equal(downloads.pop(), "dn100-gost-33259-2015-reference-r12.dxf");
assert.equal(button(rows()[0]).disabled, false);
for (const row of rows().slice(1)) button(row).fire("click");
assert.deepEqual(downloads, []);
for (const k of ["od","pcd","bolts","hole"]) {
  ctx.applyPreset("gost100");
  get("f_"+k).value = "";
  ctx.runMatch();
  assert.equal(get("btn-export-dxf").disabled, true);
  ctx.downloadDxf();
  for (const row of rows()) button(row).fire("click");
}
ctx.applyPreset("chord100");
assert.equal(get("f_pcd").value,"180.0");
assert.equal(get("btn-export-dxf").disabled,true);
assert.match(get("rfq-out").textContent,/Estimated PCD/);
get("f_chord").value = "";
ctx.handleChordInput();
assert.equal(get("f_pcd").value, "");
ctx.downloadDxf();
assert.deepEqual(downloads, []);
console.log("Reference-only checks passed for ties, reselect, stale, invalid, estimated and partial readings");
