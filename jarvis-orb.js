(() => {
  const orb = document.getElementById('orb');
  const orbBig = document.getElementById('orbBig');
  function pulse(el){
    if(!el) return;
    el.classList.add('thinking');
    setTimeout(()=>el.classList.remove('thinking'), 1200);
  }
  function onOrbClick(){
    pulse(orb); pulse(orbBig);
    const t = document.getElementById('toast');
    if(t){ t.textContent='JARVIS online • local control plane active'; t.classList.add('show'); setTimeout(()=>t.classList.remove('show'), 1600); }
    const log = document.getElementById('log');
    if(log && log.children.length === 0){
      const m=document.createElement('div'); m.className='msg ai'; m.innerHTML='<span class="tag local">JARVIS</span>Systems online. How can I assist?'; log.appendChild(m);
    }
  }
  if(orb){ orb.title='JARVIS Thinking Orb — tap to activate'; orb.addEventListener('click', onOrbClick); }
  if(orbBig){ orbBig.title='JARVIS Thinking Orb'; orbBig.addEventListener('click', ()=>{ pulse(orbBig); pulse(orb); }); }
  // Expose state hook for existing code
  window.jarvisOrb = {setThinking(v){ [orb,orbBig].forEach(el=>{ if(!el) return; el.classList.toggle('thinking', !!v); }); }, pulse(){ pulse(orb); pulse(orbBig);} };
})();
