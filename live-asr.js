(()=>{"use strict";
const by=id=>document.getElementById(id);
const button=by("asrToggle"), language=by("asrLanguage"), engine=by("asrEngine"), status=by("asrStatus"), caption=by("asrCaption"), history=by("asrHistory");
let session=null,busy=false,after=0,source=null,polling=false;
const mode=by("asrTranslate"), jp=by("asrJapanese"), ts=by("asrTranslationStatus");
let worker=null,pending=[],job=null,nextId=0,epoch=0,failed=false,skipped=0;
const fast=window.crossOriginIsolated===true;
by("asrFastLink").textContent=fast?"通常モードへ":"高速翻訳モードへ";by("asrFastLink").href=fast?"/":"/?fast=1";
function resetTranslation(){epoch++;pending=[];failed=false;skipped=0;jp.textContent="";ts.textContent="";if(worker&&job){worker.terminate();worker=null;job=null;}}
function dispatch(){
 if(job||!pending.length||failed)return;
 if(!worker){
   worker=new Worker("translation-worker.js?v=15"+(fast?"&fast=1":""),{type:"module"});
   worker.onmessage=({data:d})=>{
     if(d.type==="progress"){ts.textContent="翻訳モデル準備中: "+d.file+" "+d.percent+"%";return;}
     if(!job||d.id!==job.id)return;
     const done=job;job=null;
     if(done.epoch===epoch){
       if(d.type==="result"){
         if(d.text){jp.textContent=d.text;caption.textContent=done.text;done.el.textContent="["+fmt(done.start)+"] "+done.text+" / "+d.text;ts.textContent="日本語訳 / "+fmt(done.start)+" / 翻訳 "+(d.ms/1000).toFixed(2)+"秒 / "+d.threads+"スレッド"+(skipped?" / 省略 "+skipped+"件":"");}
         else ts.textContent="翻訳結果なし";
       }else if(d.type==="rejected"){jp.textContent="";caption.textContent=done.text;ts.textContent="翻訳保留 / "+d.reason+" / "+fmt(done.start)+" / "+(d.ms/1000).toFixed(2)+"秒";done.el.textContent="["+fmt(done.start)+"] "+done.text+"（翻訳保留）";}else{failed=true;jp.textContent="";caption.textContent=done.text;ts.textContent="翻訳エラー: "+d.error+"（原文認識は継続）";pending=[];worker.terminate();worker=null;}
     }
     dispatch();
   };
   worker.onerror=e=>{failed=true;jp.textContent="";if(job)caption.textContent=job.text;job=null;pending=[];ts.textContent="翻訳エンジン起動失敗: "+(e.message||"不明")+"（原文認識は継続）";worker.terminate();worker=null;};
 }
 job=pending.shift();if(!jp.textContent)ts.textContent="日本語に翻訳中…";
 worker.postMessage({type:"translate",id:job.id,lang:job.lang,text:job.text});
}
function translate(s,el){
 if(mode.value!=="ja"||failed)return;
 if(!["ko","en","zh","ja"].includes(language.value)){ts.textContent="翻訳する場合は認識言語を朝鮮語・英語・中国語・日本語に指定";return;}
 if(language.value==="ja"){jp.textContent=s.text;caption.textContent=s.text;return;}
 pending.push({id:++nextId,epoch,lang:language.value,text:s.text,start:s.start,el});
 if(pending.length>1){skipped+=pending.length-1;pending=pending.slice(-1);}
 dispatch();
}
const fmt=t=>{const ms=Math.max(0,Math.round(t*1000));return [Math.floor(ms/3600000),Math.floor(ms/60000)%60,Math.floor(ms/1000)%60].map(x=>String(x).padStart(2,"0")).join(":")+"."+String(ms%1000).padStart(3,"0")};
async function request(path,body){const opts=body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)};const r=await fetch(path,{...opts,signal:AbortSignal.timeout(12000),cache:"no-store"});const d=await r.json();if(!r.ok)throw Error(d.error||r.status);return d}
function refresh(){button.disabled=busy||(!session&&!window.chollimaASRSource);button.textContent=session?"字幕停止":"字幕開始";language.disabled=engine.disabled=mode.disabled=busy||!!session}
async function stop(){if(!session||busy)return;busy=true;refresh();const id=session;try{const d=await request("/api/asr/stop",{id});status.textContent="停止 / 保存: "+d.record;session=null;source=null;resetTranslation();caption.textContent="字幕停止中"}catch(e){status.textContent="停止失敗: "+e.message}finally{busy=false;refresh()}}
button.onclick=async()=>{if(session){await stop();return}const s=window.chollimaASRSource;if(!s||busy)return;busy=true;refresh();history.replaceChildren();resetTranslation();caption.textContent="音声認識を準備中…";after=0;try{const d=await request("/api/asr/start",{...s,lang:language.value,engine:engine.value});session=d.id;source=s;status.textContent="開始 / "+d.record}catch(e){status.textContent=e.message;caption.textContent="字幕を開始できません"}finally{busy=false;refresh()}};
async function poll(){refresh();if(!session||busy||polling)return;const active=window.chollimaASRSource;if(!active||active.url!==source.url||active.station!==source.station){await stop();return}polling=true;const id=session;try{const d=await request("/api/asr/status?id="+encodeURIComponent(id)+"&after="+after);if(session!==id)return;for(const r of d.rows){after=Math.max(after,r.seq);for(const s of r.segments||[]){if(!s.text)continue;if(mode.value!=="ja"||failed||!["ko","en","zh","ja"].includes(language.value)||!jp.textContent)caption.textContent=s.text;const item=document.createElement("div");item.textContent="["+fmt(s.start)+"] "+s.text;history.append(item);translate(s,item);while(history.children.length>120)history.firstElementChild.remove()}}status.textContent=({starting:"準備中",running:"認識中",stopped:"停止",error:"エラー"}[d.state]||d.state)+" / "+(d.error||d.record);if(d.state==="stopped"||d.state==="error"){session=null;source=null;resetTranslation();caption.textContent="字幕停止中"}}catch(e){status.textContent="通信エラー: "+e.message;if(/Unknown session/.test(e.message)){session=null;source=null}}finally{polling=false;refresh()}}
setInterval(poll,1000);refresh();
window.addEventListener("pagehide",()=>{if(session)fetch("/api/asr/stop",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:session}),keepalive:true}).catch(()=>{})});
})();