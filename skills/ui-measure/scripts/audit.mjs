#!/usr/bin/env node
// One browser process at a time. Write the plan before starting and checkpoint after every job.
import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {createHash} from "node:crypto";
import {spawnSync} from "node:child_process";
import {HERE,args,list,device,sizeDevice,readStates,readSteps,slug,targetUrl,controlled,
        DEFAULT_DEVICES,LAYOUT_WIDTHS,outDir,save} from "./lib.mjs";
import {variants} from "./steps.mjs";

const hash=file=>createHash("sha256").update(fs.readFileSync(file)).digest("hex");
const all=["layout","interact","flow","shift","states","consistency","motion","slop"];
const a=args();
function run(){
  if(typeof a.out!=="string")throw Error("Choose a private scratch directory with --out.");
  const url=targetUrl(a._[0]), local=controlled(url);
  const requested=a.passes&&a.passes!=="all"?list(a.passes):all;
  if(!requested.length || requested.some(p=>!all.includes(p)))throw Error("Invalid pass list.");
  const has=p=>requested.includes(p);
  const profiles=[...new Set(a.devices?list(a.devices):DEFAULT_DEVICES)].map(device);
  const widths=[...new Set(a.widths?list(a.widths):LAYOUT_WIDTHS)];
  if(!profiles.length || !widths.length)throw Error("Empty profile or width list.");
  widths.forEach(sizeDevice);
  const stateFiles=list(a.state), states=readStates(a.state).map((s,i)=>({name:s.name||"default",file:stateFiles[i-1]}));
  const files=list(a.flows),tasks=files.map(file=>({name:slug(path.basename(file,".json")),file,
    points:variants(readSteps(file,{flow:true})).map(t=>t.name)}));
  if(tasks.some(t=>!t.name)||new Set(tasks.map(t=>t.name)).size!==tasks.length)throw Error("Use distinct flow filenames.");
  const previous=a.previous?JSON.parse(fs.readFileSync(a.previous,"utf8")):null;
  if(previous && !Array.isArray(previous.cases))throw Error("Expected a previous audit.json.");
  const out=outDir(a.out,"audit"), when=new Date().toISOString();
  const data={tool:"ui-measure/audit",when,url,build:a.build||null,
    htmlHash:url.startsWith("file:")?hash(fileURLToPath(url)):null,requested,profiles,widths,
    watch:a.watch,hide:list(a.hide),assets:list(a.assets),
    inputs:[...stateFiles,...files].map(file=>({file,hash:hash(file)})),jobs:[],cases:[],gaps:[],observations:[]};
  const gap=message=>data.gaps.push(message);
  const plans=[];
  const names=profiles.map(d=>d.name);
  const common=["--devices",names.join(",")];
  const stateArg=stateFiles.length?["--state",stateFiles.join(",")]:[];
  const options=keys=>keys.flatMap(k=>a[k]===undefined?[]:a[k]===true?["--"+k]:["--"+k,list(a[k]).join(",")]);
  const plan=(id,script,params,output,keys)=>{
    const job={id,script,params,output,status:"planned",keys};
    plans.push(job);
    for(const key of keys)data.cases.push({key,job:id,status:"planned"});
  };
  const statesAt=labels=>states.flatMap(s=>labels.map(l=>l+"@"+s.name));
  if(has("layout")){
    plan("layout","layout",[...stateArg,...options(["widths","no-breakpoints","breakpoints","no-shots"])],"layout",
      statesAt(widths.map(x=>sizeDevice(x).name)).map(k=>"layout/"+k));
  }
  if(!local && states.length>1)throw Error("Use a local demo for state changes.");
  if(!local && requested.some(p=>!["layout","shift"].includes(p)))gap("External target. Active checks skipped.");
  if(local && has("interact"))for(const s of states){
    plan("interact-"+s.name,"interact",[...common,...(s.file?["--state",s.file]:[]),...options(["max","max-tab","tab-phones","retry-ms"])],
      "interact",names.map(n=>"interact/"+n+"@"+s.name));
  }
  if(has("shift"))plan("shift","shift",common,"shift",names.flatMap(n=>["new","returning"].map(v=>"shift/"+n+"@"+v)));
  if(local && has("flow")){
    if(!tasks.length)gap("No explicit task outcomes supplied. Function flows untested.");
    for(const t of tasks)plan("flow-"+t.name,"flow",[...common,"--steps",t.file],"flow-"+t.name,
      names.flatMap(n=>t.points.map(p=>"flow/"+n+"@"+t.name+"/"+p)));
  }
  const review=all.slice(4).filter(has);
  if(local && review.length){
    const motion=review.includes("motion") && tasks.length && typeof a.watch==="string";
    if(review.includes("motion") && !motion)gap("Missing motion task or watched selector.");
    const passes=review.filter(p=>p!=="motion"||motion);
    if(passes.length)plan("review","review",[...common,...stateArg,"--passes",passes.join(","),...options(["max-tab"]),
      ...(motion?["--watch",a.watch,"--steps",files.join(",")]:[])],"review",
      passes.flatMap(p=>statesAt(names).flatMap(k=>p==="motion"?tasks.flatMap(t=>t.points.map(v=>p+"/"+k+"/"+t.name+"/"+v)):[p+"/"+k])));
  }
  const checkpoint=()=>save(path.join(out,"audit.json"),data);
  data.jobs=plans;
  checkpoint();
  for(const job of plans){
    const dir=path.join(out,job.id);
    job.status="running";checkpoint();
    console.log("Running",job.id);
    const child=spawnSync(process.execPath,[path.join(HERE,job.script+".mjs"),url,"--out",dir,
      ...options(["hide","assets"]),...job.params],{encoding:"utf8",maxBuffer:32*1024*1024});
    job.exit=child.status;
    job.report=path.join(dir,job.output+".json");
    fs.mkdirSync(dir,{recursive:true});
    fs.writeFileSync(path.join(dir,"console.txt"),[child.stdout,child.stderr,child.error?.message].join("\n"));
    const cases=data.cases.filter(x=>x.job===job.id);
    if(!fs.existsSync(job.report)){
      job.status="blocked";gap(job.id+" produced no report. See console.txt.");
      for(const c of cases)c.status="blocked";
      checkpoint();continue;
    }
    const report=JSON.parse(fs.readFileSync(job.report,"utf8"));
    for(const f of report.findings||[])data.observations.push({job:job.id,id:f.id,check:f.check,path:f.path,at:f.at||f.where,lane:f.lane});
    const mark=(key,status,details={})=>{
      let c=cases.find(x=>x.key===key);
      if(!c){c={job:job.id,key};cases.push(c);data.cases.push(c);}
      Object.assign(c,{status},details);
    };
    if(job.script==="layout"){
      for(const r of report.coverage.filter(x=>x.round===1)){
        const key="layout/"+r.where+(r.where.includes("@")?"":"@default");
        mark(key,!r.assetStatus.ready || r.shots?.complete===false?"partial":"ran",{shots:r.shots?.files?.length||0});
      }
      for(const b of report.blocked)mark("layout/"+b.where+(b.where.includes("@")?"":"@default"),"blocked",{reason:b.reason});
    }
    if(job.script==="interact")for(const [name,r] of Object.entries(report.perDevice)){
      const t=r.taps;
      const partial=t?.remaining || !t?.assetStatus.ready || t?.skipped || r.tab?.end==="limit" || r.tab?.end==="page unavailable";
      mark("interact/"+name+"@"+job.id.slice(9),r.blocked?"blocked":partial?"partial":"ran",
        {inventory:t?.inventory,tapped:t?.tapped,skipped:t?.skipped,remaining:t?.remaining,tabStops:r.tab?.stops,tabEnd:r.tab?.end});
    }
    if(job.script==="shift")for(const c of cases){
      const loads=report.loads.filter(l=>"shift/"+l.device+"@"+l.visit===c.key);
      mark(c.key,loads.length===2 && loads.every(l=>l.assetStatus.ready)?"ran":"partial");
    }
    if(job.script==="flow")for(const c of cases){
      const rows=report.results.filter(x=>"flow/"+x.device+"@"+report.name+"/"+x.variant===c.key);
      const failure=report.failures.find(x=>"flow/"+x.device+"@"+report.name+"/"+x.variant===c.key);
      mark(c.key,rows.length!==2 || failure?.blocked?"blocked":failure?"failed":rows.every(x=>x.assetStatus.ready)?"ran":"partial",
        {repeated:failure?.reproduced,problems:failure?.problems});
    }
    if(job.script==="review")for(const r of report.coverage){
      const blocked=report.blocked.some(b=>b.where===r.where && !b.pass);
      for(const p of report.passes){
        if(p!=="motion"){
          const partial=!r.assetStatus?.ready || !r.shots?.complete || p==="states" &&
            (r.focusEnd==="limit" || r.hover?.some(x=>x.blocked) || !r.spacing?.assetStatus.ready);
          mark(p+"/"+r.where,blocked?"blocked":partial?"partial":"ran",{uncertainColours:p==="states"?r.uncertain?.length:undefined});
        } else for(const task of r.tasks){
          const index=Number(task.name.split("-")[0])-1, t=tasks[index];
          const variant=task.name.slice((index+1+"-"+t.name+"-").length);
          mark("motion/"+r.where+"/"+t.name+"/"+variant,task.attempts.some(x=>x.blocked)?"blocked":
            task.attempts.every(x=>x.assetStatus.ready)?"ran":"partial");
        }
      }
    }
    for(const c of cases)if(c.status==="planned")c.status="blocked";
    job.status=cases.some(c=>c.status==="blocked")?"blocked":child.status?"attention":"finished";
    if(job.status==="blocked" || child.status!==0 && !(child.status===1 && job.script==="flow"))gap(job.id+" incomplete. Inspect the job report.");
    checkpoint();
  }
  const ran=data.cases.filter(c=>["ran","failed"].includes(c.status));
  const current=new Set(ran.map(c=>c.key));
  data.lost=previous?.cases.filter(c=>["ran","failed"].includes(c.status)&&!current.has(c.key)).map(c=>c.key)||[];
  if(previous){
    data.changedInputs=data.inputs.filter(i=>!previous.inputs?.some(p=>path.basename(i.file)===path.basename(p.file)&&p.hash===i.hash)).map(i=>i.file);
    if(data.changedInputs.length || ["hide","assets","watch"].some(k=>JSON.stringify(previous[k])!==JSON.stringify(data[k])))
      gap("Inputs or inspection settings changed. Compare affected cases manually.");
  }
  if(!plans.length)gap("No applicable jobs.");
  const failed=ran.filter(x=>x.status==="failed");
  data.partial=!!(data.gaps.length || data.lost.length || ran.length!==data.cases.length);
  data.summary={planned:data.cases.length,ran:ran.length,failed:failed.length,lost:data.lost.length,observations:data.observations.length};
  data.finished=new Date().toISOString();
  checkpoint();
  const lines=["# Design audit evidence","",data.partial?"Coverage incomplete.":"Planned automated passes ran.",
    ran.length+" of "+data.cases.length+" cases ran. "+failed.length+" failed task cases. "+data.lost.length+" earlier cases missing.",
    data.observations.length+" observations need review. No final verdict until screenshots and repeat evidence are checked.",
    "","## Gaps",...data.gaps.map(x=>"- "+x),...data.lost.map(x=>"- Earlier case missing — "+x),
    ...data.cases.filter(c=>["blocked","partial","failed"].includes(c.status)).map(c=>"- "+c.status+" — "+c.key),
    "","## Evidence",...plans.map(j=>"- ["+j.id+"]("+j.id+"/"+(fs.existsSync(j.report)?j.output+".json":"console.txt")+") — "+j.status)];
  fs.writeFileSync(path.join(out,"EVIDENCE.md"),lines.join("\n")+"\n");
  console.log(data.summary,out);
  if(data.partial)process.exitCode=3;
  else if(failed.length)process.exitCode=1;
}
try{run();}catch(e){console.error(e.message);process.exitCode=3;}
