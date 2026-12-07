// Local translation in a dedicated worker; model files fetched once and cached by Transformers.js.
let translator=null;
const threads=self.crossOriginIsolated?Math.min(4,navigator.hardwareConcurrency||2):1;
const cache=new Map();
const supported={ko:"ko",en:"en",zh:"zh",ja:"ja"};
async function load(){
  if(translator)return translator;
  const {pipeline,env}=await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1");
  env.allowLocalModels=false;
  env.useBrowserCache=true;
  env.backends.onnx.wasm.numThreads=threads;
  translator=await pipeline("translation","Xenova/m2m100_418M",{device:"wasm",dtype:"q8",progress_callback:p=>{
    if(p.status==="progress")self.postMessage({type:"progress",file:p.file||"",percent:Math.round(p.progress||0)});
    else if(p.status==="ready")self.postMessage({type:"ready"});
  }});
  return translator;
}
self.onmessage=async({data:d})=>{
  try{
    if(d.type==="load"){await load();self.postMessage({type:"ready",id:d.id,threads});return;}
    if(!supported[d.lang])throw Error("翻訳には朝鮮語・英語・中国語・日本語の明示指定が必要です");
    const start=performance.now(),key=d.lang+"\n"+d.text;
    let text=cache.get(key);
    if(text===undefined){
      text=d.lang==="ja"?d.text:(await (await load())(d.text,{src_lang:supported[d.lang],tgt_lang:"ja",max_new_tokens:160,num_beams:1}))[0].translation_text;
      text=String(text||"").trim();
      if(text){cache.set(key,text);if(cache.size>256)cache.delete(cache.keys().next().value);}
    }
    self.postMessage({type:"result",id:d.id,text,threads,ms:Math.round(performance.now()-start)});
  }catch(e){self.postMessage({type:"error",id:d.id,error:String(e.message||e)});}
};