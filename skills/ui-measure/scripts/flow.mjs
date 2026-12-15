#!/usr/bin/env node
// Exercise one local task twice at each requested point. Preserve the first divergence.
import path from "node:path";
import {args,list,targetUrl,outDir,save,launch,openPage,device,slug,requireDemo,evidence} from "./lib.mjs";
import {readSteps,runSteps,failed,variants} from "./steps.mjs";

const a=args();
let browser;
try {
  const url=targetUrl(a._[0]);
  requireDemo(url);
  if(typeof a.steps!=="string") throw Error("Give one --steps file.");
  const cases=variants(readSteps(a.steps,{flow:true}));
  const name=slug(path.basename(a.steps,".json")) || "task";
  const profiles=[...new Set(list(a.devices).length?list(a.devices):["iphone","tablet","laptop"])].map(device);
  const out=outDir(a.out || "ui-measure-out","flow-"+name);
  const results=[], failures=[];
  browser=await launch();
  for(const d of profiles) for(const task of cases) {
    const attempts=[];
    for(const round of [1,2]){
      const row={device:d.name,variant:task.name,round,planned:task.steps.length};
      let ctx;
      try {
        const opened=await openPage(browser,url,d,{hide:list(a.hide)});
        ctx=opened.ctx;
        row.steps=await runSteps(opened.page,d,task.steps,{
          shotDir:path.join(out,"proof"),prefix:["flow",name,d.name,task.name,round].join("-")
        });
        const bad=row.steps.find(failed);
        row.assetStatus=evidence(opened.log);
        row.blockedRequests=opened.log.blocked.length;
        row.outcome=bad?.error?"blocked":bad?"failed":"passed";
        if(bad) row.problem={step:bad.i,reason:bad.error || (bad.coveredAtTap?"covered":bad.missed?"missed":bad.expect.mismatch.join(","))};
      } catch(e) {
        row.outcome="blocked"; row.problem={reason:e.message.split("\n")[0]};
      } finally {await ctx?.close();}
      attempts.push(row); results.push(row);
    }
    const [first,second]=attempts;
    if(attempts.some(r=>r.outcome!=="passed")){
      const blocked=attempts.some(r=>r.outcome==="blocked");
      const repeated=!blocked && first.problem && JSON.stringify(first.problem)===JSON.stringify(second.problem);
      failures.push({device:d.name,variant:task.name,reproduced:!!repeated,blocked,problems:attempts.map(r=>r.problem)});
      process.exitCode=blocked || process.exitCode===3 ? 3 : 1;
    }
    console.log(d.name,task.name,...attempts.map(r=>r.outcome));
  }
  const file=path.join(out,"flow-"+name+".json");
  save(file,{tool:"ui-measure/flow",url,name,when:new Date().toISOString(),profiles,results,failures});
  console.log("Report",file);
} catch(e) {
  console.error(e.message);
  process.exitCode=["NO_PLAYWRIGHT","NO_BROWSER"].includes(e.code)?2:3;
} finally {await browser?.close();}
