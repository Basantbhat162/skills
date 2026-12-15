#!/usr/bin/env node
// Collect review evidence. No automatic style verdicts or accessibility certification.
import path from "node:path";
import {args,list,targetUrl,outDir,save,launch,openPage,device,requireDemo,evidence,
  readStates,DEFAULT_DEVICES,capturePage,slug} from "./lib.mjs";
import {readSteps,runSteps,failed,variants} from "./steps.mjs";
import {inspectPage,prepareFocus,clipping,startTrace,finishTrace} from "./checks.mjs";

async function states(page,dev,row,folder,prefix,limit) {
  const proof=async name=>{
    const file=path.join(folder,prefix+"-"+name+".png");
    await page.screenshot({path:file});
    return file;
  };
  const keyStops=row.focus=[];
  row.focusEnd="limit";
  await page.evaluate(prepareFocus);
  const seen=new Set();
  for(let i=0;i<limit;i++){
    await page.keyboard.press("Tab");
    await page.waitForTimeout(80);
    const stop=await page.evaluate(()=>__um.focusState());
    if(!stop){row.focusEnd="document boundary";break;}
    if(seen.has(stop.path)){row.focusEnd="repeated focus";break;}
    seen.add(stop.path); keyStops.push(stop);
    if(!stop.visible || stop.cover.share>=.6 || stop.changed===false){
      row.rows.push({...stop,pass:"states",check:!stop.visible || stop.cover.share>=.6?"focus-obscured":"focus-style",
        detail:"Inspect keyboard focus and its surrounding area.",proof:await proof("tab-"+i)});
    }
  }
  row.hover=[];
  if(!dev.mobile)for(const item of row.inventory.filter(x=>!x.disabled)){
    const loc=page.locator(item.path);
    const sample=e=>{
      const s=getComputedStyle(e);
      const b=e.getBoundingClientRect();
      return {width:b.width,height:b.height,style:[s.backgroundColor,s.color,s.outline,s.border,s.boxShadow,s.transform]};
    };
    const hover={path:item.path};
    row.hover.push(hover);
    try {
      await page.mouse.move(0,0);
      await loc.scrollIntoViewIfNeeded({timeout:1200});
      hover.before=await loc.evaluate(sample);
      await loc.hover({timeout:1200});
      await page.waitForTimeout(150);
      hover.after=await loc.evaluate(sample);
      if(["width","height"].some(k=>Math.abs(hover.after[k]-hover.before[k])>1))
        row.rows.push({...hover,pass:"states",check:"hover-size",detail:"Control size changes on hover.",proof:await proof("hover-"+row.hover.length)});
    } catch(e){hover.blocked=e.message.split("\n")[0];}
  }
}

async function spacing(page,row,folder,prefix){
  const original=new Set((await page.evaluate(clipping)).map(x=>x.path));
  await page.addStyleTag({content:"*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}"});
  await page.evaluate(()=>__um.waitAnims());
  const after=(await page.evaluate(clipping)).filter(x=>!original.has(x.path));
  row.spacing={newClips:after.length};
  if(after.length)row.spacing.shots=await capturePage(page,folder,prefix+"-spacing");
  for(const x of after)row.rows.push({...x,pass:"states",check:"spacing-clip",detail:"New overflow under increased text spacing.",shots:row.spacing.shots});
}

function summarize(trace){
  const distance=trace.paths.map((_,i)=>{
    const points=trace.samples.map(s=>s.boxes[i]).filter(Boolean);
    if(points.length<2)return null;
    const range=k=>Math.max(...points.map(p=>p[k]))-Math.min(...points.map(p=>p[k]));
    return Math.max(range(0),range(1));
  });
  const scroll=trace.samples.map(s=>s.scrollY);
  const temporary=[...new Set(trace.samples.flatMap(s=>s.overlaps.map(p=>p.join(","))))].filter(pair=>
    ![trace.samples[0],trace.samples.at(-1)].some(s=>s.overlaps.some(p=>p.join(",")===pair)));
  return {distance,scrollRange:Math.max(...scroll)-Math.min(...scroll),temporary};
}

async function motion(browser,url,d,opts,task,watch,folder,prefix){
  const attempts=[],rows=[];
  for(const reducedMotion of [false,true]){
    const {ctx,page,log}=await openPage(browser,url,d,{...opts,reducedMotion});
    try {
      const name=prefix+(reducedMotion?"-reduce":"-normal");
      const before=path.join(folder,name+"-start.png");
      await page.screenshot({path:before});
      await page.evaluate(startTrace,watch);
      const steps=await runSteps(page,d,task.steps,{shotDir:folder,prefix:name});
      await page.waitForTimeout(500);
      const trace=await page.evaluate(finishTrace);
      const summary=summarize(trace);
      const file=path.join(folder,name+"-trace.json");
      save(file,trace);
      const problem=steps.find(failed);
      attempts.push({reducedMotion,before,steps,file,paths:trace.paths,...summary,assetStatus:evidence(log),
        blocked:problem?"task failed at step "+problem.i:trace.truncated?"sample limit":trace.removed.length?"watched node removed":null});
      if(summary.temporary.length)rows.push({pass:"motion",check:"temporary-overlap",reducedMotion,
        detail:"Watched rectangles intersected between the first and last samples.",pairs:summary.temporary,proof:file});
    } finally {await ctx.close();}
  }
  const [normal,reduced]=attempts;
  if(normal.paths.join("|")!==reduced.paths.join("|"))reduced.blocked="different watched elements";
  if(attempts.every(x=>!x.blocked))for(const [i,dist] of normal.distance.entries()){
    if(dist>4 && reduced.distance[i]>=.8*dist)rows.push({pass:"motion",check:"motion-retained",
      path:normal.paths[i],detail:"Movement persists with reduced motion. Check its purpose.",
      normal:dist,reduced:reduced.distance[i],proof:reduced.file,comparison:normal.file});
  }
  return {attempts,rows};
}

const a=args(), all=["states","consistency","motion","slop"];
let browser;
try {
  const url=targetUrl(a._[0]);
  requireDemo(url);
  const passes=a.passes && a.passes!=="all"?list(a.passes):all;
  if(!passes.length || passes.some(x=>!all.includes(x)))throw Error("Unknown review pass");
  const limit=Number(a["max-tab"]??250);
  if(!Number.isSafeInteger(limit)||limit<1)throw Error("Invalid Tab limit");
  const profiles=(a.devices?list(a.devices):DEFAULT_DEVICES).map(device);
  if(!profiles.length)throw Error("No profiles supplied");
  const stateList=readStates(a.state);
  const tasks=passes.includes("motion")?list(a.steps).flatMap((file,n)=>variants(readSteps(file,{flow:true}))
    .map(x=>({...x,name:(n+1)+"-"+slug(path.basename(file,".json"))+"-"+x.name}))):[];
  const out=outDir(a.out||"ui-measure-out","review"),folder=path.join(out,"proof");
  const coverage=[],findings=[],blocked=[];
  browser=await launch();
  for(const state of stateList) for(const d of profiles){
    const where=d.name+"@"+(state.name||"default");
    const opts={out,hide:list(a.hide),state:state.steps};
    const row={where,device:d.name,state:state.name||"default",rows:[],tasks:[]};
    try {
      if(passes.some(p=>p!=="motion")){
        const {ctx,page,log}=await openPage(browser,url,d,opts);
        try {
          Object.assign(row,await page.evaluate(inspectPage,passes));
          row.shots=await capturePage(page,folder,"review-"+where);
          if(passes.includes("states"))await states(page,d,row,folder,where,limit);
          row.assetStatus=evidence(log);
        } finally {await ctx.close();}
        if(passes.includes("states")){
          const fresh=await openPage(browser,url,d,opts);
          try {
            await spacing(fresh.page,row,folder,where);
            row.spacing.assetStatus=evidence(fresh.log);
          } finally {await fresh.ctx.close();}
        }
      }
      if(passes.includes("motion") && (!tasks.length || typeof a.watch!=="string"))
        blocked.push({where,pass:"motion",reason:"Supply --steps and --watch for interaction motion."});
      else for(const task of tasks){
        const result=await motion(browser,url,d,opts,task,a.watch,folder,where+"-"+task.name);
        row.tasks.push({name:task.name,attempts:result.attempts});
        for(const attempt of result.attempts)if(attempt.blocked)
          blocked.push({where,pass:"motion",task:task.name,reason:attempt.blocked,reducedMotion:attempt.reducedMotion});
        row.rows.push(...result.rows.map(x=>({...x,task:task.name})));
      }
    } catch(e){blocked.push({where,reason:e.message.split("\n")[0],steps:e.steps,proof:e.proof});}
    for(const item of row.rows)findings.push({where,lane:"your-call",reviewRequired:true,...item,
      proof:item.proof || item.shots?.files || row.shots?.files});
    delete row.rows;
    coverage.push(row);
  }
  save(path.join(out,"review.json"),{tool:"ui-measure/review",passes,url,when:new Date().toISOString(),profiles,coverage,blocked,findings});
  console.log("Advisory observations",findings.length,"blocked",blocked.length,out);
  if(blocked.length)process.exitCode=3;
} catch(e){console.error(e.message);process.exitCode=3;}
finally {await browser?.close();}
