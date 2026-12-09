(()=>{
"use strict";
const by=id=>document.getElementById(id);
const button=by("asrToggle"),language=by("asrLanguage"),engine=by("asrEngine"),status=by("asrStatus"),caption=by("asrCaption"),history=by("asrHistory"),mode=by("asrTranslate"),jp=by("asrJapanese"),ts=by("asrTranslationStatus"),topic=by("asrTopic"),digest=by("asrDigest");
const fast=window.crossOriginIsolated===true;
by("asrFastLink").textContent=fast?"通常モードへ":"高速翻訳モードへ";by("asrFastLink").href=fast?"/":"/?fast=1";
let session=null,busy=false,after=0,source=null,polling=false,worker=null,job=null,buffer=[],pending=[],epoch=0,nextId=0,failed=false,skipped=0,flushTimer=null,rawWindow=[],translated=[],audioEnd=0,lastSeen=0,asrMetrics="";
// Overlay is independent of the browser's native video controls and survives screen fullscreen.
const screen=by("screen"),video=by("video"),overlay=document.createElement("div"),overlayText=document.createElement("span"),overlayNote=document.createElement("small");
overlay.id="asrScreenCaption";overlay.hidden=true;overlay.setAttribute("aria-hidden","true");
overlay.append(overlayText,overlayNote);screen.append(overlay);
const overlayStyle=document.createElement("style");
overlayStyle.textContent="#asrScreenCaption{position:absolute;left:5%;right:5%;bottom:8%;z-index:1;pointer-events:none;text-align:center;line-height:1.4;color:white;overflow-wrap:anywhere;font-size:clamp(13px,3.2vw,24px);font-weight:650;text-shadow:0 1px 3px black}#asrScreenCaption[hidden]{display:none}#asrScreenCaption span{background:#000d;padding:.12em .35em;box-decoration-break:clone;-webkit-box-decoration-break:clone}#asrScreenCaption small{display:block;width:max-content;max-width:100%;margin:4px auto 0;padding:1px 5px;background:#000b;font-size:10px;font-weight:400}#screen:has(#tvControls:not([hidden])) #asrScreenCaption{bottom:65px}#screen:fullscreen #asrScreenCaption,#screen.focusScreen #asrScreenCaption{font-size:clamp(16px,3.5vmin,36px);bottom:max(8%,env(safe-area-inset-bottom))}#screen:fullscreen:has(#tvControls:not([hidden])) #asrScreenCaption,#screen.focusScreen:has(#tvControls:not([hidden])) #asrScreenCaption{bottom:calc(65px + env(safe-area-inset-bottom))}";
document.head.append(overlayStyle);
const overlayToggle=document.createElement("button");
overlayToggle.type="button";overlayToggle.className="control";overlayToggle.title="テレビ画面の字幕を切り替え（音声受信は別系統）";
let overlayEnabled=true;
try{overlayEnabled=localStorage.getItem("chollima.asr.overlay")!=="off"}catch{}
function updateOverlayToggle(){overlayToggle.textContent=overlayEnabled?"画面字幕 ON":"画面字幕 OFF";overlayToggle.setAttribute("aria-pressed",String(overlayEnabled))}
overlayToggle.onclick=()=>{overlayEnabled=!overlayEnabled;try{localStorage.setItem("chollima.asr.overlay",overlayEnabled?"on":"off")}catch{}updateOverlayToggle();renderOverlay()};
mode.after(overlayToggle);updateOverlayToggle();
const profile=document.createElement("select");
profile.setAttribute("aria-label","翻訳モデル");
for(const [value,label] of [["m2m","標準 M2M100"],["nllb","比較 NLLB（非商用・約900MB）"],["native","ネイティブ Hy-MT（試験）"]]){
 const opt=document.createElement("option");opt.value=value;opt.textContent=label;profile.append(opt);
}
profile.style.cssText=mode.style.cssText;
mode.after(profile);
try{const saved=localStorage.getItem("chollima.mt.profile");if([...profile.options].some(x=>x.value===saved))profile.value=saved;}catch{}
profile.onchange=()=>{try{localStorage.setItem("chollima.mt.profile",profile.value)}catch{}if(worker&&!job){worker.terminate();worker=null;}};
const MAX_WAIT_AUDIO=8;
function trimQueue(queue,end){return queue.filter(x=>end-x.end<=MAX_WAIT_AUDIO).slice(-2);}
function isCurrent(end,latest){return latest-end<=5;}
function selectOverlay(raw,japanese,end,translateOn){
 const original=raw.at(-1),result=japanese.at(-1);
 if(!original||end-original.end>=8)return null;
 if(translateOn&&result&&end-result.end<=8&&original.end-result.end<=5)return {text:result.text,note:"日本語訳 · 別受信"};
 return {text:original.text,note:translateOn?"原文 · 翻訳待ち／未翻訳":"原文 · 別受信"};
}
function renderOverlay(){
 const active=window.chollimaASRSource;
 const valid=overlayEnabled&&session&&source&&active&&active.url===source.url&&active.station===source.station&&!video.hidden&&!video.paused&&!screen.classList.contains("radio");
 const row=valid?selectOverlay(rawWindow,translated,audioEnd,mode.value==="ja"&&!failed):null;
 overlay.hidden=!row;
 overlayText.textContent=row?.text||"";overlayNote.textContent=row?.note||"";
}
for(const name of ["playing","pause","emptied"])video.addEventListener(name,renderOverlay);
new MutationObserver(renderOverlay).observe(video,{attributes:true,attributeFilter:["hidden"]});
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
 epoch++;clearTimeout(flushTimer);flushTimer=null;buffer=[];pending=[];failed=false;skipped=0;rawWindow=[];translated=[];audioEnd=0;lastSeen=0;asrMetrics="";jp.textContent="";ts.textContent="";updateTopic();updateDigest();
 if(worker&&job){worker.terminate();worker=null;}job=null;renderOverlay();
}
function mark(parts,label){for(const x of parts)x.el.textContent="["+fmt(x.start)+"] "+x.text+"（"+label+"）";}
function addHistory(text){const d=document.createElement("div");d.textContent=text;history.append(d);while(history.children.length>240)history.firstElementChild.remove();return d}
function dispatch(){
 if(job||!pending.length||failed)return;
 if(!worker){
   worker=new Worker("translation-worker.js?v=20"+(fast?"&fast=1":""),{type:"module"});
   worker.onmessage=({data:d})=>{
     if(d.type==="progress"){ts.textContent="翻訳モデル準備中: "+d.file+" "+d.percent+"%";return;}
     if(!job||d.id!==job.id)return;
     const done=job;job=null;
     if(done.epoch===epoch){
       if(d.type==="result"&&d.text){
         if(isCurrent(done.end,audioEnd)){jp.textContent=d.text;caption.textContent=done.text;}
         else{jp.textContent="";caption.textContent=rawWindow.at(-1)?.text||"";}
         const first=done.parts[0].el, note=document.createElement("div");
         note.className="asrTranslatedLine";note.textContent="日本語 ["+fmt(done.start)+"–"+fmt(done.end)+"] "+d.text;
         if(first.isConnected)done.parts[done.parts.length-1].el.after(note);
         translated.push({start:done.start,end:done.end,text:d.text});updateDigest();renderOverlay();
         ts.textContent="日本語訳 / "+fmt(done.start)+" / 翻訳 "+(d.ms/1000).toFixed(2)+"秒 / "+(d.profile==="native"?(d.cached?"ネイティブ・キャッシュ":"ネイティブ"):d.threads+"スレッド")+" / 待ち "+((done.started-done.queued)/1000).toFixed(1)+"秒 / 原文との差 "+Math.max(0,audioEnd-done.end).toFixed(1)+"秒"+(skipped?" / 未翻訳 "+skipped+"件":"");
       }else if(d.type==="rejected"||d.type==="result"){
         jp.textContent="";caption.textContent=rawWindow.at(-1)?.text||done.text;mark(done.parts,"翻訳保留");
         ts.textContent="翻訳保留 / "+(d.reason||"空の結果")+" / "+fmt(done.start);
       }else{
         mark(done.parts,"翻訳失敗");fail(d.error||"不明");
       }
     }
     dispatch();
   };
   worker.onerror=e=>{if(job)mark(job.parts,"翻訳失敗");fail(e.message||"起動失敗");};
 }
 const keep=trimQueue(pending,audioEnd);for(const old of pending){if(!keep.includes(old)){skipped+=old.parts.length;mark(old.parts,"未翻訳・遅延抑制");}}pending=keep;
 if(!pending.length)return;
 job=pending.shift();job.started=performance.now();
 if(!jp.textContent)ts.textContent="日本語に翻訳中…";
 worker.postMessage({type:"translate",id:job.id,lang:job.lang,text:job.text,profile:profile.value,context:profile.value==="native"?job.context:""});
}
function fail(message){
 failed=true;jp.textContent="";caption.textContent=rawWindow.at(-1)?.text||"";
 for(const x of pending)mark(x.parts,"未翻訳");mark(buffer,"未翻訳");
 pending=[];buffer=[];clearTimeout(flushTimer);flushTimer=null;job=null;
 ts.textContent="翻訳エラー: "+message+"（原文認識は継続）";
 if(worker)worker.terminate();worker=null;renderOverlay();
}
// Only a contiguous forced cut supplies background; never mix channels or old topics.
function previousContext(rows,start){
 const prev=[...rows].reverse().find(x=>x.end<=start+0.03&&x.start<start);
 return prev&&prev.boundary==="limit"&&start-prev.end<=0.8?Array.from(prev.text).slice(-120).join(""):"";
}
function combine(parts){
 return {id:++nextId,epoch,lang:language.value,parts,start:parts[0].start,end:parts.at(-1).end,queued:parts[0].queued,text:parts.map(x=>x.text).join(" "),context:previousContext(rawWindow,parts[0].start)};
}
function flush(){
 clearTimeout(flushTimer);flushTimer=null;
 if(!buffer.length||failed)return;
 const group=combine(buffer);buffer=[];
 // Merge consecutive waiting groups if bounded, instead of silently throwing them away.
 const prev=pending.at(-1);
 if(prev&&group.start-prev.end<=1.5&&group.end-prev.start<=8&&prev.text.length+group.text.length<=90){
   pending[pending.length-1]=combine([...prev.parts,...group.parts]);
 }else pending.push(group);
 const keep=trimQueue(pending,audioEnd);for(const old of pending){if(!keep.includes(old)){skipped+=old.parts.length;mark(old.parts,"未翻訳・遅延抑制");}}pending=keep;
 dispatch();
}
function translate(s,el,boundary){
 if(mode.value!=="ja"||failed)return;
 if(!["ko","en","zh","ja"].includes(language.value)){ts.textContent="翻訳する場合は認識言語を明示指定";return;}
 if(language.value==="ja"){jp.textContent=s.text;caption.textContent=s.text;translated.push(s);updateDigest();return;}
 if(buffer.length&&(s.start-buffer.at(-1).end>1.2||s.end-buffer[0].start>12||buffer.map(x=>x.text).join(" ").length+s.text.length>150))flush();
 buffer.push({...s,el,queued:performance.now()});clearTimeout(flushTimer);
 // Forced cuts are often incomplete; briefly wait for the continuation.
 if(boundary==="pause"||boundary==="end"||buffer.length>=2)flush();
 else flushTimer=setTimeout(flush,profile.value==="native"?250:650);
}
async function request(path,body){const opts=body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)};const r=await fetch(path,{...opts,signal:AbortSignal.timeout(12000),cache:"no-store"});const d=await r.json();if(!r.ok)throw Error(d.error||r.status);return d}
function refresh(){button.disabled=busy||(!session&&!window.chollimaASRSource);button.textContent=session?"字幕停止":"字幕開始";language.disabled=engine.disabled=mode.disabled=profile.disabled=busy||!!session}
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
 refresh();renderOverlay();if(!session||busy||polling)return;
 const active=window.chollimaASRSource;
 if(!active||active.url!==source.url||active.station!==source.station){await stop();return;}
 polling=true;const id=session;
 try{
   const d=await request("/api/asr/status?id="+encodeURIComponent(id)+"&after="+after);if(session!==id)return;
   for(const r of d.rows){
     after=Math.max(after,r.seq);audioEnd=Math.max(audioEnd,r.audio_end||0);
     if(Number.isFinite(r.queue_seconds)){
       const lost=r.dropped_audio_seconds||0;
       asrMetrics=" / ASR待ち "+r.queue_seconds.toFixed(2)+"秒 / 音声先読み "+(r.buffered_audio_seconds||0).toFixed(1)+"秒"+(lost?" / 認識欠落 "+lost.toFixed(1)+"秒":"");
       if(r.segments?.length)asrMetrics+=" / 認識 "+(r.processing_seconds||0).toFixed(2)+"秒";
     }
     if(r.boundary==="overload"){
       flush();
       addHistory("["+fmt(r.audio_start)+"–"+fmt(r.audio_end)+"] 音声認識が追いつかず一部欠落");
       jp.textContent="";caption.textContent="音声認識の遅延を回復中";
       continue;
     }
     for(const s of r.segments||[]){
       if(!s.text)continue;lastSeen=s.end;rawWindow.push({...s,boundary:r.boundary});
       if(mode.value!=="ja"||failed||!["ko","en","zh","ja"].includes(language.value)||!jp.textContent||!isCurrent(translated.at(-1)?.end??-Infinity,audioEnd)){caption.textContent=s.text;jp.textContent="";}
       const item=addHistory("["+fmt(s.start)+"] "+s.text);
       translate(s,item,r.boundary);
     }
     if(r.boundary==="idle"&&buffer.length&&audioEnd-buffer.at(-1).end>=0.6)flush();
   }
   if(language.value==="ko")updateTopic();else topic.textContent="話題の用語検出は朝鮮語のみ";
   updateDigest();renderOverlay();
   if(d.rows.length&&audioEnd-lastSeen>=8&&!job&&!pending.length&&!buffer.length){jp.textContent="";caption.textContent="音声待機中";}
   status.textContent=({starting:"準備中",running:"認識中",stopped:"停止",error:"エラー"}[d.state]||d.state)+" / "+(d.error||d.record)+asrMetrics;
   if(d.state==="stopped"||d.state==="error"){session=null;source=null;resetTranslation();caption.textContent="字幕停止中";}
 }catch(e){status.textContent="通信エラー: "+e.message;if(/Unknown session/.test(e.message)){session=null;source=null;resetTranslation();}}
 finally{polling=false;refresh();}
}
setInterval(poll,350);refresh();
window.addEventListener("pagehide",()=>{if(session)fetch("/api/asr/stop",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:session}),keepalive:true}).catch(()=>{});});
})();