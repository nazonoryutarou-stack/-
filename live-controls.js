'use strict';
(()=>{
 const screen=$('screen'), video=$('video'), panel=$('tvControls'), resume=$('tvResume'), mute=$('tvMute'), volume=$('tvVolume'), full=$('tvFull');
 let hideTimer=null;
 const active=()=>!video.hidden&&!screen.classList.contains('radio');
 function syncSound(){mute.textContent=video.muted||video.volume===0?'消音中':'音声';mute.setAttribute('aria-pressed',String(video.muted||video.volume===0));volume.value=String(video.volume)}
 const saved=get('tv.sound',{volume:1,muted:false});try{video.volume=Math.max(0,Math.min(1,Number(saved.volume)||0));video.muted=Boolean(saved.muted)}catch{}
 syncSound();
 function hide(){if(!active()||!video.paused){panel.hidden=true}}
 function reveal(){if(!active())return;panel.hidden=false;resume.hidden=!video.paused;clearTimeout(hideTimer);if(!video.paused)hideTimer=setTimeout(hide,3000)}
 function state(){if(!active()){clearTimeout(hideTimer);panel.hidden=true;return}resume.hidden=!video.paused;if(video.paused)reveal();else if(!panel.hidden){clearTimeout(hideTimer);hideTimer=setTimeout(hide,3000)}}
 video.addEventListener('click',()=>{if(panel.hidden)reveal();else if(!video.paused)hide()});
 video.addEventListener('playing',()=>{resume.hidden=true;reveal()});
 video.addEventListener('pause',state);
 video.addEventListener('volumechange',()=>{syncSound();set('tv.sound',{volume:video.volume,muted:video.muted})});
 resume.onclick=()=>{video.play().catch(()=>{status('再生失敗 / 再接続してください')});reveal()};
 mute.onclick=()=>{video.muted=!video.muted;if(!video.muted&&video.volume===0)video.volume=0.5;reveal()};
 volume.oninput=()=>{try{video.volume=Number(volume.value);video.muted=false}catch{}reveal()};
 full.onclick=()=>{window.chollimaFullscreen(screen);reveal()};
 panel.addEventListener('pointerdown',()=>clearTimeout(hideTimer));
 panel.addEventListener('pointerup',reveal);
 panel.addEventListener('focusin',()=>clearTimeout(hideTimer));
 panel.addEventListener('focusout',reveal);
 document.addEventListener('fullscreenchange',()=>{if(active())reveal()});
 new MutationObserver(state).observe(video,{attributes:true,attributeFilter:['hidden']});
 state();
})();