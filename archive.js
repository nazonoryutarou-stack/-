'use strict';
(()=>{
 const el=id=>document.getElementById(id); let entries=[],filter='すべて',mediaURL=null,subURL=null,mediaType='';
 const cinema=el('cinema');let screening=null, edition=0;
 const variants=r=>[...(r.youtube?[{type:'youtube',id:r.youtube,label:r.subtitle||'字幕情報なし',source:r.watchSource}]:[]),...(r.editions||[]),...(r.dailymotion?[{type:'dailymotion',id:r.dailymotion,label:'公開元字幕（言語・可否はプレーヤーで確認）',source:'Dailymotion'}]:[]),...(r.media?[{type:'media',url:r.media,label:'公開動画',source:r.source}]:[])].filter(v=>v.type==='media'?/^https:\/\/[^\s]+$/i.test(v.url||''):v.type==='dailymotion'?/^x[a-z0-9]+$/i.test(v.id||''):/^[A-Za-z0-9_-]{11}$/.test(v.id||''));
 let filmHls=null;
 let ytPlayer=null,ytGeneration=0;
 function clearFrame(){ytGeneration++;if(ytPlayer){try{ytPlayer.destroy()}catch{}ytPlayer=null}if(filmHls){filmHls.destroy();filmHls=null}const video=el('cinemaFrame').querySelector('video');if(video){video.pause();video.removeAttribute('src');video.load()}el('cinemaFrame').replaceChildren()}
 function closeCinema(){if(document.fullscreenElement&&cinema.contains(document.fullscreenElement))document.exitFullscreen().catch(()=>{});clearFrame();if(cinema.open)cinema.close();screening=null}
 el('cinemaClose').onclick=closeCinema;
 cinema.addEventListener('close',()=>{clearFrame();screening=null});
 function loadEdition(){if(!screening)return;const list=variants(screening),v=list[edition];if(!v)return;
   el('cinemaInfo').textContent=[screening.original,screening.year,v.label].filter(Boolean).join(' / ');
   el('cinemaRights').textContent='出典：'+(v.source||screening.source)+'　権利：'+screening.rights;
   const type=v.type||'youtube';
   el('cinemaNext').hidden=list.length<2;el('cinemaStatus').textContent='公開版 '+(edition+1)+' / '+list.length;
   clearFrame();
   el('subtitleHelp').textContent=type==='youtube'?'字幕（CC）→ 設定 → 字幕 → 自動翻訳 → 日本語（提供される場合）。':type==='dailymotion'?'字幕はプレーヤーの設定から選択。日本語字幕は未収録。':'動画自体の字幕情報に依存します。';
   if(type==='media'){
      el('cinemaSource').href=v.url;const m=document.createElement('video');m.controls=true;m.playsInline=true;m.preload='metadata';el('cinemaFrame').append(m);
      const load=()=>m.play().catch(()=>{});m.onerror=()=>el('cinemaStatus').textContent='公開動画を再生できません（形式・CORS・配信制限）';
      if(/\.m3u8(?:$|[?#])/i.test(v.url)&&window.Hls?.isSupported()){filmHls=new Hls();filmHls.on(Hls.Events.MANIFEST_PARSED,load);filmHls.on(Hls.Events.ERROR,(_,d)=>{if(d.fatal)el('cinemaStatus').textContent='HLS再生失敗：'+d.details});filmHls.loadSource(v.url);filmHls.attachMedia(m)}else{m.src=v.url;load()}return
   }
   const iframe=document.createElement('iframe');iframe.title=screening.title;iframe.allow='autoplay; encrypted-media; fullscreen; picture-in-picture; web-share';iframe.allowFullscreen=true;iframe.referrerPolicy='strict-origin-when-cross-origin';
   if(type==='dailymotion'){const id=get('dm.player','');el('cinemaSource').href='https://www.dailymotion.com/video/'+v.id;iframe.src=/^[A-Za-z0-9_-]{3,30}$/.test(id)?'https://geo.dailymotion.com/player/'+id+'.html?video='+v.id:'https://www.dailymotion.com/embed/video/'+v.id;if(!id)el('cinemaStatus').textContent+='・旧共有プレーヤー（制限の可能性）'}
   else{el('cinemaSource').href='https://www.youtube.com/watch?v='+v.id;iframe.src='https://www.youtube-nocookie.com/embed/'+v.id+'?playsinline=1&rel=0&autoplay=1&cc_load_policy=1&cc_lang_pref=ja&hl=ja&enablejsapi=1&origin='+encodeURIComponent(location.origin)}
   el('cinemaFrame').append(iframe);
   if(type==='youtube'){
     const token=ytGeneration;
     // Official YouTube IFrame API, loaded only when a video is requested.
     const connect=()=>{if(token!==ytGeneration||!iframe.isConnected||!window.YT?.Player)return;
       try{ytPlayer=new YT.Player(iframe,{events:{onReady:()=>{if(token===ytGeneration)el('cinemaStatus').textContent='再生準備完了'},onStateChange:e=>{if(token!==ytGeneration)return;if(e.data===1)el('cinemaStatus').textContent='上映中';if(e.data===0){el('cinemaStatus').textContent='上映終了';if(screening?.episode)markWatched()}},onError:e=>{if(token!==ytGeneration)return;el('cinemaStatus').textContent='YouTube再生エラー '+e.data+'：別の公開版または公開元を確認してください'}}})}catch{}
     };
     if(window.YT?.Player)connect();else{const old=window.onYouTubeIframeAPIReady;window.onYouTubeIframeAPIReady=()=>{if(typeof old==='function')old();connect()};if(!document.getElementById('ytIframeAPI')){const s=document.createElement('script');s.id='ytIframeAPI';s.src='https://www.youtube.com/iframe_api';document.head.append(s)}}
   }
 }
 el('cinemaRetry').onclick=loadEdition;
 el('cinemaNext').onclick=()=>{if(screening){edition=(edition+1)%variants(screening).length;loadEdition()}};
 el('cinemaFull').onclick=()=>window.chollimaFullscreen(el('cinemaFrame'));
 function markWatched(){if(!screening?.episode)return;const watched=get('series.watched',[]);if(!watched.includes(screening.episode))set('series.watched',[...watched,screening.episode]);el('cinemaMark').textContent='視聴済み ✓';window.dispatchEvent(new Event('chollima-watched'))}
 el('cinemaMark').onclick=markWatched;
 function watch(r){if(!variants(r).length)return;stop();el('localPlayer').pause();screening=r;edition=0;el('cinemaMark').hidden=!r.episode;el('cinemaMark').textContent=get('series.watched',[]).includes(r.episode)?'視聴済み ✓':'視聴済みにする';el('cinemaTitle').textContent=r.title;el('cinemaPrevEp').hidden=!r.episode||r.episode<=1;el('cinemaNextEp').hidden=!r.episode||r.episode>=32;if(!cinema.open)cinema.showModal();loadEdition();}
 window.chollimaWatch=watch;
 const categories=['すべて','映画','アニメ','音楽','放送記録','記録映画'];
 const favorites=()=>{const a=get('archive.saved',[]);return Array.isArray(a)?a:[]};
 const store=a=>set('archive.saved',a);
 const make=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e};
 function tab(name){closeCinema();for(const b of document.querySelectorAll('[data-tab]'))b.setAttribute('aria-pressed',String(b.dataset.tab===name));for(const t of ['live','archive','library','guide','series'])el(t+'Panel').hidden=t!==name; if(name==='live')el('localPlayer').pause();if(name==='library')drawSaved();window.scrollTo(0,0)}
 document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));
 function card(r){const a=make('article','entry');a.append(make('div','tag',r.category+' / '+(r.year||'年代未設定')+' / '+({work:'作品',collection:'資料集',reference:'目録'}[r.kind])),make('h3','',r.title),make('div','original',r.original),make('p','',r.description),make('div','source',r.source+' · 権利：'+r.rights));const row=make('div','row'),link=make('a','',r.kind==='reference'?'目録を開く ↗':'公開元を開く ↗');link.href=r.url;link.target='_blank';link.rel='noopener noreferrer';const b=make('button','control',favorites().includes(r.id)?'保存済':'保存');b.setAttribute('aria-pressed',String(favorites().includes(r.id)));b.onclick=()=>{let ids=favorites();store(ids.includes(r.id)?ids.filter(i=>i!==r.id):[...ids,r.id]);draw();drawSaved()};if(variants(r).length){const w=make('button','watchbutton','▶ 館内で上映');w.onclick=()=>watch(r);row.append(w);a.classList.add('screenable');const h=a.querySelector('h3');const title=make('button','filmTitle',r.title);title.onclick=()=>watch(r);h.replaceChildren(title)}else{row.append(link)}row.append(b);a.append(row);return a}
 const norm=s=>String(s??'').normalize('NFKC').toLowerCase();
 function draw(){const words=norm(el('query').value).trim().split(/\s+/).filter(Boolean);let list=entries.filter(r=>(filter==='すべて'||r.category===filter)&&(!el('watchOnly').checked||Boolean(variants(r).length))&&words.every(w=>norm([r.title,r.original,r.year,r.description,r.source].join(' ')).includes(w)));if(el('sort').value!=='default'){const d=el('sort').value==='old'?1:-1;list.sort((a,b)=>a.year==null?b.year==null?0:1:b.year==null?-1:d*(a.year-b.year))}if(el('sort').value==='default')list.sort((a,b)=>Number(Boolean(variants(b).length))-Number(Boolean(variants(a).length)));el('count').textContent=list.length+' 件';el('results').replaceChildren(...(list.length?list.map(card):[make('p','empty','該当する資料がありません。')]))}
 function drawSaved(){const list=entries.filter(r=>favorites().includes(r.id));el('saved').replaceChildren(...(list.length?list.map(card):[make('p','empty','資料館で「保存」を押すと、ここに表示されます。')]))}
 for(const c of categories){const b=make('button','',c);b.setAttribute('aria-pressed',String(c===filter));b.onclick=()=>{filter=c;for(const x of el('filters').children)x.setAttribute('aria-pressed',String(x.textContent===c));draw()};el('filters').append(b)}
 el('watchOnly').onchange=draw;el('query').oninput=draw;el('sort').onchange=draw;
 fetch('catalog.json?v=9').then(r=>{if(!r.ok)throw Error(r.status);return r.json()}).then(data=>{entries=data;draw();drawSaved()}).catch(()=>{el('count').textContent='目録の読み込みに失敗しました。再起動してください。'});
 const player=el('localPlayer');
 function clearSub(){for(const t of player.querySelectorAll('track'))t.remove();if(subURL)URL.revokeObjectURL(subURL);subURL=null;el('localSub').value='';el('subStatus').textContent=''}
 function closeMedia(){player.pause();player.removeAttribute('src');clearSub();player.load();if(mediaURL)URL.revokeObjectURL(mediaURL);mediaURL=null;player.hidden=true;el('localMedia').value='';el('localName').textContent='ファイル未選択';el('localClose').disabled=true;el('localSub').disabled=true}
 el('localMedia').onchange=()=>{const f=el('localMedia').files[0];if(!f)return;closeMedia();stop();mediaURL=URL.createObjectURL(f);player.src=mediaURL;player.hidden=false;el('localName').textContent=f.name;el('localClose').disabled=false;el('localSub').disabled=false;player.play().catch(()=>{})};
 player.onplay=()=>{if(!el('stop').disabled)stop()};player.onerror=()=>{if(mediaURL)el('localName').textContent='再生できない形式です。MP4・WebM・MP3などをお試しください。'};
 el('localClose').onclick=closeMedia;
 el('localSub').onchange=async()=>{const f=el('localSub').files[0],target=mediaURL;if(!f||!target)return;try{let s=(await f.text()).replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n');if(target!==mediaURL)return;clearSub();if(/\.srt$/i.test(f.name)){s='WEBVTT\n\n'+s.replace(/(\d{2}:\d{2}:\d{2}),(\d{3})/g,'$1.$2')}if(!/^WEBVTT(?:\s|$)/.test(s))throw Error('invalid subtitle');subURL=URL.createObjectURL(new Blob([s],{type:'text/vtt'}));const track=document.createElement('track');track.kind='subtitles';track.label='読み込んだ字幕';track.srclang='ja';track.src=subURL;track.default=true;player.append(track);track.track.mode='showing';el('subStatus').textContent='字幕を読み込みました：'+f.name}catch{el('subStatus').textContent='字幕を読み込めませんでした。UTF-8のSRT/VTTを使用してください。'}};
})();
