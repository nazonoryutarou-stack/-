// Local translation in a dedicated worker; model files fetched once and cached by Transformers.js.
let translator=null,loadedProfile=null;
const profiles={m2m:{model:"Xenova/m2m100_418M",lang:{ko:"ko",en:"en",zh:"zh",ja:"ja"},target:"ja"},nllb:{model:"Xenova/nllb-200-distilled-600M",lang:{ko:"kor_Hang",en:"eng_Latn",zh:"zho_Hans",ja:"jpn_Jpan"},target:"jpn_Jpan"}};
const threads=self.crossOriginIsolated?Math.min(4,navigator.hardwareConcurrency||2):1;
const cache=new Map();
// Normalize only established spelling variants; keep the original ASR text in the UI.
function normalizeKorean(text){
 const pairs=[["조선로동당","조선노동당"],["로동신문","노동신문"],["로동자","노동자"],["로동계급","노동계급"],["로동당","노동당"],["로동","노동"],["녀성","여성"],["녀자","여자"],["력사","역사"],["량심","양심"],["리론","이론"],["리해","이해"],["련합","연합"],["련속","연속"],["령도","영도"],["령역","영역"],["렬차","열차"],["래일","내일"],["랭동","냉동"],["료리","요리"],["류학생","유학생"]];
 for(const [a,b] of pairs)text=text.replaceAll(a,b);
 return text;
}
function normalizeInput(text,lang){text=text.normalize("NFC").replace(/\s+/g," ").trim();return lang==="ko"?normalizeKorean(text):text;}
function generationBudget(text){
  const n=Array.from(text.replace(/\s/g,"")).length;
  return Math.min(120,Math.max(16,Math.ceil(n*1.2)+12));
}
function invalidTranslation(source,text){
  const chars=Array.from(text.replace(/[\s\p{P}\p{S}]/gu,""));
  if(!chars.length)return "空の翻訳";
  if(/[\p{Script=Hangul}]/u.test(source)&&!/[\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Han}]/u.test(text))return "日本語になっていない";
  if(Array.from(text.matchAll(/\p{Script=Hangul}/gu)).length>Math.max(3,chars.length*0.25))return "朝鮮語が多く残っている";
  if(chars.length>Math.max(48,Array.from(source.replace(/\s/g,"")).length*3+16))return "不自然に長い翻訳";
  for(let width=2;width<=Math.min(24,Math.floor(chars.length/3));width++){
    for(let i=0;i+3*width<=chars.length;i++){
      const phrase=chars.slice(i,i+width).join("");
      if(phrase===chars.slice(i+width,i+2*width).join("")&&phrase===chars.slice(i+2*width,i+3*width).join(""))return "反復生成";
    }
  }
  return "";
}

async function load(profile){
  if(translator&&loadedProfile===profile)return translator;
  if(translator){await translator.dispose();translator=null;loadedProfile=null;}
  const config=profiles[profile];
  if(!config)throw Error("Unknown translation model");
  const {pipeline,env}=await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1");
  env.allowLocalModels=false;
  env.useBrowserCache=true;
  env.backends.onnx.wasm.numThreads=threads;
  translator=await pipeline("translation",config.model,{device:"wasm",dtype:"q8",progress_callback:p=>{
    if(p.status==="progress")self.postMessage({type:"progress",file:p.file||"",percent:Math.round(p.progress||0)});
    else if(p.status==="ready")self.postMessage({type:"ready"});
  }});
  loadedProfile=profile;
  return translator;
}
self.onmessage=async({data:d})=>{
  try{
    const profile=d.profile||"m2m",config=profiles[profile];
    if(profile==="native"){
      const start=performance.now();
      const response=await fetch("/api/mt/translate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text:d.text,lang:d.lang,context:d.context||""}),signal:AbortSignal.timeout(40000)});
      const data=await response.json();
      if(!response.ok)throw Error(data.error||"Native translation failed");
      const reason=d.lang==="ja"?"":invalidTranslation(d.text,data.text);
      if(reason){self.postMessage({type:"rejected",id:d.id,reason,threads:0,profile,ms:Math.round(performance.now()-start)});return;}
      self.postMessage({type:"result",id:d.id,text:data.text,threads:0,profile,ms:Math.round(performance.now()-start),timings:data.timings,cached:data.cached});return;
    }
    if(!config)throw Error("Unknown translation model");
    if(d.type==="load"){await load(profile);self.postMessage({type:"ready",id:d.id,threads,profile});return;}
    if(!config.lang[d.lang])throw Error("翻訳には朝鮮語・英語・中国語・日本語の明示指定が必要です");
    const input=normalizeInput(d.text,d.lang);
    const start=performance.now(),key=profile+"\n"+d.lang+"\n"+input;
    let text=cache.get(key);
    if(text===undefined){
      text=d.lang==="ja"?d.text:(await (await load(profile))(input,{src_lang:config.lang[d.lang],tgt_lang:config.target,max_new_tokens:generationBudget(input),num_beams:1,do_sample:false,no_repeat_ngram_size:3,repetition_penalty:1.08}))[0].translation_text;
      text=String(text||"").trim();
      const reason=d.lang==="ja"?"":invalidTranslation(d.text,text);
      if(reason){self.postMessage({type:"rejected",id:d.id,reason,threads,ms:Math.round(performance.now()-start)});return;}
      if(text){cache.set(key,text);if(cache.size>256)cache.delete(cache.keys().next().value);}
    }
    self.postMessage({type:"result",id:d.id,text,threads,profile,ms:Math.round(performance.now()-start)});
  }catch(e){self.postMessage({type:"error",id:d.id,error:String(e.message||e)});}
};