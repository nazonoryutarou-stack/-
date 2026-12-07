(()=>{
"use strict";
const by=id=>document.getElementById(id);
const button=by("asrToggle"),language=by("asrLanguage"),engine=by("asrEngine"),status=by("asrStatus"),caption=by("asrCaption"),history=by("asrHistory"),mode=by("asrTranslate"),jp=by("asrJapanese"),ts=by("asrTranslationStatus"),topic=by("asrTopic"),digest=by("asrDigest");
const fast=window.crossOriginIsolated===true;
by("asrFastLink").textContent=fast?"通常モードへ":"高速翻訳モードへ";by("asrFastLink").href=fast?"/":"/?fast=1";
let session=null,busy=false,after=0,source=null,polling=false,worker=null,job=null,buffer=[],pending=[],epoch=0,nextId=0,failed=false,skipped=0,flushTimer=null,rawWindow=[],translated=[],audioEnd=0,lastSeen=0;
const fmt=t=>{const ms=Math.max(0,Math.round(t*1000));return [Math.floor(ms/3600000),Math.floor(ms/60000)%60,Math.floor(ms/1000)%60].map(x=>String(x).padStart(2,"0")).join(":")+"."+String(ms%1000).padStart(3,"0")};
const terms=[
 ["縮地法",/축지법|축지술/],["行軍",/행군/],["移動速度・時間短縮",/이동속도|행군속도|시간을(?:대폭)?단축|시간단축/],
 ["軍事・軍人",/군인|군대|최고사령관|군사훈련/],["金日成",/김일성/],["金正日",/김정일/],["金正恩",/김정은/],
 ["朝鮮労働党",/조선로동당|조선노동당/],["経済・生産",/경제발전|생산계획|공장|생산량/],
 ["農業",/농업|농사|농장|수확/],["教育",/학교|교육|학생/],["科学技術",/과학기술|연구소/],
 ["音楽・歌",/음악|노래|악단|가요/],["天気",/날씨|기상예보|기온/]
];
function updateTopic(){
 rawWindow=rawWindow.filter(x=>x.end>=audioEnd-60).slice(-40);
 const matches=[];
 for(const [label,rx] of terms){
   const hit=[...rawWindow].reverse().find(x=>rx.test(x.text.replace(/\s+/g,"")));
   if(hit)matches.push({label,hit});
 }
 matches.sort((a,b)=>b.hit.end-a.hit.end);
 topic.replaceChildren();
 if(!matches.length){topic.textContent="話題を特定できる用語はまだありません。";return;}
 for(const {label,hit} of matches.slice(0,4)){
   const d=document.createElement("div");d.textContent=label+" ["+fmt(hit.start)+"] "+hit.text;topic.append(d);
 }
}
function updateDigest(){
 translated=translated.filter(x=>x.end>=audioEnd-60).slice(-3);
 digest.replaceChildren();
 if(!translated.length){digest.textContent="日本語訳の蓄積待ち";return;}
 for(const x of translated){const d=document.createElement("div");d.textContent="["+fmt(x.start)+"] "+x.text;digest.append(d);}
}
function resetTranslation(){
 epoch++;clearTimeout(flushTimer);flushTimer=null;buffer=[];pending=[];failed=false;skipped=0;rawWindow=[];translated=[];audioEnd=0;lastSeen=0;jp.textContent="";ts.textContent="";updateTopic();updateDigest();
 if(worker&&job){worker.terminate();worker=null;}job=null;
}
function mark(parts,label){for(const x of parts)x.el.textContent="["+fmt(x.start)+"] "+x.text+"（"+label+"）";}
function addHistory(text){const d=document.createElement("div");d.textContent=text;history.append(d);while(history.children.length>240)history.firstElementChild.remove();return d}
function dispatch(){
 if(job||!pending.length||failed)return;
 if(!worker){
   worker=new Worker("translation-worker.js?v=16"+(fast?"&fast=1":""),{type:"module"});
   worker.onmessage=({data:d})=>{
     if(d.type==="progress"){ts.textContent="翻訳モデル準備中: "+d.file+" "+d.percent+"%";return;}
     if(!job||d.id!==job.id)return;
     const done=job;job=null;
     if(done.epoch===epoch){
       if(d.type==="result"&&d.text){
         jp.textContent=d.text;caption.textContent=done.text;
         const first=done.parts[0].el, note=document.createElement("div");
         note.className="asrTranslatedLine";note.textContent="日本語 ["+fmt(done.start)+"–"+fmt(done.end)+"] "+d.text;
         if(first.isConnected)done.parts[done.parts.length-1].el.after(note);
         translated.push({start:done.start,end:done.end,text:d.text});updateDigest();
         ts.textContent="日本語訳 / "+fmt(done.start)+" / 翻訳 "+(d.ms/1000).toFixed(2)+"秒 / "+d.threads+"スレッド / 原文との差 "+Math.max(0,audioEnd-done.end).toFixed(1)+"秒"+(skipped?" / 未翻訳 "+skipped+"件":"");
       }else if(d.type==="rejected"||d.type==="result"){
         jp.textContent="";caption.textContent=done.text;mark(done.parts,"翻訳保留");
         ts.textContent="翻訳保留 / "+(d.reason||"空の結果")+" / "+fmt(done.start);
       }else{
         mark(done.parts,"翻訳失敗");fail(d.error||"不明");
       }
     }
     dispatch();
   };
   worker.onerror=e=>{if(job)mark(job.parts,"翻訳失敗");fail(e.message||"起動失敗");};
 }
 job=pending.shift();
 if(!jp.textContent)ts.textContent="日本語に翻訳中…";
 worker.postMessage({type:"translate",id:job.id,lang:job.lang,text:job.text});
}
function fail(message){
 failed=true;jp.textContent="";caption.textContent=rawWindow.at(-1)?.text||"";
 for(const x of pending)mark(x.parts,"未翻訳");mark(buffer,"未翻訳");
 pending=[];buffer=[];clearTimeout(flushTimer);flushTimer=null;job=null;
 ts.textContent="翻訳エラー: "+message+"（原文認識は継続）";
 if(worker)worker.terminate();worker=null;
}
function combine(parts){
 return {id:++nextId,epoch,lang:language.value,parts,start:parts[0].start,end:parts.at(-1).end,text:parts.map(x=>x.text).join(" ")};
}
function flush(){
 clearTimeout(flushTimer);flushTimer=null;
 if(!buffer.length||failed)return;
 const group=combine(buffer);buffer=[];
 // Merge consecutive waiting groups if bounded, instead of silently throwing them away.
 const prev=pending.at(-1);
 if(prev&&group.start-prev.end<=1.5&&group.end-prev.start<=14&&prev.text.length+group.text.length<=150){
   pending[pending.length-1]=combine([...prev.parts,...group.parts]);
 }else pending.push(group);
 while(pending.length>4){const old=pending.shift();skipped+=old.parts.length;mark(old.parts,"未翻訳・処理待ち超過");}
 dispatch();
}
function translate(s,el,boundary){
 if(mode.value!=="ja"||failed)return;
 if(!["ko","en","zh","ja"].includes(language.value)){ts.textContent="翻訳する場合は認識言語を明示指定";return;}
 if(language.value==="ja"){jp.textContent=s.text;caption.textContent=s.text;translated.push(s);updateDigest();return;}
 if(buffer.length&&(s.start-buffer.at(-1).end>1.2||s.end-buffer[0].start>12||buffer.map(x=>x.text).join(" ").length+s.text.length>150))flush();
 buffer.push({...s,el});clearTimeout(flushTimer);
 // Forced cuts are often incomplete; briefly wait for the continuation.
 if(boundary==="pause"||boundary==="end"||buffer.length>=2)flush();
 else flushTimer=setTimeout(flush,1800);
}
async function request(path,body){const opts=body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)};const r=await fetch(path,{...opts,signal:AbortSignal.timeout(12000),cache:"no-store"});const d=await r.json();if(!r.ok)throw Error(d.error||r.status);return d}
function refresh(){button.disabled=busy||(!session&&!window.chollimaASRSource);button.textContent=session?"字幕停止":"字幕開始";language.disabled=engine.disabled=mode.disabled=busy||!!session}
async function stop(){
 if(!session||busy)return;busy=true;refresh();
 try{const d=await request("/api/asr/stop",{id:session});status.textContent="停止 / 保存: "+d.record;session=null;source=null;resetTranslation();caption.textContent="字幕停止中";}
 catch(e){status.textContent="停止失敗: "+e.message;}finally{busy=false;refresh();}
}
button.onclick=async()=>{
 if(session){await stop();return;}const s=window.chollimaASRSource;if(!s||busy)return;
 busy=true;refresh();history.replaceChildren();resetTranslation();caption.textContent="音声認識を準備中…";after=0;
 try{const d=await request("/api/asr/start",{...s,lang:language.value,engine:engine.value});session=d.id;source=s;status.textContent="開始 / "+d.record;}
 catch(e){status.textContent=e.message;caption.textContent="字幕を開始できません";}finally{busy=false;refresh();}
};
async function poll(){
 refresh();if(!session||busy||polling)return;
 const active=window.chollimaASRSource;
 if(!active||active.url!==source.url||active.station!==source.station){await stop();return;}
 polling=true;const id=session;
 try{
   const d=await request("/api/asr/status?id="+encodeURIComponent(id)+"&after="+after);if(session!==id)return;
   for(const r of d.rows){
     after=Math.max(after,r.seq);audioEnd=Math.max(audioEnd,r.audio_end||0);
     for(const s of r.segments||[]){
       if(!s.text)continue;lastSeen=s.end;rawWindow.push(s);
       if(mode.value!=="ja"||failed||!["ko","en","zh","ja"].includes(language.value)||!jp.textContent)caption.textContent=s.text;
       const item=addHistory("["+fmt(s.start)+"] "+s.text);
       translate(s,item,r.boundary);
     }
     if(r.boundary==="idle"&&buffer.length&&audioEnd-buffer.at(-1).end>=0.6)flush();
   }
   if(language.value==="ko")updateTopic();else topic.textContent="話題の用語検出は朝鮮語のみ";
   updateDigest();
   if(d.rows.length&&audioEnd-lastSeen>=8&&!job&&!pending.length&&!buffer.length){jp.textContent="";caption.textContent="音声待機中";}
   status.textContent=({starting:"準備中",running:"認識中",stopped:"停止",error:"エラー"}[d.state]||d.state)+" / "+(d.error||d.record);
   if(d.state==="stopped"||d.state==="error"){session=null;source=null;resetTranslation();caption.textContent="字幕停止中";}
 }catch(e){status.textContent="通信エラー: "+e.message;if(/Unknown session/.test(e.message)){session=null;source=null;resetTranslation();}}
 finally{polling=false;refresh();}
}
setInterval(poll,750);refresh();
window.addEventListener("pagehide",()=>{if(session)fetch("/api/asr/stop",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:session}),keepalive:true}).catch(()=>{});});
})();