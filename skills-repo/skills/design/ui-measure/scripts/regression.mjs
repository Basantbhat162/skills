#!/usr/bin/env node
// Offline integration cases. Only the parent self-test runs this after the original browser has closed.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {spawnSync} from "node:child_process";
import {HERE,args,save,outDir,requireDemo,sizeDevice} from "./lib.mjs";
import {validateSteps} from "./steps.mjs";

const dir=outDir(args().out || fs.mkdtempSync(path.join(os.tmpdir(),"review-test-")),"regression");
const page=path.join(HERE,"../fixtures/review.html"),long=path.join(HERE,"../fixtures/controls.html");
const file=(name,data)=>{const p=path.join(dir,name+".json");save(p,data);return p;};
const read=(...parts)=>JSON.parse(fs.readFileSync(path.join(dir,...parts),"utf8"));
const exists=p=>!!p && fs.statSync(p).size>0;
const checks=[];
function check(name,condition){
  assert.ok(condition,name);
  checks.push(name);
  console.log("ok",name);
}
function run(script,target,folder,extra,exit=0){
  const cmd=[path.join(HERE,script+".mjs"),target,"--out",path.join(dir,folder),...extra];
  const r=spawnSync(process.execPath,cmd,{encoding:"utf8"});
  assert.equal(r.status,exit,script+" "+folder+"\n"+r.stdout+"\n"+r.stderr);
  return r.stdout;
}
assert.throws(()=>validateSteps([{expect:"#plan",val:"Annual"}]),/unsupported/);
assert.throws(()=>validateSteps([{tap:"#annual"}],{flow:true}),/expect/);
assert.throws(()=>validateSteps([{tap:"#annual",points:[0,1]}],{flow:true}),/points/);
assert.throws(()=>requireDemo("https://example.com/"));
check("schema, active target guard and size parsing",sizeDevice("1366x657").h===657);
const moving=file("moving",[{fill:"#field",value:"x",after:0},{tap:"#moving",points:[.25,.5,.75],after:0},{expect:"#done",exactText:"Ready",timeout:200}]);
const stable=file("stable",[{fill:"#field",value:"valid",after:0},{tap:"#moving",points:[.25,.5,.75],after:0},{expect:"#done",exactText:"Ready",timeout:200}]);
const devices=["--devices","iphone,laptop"];
run("flow",page,"press",["--steps",moving,...devices],1);
const press=read("press","flow-moving.json");
check("upper press fails twice on both profiles",press.failures.length===2 && press.failures.every(f=>f.reproduced && f.variant==="y0.25"));
check("press evidence shows real displacement",press.results.filter(r=>r.variant==="y0.25").every(r=>{
  const tap=r.steps[1];
  return tap.events.some(e=>e.top-tap.press.top>=17) && exists(tap.beforeShot) && exists(tap.shot);
}));
check("middle and lower presses work",press.results.filter(r=>r.outcome==="passed").length===8);
run("flow",page,"press",["--steps",stable,...devices]);
check("stable control works at all points",read("press","flow-stable.json").results.filter(x=>x.outcome==="passed").length===12);
const wrong=file("wrong",[{tap:"#annual",after:0},{expect:"#plan",value:"Annual",timeout:150}]);
const good=file("good",[{expect:"#plan",value:"Monthly",visible:true}]);
const laptop=["--devices","laptop"];
run("flow",page,"response",["--steps",wrong,...laptop],1);
const result=read("response","flow-wrong.json");
check("telemetry cannot satisfy a value check",result.results.every(r=>r.steps[1].expect.mismatch.includes("value")));
run("layout",page,"gap",["--state",good+","+wrong,"--widths","390,1366x657","--no-shots"],3);
const layout=read("gap","layout.json");
check("default and named states survive a blocked setup",layout.coverage.filter(r=>r.round===1).length===4 &&
  layout.blocked.length===2 && layout.blocked.every(b=>b.where.endsWith("@wrong") && exists(b.proof)));
for(const type of ["collapses","grows"]){
  const rows=layout.findings.filter(f=>f.check==="heading-gap-"+type);
  check("heading gap "+type+" repeats in both states",rows.length===2 && rows.every(r=>r.reproduced && r.pair.length===2 &&
    r.path===(type==="collapses"?"#collapse":"#grow") && r.pair.every(k=>exists(r.proofs[k]))));
}
check("short window measurement",run("measure",page,"short",["--widths","1366x657","--sel","#moving"]).includes("1366x657"));
run("interact",long,"items",[...laptop,"--no-tab"]);
const items=read("items","interact.json"), t=items.perDevice.laptop.taps;
check("control 81 is covered",t.inventory===82 && t.remaining===0 && items.findings.some(x=>x.path==="#last" && x.reproduced));
check("slow response survives longer retry",!items.findings.some(x=>x.path==="#slow") && t.unresolved.some(x=>x.path==="#slow" && x.effect==="visible text"));
run("interact",long,"limit",[...laptop,"--no-tab","--max","1"]);
check("owner limit leaves a count",read("limit","interact.json").perDevice.laptop.taps.remaining===81);
const movie=file("movie",[{tap:"#animate",after:600},{expect:"#done",exactText:"Shown"}]);
run("audit",page,"audit",[...laptop,"--passes","states,consistency,motion,slop,flow","--flows",movie,"--watch","#watch,#calm"]);
const review=read("audit","review","review.json");
const has=(check,node)=>review.findings.some(x=>x.check===check && x.path===node);
check("contrast for normal text",has("text-contrast","#faint") && !has("text-contrast","#similar"));
check("focus cue",has("focus-style","#moving") && !has("focus-style","#stable"));
check("increased text spacing",has("spacing-clip","#spaced") && !has("spacing-clip","#similar"));
check("peer edge and radius",has("peer-left","#odd") && has("peer-radius","#odd") && !has("peer-left","#one"));
check("reduced motion comparison",has("motion-retained","#watch") && !has("motion-retained","#calm"));
check("editorial signals stay advisory",has("repeated-heading","#even") && !has("repeated-heading","#collapse") &&
  review.findings.every(f=>f.lane==="your-call"));
check("complete declared scope",read("audit","audit.json").summary.ran===5);
const first=path.join(dir,"audit","audit.json"), prior=fs.readFileSync(first,"utf8");
run("audit",long,"audit",[...laptop,"--passes","slop","--previous",first],3);
const retry=fs.readdirSync(path.join(dir,"audit")).find(x=>x.startsWith("audit-retry-"));
const second=read("audit",retry,"audit.json");
check("retry keeps prior evidence and lists lost coverage",fs.readFileSync(first,"utf8")===prior && second.partial && second.lost.length===4);
const tiles=read("audit",retry,"review","review.json").coverage[0].shots;
check("full height evidence",tiles.complete && tiles.files.length>2 && tiles.files.every(x=>exists(x.file)) && tiles.files.at(-1).y>9000);
save(path.join(dir,"regression.json"),{checks});
console.log(checks.length,"additional checks passed.");
