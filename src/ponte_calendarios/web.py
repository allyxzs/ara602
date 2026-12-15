"""Interface-objeto: ponte pênsil sobre o rio, agendas nas margens."""

PAGINA = r"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARA 602 — Ponte de Calendários</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:Georgia,'Times New Roman',serif;
background:linear-gradient(#cfe3e8 0 46%,#7fb0b5 46% 62%,#4e7f8c 62%);color:#26343b;min-height:100vh}
header{text-align:center;padding:18px 10px 0}h1{margin:0;font-size:34px;letter-spacing:1px}
.sub{font-style:italic;color:#47626b;margin:4px 0 0}
.cena{position:relative;max-width:1060px;margin:6px auto 0;height:330px}
.margem{position:absolute;bottom:96px;width:190px;background:#efe3c2;border:3px solid #8a5a33;
border-radius:10px;padding:10px;box-shadow:0 6px 14px #0003}
.margem h2{margin:0 0 6px;font-size:17px}.margem ul{margin:0;padding-left:17px;font-size:13px}
#esq{left:8px}#dir{right:8px}
svg.ponte{position:absolute;inset:0;width:100%;height:100%}
.barco{position:absolute;bottom:38px;background:#fff8e6;border:2px solid #b5533c;border-radius:4px 4px 14px 14px;
padding:5px 10px;font-size:13px;animation:navega 9s ease-in-out infinite alternate}
@keyframes navega{from{left:34%}to{left:56%}}
main{max-width:1060px;margin:0 auto;padding:0 14px 34px;display:grid;grid-template-columns:1.2fr .8fr;gap:16px}
@media(max-width:760px){main{grid-template-columns:1fr}.margem{width:150px}}
.tabuleiro{background:#f7efda;border:3px solid #8a5a33;border-radius:12px;padding:16px;box-shadow:0 8px 18px #0004}
.tabuleiro h2{margin-top:0}.ev{display:flex;gap:10px;border-bottom:1px dashed #b39b6d;padding:7px 0;font-size:15px}
.hora{font-variant-numeric:tabular-nums;font-weight:bold;min-width:118px}
.tag{font-size:11px;border-radius:9px;padding:1px 8px;color:#fff;align-self:center}
textarea{width:100%;min-height:130px;font-family:ui-monospace,monospace;font-size:12px;
border:2px solid #8a5a33;border-radius:8px;background:#fffdf4;padding:8px}
button{background:#b5533c;color:#fff;border:0;border-radius:8px;padding:9px 16px;font:inherit;cursor:pointer}
button:hover{background:#96422e}.nota{font-size:13px;color:#5a6a72;font-style:italic}
#resumo{font-size:17px}.livre{background:#dcefe4;border-radius:8px;padding:8px 12px;margin:6px 0}
</style></head><body>
<header><h1>🌉 Ponte de Calendários</h1>
<p class="sub">ARA 602 · agendas unificadas sem conflito — tudo nesta máquina, 127.0.0.1:6020</p></header>
<section class="cena" aria-label="Ponte pênsil ligando as agendas">
<svg class="ponte" viewBox="0 0 1060 330" preserveAspectRatio="none" aria-hidden="true">
<path d="M0 250 Q530 196 1060 250" stroke="#6b4423" stroke-width="14" fill="none"/>
<path d="M210 250 L210 60 M850 250 L850 60" stroke="#8a5a33" stroke-width="16"/>
<path d="M0 150 Q210 60 530 210 Q850 60 1060 150" stroke="#37474f" stroke-width="4" fill="none"/>
<g stroke="#37474f" stroke-width="2">
<line x1="300" y1="105" x2="300" y2="232"/><line x1="410" y1="160" x2="410" y2="222"/>
<line x1="530" y1="210" x2="530" y2="216"/><line x1="650" y1="160" x2="650" y2="222"/>
<line x1="760" y1="105" x2="760" y2="232"/></g>
<path d="M0 292 q60 -14 120 0 t120 0 t120 0 t120 0 t120 0 t120 0 t120 0 t120 0 t120 0"
stroke="#dcefe4" stroke-width="3" fill="none" opacity=".7"/></svg>
<div class="margem" id="esq"><h2>🏢 Margem do trabalho</h2><ul id="lista-trabalho"></ul></div>
<div class="margem" id="dir"><h2>🏠 Margem pessoal</h2><ul id="lista-pessoal"></ul></div>
<div class="barco" id="barco">⛵ carregando a travessia…</div>
</section>
<main>
<section class="tabuleiro"><h2>Tabuleiro da ponte — agenda unificada</h2>
<p id="resumo">…</p><div id="eventos"></div>
<h3>Janelas livres no dia</h3><div id="livres"></div></section>
<section class="tabuleiro"><h2>Atravessar outra agenda</h2>
<p class="nota">Cole um calendário ICS: ele é analisado localmente, sem sair da máquina.
Para buscar de uma URL, use o comando <code>importar-url</code> no terminal — só a URL que você indicar.</p>
<textarea id="ics" aria-label="Calendário ICS"></textarea>
<p><button id="analisar">Analisar nesta ponte</button></p>
<div id="resultado"></div></section>
</main>
<script>
const cores={trabalho:'#b5533c',pessoal:'#2e7d6b',familia:'#c9932b',colada:'#557'};
const esc=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function mostrar(d){
 document.getElementById('resumo').textContent=
  d.total_eventos+' eventos unificados · '+d.duplicados_removidos+' duplicado removido · '+
  d.total_conflitos+' conflito(s) — simulação local';
 document.getElementById('eventos').innerHTML=d.eventos.map(e=>
  '<div class="ev"><span class="hora">'+esc(e.inicio.slice(0,16).replace('T',' '))+'</span>'+
  '<span>'+esc(e.titulo)+(e.local?' · 📍'+esc(e.local):'')+'</span>'+
  '<span class="tag" style="background:'+(cores[e.agenda]||'#557')+'">'+esc(e.agenda)+'</span></div>').join('');
 const por=a=>d.eventos.filter(e=>e.agenda===a).slice(0,5)
  .map(e=>'<li>'+esc(e.titulo)+'</li>').join('')||'<li>(vazia)</li>';
 document.getElementById('lista-trabalho').innerHTML=por('trabalho');
 document.getElementById('lista-pessoal').innerHTML=por('pessoal');
 document.getElementById('barco').textContent=d.conflitos.length?
  '⛵ conflito: '+d.conflitos[0].a+' × '+d.conflitos[0].b+' ('+d.conflitos[0].minutos+' min)':
  '⛵ rio livre, sem conflitos';
 document.getElementById('livres').innerHTML='<p class="nota">'+esc(d.livres_no_dia.dia)+
  ' (08:00–20:00, janelas ≥ 60 min)</p>'+d.livres_no_dia.janelas.map(j=>
  '<div class="livre">🟢 '+j.de+'–'+j.ate+' · '+j.minutos+' min livres</div>').join('');
}
fetch('/api/demo').then(r=>r.json()).then(mostrar);
document.getElementById('analisar').onclick=async()=>{
 const r=await fetch('/api/analisar',{method:'POST',
  headers:{'Content-Type':'application/json'},
  body:JSON.stringify({ics:document.getElementById('ics').value})});
 const d=await r.json();
 document.getElementById('resultado').innerHTML=d.erro?
  '<p>⚠️ '+esc(d.erro)+'</p>':'<p>✅ '+d.total_eventos+' evento(s), '+
  d.total_conflitos+' conflito(s) na agenda colada.</p>';
 if(!d.erro) mostrar(d);
};
</script></body></html>
"""
