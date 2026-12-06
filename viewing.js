'use strict';
(()=>{
 const screen=document.getElementById('screen'), exit=document.getElementById('liveExit'), video=document.getElementById('video'), full=document.getElementById('liveFull');
 function closeFocus(){screen.classList.remove('focusScreen');document.body.classList.remove('focusViewing');exit.hidden=true}
 window.chollimaFullscreen=async element=>{
  if(document.fullscreenElement){await document.exitFullscreen();return}
  if(element===screen&&screen.classList.contains('radio'))return;
  try{if(element.requestFullscreen){await element.requestFullscreen();return}}catch{}
  if(element===screen){screen.classList.add('focusScreen');document.body.classList.add('focusViewing');exit.hidden=false}
  else{const d=document.getElementById('cinema');d.classList.toggle('cinemaExpanded')}
 };
 full.onclick=()=>window.chollimaFullscreen(screen);
 exit.onclick=()=>{if(document.fullscreenElement)document.exitFullscreen().catch(()=>{});closeFocus()};
 document.addEventListener('fullscreenchange',()=>{exit.hidden=document.fullscreenElement!==screen&&!screen.classList.contains('focusScreen')});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')closeFocus()});
 document.querySelectorAll('[data-tab]').forEach(b=>b.addEventListener('click',closeFocus));
 const sync=()=>{full.disabled=screen.classList.contains('radio')||video.hidden;if(full.disabled&&screen.classList.contains('focusScreen'))closeFocus()};
 new MutationObserver(sync).observe(screen,{attributes:true,subtree:true,attributeFilter:['class','hidden']});
 sync();
})();
