'use strict';
(()=>{
 const el=id=>document.getElementById(id); let entries=[],filter='すべて',mediaURL=null,subURL=null,mediaType='';
 const cinema=el('cinema');
 function closeCinema(){el('cinemaFrame').replaceChildren();if(cinema.open)cinema.close()}
 el('cinemaClose').onclick=closeCinema;
 cinema.addEventListener('close',()=>el('cinemaFrame').replaceChildren());
 function watch(r){if(!/^[A-Za-z0-9_-]{11}$/.test(r.youtube||''))return;
   stop();el('localPlayer').pause();el('cinemaTitle').textContent=r.title;
   el('cinemaInfo').textContent=[r.original,r.year,r.subtitle||'字幕情報なし'].filter(Boolean).join(' / ');
   el('cinemaRights').textContent='出典：'+r.watchSource+'　権利：'+r.rights;
   el('cinemaSource').href='https://www.youtube.com/watch?v='+r.youtube;
   const iframe=document.createElement('iframe');iframe.title=r.title+' — YouTube';iframe.src='https://www.youtube-nocookie.com/embed/'+r.youtube+'?playsinline=1&rel=0';iframe.allow='encrypted-media; fullscreen; picture-in-picture';iframe.allowFullscreen=true;iframe.referrerPolicy='strict-origin-when-cross-origin';
   el('cinemaFrame').replaceChildren(iframe);if(!cinema.open)cinema.showModal();
 }
 const categories=['すべて','映画','アニメ','音楽','放送記録','記録映画'];
 const favorites=()=>{const a=get('archive.saved',[]);return Array.isArray(a)?a:[]};
 const store=a=>set('archive.saved',a);
 const make=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e};
 function tab(name){closeCinema();for(const b of document.querySelectorAll('[data-tab]'))b.setAttribute('aria-pressed',String(b.dataset.tab===name));for(const t of ['live','archive','library'])el(t+'Panel').hidden=t!==name; if(name==='live')el('localPlayer').pause();if(name==='library')drawSaved();window.scrollTo(0,0)}
 document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));
 function card(r){const a=make('article','entry');a.append(make('div','tag',r.category+' / '+(r.year||'年代未設定')+' / '+({work:'作品',collection:'資料集',reference:'目録'}[r.kind])),make('h3','',r.title),make('div','original',r.original),make('p','',r.description),make('div','source',r.source+' · 権利：'+r.rights));const row=make('div','row'),link=make('a','',r.kind==='reference'?'目録を開く ↗':'公開元を開く ↗');link.href=r.url;link.target='_blank';link.rel='noopener noreferrer';const b=make('button','control',favorites().includes(r.id)?'保存済':'保存');b.setAttribute('aria-pressed',String(favorites().includes(r.id)));b.onclick=()=>{let ids=favorites();store(ids.includes(r.id)?ids.filter(i=>i!==r.id):[...ids,r.id]);draw();drawSaved()};if(r.youtube){const w=make('button','watchbutton','▶ 館内で上映');w.onclick=()=>watch(r);row.append(w)}row.append(link,b);a.append(row);return a}
 const norm=s=>String(s??'').normalize('NFKC').toLowerCase();
 function draw(){const words=norm(el('query').value).trim().split(/\s+/).filter(Boolean);let list=entries.filter(r=>(filter==='すべて'||r.category===filter)&&(!el('watchOnly').checked||Boolean(r.youtube))&&words.every(w=>norm([r.title,r.original,r.year,r.description,r.source].join(' ')).includes(w)));if(el('sort').value!=='default'){const d=el('sort').value==='old'?1:-1;list.sort((a,b)=>a.year==null?b.year==null?0:1:b.year==null?-1:d*(a.year-b.year))}el('count').textContent=list.length+' 件';el('results').replaceChildren(...(list.length?list.map(card):[make('p','empty','該当する資料がありません。')]))}
 function drawSaved(){const list=entries.filter(r=>favorites().includes(r.id));el('saved').replaceChildren(...(list.length?list.map(card):[make('p','empty','資料館で「保存」を押すと、ここに表示されます。')]))}
 for(const c of categories){const b=make('button','',c);b.setAttribute('aria-pressed',String(c===filter));b.onclick=()=>{filter=c;for(const x of el('filters').children)x.setAttribute('aria-pressed',String(x.textContent===c));draw()};el('filters').append(b)}
 el('watchOnly').onchange=draw;el('query').oninput=draw;el('sort').onchange=draw;
 fetch('catalog.json?v=6').then(r=>{if(!r.ok)throw Error(r.status);return r.json()}).then(data=>{entries=data;draw();drawSaved()}).catch(()=>{el('count').textContent='目録の読み込みに失敗しました。再起動してください。'});
 const player=el('localPlayer');
 function clearSub(){for(const t of player.querySelectorAll('track'))t.remove();if(subURL)URL.revokeObjectURL(subURL);subURL=null;el('localSub').value='';el('subStatus').textContent=''}
 function closeMedia(){player.pause();player.removeAttribute('src');clearSub();player.load();if(mediaURL)URL.revokeObjectURL(mediaURL);mediaURL=null;player.hidden=true;el('localMedia').value='';el('localName').textContent='ファイル未選択';el('localClose').disabled=true;el('localSub').disabled=true}
 el('localMedia').onchange=()=>{const f=el('localMedia').files[0];if(!f)return;closeMedia();stop();mediaURL=URL.createObjectURL(f);player.src=mediaURL;player.hidden=false;el('localName').textContent=f.name;el('localClose').disabled=false;el('localSub').disabled=false;player.play().catch(()=>{})};
 player.onplay=()=>{if(!el('stop').disabled)stop()};player.onerror=()=>{if(mediaURL)el('localName').textContent='再生できない形式です。MP4・WebM・MP3などをお試しください。'};
 el('localClose').onclick=closeMedia;
 el('localSub').onchange=async()=>{const f=el('localSub').files[0],target=mediaURL;if(!f||!target)return;try{let s=(await f.text()).replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n');if(target!==mediaURL)return;clearSub();if(/\.srt$/i.test(f.name)){s='WEBVTT\n\n'+s.replace(/(\d{2}:\d{2}:\d{2}),(\d{3})/g,'$1.$2')}if(!/^WEBVTT(?:\s|$)/.test(s))throw Error('invalid subtitle');subURL=URL.createObjectURL(new Blob([s],{type:'text/vtt'}));const track=document.createElement('track');track.kind='subtitles';track.label='読み込んだ字幕';track.srclang='ja';track.src=subURL;track.default=true;player.append(track);track.track.mode='showing';el('subStatus').textContent='字幕を読み込みました：'+f.name}catch{el('subStatus').textContent='字幕を読み込めませんでした。UTF-8のSRT/VTTを使用してください。'}};
})();
