// Functions in this file execute inside a fresh page. Each observation needs human review.
export function inspectPage(passes) {
  const rows=[], groups=new Map(), uncertain=[], inventory=[];
  const visible=e=>__um.visible(e);
  const add=(pass,check,e,detail,data={})=>rows.push({pass,check,path:__um.path(e),label:__um.label(e),detail,...data});
  const rgb=s=>s.match(/^rgb\((\d+), (\d+), (\d+)\)$/)?.slice(1).map(Number);
  const lum=c=>c.map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4)
    .reduce((sum,x,i)=>sum+x*[.2126,.7152,.0722][i],0);
  function contrast(e,s) {
    if (e.closest(":disabled,[aria-disabled=true]") || ![...e.childNodes].some(n=>n.nodeType===3 && n.data.trim())) return;
    const fg=rgb(s.color);
    let bg;
    for(let n=e;n;n=n.parentElement){
      const c=getComputedStyle(n);
      if(+c.opacity<1 || c.filter!=="none" || c.mixBlendMode!=="normal")return uncertain.push(__um.path(e));
      if(bg)continue;
      if(c.backgroundImage!=="none")return uncertain.push(__um.path(e));
      if(c.backgroundColor!=="rgba(0, 0, 0, 0)"){
        bg=rgb(c.backgroundColor);
        if(!bg)return uncertain.push(__um.path(e));
      }
    }
    if(!fg || !bg || s.textShadow!=="none")return uncertain.push(__um.path(e));
    const [lo,hi]=[lum(fg),lum(bg)].sort((a,b)=>a-b);
    const ratio=(hi+.05)/(lo+.05), size=parseFloat(s.fontSize);
    const threshold=size>=24 || (+s.fontWeight>=700 && size>=56/3)?3:4.5;
    if(ratio<threshold)add("states","text-contrast",e,"Solid colours give "+ratio.toFixed(2)+":1. Check against "+threshold+":1.",
      {ratio,threshold,fg,bg,size,weight:s.fontWeight});
  }
  const elements=[...document.querySelectorAll("body *")].filter(visible);
  for(const e of elements) {
    const s=getComputedStyle(e), r=e.getBoundingClientRect();
    if(passes.includes("states")){
      contrast(e,s);
      if(e.matches("a[href],button,input,select,textarea,summary,[tabindex],[role=button],[role=tab],[role=radio]")){
        const disabled=e.matches(":disabled,[aria-disabled=true]");
        inventory.push({path:__um.path(e),disabled,width:r.width,height:r.height,
          selected:e.matches(":checked,[aria-pressed=true],[aria-selected=true]"),
          invalid:e.matches("[aria-invalid=true]"),busy:e.matches("[aria-busy=true]")});
        if(!disabled && Math.min(r.width,r.height)<24 && s.display!=="inline")
          add("states","target-size",e,"Check adjacent target spacing and exceptions.",{width:r.width,height:r.height});
      }
    }
    if(passes.includes("slop") && e.matches("h1,h2,h3,h4,[role=heading]")){
      const next=e.nextElementSibling;
      const plain=n=>n.innerText?.trim().replace(/\s+/g," ").toLowerCase();
      if(next && visible(next) && plain(e) && plain(e)===plain(next))
        add("slop","repeated-heading",e,"The next block repeats this heading verbatim.",{peer:__um.path(next)});
    }
    if(!e.classList.length && !e.matches("button,input,li,svg,img,[role]"))continue;
    if(!passes.includes("consistency") || !e.parentElement || /absolute|fixed/.test(s.position))continue;
    const group=[__um.path(e.parentElement),e.tagName,[...e.classList].sort().join("."),e.getAttribute("role"),
      e.matches(":checked,:disabled"),...["selected","pressed","expanded","disabled","current","invalid","checked"].map(k=>e.getAttribute("aria-"+k))].join("|");
    const item={e,values:{font:[s.fontFamily,s.fontSize,s.fontWeight,s.lineHeight].join(" "),radius:s.borderRadius,
      padding:s.padding,gap:s.gap,border:s.borderStyle==="none"?"none":[s.borderWidth,s.borderStyle,s.borderColor].join(" "),color:s.color,
      left:r.left,right:r.right}};
    if(e.matches("img,svg"))item.values.icon=r.width+"x"+r.height;
    if(!groups.has(group))groups.set(group,[]);
    groups.get(group).push(item);
  }
  for(const peers of groups.values()){
    if(peers.length<3)continue;
    const vertical=peers.every(({e},i)=>!i || e.getBoundingClientRect().top>=peers[i-1].e.getBoundingClientRect().bottom-1);
    for(const key of Object.keys(peers[0].values)){
      const edge=key==="left" || key==="right";
      if(edge && !vertical)continue;
      const counts=new Map();
      for(const {values} of peers)counts.set(values[key],(counts.get(values[key])||0)+1);
      const [common,count]=[...counts].sort((a,b)=>b[1]-a[1])[0];
      if(count<=peers.length/2 || count===peers.length)continue;
      const matching=peers.filter(p=>p.values[key]===common).map(p=>__um.path(p.e));
      for(const {e,values} of peers){
        const actual=values[key];
        if(actual===common || edge && Math.abs(actual-common)<=1)continue;
        add("consistency","peer-"+key,e,key+" differs from "+count+" of "+peers.length+" peers.",
          {actual,common,peers:matching,delta:edge?actual-common:undefined});
      }
    }
  }
  return {rows,uncertain,inventory,visibleElements:elements.length};
}

// Compare computed focus styles with the same node at rest, including ancestors and pseudo-elements.
export function prepareFocus(){
  const signature=e=>{
    const styles=[];
    for(let n=e;n && n!==document.body;n=n.parentElement){
      for(const pseudo of [null,"::before","::after"]){
        const s=getComputedStyle(n,pseudo);
        if(pseudo && s.content==="none")continue;
        styles.push([s.outline,s.outlineOffset,s.boxShadow,s.color,s.background,s.border,s.textDecoration,
          s.opacity,s.filter,s.transform,s.content].join("|"));
      }
    }
    return styles.join(";");
  };
  const rest=new WeakMap();
  for(const e of document.querySelectorAll("a[href],button,input,textarea,select,summary,[tabindex],[contenteditable]")){
    if(e!==document.activeElement)rest.set(e,signature(e));
  }
  __um.focusState=()=>{
    const e=document.activeElement;
    if(!e || e===document.body)return null;
    return {path:__um.path(e),label:__um.label(e),visible:__um.visible(e),cover:__um.cover(e),
      changed:rest.has(e)?rest.get(e)!==signature(e):null};
  };
}

export function clipping(){
  return [...document.querySelectorAll("body *")].filter(e=>{
    const s=getComputedStyle(e);
    return __um.visible(e) && /hidden|clip/.test(s.overflow) && e.innerText?.trim() &&
      (e.scrollWidth>e.clientWidth+1 || e.scrollHeight>e.clientHeight+1);
  }).map(e=>({path:__um.path(e),label:__um.label(e),width:e.clientWidth,neededWidth:e.scrollWidth,
       height:e.clientHeight,neededHeight:e.scrollHeight}));
}

export function startTrace(watch){
  const nodes=[...document.querySelectorAll(watch)];
  if(!nodes.length)throw Error("No watched elements at the start of the task");
  const trace=__um.trace={samples:[],removed:[],paths:nodes.map(__um.path)};
  const t0=performance.now();
  function tick(){
    const t=Math.round(performance.now()-t0);
    const boxes=nodes.map((e,i)=>{
      if(!e.isConnected){
        if(!trace.removed.includes(i))trace.removed.push(i);
        return null;
      }
      if(!__um.visible(e))return null;
      const r=e.getBoundingClientRect();
      return [r.x+scrollX,r.y+scrollY,r.width,r.height].map(x=>+x.toFixed(2));
    });
    const overlaps=[];
    for(let i=0;i<boxes.length;i++)for(let j=0;j<i;j++){
      if(!boxes[i]||!boxes[j]||nodes[i].contains(nodes[j])||nodes[j].contains(nodes[i]))continue;
      const [x,y,w,h]=boxes[i], [a,b,c,d]=boxes[j];
      if(Math.min(x+w,a+c)-Math.max(x,a)>1 && Math.min(y+h,b+d)-Math.max(y,b)>1)overlaps.push([j,i]);
    }
    trace.samples.push({t,scrollY,boxes,overlaps,animations:document.getAnimations().length});
    if(t<30000)trace.id=requestAnimationFrame(tick);
    else trace.truncated=true;
  }
  tick();
}
export function finishTrace(){
  const trace=__um.trace;
  cancelAnimationFrame(trace.id);
  return trace;
}
