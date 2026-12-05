"""Tableau de bord F1 100 % côté navigateur (canvas + JavaScript).

Tout ce qui dépend du temps de la course (animation, classement, projection de pit stop,
analyse par gomme, usure des pneus) tourne dans la page : il n'y a aucun aller-retour
avec Python pendant la lecture, donc tout reste synchronisé avec l'endroit où vous êtes.
Cliquer sur un pilote (classement ou cercle) en fait le pilote suivi.
"""
from __future__ import annotations

from .i18n import localize

import json

import numpy as np
import pandas as pd

from .strategy import FUEL_EFFECT_S_PER_LAP, NEUTRAL_FACTOR, clean_laps, pit_stops_by_driver

_TEMPLATE = r"""
<!DOCTYPE html><html><head><meta charset="utf-8"><style>
:root{--bg:#0f1115;--pn:#161a21;--bd:#232933;--tx:#d7dce5;--mut:#7d8696;--ac:#f5c542;--up:#3fb950;--dn:#e5484d}
*{box-sizing:border-box}
body{margin:0;padding:22px 28px 30px;box-sizing:border-box;background:var(--bg);color:var(--tx);font:13px 'Segoe UI',system-ui,sans-serif;user-select:none}
#top{display:flex;align-items:center;gap:8px;padding:2px 0 8px}
#title{font-size:16px;font-weight:600;flex:1}
.pill{padding:3px 10px;border-radius:6px;font-size:12px;font-weight:600;background:var(--pn);border:1px solid var(--bd)}
#ctl{display:flex;align-items:center;gap:16px;flex-wrap:wrap;background:var(--pn);border:1px solid var(--bd);
 border-radius:8px;padding:6px 10px}
.grp{display:flex;align-items:center;gap:6px}
.lbl{color:var(--mut);font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.6px}
.seg{display:inline-flex;border:1px solid var(--bd);border-radius:6px;overflow:hidden}
button,select{background:var(--bg);color:var(--tx);border:1px solid var(--bd);padding:5px 10px;cursor:pointer;
 font:600 12px 'Segoe UI',system-ui,sans-serif;border-radius:6px}
.seg button{border:0;border-radius:0}.seg button+button{border-left:1px solid var(--bd)}
button.on{background:var(--ac);color:#111;border-color:var(--ac)}
button:hover:not(.on){background:#1e242e}
#play{min-width:92px}
#lapin{width:56px;background:var(--bg);color:var(--tx);border:1px solid var(--bd);border-radius:6px;padding:4px;
 font:700 13px 'Segoe UI',system-ui,sans-serif;text-align:center}
#tlw{margin:6px 0}
#main{display:flex;gap:10px;align-items:stretch;height:642px}
#stage{position:relative;height:642px;flex:1;min-width:0;background:var(--pn);border:1px solid var(--bd);border-radius:8px;overflow:hidden}
canvas{display:block}
.card{background:var(--pn);border:1px solid var(--bd);border-radius:8px;padding:9px 12px}
#rcol{width:226px;flex:none;display:flex;flex-direction:column;gap:10px;min-height:0}
#lbw{padding:8px;flex:1;min-height:0;display:flex;flex-direction:column;overflow:hidden}
#lb{flex:1;min-height:0;overflow-y:auto}
.ch{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.6px;color:var(--mut);margin-bottom:5px}
.ch small{text-transform:none;letter-spacing:0;font-weight:500}
.row{display:flex;align-items:center;gap:6px;height:24px;padding:0 6px;border-radius:5px;font-size:12px;cursor:pointer}
.row:hover{background:#1e242e}
.row.f{background:rgba(245,197,66,.14);color:var(--ac);font-weight:700}
.row.out{color:#667085}
#golive{border-color:#e5484d;color:#e5484d}#golive.on{background:#e5484d;color:#fff;border-color:#e5484d}
.row .ps{width:18px;text-align:right;color:var(--mut)}
.row .bar{width:3px;height:12px;border-radius:2px}
.row .nm{flex:1;font-weight:600}
.row .gp{color:var(--mut);font-size:11px;font-variant-numeric:tabular-nums}
.row .tm{font-size:11.5px;font-weight:600;font-variant-numeric:tabular-nums;color:var(--tx)}
.row .gp2{width:44px;text-align:right;color:var(--mut);font-size:10.5px;font-variant-numeric:tabular-nums}
.tyre{display:inline-flex;align-items:center;justify-content:center;width:15px;height:15px;border-radius:50%;
 font-size:9px;font-weight:800;border:2px solid}
#cards{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr) minmax(0,1.3fr) minmax(0,1.1fr);gap:10px;margin-top:10px}
#cards .card{min-width:0;overflow-x:auto;overflow-y:hidden}
.dh{display:flex;align-items:center;gap:8px;margin-bottom:6px}
.sw{width:4px;height:34px;border-radius:2px}
.dn{font-size:15px;font-weight:700;color:var(--ac)}.ds{font-size:11px;color:var(--mut)}
.pos{margin-left:auto;font-size:26px;font-weight:800}
.kv{display:flex;justify-content:space-between;gap:8px;padding:2px 0;color:var(--mut);font-size:12px}
.kv b{color:var(--tx);font-weight:600;text-align:right}
.pr{display:grid;grid-template-columns:44px 1fr 40px;padding:3px 6px;border-radius:5px;color:var(--mut);font-size:12px}
.pr b{color:var(--tx)}.pr.act{background:rgba(245,197,66,.14)}.pr.act b{color:var(--ac)}
.pr .pl{text-align:right;font-weight:800}
table{width:100%;border-collapse:collapse;font-size:12px}
th{color:var(--mut);font-weight:600;text-align:right;padding:2px 4px;font-size:11px}th:first-child{text-align:left}
td{padding:3px 4px;text-align:right;font-variant-numeric:tabular-nums;border-top:1px solid var(--bd)}td:first-child{text-align:left}
.pos2{color:var(--up);font-weight:700}.neg{color:var(--dn);font-weight:700}
.note{font-size:11px;color:var(--mut);margin-top:5px;line-height:1.35}
.sp{color:#b36cff;font-weight:700}.sg{color:#3fb950;font-weight:700}.sy{color:#d7dce5}
.secs{display:flex;gap:8px;font-variant-numeric:tabular-nums}
.hl{color:var(--ac);font-weight:700}
.why{font-size:10px;color:var(--mut);font-weight:500;line-height:1.2}
/* qualifs : zone d'élimination (rouge clair) et éliminés (rouge plein) */
.row.qd{background:rgba(229,72,77,.20)}
.row.qo{background:rgba(200,30,40,.85);color:#fff}.row.qo .gp,.row.qo .ps{color:#ffd9db}
table.tt .sp,table.tt .sg,table.tt .sy{font-weight:700}
.pitl{font-size:12px;color:var(--mut);line-height:1.5}
tr.curr td{background:rgba(245,197,66,.07)}
table.tt td,table.tt th{white-space:nowrap;font-size:11.5px;padding:4px 3px}
table.sx{table-layout:fixed;width:100%}
table.sx th,table.sx td{overflow:hidden;text-overflow:clip}
table.sx small{font-size:9.5px;color:var(--mut);margin-left:2px}
table.tt td.ok{font-size:20px;font-weight:800;text-align:center}
table.tt th:last-child{text-align:center}
table.tt small{color:var(--mut);font-size:10px}
#wx{display:none;width:226px;flex:none;align-self:stretch;padding:8px;flex-direction:column;min-height:0;overflow:hidden}
#toast{position:absolute;top:18px;left:50%;transform:translateX(-50%);z-index:20;display:none;align-items:center;gap:14px;padding:12px 20px;border-radius:12px;font-size:18px;max-width:86%;text-align:center;line-height:1.25;font-weight:700;box-shadow:0 6px 24px rgba(0,0,0,.5);border:1px solid}
#toast.rain{background:#10243d;border-color:#58a6ff;color:#cfe5ff}
#toast.dry{background:#14291c;border-color:#3fb950;color:#c9f2d3}
#toast button{background:none;border:0;color:inherit;font-size:16px;cursor:pointer;padding:0 2px}
#wxb{flex:1;display:flex;flex-direction:column;min-height:0}
#wxt{display:flex;flex-direction:column;gap:3px}
.wt{display:flex;justify-content:space-between;align-items:baseline;gap:8px;background:#12161d;border:1px solid var(--bd);border-radius:7px;padding:4px 9px;min-width:0}
.wt small{white-space:nowrap;font-size:10.5px;color:var(--mut);text-transform:uppercase;letter-spacing:.6px;font-weight:700}
.wt b{text-align:right;font-size:14px;line-height:1.25;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
.wt i{font-style:normal;color:var(--mut);font-size:10.5px;font-weight:500;margin-left:6px}
#wxr{flex:1;min-height:90px;min-width:0;margin-top:6px;position:relative}
#wxc{position:absolute;left:0;top:0}
#fc{display:flex;gap:4px;overflow:hidden}
.fch{flex:1;min-width:0;background:#12161d;border:1px solid var(--bd);border-radius:8px;padding:5px 6px;text-align:center;font-size:11px;color:var(--mut)}
.fch b{display:block;color:var(--tx);font-size:13px}
.fch .rn{color:#58a6ff;font-weight:700}
</style></head><body>
<div id="top"><div id="title"></div><button id="golive" style="display:none"></button><div class="pill" id="qpill" style="display:none"></div><div class="pill" id="st"></div><div class="pill" id="clk"></div></div>
<div id="ctl">
 <div class="grp"><button id="prevL" title="Tour précédent">⏮</button><button id="play">⏸ Pause</button><button id="nextL" title="Tour suivant">⏭</button></div>
 <div class="grp" id="lapgrp"><span class="lbl">Tour</span><input id="lapin" type="number" min="1" value="1"><span id="laptot"></span></div>
 <div class="grp"><span class="lbl">Vitesse</span><span class="seg" id="spd"></span></div>
 <div class="grp"><span class="lbl">Pilote</span><select id="drv"></select></div>
 <div class="grp"><button id="vwb"></button><button id="oth"></button><button id="pj"></button></div>
</div>
<div id="tlw"><canvas id="tl"></canvas></div>
<div id="main">
 <div class="card" id="wx"><div class="ch">Météo <small id="wxs"></small></div><div id="wxb"><div id="wxt"></div><div id="fc"></div><div id="wxr"><canvas id="wxc"></canvas></div></div></div>
 <div id="stage"><canvas id="cv"></canvas><div id="toast"></div></div>
 <div id="rcol"><div class="card" id="lbw"><div class="ch">Classement <small>· clic = suivre</small></div><div id="lb"></div></div></div>
</div>
<div id="cards"><div class="card" id="c1"></div><div class="card" id="c2"></div><div class="card" id="c3"></div>
 <div class="card" id="c4"><div class="ch">Usure des pneus <small>· modèle</small></div><canvas id="tyc"></canvas><div class="note" id="tyn"></div></div></div>
<script>
let D=__DATA__;
const LIVE=D.live||null;
let N=D.drivers.length,maxT=Math.max(0,(D.n-1)*D.step),follow=!!LIVE;
const L2N={S:'SOFT',M:'MEDIUM',H:'HARD',I:'INTERMEDIATE',W:'WET'},N2L={SOFT:'S',MEDIUM:'M',HARD:'H',INTERMEDIATE:'I',WET:'W'};
const TY={S:'#e5484d',M:'#e8c547',H:'#e6e8ec',I:'#46a758',W:'#3e8bff','?':'#7d8696'};
const COL={GREEN:'#3fb950',YELLOW:'#d6a31a',VSC:'#e8890c',SC:'#e5484d',RED:'#c4262e'};
const LBL={GREEN:'PISTE LIBRE',YELLOW:'JAUNE',VSC:'VSC',SC:'SAFETY CAR',RED:'DRAPEAU ROUGE'};
const AC='#f5c542',GREY='#4a5262',MODES=['solo','near','all'],MLBL={solo:'Pilote seul',near:'+ voisins',all:'Tous (discret)'};
const $=id=>document.getElementById(id);
const cv=$('cv'),ctx=cv.getContext('2d'),tl=$('tl'),tc=tl.getContext('2d');
let FOC=D.focus,view='circle',playing=true,speed=10,sim=0,last=null,seeking=false,showProj=true,mode='near';
let QR=null,W=900,H=640,TW=900,TH=54,lastSide=0,mx=-1,my=-1;const hits=[];
const KEY=LIVE?'f1dash_live':'f1dash_'+D.title;
try{const s=JSON.parse(localStorage.getItem(KEY)||'null');
 if(s){sim=0;speed=s.speed||10;view=s.view||'circle';playing=true;   // changement de course/séance : toujours depuis le début
  showProj=s.showProj!==false;mode=MODES.includes(s.mode)?s.mode:'near';const fi=D.drivers.indexOf(s.focus);if(fi>=0)FOC=fi;}}catch(e){}
// ➜ Mémorise le pilote suivi et les réglages d'affichage.
function save(){try{localStorage.setItem(KEY,JSON.stringify({sim,speed,view,playing,showProj,mode,focus:D.drivers[FOC]}));}catch(e){}}
setInterval(save,500);

let LS=[];   // début de chaque tour (1er pilote qui franchit la ligne)
// ➜ Construit les infos par tour (tours terminés, positions) à partir des données.
function buildLS(){LS=[D.t0];for(let j=2;j<=D.totalLaps;j++){let m=1e18;for(let k=0;k<N;k++){const v=D.lapEnd[k][j-2];if(v!=null&&v<m)m=v;}LS.push(m<1e17?m:LS[LS.length-1]);}}
buildLS();
// ➜ Texte « tour X / N » (N inconnu en direct).
function lapTxt(l){return (D.timed||D.totalKnown===false)?''+l:l+' / '+D.totalLaps;}

// ➜ Adapte la taille des canevas (carte et timeline) à la fenêtre.
function resize(){const dpr=window.devicePixelRatio||1,pw=$('stage').clientWidth||900;
 W=pw;H=640;cv.style.width=W+'px';cv.style.height=H+'px';cv.width=W*dpr;cv.height=H*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);
 TW=$('tlw').clientWidth||900;tl.style.width=TW+'px';tl.style.height=TH+'px';tl.width=TW*dpr;tl.height=TH*dpr;tc.setTransform(dpr,0,0,dpr,0,0);}
window.addEventListener('resize',resize);resize();

// ---------- contrôles ----------
// ➜ Adapte l'interface au type de séance : course (projection d'arrêt, analyse) ou essais/qualifs (meilleurs tours).
function applyMode(){const tm=!!D.timed;
 $('pj').style.display=tm?'none':'';$('lapgrp').style.display=tm?'none':'';
 $('prevL').title=tm?'−5 min':'Tour précédent';$('nextL').title=tm?'+5 min':'Tour suivant';}
// ➜ Met à jour le total de tours affiché.
function setLapTot(){$('laptot').textContent=D.totalKnown===false?'':'/ '+D.totalLaps;$('lapin').max=D.totalLaps;}
setLapTot();applyMode();
$('spd').innerHTML=[1,5,10,30,60,120,300].map(v=>'<button data-s="'+v+'">'+v+'×</button>').join('');
// ➜ Remplit la liste déroulante des pilotes.
function fillDrv(){$('drv').innerHTML=D.drivers.map((d,k)=>'<option value="'+k+'">'+d+'</option>').join('');}
fillDrv();
// ➜ Rafraîchit l'état des boutons (Play, vitesse, vue, projection, direct).
function sync(){document.querySelectorAll('#spd button').forEach(b=>b.classList.toggle('on',+b.dataset.s===speed));
 $('play').textContent=playing?'⏸ Pause':'▶ Play';$('play').classList.toggle('on',!playing);
 $('vwb').textContent='Vue : '+(view==='circle'?'Cercle':'Tracé réel');
 $('oth').textContent='Autres : '+MLBL[mode];$('pj').textContent='Projection : '+(showProj?'ON':'OFF');$('pj').classList.toggle('on',showProj);
 $('drv').value=FOC;
 if(LIVE){$('golive').style.display='';$('golive').classList.toggle('on',follow);$('golive').textContent=follow?'● EN DIRECT':'↦ Retour au direct';}}
// ➜ Choisit le pilote suivi.
function setFocus(k){if(k<0||k>=N)return;FOC=k;lastSide=0;sync();save();}
// ➜ Nombre de tours terminés par un pilote à un instant donné.
function lapsDone(k,t){let c=0;for(const e of D.lapEnd[k]){if(e<=t)c++;else break;}return c;}
// ➜ Tour actuel du pilote suivi.
function curLap(){let m=0;for(let k=0;k<N;k++)m=Math.max(m,lapsDone(k,D.t0+sim));return Math.min(m+1,D.totalLaps);}
// ➜ Saute au début d'un tour demandé.
function seekLap(j){if(LIVE)follow=false;j=Math.max(1,Math.min(D.totalLaps,j));sim=Math.min(maxT,Math.max(0,LS[j-1]-D.t0));}
$('spd').onclick=e=>{const b=e.target.closest&&e.target.closest('button');if(b){speed=+b.dataset.s;sync();}};
$('play').onclick=()=>{if(!playing&&sim>=maxT&&!LIVE)sim=0;playing=!playing;if(LIVE&&!playing)follow=false;sync();};
$('golive').onclick=()=>{follow=true;playing=true;sim=Math.max(0,maxT-(D.liveDelay||0));sync();};
$('prevL').onclick=()=>{if(LIVE)follow=false;D.timed?(sim=Math.max(0,sim-300)):seekLap(curLap()-1);};$('nextL').onclick=()=>{if(LIVE)follow=false;D.timed?(sim=Math.min(maxT,sim+300)):seekLap(curLap()+1);};
$('vwb').onclick=()=>{view=view==='circle'?'track':'circle';sync();};
$('oth').onclick=()=>{mode=MODES[(MODES.indexOf(mode)+1)%3];sync();};
$('pj').onclick=()=>{showProj=!showProj;sync();};
$('drv').onchange=function(){setFocus(+this.value);};
$('lapin').onchange=function(){seekLap(+this.value||1);};
$('lb').onclick=e=>{const r=e.target.closest&&e.target.closest('.row');if(r)setFocus(+r.dataset.k);};
cv.addEventListener('mousemove',e=>{const r=cv.getBoundingClientRect();mx=e.clientX-r.left;my=e.clientY-r.top;});
cv.addEventListener('mouseleave',()=>{mx=-1;my=-1;});
cv.addEventListener('click',e=>{const r=cv.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;let b=null,bd=20*20;
 for(const h of hits){const d=(h.x-x)*(h.x-x)+(h.y-y)*(h.y-y);if(d<bd){bd=d;b=h;}}if(b)setFocus(b.k);});
window.addEventListener('keydown',e=>{if(e.target&&(e.target.tagName==='INPUT'||e.target.tagName==='SELECT'))return;
 if(e.code==='Space'){e.preventDefault();$('play').onclick();}
 else if(e.code==='ArrowRight')sim=Math.min(maxT,sim+30);else if(e.code==='ArrowLeft'){if(LIVE)follow=false;sim=Math.max(0,sim-30);}});
// ➜ Place la lecture à un instant précis (timeline).
function seekTo(e){if(LIVE)follow=false;const r=tl.getBoundingClientRect();sim=Math.min(1,Math.max(0,(e.clientX-r.left)/r.width))*maxT;}
tl.addEventListener('pointerdown',e=>{seeking=true;seekTo(e);});
window.addEventListener('pointermove',e=>{if(seeking)seekTo(e);});
window.addEventListener('pointerup',()=>{seeking=false;});
sync();

// ---------- utilitaires ----------
let minX,maxX,minY,maxY;
// ➜ Calcule les limites du dessin du circuit réel.
function bounds(){minX=1e18;maxX=-1e18;minY=1e18;maxY=-1e18;
 for(const [x,y] of D.ref){minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=Math.max(maxY,y);}}
bounds();
// ➜ Convertit une position brute X/Y du circuit en pixels sur la carte (vue tracé réel).
function tx(x,y){const m=60,s=Math.min((W-2*m)/(maxX-minX),(H-2*m)/(maxY-minY));
 return [W/2+(x-(minX+maxX)/2)*s,H/2-(y-(minY+maxY)/2)*s];}
// ➜ Point du circuit de référence pour une progression donnée.
function refAt(p){const L=D.ref.length,i=((p%1)+1)%1*L,a=Math.floor(i)%L,b=(a+1)%L,f=i-Math.floor(i);
 return [D.ref[a][0]+f*(D.ref[b][0]-D.ref[a][0]),D.ref[a][1]+f*(D.ref[b][1]-D.ref[a][1])];}
const PR={GREEN:0,YELLOW:1,VSC:2,SC:3,RED:4};
// ➜ Statut de piste (vert, VSC, SC, rouge) à un instant.
function statusAt(t){let s='GREEN';for(const [a,b,l] of D.status){if(a<=t&&t<b&&PR[l]>PR[s])s=l;}return s;}
// ➜ Dit si un pilote est dans la voie des stands à cet instant.
function inPit(k,t){for(const [a,b] of D.pits[k]){if(a<=t&&t<=b)return true;}return false;}
// ➜ Dit si un pilote a abandonné à cet instant.
function isOut(k,t){return D.outT[k]!==null&&t>=D.outT[k];}
// ➜ Formate un temps au tour (m:ss.mmm).
function fmtLap(s){if(s==null)return '–';const m=Math.floor(s/60);return m+':'+(s-m*60).toFixed(3).padStart(6,'0');}
// ➜ Formate l'horloge de course (h:mm:ss).
function fmtClock(s){s=Math.max(0,Math.floor(s));const h=Math.floor(s/3600),m=Math.floor(s%3600/60);
 return h+':'+String(m).padStart(2,'0')+':'+String(s%60).padStart(2,'0');}
// ➜ Position interpolée (fluide) d'un pilote entre deux points de données.
function pos(k,T){T=Math.max(0,Math.min(T,maxT));
 const idx=T/D.step,i0=Math.floor(idx),i1=Math.min(i0+1,D.n-1),f=idx-i0;
 const p0=D.p[k][i0],p1=D.p[k][i1],dp=((p1-p0+0.5)%1+1)%1-0.5,a=D.xy[k][i0],b=D.xy[k][i1];
 return {k,p:((p0+f*dp)%1+1)%1,cum:D.cum[k][i0]+f*(D.cum[k][i1]-D.cum[k][i0]),x:a[0]+f*(b[0]-a[0]),y:a[1]+f*(b[1]-a[1])};}
// ➜ Dessine un rectangle aux coins arrondis.
function rr(c,x,y,w,h,r){c.beginPath();c.moveTo(x+r,y);c.arcTo(x+w,y,x+w,y+h,r);c.arcTo(x+w,y+h,x,y+h,r);
 c.arcTo(x,y+h,x,y,r);c.arcTo(x,y,x+w,y,r);c.closePath();}
// ➜ Dessine une étiquette arrondie avec du texte.
function pill(txt,x,y,bg,fg,font,bd){ctx.font=font;const w=ctx.measureText(txt).width+12,h=17;
 rr(ctx,x-w/2,y-h/2,w,h,6);ctx.fillStyle=bg;ctx.fill();if(bd){ctx.strokeStyle=bd;ctx.lineWidth=1;ctx.stroke();}
 ctx.fillStyle=fg;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(txt,x,y+0.5);}
// ➜ Pastille HTML de la gomme (S/M/H…) d'un pilote.
function tyreBadge(k,lap){const c=(D.tyres[k][lap-1])||'?';
 return '<span class="tyre" style="border-color:'+TY[c]+';background:'+TY[c]+'22;color:'+TY[c]+'">'+c+'</span>';}
// ➜ Formate un écart (secondes ou tours).
function gapLaps(d){return d>=1?Math.floor(d)+' T':(d*D.medLap).toFixed(1)+' s';}   // d = écart en tours

// ---------- modèle de stratégie (port de strategy.py) ----------
// ➜ Simule le temps de course restant pour un plan d'arrêt (port de strategy.py).
const ALL5=['SOFT','MEDIUM','HARD','INTERMEDIATE','WET'];
// ➜ Modèle d'une gomme : réel si elle a roulé, sinon estimé à partir d'une autre gomme sèche (≈ Soft plus rapide/usure forte, Hard l'inverse).
function modelOf(nc){if(D.models[nc])return D.models[nc];
 const dry=D.models.MEDIUM||D.models.SOFT||D.models.HARD;if(!dry)return null;
 const f={SOFT:{b:-0.7,d:1.5},HARD:{b:0.6,d:0.6},MEDIUM:{b:0,d:1},INTERMEDIATE:{b:5,d:1.6},WET:{b:12,d:1.3}}[nc];   // pneus pluie : ordre de grandeur sur piste sèche
 return f?{base:dry.base+f.b,deg:dry.deg*f.d,est:true}:null;}
function sim_(from,total,comp,age,plan){let t=0,c=comp;
 for(let lap=from;lap<=total;lap++){const m=modelOf(c)||D.models[Object.keys(D.models)[0]];
  t+=m.base+m.deg*age-D.fuel*lap;age++;if(plan[lap]){c=plan[lap][0];t+=plan[lap][1];age=1;}}return t;}
const cmpCache={};let STK='GREEN';   // statut de piste courant (utilisé par compare)
// ➜ Compare arrêt vert / VSC / SC pour le pilote suivi et la place retrouvée.
function compare(from,total,comp,age){
 if(from>=total-1||!modelOf(comp))return [];
 const key=FOC+'|'+from+'|'+comp+'|'+age+'|'+STK;if(cmpCache[key])return cmpCache[key];
 const rows=[];
 for(const nc of ALL5){if(!modelOf(nc)){rows.push({nc,bl:from,vsc:0,sc:0,gain:null});continue;}let bl=null,bt=1e18;
  for(let lap=from;lap<total;lap++){const t=sim_(from,total,comp,age,{[lap]:[nc,D.pitLoss]});if(t<bt){bt=t;bl=lap;}}
  const v=sim_(from,total,comp,age,{[from]:[nc,D.pitLoss*D.neu.VSC]}),s=sim_(from,total,comp,age,{[from]:[nc,D.pitLoss*D.neu.SC]});
  const stay=sim_(from,total,comp,age,{}),fac=STK==='SC'?D.neu.SC:(STK==='VSC'?D.neu.VSC:1),now=sim_(from,total,comp,age,{[from]:[nc,D.pitLoss*fac]});
  rows.push({nc,bl,vsc:bt-v,sc:bt-s,gain:stay-now});}
 cmpCache[key]=rows;return rows;}

// ---------- projection : si arrêt maintenant ----------
// ➜ Calcule la projection de pit stop affichée sur la carte.
function projection(S,t,st){
 const fi=S.findIndex(s=>s.k===FOC);if(fi<0||isOut(FOC,t))return null;
 const lead=S.find(s=>!isOut(s.k,t)),F=S[fi],gapF=(lead.cum-F.cum)*D.medLap;
 const scen=[['Vert',D.pitLoss],['VSC',D.pitLoss*D.neu.VSC],['SC',D.pitLoss*D.neu.SC]];
 const act=st==='SC'?2:(st==='VSC'?1:0);
 return {act,F,fi,list:scen.map(([n,loss])=>{const ng=gapF+loss;let place=1;
  for(const s of S){if(s.k===FOC||isOut(s.k,t))continue;if((lead.cum-s.cum)*D.medLap<ng)place++;}
  return {n,loss,place,pg:(((F.p-loss/D.medLap)%1)+1)%1};})};
}

// ---------- secteurs ----------
let B1=D.sectors[0],B2=D.sectors[1];
// ➜ Secteur (1, 2 ou 3) où se trouve une progression.
function secOf(p){return p<B1?1:(p<B2?2:3);}
// ➜ Meilleurs temps de secteur (pour colorer violet/vert).
function secBests(t,k0){const all=[1e9,1e9,1e9],me=[1e9,1e9,1e9];
 for(let k=0;k<N;k++){const dn=lapsDone(k,t);for(let l=0;l<dn;l++){const r=D.sec[k][l];if(!r)continue;
  for(let i=0;i<3;i++){const v=r[i];if(v==null)continue;if(v<all[i])all[i]=v;if(k===k0&&v<me[i])me[i]=v;}}}
 return {all,me};}
// ➜ Dessine les repères de secteurs sur la carte.
function drawSectors(cx,cy,R,F){
 const act=F?secOf(F.p):0,mids=[B1/2,(B1+B2)/2,(B2+1)/2];
 if(view==='circle'){
  ctx.strokeStyle='#8a93a6';ctx.lineWidth=2;
  for(const b of [B1,B2]){const a=-Math.PI/2+2*Math.PI*b;ctx.beginPath();ctx.moveTo(cx+(R-13)*Math.cos(a),cy+(R-13)*Math.sin(a));ctx.lineTo(cx+(R+13)*Math.cos(a),cy+(R+13)*Math.sin(a));ctx.stroke();}
  ctx.font='700 12px Segoe UI,system-ui';ctx.textAlign='center';ctx.textBaseline='middle';
  mids.forEach((m,i)=>{const a=-Math.PI/2+2*Math.PI*m;ctx.fillStyle=(i+1===act)?AC:'#6b7385';ctx.fillText('S'+(i+1),cx+(R+40)*Math.cos(a),cy+(R+40)*Math.sin(a));});
 } else {
  ctx.font='700 11px Segoe UI,system-ui';ctx.textAlign='center';ctx.textBaseline='middle';
  [B1,B2].forEach(b=>{const [x,y]=tx(...refAt(b));ctx.fillStyle='#8a93a6';ctx.beginPath();ctx.arc(x,y,4,0,6.2832);ctx.fill();});
  mids.forEach((m,i)=>{const [x,y]=tx(...refAt(m));pill('S'+(i+1),x,y-16,'rgba(15,17,21,.85)',(i+1===act)?AC:'#8a93a6','700 11px Segoe UI,system-ui',null);});
 }
}

// ---------- scène ----------
// ➜ Dessine la voiture fantôme : où le pilote ressortirait après un arrêt.
function ghost(P,cx,cy,R){
 const F=P.F;
 for(let i=P.list.length-1;i>=0;i--){
  const g=P.list[i],a=i===P.act;let px,py;
  if(view==='circle'){const ang=-Math.PI/2+2*Math.PI*g.pg;px=cx+R*Math.cos(ang);py=cy+R*Math.sin(ang);}
  else{[px,py]=tx(...refAt(g.pg));}
  if(a){ctx.save();ctx.setLineDash([6,5]);ctx.strokeStyle=AC;ctx.lineWidth=4;ctx.lineCap='butt';ctx.beginPath();
   if(view==='circle'){const a0=-Math.PI/2+2*Math.PI*g.pg,a1=a0+2*Math.PI*(((F.p-g.pg)%1+1)%1);ctx.arc(cx,cy,R,a0,a1,false);}
   else{const span=((F.p-g.pg)%1+1)%1;for(let j=0;j<=30;j++){const [qx,qy]=tx(...refAt(g.pg+span*j/30));j?ctx.lineTo(qx,qy):ctx.moveTo(qx,qy);}}
   ctx.stroke();ctx.restore();}
  ctx.save();ctx.strokeStyle=AC;ctx.lineWidth=a?2.5:1.5;ctx.fillStyle=a?'rgba(245,197,66,.22)':'rgba(15,17,21,.7)';
  ctx.beginPath();ctx.arc(px,py,a?10:6,0,6.2832);ctx.fill();ctx.stroke();ctx.restore();
  let lx=px,ly=py-(a?24:17);if(view==='circle'){const ang=-Math.PI/2+2*Math.PI*g.pg;lx=px-Math.cos(ang)*(a?38:30);ly=py-Math.sin(ang)*(a?38:30);}
  pill((a?'→ ':'')+'P'+g.place+' · '+g.n,lx,ly,a?AC:'rgba(15,17,21,.9)',a?'#111':AC,'700 '+(a?12:10)+'px Segoe UI,system-ui',AC);
 }
}
// ➜ Dessine un pilote (point, nom, écart) sur la carte.
function dot(s,t,rad,px,py,ang,f,label,bg,fg,bd,ld){
 const k=s.k,out=isOut(k,t),col=out?GREY:D.colors[k];hits.push({k,x:px,y:py});
 ctx.fillStyle=col;ctx.strokeStyle=f?AC:'#0f1115';ctx.lineWidth=f?3:2;ctx.beginPath();
 if(!out&&inPit(k,t)){ctx.moveTo(px,py-rad-2);ctx.lineTo(px+rad+2,py);ctx.lineTo(px,py+rad+2);ctx.lineTo(px-rad-2,py);ctx.closePath();}
 else ctx.arc(px,py,rad,0,6.2832);
 ctx.fill();ctx.stroke();
 if(label){const lx=view==='circle'?px+Math.cos(ang)*(ld!=null?ld:(f?30:26)):px,ly=view==='circle'?py+Math.sin(ang)*(ld!=null?ld:(f?30:26)):py-(f?24:19);
  pill(label,lx,ly,bg,fg,(f?'800 13px':'600 11px')+' Segoe UI,system-ui',bd);}
}
// ➜ Vent actuel : direction vers laquelle il souffle (repère X/Y du circuit) et vitesse en km/h.
function windNow(t){if(!D.wx||!D.wx.t||!D.wx.t.length)return null;let i=wxIdx(t);const ok=q=>D.wx.dir[q]!=null&&D.wx.wind[q]!=null;
 if(!ok(i)){let a=i,b=i;while(a>0&&!ok(a))a--;while(b<D.wx.t.length-1&&!ok(b))b++;i=ok(a)?a:(ok(b)?b:-1);if(i<0)return null;}   // mesure manquante : on reprend la plus proche valide
 const d=D.wx.dir[i],v=D.wx.wind[i];
 const b=(d+180)*Math.PI/180,vx=Math.sin(b),vy=Math.cos(b),a=(D.rot||0)*Math.PI/180;
 return {x:vx*Math.cos(a)+vy*Math.sin(a),y:-vx*Math.sin(a)+vy*Math.cos(a),kmh:v*3.6,dir:d};}
// ➜ Écrit en haut à gauche du tracé, sous « Tour N », le segment en cours (Q1/Q2/Q3 ou essais) et le temps restant.
function drawClock(x,y){if(!D.timed||!D.clock||!D.clock.length)return;const qs=qState(D.t0+sim);
 const c=qs.phase==='run'?'#3fb950':(qs.phase==='flag'?'#f5c542':'#9aa4b5');
 ctx.save();ctx.textAlign='left';ctx.textBaseline='alphabetic';ctx.font='800 16px Segoe UI,system-ui';ctx.fillStyle=c;ctx.fillText(qLabel(qs),x,y);ctx.restore();}
// ➜ Dessine la boussole du vent sur la carte : flèche = sens où il pousse, + face/arrière/travers pour la voiture suivie.
function drawWind(S,t){const w=windNow(t);if(!w||W<420)return;
 const F=S.find(s=>s.k===FOC),r=28,bw=196,bh=2*r+28;let along=null,cross=0,bx=10,by=H-bh-10,busy=0;
 // ➜ Vue tracé : la boussole se place dans le coin (bas ou haut, gauche ou droite) où il y a le moins de circuit dessous
 if(view!=='circle'){const cnt=(x0,y0)=>{let c=0;for(let i=0;i<400;i++){const [X,Y]=refAt(i/400),[a,b]=tx(X,Y);if(a>x0-10&&a<x0+bw+10&&b>y0-10&&b<y0+bh+10)c++;}return c;};
  const C=[[10,H-bh-10],[W-bw-10,H-bh-10],[10,66],[W-bw-10,112]];let bc=1e9;
  for(const [x0,y0] of C){const c=cnt(x0,y0);if(c<bc){bc=c;bx=x0;by=y0;}}busy=bc;}
 const cx=bx+38,cy=by+r+14;
 if(F&&!isOut(FOC,t)){const q=pos(FOC,sim-4),hx=F.x-q.x,hy=F.y-q.y,hn=Math.hypot(hx,hy);
  if(hn>1e-6){const ux=hx/hn,uy=hy/hn;along=w.x*ux+w.y*uy;cross=w.x*uy-w.y*ux;}}
 let ax,ay;
 if(view==='circle'){if(along==null){ax=0;ay=0;}else{ax=cross;ay=-along;}}   // vue cercle : repère de la voiture (haut = sens de marche)
 else{ax=w.x;ay=-w.y;}                                                        // vue tracé : repère réel du circuit
 ctx.save();ctx.fillStyle=busy?'rgba(15,17,21,.4)':'rgba(15,17,21,.75)';ctx.strokeStyle='#232933';ctx.lineWidth=1;rr(ctx,bx,by,bw,bh,10);ctx.fill();ctx.stroke();
 ctx.strokeStyle='#323a49';ctx.beginPath();ctx.arc(cx,cy,r,0,6.2832);ctx.stroke();
 ctx.fillStyle='#7d8696';ctx.font='600 10px Segoe UI,system-ui';ctx.textAlign='center';ctx.textBaseline='middle';
 if(view==='circle')ctx.fillText('▲ voiture',cx,cy-r-6);
 else{const a=(D.rot||0)*Math.PI/180;ctx.fillText('N',cx+Math.sin(a)*(r+7),cy-Math.cos(a)*(r+7));}
 const n=Math.hypot(ax,ay);
 if(n>0.05){const ux=ax/n,uy=ay/n,x0=cx-ux*r*.8,y0=cy-uy*r*.8,x1=cx+ux*r*.8,y1=cy+uy*r*.8;
  ctx.strokeStyle='#58a6ff';ctx.fillStyle='#58a6ff';ctx.lineWidth=3;ctx.lineCap='round';
  ctx.beginPath();ctx.moveTo(x0,y0);ctx.lineTo(x1,y1);ctx.stroke();
  ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x1-ux*9-uy*6,y1-uy*9+ux*6);ctx.lineTo(x1-ux*9+uy*6,y1-uy*9-ux*6);ctx.closePath();ctx.fill();}
 ctx.textAlign='left';ctx.textBaseline='alphabetic';ctx.fillStyle='#7d8696';ctx.font='700 10px Segoe UI,system-ui';ctx.fillText('VENT',cx+r+14,cy-10);
 ctx.fillStyle='#e6e9ef';ctx.font='700 15px Segoe UI,system-ui';ctx.fillText(w.kmh.toFixed(0)+' km/h',cx+r+14,cy+7);
 ctx.font='600 11px Segoe UI,system-ui';
 if(along!=null){const a=Math.abs(along*w.kmh),lab=Math.abs(along)<0.35?'de travers':(along>0?'arrière':'de face');
  ctx.fillStyle=along>0.35?'#3fb950':(along<-0.35?'#e5484d':'#d7dce5');ctx.fillText(lab+' · '+a.toFixed(0)+' km/h',cx+r+14,cy+22);}
 else if(view!=='circle'&&D.rot==null){ctx.fillStyle='#7d8696';ctx.fillText('orientation approx.',cx+r+14,cy+22);}
 ctx.restore();}
// ➜ Dessine toute la carte : circuit, pilotes, trace, projection, abandons.
// ➜ Vue cercle : une voiture au stand est placée sur l'arc intérieur de la voie des stands (elle reste sur la carte et se fait doubler).
function pitSlot(s,t,R){const PL=D.pitlane;if(!PL||isOut(s.k,t)||!inPit(s.k,t))return null;
 const len=((PL.pout-PL.pin)%1+1)%1,u=((s.p-PL.pin)%1+1)%1;let v=u;if(u>len)v=(u-len<1-u)?len:0;
 return {r:R-36,p:PL.pin+v};}
// ➜ Dessine la voie des stands : arc intérieur (vue cercle) ou vraie trajectoire (vue tracé), avec l'étiquette PIT.
function drawPitLane(cx,cy,R){const PL=D.pitlane;if(!PL)return;ctx.save();
 if(view==='circle'){const len=((PL.pout-PL.pin)%1+1)%1,a0=-Math.PI/2+2*Math.PI*PL.pin,a1=a0+2*Math.PI*len;
  ctx.strokeStyle='#1c222c';ctx.lineWidth=12;ctx.beginPath();ctx.arc(cx,cy,R-36,a0,a1,false);ctx.stroke();
  ctx.strokeStyle='#4b5563';ctx.lineWidth=1.2;ctx.setLineDash([4,4]);ctx.beginPath();ctx.arc(cx,cy,R-36,a0,a1,false);ctx.stroke();ctx.setLineDash([]);
  ctx.strokeStyle='#4b5563';ctx.lineWidth=1.5;for(const a of [a0,a1]){ctx.beginPath();ctx.moveTo(cx+(R-3)*Math.cos(a),cy+(R-3)*Math.sin(a));ctx.lineTo(cx+(R-36)*Math.cos(a),cy+(R-36)*Math.sin(a));ctx.stroke();}
  const am=(a0+a1)/2;ctx.fillStyle='#7d8696';ctx.font='700 10px Segoe UI,system-ui';ctx.textAlign='center';ctx.textBaseline='middle';
  ctx.fillText('PIT',cx+(R-56)*Math.cos(am),cy+(R-56)*Math.sin(am));}
 else{ctx.strokeStyle='#1c222c';ctx.lineWidth=9;ctx.beginPath();PL.xy.forEach(([x,y],i)=>{const [a,b]=tx(x,y);i?ctx.lineTo(a,b):ctx.moveTo(a,b);});ctx.stroke();
  ctx.strokeStyle='#4b5563';ctx.lineWidth=1.2;ctx.setLineDash([4,4]);ctx.stroke();ctx.setLineDash([]);
  const m=PL.xy[Math.floor(PL.xy.length/2)],[a,b]=tx(m[0],m[1]);ctx.fillStyle='#7d8696';ctx.font='700 10px Segoe UI,system-ui';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('PIT',a,b-12);}
 ctx.restore();}
// ➜ Vue tracé : ligne d'arrivée (trait blanc perpendiculaire à la piste au point 0 du circuit).
function drawFinishReal(){const [x0,y0]=tx(D.ref[0][0],D.ref[0][1]),[x1,y1]=tx(D.ref[2][0],D.ref[2][1]);
 const dx=x1-x0,dy=y1-y0,n=Math.hypot(dx,dy)||1,nx=-dy/n,ny=dx/n;ctx.save();ctx.strokeStyle='#e8ecf3';ctx.lineWidth=3;ctx.lineCap='butt';
 ctx.beginPath();ctx.moveTo(x0+nx*22,y0+ny*22);ctx.lineTo(x0-nx*22,y0-ny*22);ctx.stroke();
 ctx.fillStyle='#9aa4b5';ctx.font='600 10px Segoe UI,system-ui';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('ARRIVÉE',x0+nx*40,y0+ny*40);ctx.restore();}
function drawStage(S,t,st,P){
 ctx.clearRect(0,0,W,H);hits.length=0;const cx=W/2,cy=H/2,R=Math.min(W,H)*0.34;
 ctx.lineCap='round';ctx.lineJoin='round';
 const fi=S.findIndex(s=>s.k===FOC),F=S[fi],lead=S.find(s=>!isOut(s.k,t))||S[0];
 const lap=Math.min(lapsDone(D.timed?FOC:lead.k,t)+1,D.totalLaps),fout=isOut(FOC,t);
 if(view==='circle'){
  ctx.strokeStyle='#232933';ctx.lineWidth=14;ctx.beginPath();ctx.arc(cx,cy,R,0,6.2832);ctx.stroke();
  ctx.strokeStyle=COL[st];ctx.lineWidth=3;ctx.beginPath();ctx.arc(cx,cy,R,0,6.2832);ctx.stroke();
  ctx.strokeStyle='#323a49';ctx.lineWidth=1;
  for(let i=0;i<60;i++){const a=i/60*6.2832,r1=R+13,r2=R+(i%5===0?19:16);
   ctx.beginPath();ctx.moveTo(cx+r1*Math.cos(a),cy+r1*Math.sin(a));ctx.lineTo(cx+r2*Math.cos(a),cy+r2*Math.sin(a));ctx.stroke();}
  ctx.strokeStyle='#e8ecf3';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(cx,cy-R-24);ctx.lineTo(cx,cy-R+(D.pitlane?44:12));ctx.stroke();
  ctx.fillStyle='#7d8696';ctx.font='11px Segoe UI,system-ui';ctx.textAlign='center';ctx.textBaseline='alphabetic';
  ctx.fillText('ARRIVÉE',cx,cy-R-30);
  ctx.font='600 11px Segoe UI,system-ui';ctx.fillText('PILOTE SUIVI',cx,cy-50);
  ctx.fillStyle=AC;ctx.font='800 44px Segoe UI,system-ui';ctx.fillText(D.drivers[FOC],cx,cy);
  ctx.fillStyle='#d7dce5';ctx.font='700 22px Segoe UI,system-ui';ctx.fillText(fout?'OUT':'P'+(fi+1),cx,cy+30);
  ctx.fillStyle='#7d8696';ctx.font='13px Segoe UI,system-ui';ctx.fillText('Tour '+lapTxt(lap)+(F&&!fout?'  ·  S'+secOf(F.p):''),cx,cy+54);
  ctx.fillStyle=COL[st];ctx.font='700 12px Segoe UI,system-ui';ctx.fillText(LBL[st],cx,cy+74);
  ctx.fillStyle='#7d8696';ctx.font='600 12px Segoe UI,system-ui';ctx.textAlign='left';ctx.fillText('Tour '+lapTxt(lap)+' · '+LBL[st],16,24);drawClock(16,48);
 } else {
  ctx.strokeStyle='#232933';ctx.lineWidth=14;ctx.beginPath();
  D.ref.forEach(([x,y],i)=>{const [a,b]=tx(x,y);i?ctx.lineTo(a,b):ctx.moveTo(a,b);});ctx.closePath();ctx.stroke();
  ctx.strokeStyle=COL[st];ctx.lineWidth=2.5;ctx.stroke();
  ctx.fillStyle='#7d8696';ctx.font='600 12px Segoe UI,system-ui';ctx.textAlign='left';
  ctx.fillText('Tour '+lapTxt(lap)+' · '+LBL[st],16,24);drawClock(16,48);
 }
 drawPitLane(cx,cy,R);if(view!=='circle')drawFinishReal();
 if(P&&showProj)ghost(P,cx,cy,R);
 drawSectors(cx,cy,R,fout?null:F);
 // traînée du pilote suivi : dessinée SOUS les autres voitures pour ne rien masquer
 if(fi>=0&&!fout){const trail=18;ctx.strokeStyle=D.colors[FOC];ctx.globalAlpha=.5;ctx.lineWidth=4;ctx.beginPath();
  if(view==='circle'){const pb=pos(FOC,sim-trail).p,a0=-Math.PI/2+2*Math.PI*pb,a1=a0+2*Math.PI*(((F.p-pb)%1+1)%1);ctx.arc(cx,cy,R,a0,a1,false);}
  else{for(let j=0;j<=6;j++){const q=pos(FOC,sim-trail+trail*j/6),[a,b]=tx(q.x,q.y);j?ctx.lineTo(a,b):ctx.moveTo(a,b);}}
  ctx.stroke();ctx.globalAlpha=1;}
 const place=(s,rad,f,label,bg,fg,bd,r)=>{let px,py,ang=0;
  if(view==='circle'){const ps=pitSlot(s,t,R);ang=-Math.PI/2+2*Math.PI*(ps?ps.p:s.p);const rq=ps?ps.r:R;px=cx+rq*Math.cos(ang);py=cy+rq*Math.sin(ang);}else{[px,py]=tx(s.x,s.y);}
  dot(s,t,rad,px,py,ang,f,label,bg,fg,bd,r>R?58:(r<R?-28:null));};
 const near=new Set();
 if(mode!=='solo'&&fi>=0&&!fout){const a=S[fi-1],b=S[fi+1];
  if(a&&!isOut(a.k,t))near.add(a.k);if(b&&!isOut(b.k,t))near.add(b.k);}
 S.forEach((s,r)=>{const out=isOut(s.k,t);if(s.k===FOC||near.has(s.k))return;if(!out&&mode!=='all')return;if(out&&mode==='solo')return;
  let px,py,ang=0;if(view==='circle'){const ps=pitSlot(s,t,R);ang=-Math.PI/2+2*Math.PI*(ps?ps.p:s.p);const rad=ps?ps.r:R;px=cx+rad*Math.cos(ang);py=cy+rad*Math.sin(ang);}else{[px,py]=tx(s.x,s.y);}
  hits.push({k:s.k,x:px,y:py});ctx.fillStyle=out?GREY:D.colors[s.k];ctx.strokeStyle='#0f1115';ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(px,py,out?4.5:5,0,6.2832);ctx.fill();ctx.stroke();
  if(out){ctx.strokeStyle='#0f1115';ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(px-2.5,py-2.5);ctx.lineTo(px+2.5,py+2.5);ctx.moveTo(px+2.5,py-2.5);ctx.lineTo(px-2.5,py+2.5);ctx.stroke();}
  ctx.fillStyle=out?'#667085':'#b4bccb';ctx.font='600 10px Segoe UI,system-ui';ctx.textAlign='center';ctx.textBaseline='middle';
  if(view==='circle')ctx.fillText(D.drivers[s.k],px+Math.cos(ang)*16,py+Math.sin(ang)*16);else ctx.fillText(D.drivers[s.k],px,py-11);});
 for(const k of near){const s=S.find(q=>q.k===k),ahead=S.indexOf(s)<fi,g=F.cum-s.cum;
  const lab=D.drivers[k]+(ahead?'  ▲ ':'  ▼ ')+gapLaps(Math.abs(g));
  place(s,6,false,lab,'rgba(15,17,21,.9)','#d7dce5',D.colors[k],ahead?R+24:R-24);}
 if(fi>=0)place(F,9,true,D.drivers[FOC]+(fout?' · OUT':(inPit(FOC,t)?' · PIT':'')),AC,'#111',null,R);
 const outs=S.filter(q=>isOut(q.k,t));
 if(outs.length){ctx.textAlign='right';ctx.textBaseline='alphabetic';ctx.fillStyle='#7d8696';ctx.font='700 11px Segoe UI,system-ui';
  ctx.fillText('ABANDONS ('+outs.length+')',W-14,22);ctx.font='600 12px Segoe UI,system-ui';ctx.fillStyle='#8f98a8';
  for(let i=0;i<outs.length;i+=5)ctx.fillText(outs.slice(i,i+5).map(q=>D.drivers[q.k]).join('  '),W-14,40+(i/5)*16);}
 // survol : nom complet du pilote sous le curseur
 let hov=null;if(mx>=0){let bd=18*18;for(const h of hits){const d=(h.x-mx)*(h.x-mx)+(h.y-my)*(h.y-my);if(d<bd){bd=d;hov=h;}}}
 cv.style.cursor=hov?'pointer':'default';
 if(hov){const k=hov.k,ri=S.findIndex(q=>q.k===k),o=isOut(k,t),L=[D.full[k],D.team[k]+' · '+(o?'OUT':'P'+(ri+1)),
   o?'':(k===lead.k?'Leader':'+'+gapLaps(lead.cum-S[ri].cum)+' du leader'),'Clic = suivre ce pilote'].filter(Boolean);
  ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.beginPath();ctx.arc(hov.x,hov.y,13,0,6.2832);ctx.stroke();
  ctx.font='700 12px Segoe UI,system-ui';let w=0;L.forEach((l,i)=>{ctx.font=(i===0?'700 ':'500 ')+'12px Segoe UI,system-ui';w=Math.max(w,ctx.measureText(l).width);});
  const bw=w+18,bh=L.length*17+10;let bx=hov.x+16,by=hov.y-bh-6;if(bx+bw>W-4)bx=hov.x-bw-16;if(by<4)by=hov.y+16;
  rr(ctx,bx,by,bw,bh,6);ctx.fillStyle='rgba(22,26,33,.97)';ctx.fill();ctx.strokeStyle=D.colors[k];ctx.lineWidth=1.5;ctx.stroke();
  ctx.textAlign='left';ctx.textBaseline='middle';
  L.forEach((l,i)=>{ctx.font=(i===0?'700 ':'500 ')+'12px Segoe UI,system-ui';ctx.fillStyle=i===0?'#fff':(i===L.length-1?AC:'#aab2c0');ctx.fillText(l,bx+9,by+14+i*17);});}
}
// ➜ Dessine la timeline : tours, statuts, arrêts, curseur.
function drawTL(t,S){
 tc.clearRect(0,0,TW,TH);const y=22,h=10;
 tc.fillStyle='#232933';rr(tc,0,y,TW,h,5);tc.fill();
 for(const [a,b,l] of D.status){if(l==='GREEN')continue;const x0=(a-D.t0)/maxT*TW,x1=(b-D.t0)/maxT*TW;
  tc.globalAlpha=l==='YELLOW'?0.4:0.95;tc.fillStyle=COL[l];tc.fillRect(Math.max(0,x0),y,Math.max(2,x1-x0),h);}
 tc.globalAlpha=1;tc.font='10px Segoe UI,system-ui';tc.textBaseline='alphabetic';tc.textAlign='center';
 if(D.timed){for(let m=0;m*60<=maxT;m+=5){const x=m*60/maxT*TW,big=m%10===0;tc.fillStyle=big?'#7d8696':'#363f50';tc.fillRect(x,y+h,1,big?5:3);if(big)tc.fillText(m+"'",Math.min(TW-8,Math.max(8,x)),y+h+16);}}
 else for(let j=1;j<=D.totalLaps;j++){const x=(LS[j-1]-D.t0)/maxT*TW,big=(j===1||j%5===0);
  tc.fillStyle=big?'#7d8696':'#363f50';tc.fillRect(x,y+h,1,big?5:3);if(big)tc.fillText('T'+j,Math.min(TW-8,Math.max(8,x)),y+h+16);}
 for(const [a,b] of D.pits[FOC]){const x=(a-D.t0)/maxT*TW;tc.fillStyle=AC;
  tc.beginPath();tc.moveTo(x,y-1);tc.lineTo(x-4,y-8);tc.lineTo(x+4,y-8);tc.closePath();tc.fill();}
 const px=sim/maxT*TW;tc.fillStyle='#fff';tc.fillRect(px-1,y-3,2,h+6);tc.beginPath();tc.arc(px,y+h/2,5,0,6.2832);tc.fill();
 const lead=S.find(s=>!isOut(s.k,t))||S[0],lap=Math.min(lapsDone(lead.k,t)+1,D.totalLaps),txt=(D.timed?'':'T'+lap+' · ')+fmtClock(sim);
 tc.font='700 11px Segoe UI,system-ui';const w=tc.measureText(txt).width+12,bx=Math.min(TW-w,Math.max(0,px-w/2));
 rr(tc,bx,0,w,16,6);tc.fillStyle='#e8ecf3';tc.fill();tc.fillStyle='#111';tc.textAlign='center';tc.fillText(txt,bx+w/2,12);
}


// ---------- météo ----------
const COMP=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSO','SO','OSO','O','ONO','NO','NNO'];
// ➜ Convertit un angle en point cardinal (N, NE, O…).
const compass=d=>COMP[Math.round(((d%360)+360)%360/22.5)%16];
// ➜ Trouve la dernière mesure météo disponible à un instant donné.
function wxIdx(t){const a=D.wx.t;let lo=0,hi=a.length-1;if(hi<0)return -1;if(t<a[0])return 0;
 while(lo<hi){const m=(lo+hi+1)>>1;if(a[m]<=t)lo=m;else hi=m-1;}return lo;}
// ➜ Moyenne d'une série en ignorant les valeurs manquantes.
const avg=(arr,n)=>{let s=0,c=0;for(let i=0;i<=n;i++){const v=arr[i];if(v!=null){s+=v;c++;}}return c?s/c:null;};
// ➜ Affiche un pop-up d'alerte (pluie qui arrive, pluie qui s'arrête) pendant quelques secondes.
let toastTimer=null;
function showToast(msg,kind){const e=$('toast');e.className=kind;e.style.display='flex';
 e.innerHTML='<span>'+msg+'</span><button title="Fermer">✕</button>';e.querySelector('button').onclick=()=>{e.style.display='none';};
 clearTimeout(toastTimer);toastTimer=setTimeout(()=>{e.style.display='none';},12000);}
// ➜ Surveille la météo : alerte quand la pluie commence/finit, ou quand les prévisions annoncent de la pluie proche.
let wxPrev=null,wxPrevT=null,fcAlerted={};
function checkWxAlert(t){
 if(D.wx&&D.wx.t&&D.wx.t.length){const i=wxIdx(t),r=!!D.wx.rain[i];
  if(wxPrev!==null&&r!==wxPrev&&wxPrevT!==null&&Math.abs(t-wxPrevT)<240)
   showToast(r?'🌧 <b>Attention : pluie sur le circuit</b> · piste '+(D.wx.track[i]==null?'–':D.wx.track[i].toFixed(0)+' °C'):'☀ La pluie s\'arrête · piste encore humide','rain'.replace('rain',r?'rain':'dry'));
  wxPrev=r;wxPrevT=t;}
 if(LIVE&&follow&&D.forecast){const now=Date.now(),nxt=D.forecast.find(x=>x.ms>now&&x.ms<=now+3600e3&&x.rain>=50);
  const raining=D.wx&&D.wx.rain&&D.wx.rain[D.wx.rain.length-1];
  if(nxt&&!raining&&!fcAlerted[nxt.ms]){fcAlerted[nxt.ms]=1;showToast('🌦 <b>Pluie probable dans ~'+Math.max(1,Math.round((nxt.ms-now)/60000))+' min</b> ('+nxt.rain+' %)','rain');}}}
// ➜ Remplit la carte météo (mesures, vent moyen, prévisions).
function drawWx(t){
 const box=$('wx'),W_=D.wx&&D.wx.t&&D.wx.t.length?D.wx:null,fc=D.forecast&&D.forecast.length?D.forecast:null;
 if(box.style.display!=='flex'){box.style.display='flex';resize();}
 checkWxAlert(t);
 if(!W_&&!fc){$('wxs').textContent='';$('wxt').innerHTML='<div class="wt"><small>Météo</small><i>Pas de données météo disponibles pour cette séance (FastF1 ne les a pas publiées'+(LIVE?" et prévisions injoignables – connexion internet ?":'')+').</i></div>';$('wxt').__h=null;$('fc').style.display='none';$('wxc').style.display='none';return;}
 let tiles='';
 if(W_){const i=wxIdx(t),f=(a,nd)=>a[i]==null?'–':a[i].toFixed(nd);
  const wk=W_.wind[i]==null?null:W_.wind[i]*3.6,wm=avg(W_.wind,i),rain=W_.rain[i];
  // données dérivées utiles : tendance de la piste sur 10 min et rafale
  const a=W_.air[i],h_=W_.hum[i],tr=W_.track[i];
  let j10=i;while(j10>0&&W_.t[i]-W_.t[j10]<600)j10--;
  const dtr=(tr!=null&&W_.track[j10]!=null)?tr-W_.track[j10]:null;
  let gust=null;for(let q=i;q>=0&&W_.t[i]-W_.t[q]<600;q--){if(W_.wind[q]!=null&&(gust==null||W_.wind[q]>gust))gust=W_.wind[q];}
  const col_=v=>v==null?'inherit':(v>0.4?'#e5484d':(v<-0.4?'#58a6ff':'inherit'));
  const extra=
   '<div class="wt"><small>Piste (10 min)</small><b style="color:'+col_(dtr)+'">'+(dtr==null?'–':(dtr>=0?'▲ +':'▼ ')+dtr.toFixed(1)+' °C')+'</b></div>'+
   '<div class="wt"><small>Rafale (10 min)</small><b>'+(gust==null?'–':(gust*3.6).toFixed(0)+' km/h')+'</b></div>';
  const arrow=W_.dir[i]==null?'':'<span style="display:inline-block;transform:rotate('+(W_.dir[i]+180)+'deg)">↑</span> ';
  tiles=
   '<div class="wt"><small>Air</small><b>'+f(W_.air,1)+' °C</b></div>'+
   '<div class="wt"><small>Piste</small><b>'+f(W_.track,1)+' °C</b></div>'+
   '<div class="wt"><small>Humidité</small><b>'+f(W_.hum,0)+' %</b></div>'+
   '<div class="wt"><small>Vent'+(W_.dir[i]==null?'':' ('+compass(W_.dir[i])+')')+'</small><b>'+arrow+(wk==null?'–':wk.toFixed(0))+' km/h</b></div>'+
   '<div class="wt"><small>Vent moyen</small><b>'+(wm==null?'–':(wm*3.6).toFixed(0))+' km/h</b></div>'+
   '<div class="wt"><small>Pluie</small><b style="color:'+(rain?'#58a6ff':'inherit')+'">'+(rain?'OUI 🌧':'Non')+'</b></div>'+extra;
  $('wxs').textContent='· mesures sur le circuit';}
 else{$('wxs').textContent='· prévisions';
  tiles='<div class="wt"><small>Mesures</small><i>En attente des mesures…</i></div>';}
 if($('wxt').__h!==tiles){$('wxt').innerHTML=tiles;$('wxt').__h=tiles;}
 drawWxChart(W_,t);
 const fb=$('fc');
 if(fc){const nowMs=LIVE?Date.now():0,list=fc.filter(x=>x.ms>=nowMs-3600e3).slice(0,4);
  const h=list.map(x=>'<div class="fch">'+new Date(x.ms).toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit'})+'<b>'+Math.round(x.temp)+'°</b><span class="'+(x.rain>=40?'rn':'')+'">💧'+(x.rain==null?'–':x.rain)+'%</span><br>'+Math.round(x.wind)+' km/h</div>').join('');
  if(fb.__h!==h){fb.innerHTML=h;fb.__h=h;}fb.style.display='';}else fb.style.display='none';
}
// ➜ Dessine la courbe température air/piste avec les périodes de pluie.
function drawWxChart(W_,t){
 const c=$('wxc'),w=Math.max(150,(c.parentElement.clientWidth||210)-2),h=W_?Math.max(90,Math.min(260,(c.parentElement.clientHeight||110)-2)):0,dpr=window.devicePixelRatio||1;
 if(!W_){c.style.display='none';return;}c.style.display='';
 if(c.__w!==w||c.__h!==h){c.style.width=w+'px';c.style.height=h+'px';c.width=w*dpr;c.height=h*dpr;c.__w=w;c.__h=h;}
 const g=c.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,w,h);
 const T=W_.t,x0=T[0],x1=Math.max(T[T.length-1],x0+1),px=v=>34+(v-x0)/(x1-x0)*(w-44);
 const vals=[].concat(W_.air,W_.track).filter(v=>v!=null);if(!vals.length)return;
 let lo=Math.min(...vals)-1,hi=Math.max(...vals)+1;const py=v=>10+(1-(v-lo)/(hi-lo))*(h-30);
 g.font='10px Segoe UI,system-ui';g.textAlign='right';g.fillStyle='#7d8696';
 g.strokeStyle='#232933';g.lineWidth=1;
 for(let k=0;k<=2;k++){const v=lo+(hi-lo)*k/2,y=py(v);g.beginPath();g.moveTo(34,y);g.lineTo(w-10,y);g.stroke();g.fillText(v.toFixed(0)+'°',30,y+3);}
 g.fillStyle='rgba(88,166,255,.25)';for(let i=0;i<T.length;i++)if(W_.rain[i]){const a=px(T[i]),b=i+1<T.length?px(T[i+1]):a+3;g.fillRect(a,10,Math.max(2,b-a),h-30);}
 const line=(arr,col)=>{g.strokeStyle=col;g.lineWidth=2;g.beginPath();let s=false;
  arr.forEach((v,i)=>{if(v==null)return;const x=px(T[i]),y=py(v);if(!s){g.moveTo(x,y);s=true;}else g.lineTo(x,y);});g.stroke();};
 line(W_.track,'#f5c542');line(W_.air,'#58a6ff');
 const cx=Math.min(Math.max(px(t),34),w-10);g.strokeStyle='#e6e9ef';g.lineWidth=1.5;g.beginPath();g.moveTo(cx,6);g.lineTo(cx,h-20);g.stroke();
 g.textAlign='left';g.fillStyle='#f5c542';g.fillText('● Piste',38,h-6);g.fillStyle='#58a6ff';g.fillText('● Air',84,h-6);
 g.fillStyle='rgba(88,166,255,.8)';g.fillText('▮ Pluie',118,h-6);
}

// ---------- courbes d'usure ----------
// ➜ Dessine la courbe d'usure du pneu actuel et sa prévision.
function drawTyre(lap,comp,age){
 const c=$('tyc'),w=Math.max(200,($('c4').clientWidth||300)-26),h=210,dpr=window.devicePixelRatio||1;
 if(c.__w!==w){c.style.width=w+'px';c.style.height=h+'px';c.width=w*dpr;c.height=h*dpr;c.__w=w;}
 const g=c.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,w,h);
 if(lap<5&&!D.timed){g.fillStyle='#7d8696';g.font='12px Segoe UI,system-ui';g.textAlign='center';g.fillText('Dès le tour 5',w/2,h/2);$('tyn').textContent='';return;}
 const names=Object.keys(D.models),XM=40,ml=44,mb=34,pw=w-ml-8,ph=h-mb-8,pts=[],wsT=wetState(D.t0+sim,wxNow(D.t0+sim));
 const mc=D.drivers.length?(D.tyres[FOC]||[]):[];
 for(let L=2;L<lap;L++){const lt=(D.lapTimes[FOC]||[])[L-1],tl=mc[L-1],a=(D.ages[FOC]||[])[L-1];
  if(lt!=null&&a!=null&&tl===N2L[comp]&&lt<D.medLap*1.07)pts.push([a,lt+D.fuel*(L-lap)]);}
 let lo=1e9,hi=-1e9;
 for(const n of names)for(let a=1;a<=XM;a++){const y=D.models[n].base+D.models[n].deg*a-D.fuel*lap;lo=Math.min(lo,y);hi=Math.max(hi,y);}
 for(const [,y] of pts){lo=Math.min(lo,y);hi=Math.max(hi,y);}
 if(!(hi>lo)){hi=lo+1;}const pad=(hi-lo)*.05;lo-=pad;hi+=pad;
 const X=a=>ml+(a-1)/(XM-1)*pw,Y=y=>8+(1-(y-lo)/(hi-lo))*ph;
 g.strokeStyle='#232933';g.lineWidth=1;g.fillStyle='#7d8696';g.font='10px Segoe UI,system-ui';g.textAlign='right';
 for(let k=0;k<=3;k++){const v=lo+(hi-lo)*k/3,y=Y(v);g.beginPath();g.moveTo(ml,y);g.lineTo(ml+pw,y);g.stroke();g.fillText(fmtLap(v).slice(0,-1),ml-5,y+3);}
 g.textAlign='center';for(let a=5;a<=XM;a+=5)g.fillText(a,X(a),h-18);g.fillText('âge du pneu (tours)',ml+pw/2,h-4);
 for(const n of names){g.strokeStyle=TY[N2L[n]]||TY['?'];g.lineWidth=n===comp?3:1.5;const slick=(n!=='INTERMEDIATE'&&n!=='WET');g.globalAlpha=n===comp?1:((wsT.lvl>=1&&slick)?0.18:0.65);g.beginPath();
  for(let a=1;a<=XM;a++){const y=D.models[n].base+D.models[n].deg*a-D.fuel*lap;a===1?g.moveTo(X(a),Y(y)):g.lineTo(X(a),Y(y));}g.stroke();}
 g.globalAlpha=.9;g.fillStyle=TY[N2L[comp]]||'#fff';for(const [a,y] of pts){g.beginPath();g.arc(X(a),Y(y),2.6,0,6.2832);g.fill();}
 g.globalAlpha=1;
 if(D.models[comp]){const m=D.models[comp],a=Math.min(XM,Math.max(1,age)),y=m.base+m.deg*a-D.fuel*lap;
  g.fillStyle=AC;g.strokeStyle='#0f1115';g.lineWidth=2;g.beginPath();g.arc(X(a),Y(y),5.5,0,6.2832);g.fill();g.stroke();
  const leg=names.map(n=>'<span class="tyre" style="border-color:'+TY[N2L[n]]+';color:'+TY[N2L[n]]+';background:'+TY[N2L[n]]+'22">'+N2L[n]+'</span> '+D.models[n].deg.toFixed(3)+' s/t').join(' &nbsp; ');
  $('tyn').innerHTML='<b class="hl">'+comp.charAt(0)+comp.slice(1).toLowerCase()+'</b> à '+age+' tours : <b>'+fmtLap(y)+'</b> · dégradation ≈ '+m.deg.toFixed(3)+' s/tour<br>Points = vos tours réels (corrigés du carburant)'+(wsT.lvl>=1?'. <span style="color:#58a6ff">Piste humide : courbes slick estompées (temps non représentatifs)</span>':'')+'.<br>Dégradation : '+leg;}
 else $('tyn').textContent='Pas de modèle pour ce pneu.';
}

// ---------- panneaux ----------
// ➜ Météo « à l'instant t » : pluie, températures, vent (None si pas de mesures).
function wxNow(t){if(!D.wx||!D.wx.t||!D.wx.t.length)return null;const i=wxIdx(t);return {rain:!!D.wx.rain[i],track:D.wx.track[i],air:D.wx.air[i],wind:D.wx.wind[i]==null?null:D.wx.wind[i]*3.6};}
// ➜ Moyenne des temps au tour prévus sur n tours avec une gomme (âge de départ a0), à carburant décroissant.
function avgPace(nc,a0,lap,n){const m=modelOf(nc);if(!m)return null;let s=0;for(let i=0;i<n;i++)s+=m.base+m.deg*(a0+i)-D.fuel*(lap+i);return s/n;}
// ➜ Estime l'état de la piste (sèche / en train de sécher / mouillée) : pluie mesurée, pluie récente ET pneus choisis par le plateau.
function wetState(t,w){
 let run=0,wetN=0;for(let k=0;k<N;k++){if(isOut(k,t))continue;const l=Math.min(lapsDone(k,t)+1,D.totalLaps),c=(D.tyres[k]||[])[l-1];
  if(c==='?'||c==null)continue;run++;if(c==='I'||c==='W')wetN++;}
 const fw=run?wetN/run:0;let ago=null;
 if(D.wx&&D.wx.t&&D.wx.t.length){for(let i=wxIdx(t);i>=0;i--){if(D.wx.rain[i]){ago=t-D.wx.t[i];break;}if(t-D.wx.t[i]>3600)break;}}
 const rainNow=!!(w&&w.rain),recent=ago!=null&&ago<=1500,parts=[];
 if(rainNow)parts.push('pluie en cours');else if(recent)parts.push('pluie il y a '+Math.max(1,Math.round(ago/60))+' min');
 if(fw>=0.15)parts.push(Math.round(fw*100)+' % du plateau en pneus pluie');
 let lvl=0;
 if(rainNow||fw>=0.5||(recent&&fw>=0.2))lvl=2;else if(recent||fw>=0.15)lvl=1;
 return {lvl,fw,ago,rainNow,txt:lvl===2?'piste mouillée':(lvl===1?'piste humide, elle sèche':'piste sèche'),why:parts.join(' · ')};}
// ➜ Avis sur un changement de gomme (✔ bon / ● neutre / ✘ non) : état de la piste d'abord, puis gain de temps, usure, température.
function verdict(r,comp,w,rem,tot,lap,ws){
 const wet=(r.nc==='INTERMEDIATE'||r.nc==='WET'),why=[];let lvl;
 if(r.nc===comp)return {lvl:1,txt:'Pneu actuel',why:''};
 if(!wet){   // pneu slick
  if(ws.lvl===2)return {lvl:-1,txt:'Piste mouillée : slick interdit',why:ws.why};
  if(ws.lvl===1){if(ws.fw<0.3&&ws.ago!=null&&ws.ago>=900)return {lvl:1,txt:'Slick possible si trajectoire sèche',why:ws.why};
   return {lvl:0,txt:'Trop tôt : piste encore humide',why:ws.why};}
 }else{      // pneu pluie
  if(ws.lvl===0)return {lvl:-1,txt:'Piste sèche',why:''};
  if(ws.lvl===2)return {lvl:2,txt:r.nc==='WET'?'Adapté (forte pluie)':'Adapté piste mouillée',why:ws.why};
  return {lvl:r.nc==='INTERMEDIATE'?2:0,txt:r.nc==='INTERMEDIATE'?'Adapté piste qui sèche':'Trop de pluie pour la piste',why:ws.why};}
 if(rem<=1)return {lvl:0,txt:'Arrêt inutile (fin de course)',why:''};
 if(r.gain==null)return {lvl:0,txt:'Pas de donnée',why:''};
 lvl=r.gain>2?2:(r.gain>-1.5?1:0);
 if(lvl===2)why.push('gain '+r.gain.toFixed(1)+' s');else if(lvl===1)why.push(r.gain.toFixed(1)+' s');else why.push('perte '+Math.abs(r.gain).toFixed(1)+' s');
 const m=modelOf(r.nc),endWear=m?m.deg*Math.min(rem,30):0;
 if(rem>14&&endWear>2.6){lvl=Math.max(0,lvl-1);why.push('usure forte');}
 if(w&&w.track!=null){if(r.nc==='SOFT'&&w.track>=45&&rem>10){lvl=Math.max(0,lvl-1);why.push('piste chaude '+w.track.toFixed(0)+'°');}
  if(r.nc==='HARD'&&w.track<=25){lvl=Math.max(0,lvl-1);why.push('piste froide '+w.track.toFixed(0)+'°');}}
 return {lvl,txt:lvl>=2?'Bonne idée':(lvl===1?'Neutre':'Pas rentable'),why:why.join(' · ')};}
// ➜ Carte « Analyse des gommes » : pour chaque pneu, tour moyen prévu, écart avec le dernier tour et avis (à partir du T5).
function tyreAdvice(lap,comp,age,st,t,out,lt){
 let h='<div class="ch">Analyse des gommes <small>· tour '+lap+' · '+D.drivers[FOC]+'</small></div>';
 if(out)return h+'<div class="note">Pilote hors course.</div>';
 if(lap<5)return h+'<div class="note">Disponible à partir du tour 5.</div>';
 const tot=D.totalKnown===false?lap+20:D.totalLaps,rem=Math.max(1,tot-lap+1);
 let rows=compare(lap,tot,comp,age);
 if(!rows.length)rows=ALL5.map(nc=>({nc,bl:lap,vsc:0,sc:0,gain:modelOf(nc)?0:null}));
 const w=wxNow(t),ws=wetState(t,w),n=Math.max(1,Math.min(8,rem)),stCol=['#3fb950','#f5c542','#58a6ff'][ws.lvl];
 h+='<div class="kv"><span>Piste</span><b style="color:'+stCol+'" title="'+ws.why+'">'+ws.txt.charAt(0).toUpperCase()+ws.txt.slice(1)+'</b></div>';
 const base=modelOf(comp)?avgPace(comp,age,lap,n):null,fac=st==='SC'?D.neu.SC:(st==='VSC'?D.neu.VSC:1),pitNow=D.pitLoss*fac;
 h+='<table class="tt"><tr><th>Gomme</th><th title="Écart de rythme par tour vs votre pneu actuel, sans compter l\'arrêt">Rythme</th><th title="Temps gagné (+) ou perdu (−) sur le reste de la course, ARRÊT AUX STANDS INCLUS">Bilan arrêt</th><th>Avis</th></tr>';
 let best=null;
 for(const r of rows){const wetc=(r.nc==='INTERMEDIATE'||r.nc==='WET'),m=modelOf(r.nc),a0=r.nc===comp?age:1,v=verdict(r,comp,w,rem,tot,lap,ws);r.v=v;
  const reliable=m&&!(ws.lvl>=1&&!wetc)&&!(ws.lvl===0&&wetc),avg=reliable?avgPace(r.nc,a0,lap,n):null,d=(avg==null||base==null)?null:avg-base,cur=r.nc===comp;
  if(!cur&&v.lvl>=1&&(!best||v.lvl>best.v.lvl||(v.lvl===best.v.lvl&&(r.gain||0)>(best.gain||0))))best=r;
  const L=N2L[r.nc],ok=v.lvl>=1,est=m&&m.est?'<small title="estimé : ce pneu n\'a pas roulé"> ~</small>':'';
  h+='<tr'+(cur?' class="curr"':'')+' title="'+v.txt+(v.why?' · '+v.why:'')+'"><td><span class="tyre" style="border-color:'+TY[L]+';color:'+TY[L]+';background:'+TY[L]+'22">'+L+'</span> '+({SOFT:'Soft',MEDIUM:'Medium',HARD:'Hard',INTERMEDIATE:'Inter',WET:'Pluie'})[r.nc]+(cur?' <small>(actuel)</small>':'')+'</td>'+
   '<td>'+(cur?'<span style="color:var(--mut)">réf.</span>':(d==null?'<span style="color:var(--mut)">–</span>':'<span class="'+(d<=0?'pos2':'neg')+'">'+(d>0?'+':'')+d.toFixed(1)+' s</span>'+est))+'</td>'+
   '<td>'+(cur||!reliable||r.gain==null?'<span style="color:var(--mut)">–</span>':'<span class="'+(r.gain>=0?'pos2':'neg')+'">'+(r.gain>0?'+':'')+r.gain.toFixed(0)+' s</span>')+'</td>'+
   '<td class="ok" style="color:'+(ok?'#3fb950':'#e5484d')+'">'+(ok?'✔':'✘')+'</td></tr>';}
 h+='</table>';
 const cmpWet=(comp==='INTERMEDIATE'||comp==='WET'),nm=x=>({SOFT:'Soft',MEDIUM:'Medium',HARD:'Hard',INTERMEDIATE:'Inter',WET:'Pluie'})[x];
 let rec;
 if(rem<=1)rec='Dernier tour : aucun arrêt possible.';
 else if(ws.lvl===2)rec=cmpWet?'Rester sur '+nm(comp)+' (piste mouillée).':(best?'Piste mouillée : passer en '+nm(best.nc)+'.':'Piste mouillée : pneus pluie nécessaires.');
 else if(ws.lvl===1)rec=cmpWet?'Garder les '+nm(comp)+' tant que la piste n\'est pas sèche.':'Attendre : piste encore humide.';
 else if(cmpWet)rec='Piste sèche : repasser en slick dès que possible.';
 else if(best)rec='Meilleure option : '+nm(best.nc)+' ('+(best.gain>=0?'+':'')+best.gain.toFixed(1)+' s vs rester en piste).';
 else{const used=new Set((D.tyres[FOC]||[]).slice(0,lap).filter(c=>c==='S'||c==='M'||c==='H'));
  rec=(used.size<2&&!cmpWet)?'Rester en piste pour l\'instant : un arrêt reste obligatoire (2 gommes), voir la stratégie conseillée.':'Rester en piste : aucun arrêt ne fait gagner du temps.';}
 return h+'<div class="note"><span class="hl">'+rec+'</span></div>';}
// ➜ Plan de course : nombre d'arrêts, tours et gommes les plus rapides (usure, rythme du pilote, trafic en sortie des stands, VSC/SC, météo, règle des 2 gommes).
const planCache={};
function stratPlan(S,t,lap,comp,age,st,out){
 let h='<div class="ch" style="margin-top:8px">Stratégie conseillée <small>· '+D.drivers[FOC]+'</small></div>';
 if(out)return h+'<div class="note">Pilote hors course.</div>';
 if(lap<4)return h+'<div class="note">Disponible à partir du tour 4.</div>';
 const tot=D.totalKnown===false?lap+20:D.totalLaps;
 if(tot-lap+1<=3)return h+'<div class="note">Fin de course : aucun arrêt utile.</div>';
 const w=wxNow(t),ws=wetState(t,w);
 if(ws.lvl>=1)return h+'<div class="note">Piste '+(ws.lvl===2?'mouillée':'humide')+' : le choix dépend d\'abord de la météo (voir l\'analyse des gommes). Le plan d\'usure reprendra quand la piste sera sèche.</div>';
 const key=FOC+'|'+lap+'|'+comp+'|'+age+'|'+st+'|'+Math.round((w&&w.track)||0);if(planCache[key])return h+planCache[key];
 const DRY=['SOFT','MEDIUM','HARD'].filter(c=>modelOf(c)),BIT={SOFT:1,MEDIUM:2,HARD:4},pc=m=>(m&1)+((m>>1)&1)+((m>>2)&1);
 if(!DRY.length||!modelOf(comp))return h+'<div class="note">Pas assez de données de rythme.</div>';
 // pneu ajusté à la température de piste
 const adj=c=>{const m=modelOf(c);let b=m.base,d=m.deg;if(w&&w.track!=null){if(c==='SOFT'&&w.track>=45)d*=1.15;if(c==='HARD'&&w.track<=25)b+=0.3;}return {b,d};};
 // écart du pilote par rapport au modèle (médiane sur ses derniers tours propres)
 const ds=[];for(let j=Math.max(1,lap-7);j<lap-1;j++){const lt=D.lapTimes[FOC][j],cl=L2N[D.tyres[FOC][j]],a=D.ages[FOC][j];
  if(lt==null||!cl||a==null||a<2||!modelOf(cl))continue;const A=adj(cl);ds.push(lt+D.fuel*(j+1)-(A.b+A.d*a));}
 ds.sort((a,b)=>a-b);const off=ds.length?Math.max(-3,Math.min(3,ds[Math.floor(ds.length/2)])):0;
 const hist=(D.tyres[FOC]||[]).slice(0,lap),rule=!hist.some(c=>c==='I'||c==='W');
 let mask0=0;for(const c of hist){const n=L2N[c];if(n&&BIT[n])mask0|=BIT[n];}if(BIT[comp])mask0|=BIT[comp];
 const fuel=D.fuel;
 const fresh=(c,s,e)=>{const A=adj(c),n=e-s+1;return A.b*n+A.d*n*(n+1)/2-fuel*(s+e)*n/2+off*n;};
 const first=(e)=>{const A=adj(comp),n=e-lap+1;return A.b*n+A.d*(n*age+n*(n-1)/2)-fuel*(lap+e)*n/2+off*n;};
 // trafic : où ressortirait-on par rapport aux voitures proches (rythme de chacun projeté)
 const lead=S.find(q=>!isOut(q.k,t)),F=S.find(q=>q.k===FOC),paceOf=k=>{const a=(D.lapTimes[k]||[]).slice(Math.max(0,lapsDone(k,t)-4),lapsDone(k,t)).filter(v=>v!=null).sort((x,y)=>x-y);return a.length?a[Math.floor(a.length/2)]:D.medLap;};
 const mine=paceOf(FOC),cars=S.filter(q=>q.k!==FOC&&!isOut(q.k,t)).map(q=>({a:(q.cum-F.cum)*D.medLap,dp:paceOf(q.k)-mine}));
 const fac=st==='SC'?D.neu.SC:(st==='VSC'?D.neu.VSC:1);
 const exitAt=(b,L)=>{const m=b-lap+1;let pos=1,tr=0;
  for(const c of cars){const a=c.a-m*c.dp+L;if(a>0){pos++;if(a<2)tr+=1.0;else if(a<5)tr+=0.5;}}return {pos,tr:Math.min(4,tr)};};
 const pl=(b,fc)=>{const L=D.pitLoss*(b===lap?fc:1),e=exitAt(b,L);return L+(b===lap&&fc<1?0.4*e.tr:e.tr);};
 const minS=4,memo=new Map();
 const f=(n,s,c,mask)=>{const k=n+'|'+s+'|'+c+'|'+mask;if(memo.has(k))return memo.get(k);let best={cost:1e18,stops:[]};
  if(n===0){if(!rule||pc(mask)>=2)best={cost:fresh(c,s,tot),stops:[]};}
  else for(let b=s+minS-1;b<=tot-minS;b++){const base=fresh(c,s,b)+pl(b,1);
   for(const c2 of DRY){const r=f(n-1,b+1,c2,mask|BIT[c2]);if(base+r.cost<best.cost)best={cost:base+r.cost,stops:[{lap:b,comp:c2}].concat(r.stops)};}}
  memo.set(k,best);return best;};
 const plan=(n,fc)=>{if(n===0)return (!rule||pc(mask0)>=2)?{cost:first(tot),stops:[]}:null;let best=null;
  for(let b=lap;b<=tot-minS;b++){const base=first(b)+pl(b,fc);for(const c2 of DRY){const r=f(n-1,b+1,c2,mask0|BIT[c2]);
   if(base+r.cost<best?.cost||!best){if(base+r.cost<1e17)best={cost:base+r.cost,stops:[{lap:b,comp:c2}].concat(r.stops)};}}}return best;};
 const maxN=Math.min(3,Math.floor((tot-lap)/minS));const plans=[];for(let n=0;n<=maxN;n++){const p=plan(n,fac);if(p)plans.push({n,...p});}
 if(!plans.length)return h+'<div class="note">Aucun plan valide.</div>';
 plans.sort((a,b)=>a.cost-b.cost);const best=plans[0];
 const badge=c=>{const L=N2L[c];return '<span class="tyre" style="border-color:'+TY[L]+';color:'+TY[L]+';background:'+TY[L]+'22">'+L+'</span>';};
 const nm=x=>({SOFT:'Soft',MEDIUM:'Medium',HARD:'Hard'})[x];
 // par plan : temps perdu aux stands (perte + trafic) et position estimée à la sortie du 1er arrêt
 for(const p of plans){let lost=0,pos=null;p.stops.forEach((q,i)=>{const L=D.pitLoss*(q.lap===lap?fac:1),e=exitAt(q.lap,L);lost+=L+(q.lap===lap&&fac<1?0.4*e.tr:e.tr);if(i===0)pos=e.pos;});p.lost=lost;p.pos=pos;}
 const cur=F?S.indexOf(F)+1:null;
 let o='<table class="tt"><tr><th>Pit</th><th>Plan</th><th title="Temps perdu aux stands, trafic compris">Perdu</th><th title="Position estimée à la sortie du 1er arrêt">Sortie</th><th>Écart</th></tr>'+
  plans.map((p,i)=>'<tr'+(i===0?' class="curr"':'')+'><td>'+p.n+'</td><td>'+(p.stops.length?p.stops.map(q=>'T'+q.lap+' '+badge(q.comp)).join(' '):'<span style="color:var(--mut)">aucun</span>')+'</td><td>'+(p.n?'−'+p.lost.toFixed(0)+' s':'–')+'</td><td>'+(p.pos?'P'+p.pos:'P'+cur)+'</td><td>'+(i===0?'<span class="pos2">meilleur</span>':'<span class="neg">+'+(p.cost-best.cost).toFixed(1)+' s</span>')+'</td></tr>').join('')+'</table>';
 planCache[key]=o;return h+o;}
// ➜ État de la séance de qualification à l'instant t : segment en cours (Q1/Q2/Q3), temps restant (horloge arrêtée sous drapeau rouge).
function qState(t){const sg=(D.clock&&D.clock.length)?D.clock:((D.q&&D.q.seg)||[]);if(!sg.length)return {i:0,name:'Q1',phase:'before',rem:0};
 if(t<sg[0].s)return {i:sg[0].i,name:sg[0].n,phase:'before',rem:sg[0].dur};
 let c=sg[0];for(const x of sg)if(x.s<=t)c=x;
 const te=Math.min(t,c.e);let el=te-c.s;for(const [a,b] of c.p){const lo=Math.max(a,c.s),hi=Math.min(b,te);if(hi>lo)el-=hi-lo;}
 const rem=Math.max(0,c.dur-el);
 return {i:c.i,name:c.n,phase:t>=c.e?'ended':(rem<=0?'flag':'run'),rem,last:c===sg[sg.length-1]};}
// ➜ Meilleur temps d'un pilote dans un segment donné (Q1/Q2/Q3) à l'instant t.
function segBest(k,t,sg){const d=lapsDone(k,t),a=D.lapTimes[k],ls=D.q.lapSeg[k];let m=null;for(let j=0;j<d;j++){const v=a[j];if(v!=null&&ls[j]===sg&&(m==null||v<m))m=v;}return m;}
// ➜ Classement des qualifs : temps du segment en cours ; éliminés en bas (rouge plein) ; zone d'élimination en cours (rouge clair).
function qRank(t){
 const qs=qState(t),s=qs.i,res=[],map={};
 for(let k=0;k<N;k++){const el=D.q.elim[k],out=(el<2)&&(el<s||(el===s&&qs.phase==='ended')),seg=out?el:s;
  const x={k,out,danger:false,seg,best:qs.phase==='before'&&!out?null:segBest(k,t,seg)};res.push(x);map[k]=x;}
 const ref={};for(const x of res){if(x.best!=null&&(ref[x.seg]==null||x.best<ref[x.seg]))ref[x.seg]=x.best;}for(const x of res)x.gap=(x.best!=null&&ref[x.seg]!=null)?x.best-ref[x.seg]:null;
 res.sort((a,b)=>(a.out-b.out)||(a.out?(b.seg-a.seg):0)||((a.best==null?1e9:a.best)-(b.best==null?1e9:b.best))||(a.k-b.k));
 const adv=D.q.adv[s]; // places qualificatives du segment en cours
 if(adv!=null&&(qs.phase==='run'||qs.phase==='flag')){const alive=res.filter(x=>!x.out);
  if(alive.filter(x=>x.best!=null).length>=adv)alive.forEach((x,i)=>{x.danger=i>=adv;});}
 return {qs,res,map};}
// ➜ Texte du compteur de qualif (« Q1 · 12:34 restantes », « Q2 terminée »…).
function qLabel(qs){const f=v=>String(Math.floor(v/60)).padStart(2,'0')+':'+String(Math.floor(v%60)).padStart(2,'0');
 if(qs.phase==='before')return qs.name+' · départ';if(qs.phase==='run')return qs.name+' · '+f(qs.rem)+' restantes';
 if(qs.phase==='flag')return qs.name+' · drapeau à damier';return qs.last?(D.q?'Qualifications terminées':'Séance terminée'):qs.name+' terminée';}
// ➜ Secteurs d'un pilote à l'instant t : dernier tour, meilleur perso, record de la séance (et son détenteur), écart.
function secTable(t,k0){const rec=[1e9,1e9,1e9],who=[-1,-1,-1],me=[1e9,1e9,1e9],last=[null,null,null];
 for(let k=0;k<N;k++){const dn=lapsDone(k,t);for(let l=0;l<dn;l++){const r=D.sec[k][l];if(!r)continue;
  for(let i=0;i<3;i++){const v=r[i];if(v==null)continue;if(v<rec[i]){rec[i]=v;who[i]=k;}if(k===k0&&v<me[i])me[i]=v;}}}
 const dn=lapsDone(k0,t);if(dn>0&&D.sec[k0][dn-1])for(let i=0;i<3;i++)last[i]=D.sec[k0][dn-1][i];
 return {rec,who,me,last};}
// ➜ Carte « Secteurs » : S1/S2/S3 du pilote suivi, détenteur du meilleur secteur et différence ; tour idéal.
function sectorCard(t){
 const T=secTable(t,FOC),fm=v=>v==null||v>=1e8?'–':v.toFixed(3),has=T.rec[0]<1e8;
 let h='<div class="ch">Secteurs <small>· '+D.drivers[FOC]+'</small></div>';
 if(!has)return h+'<div class="note">Pas encore de temps de secteur.</div>';
 h+='<table class="tt sx"><colgroup><col style="width:11%"><col style="width:21%"><col style="width:21%"><col style="width:31%"><col style="width:16%"></colgroup><tr><th>S</th><th>Dernier</th><th>Perso</th><th>Record</th><th>Écart</th></tr>';
 let sumMe=0,sumRec=0,okMe=true;
 for(let i=0;i<3;i++){const L=T.last[i],me=T.me[i],rc=T.rec[i],dm=(me<1e8)?me-rc:null,holder=T.who[i]>=0?D.drivers[T.who[i]]:'–',isRec=T.who[i]===FOC;
  if(me<1e8)sumMe+=me;else okMe=false;sumRec+=rc;
  const cl=L==null?'':(L<=rc+0.0005?'sp':(L<=me+0.0005?'sg':'sy'));
  h+='<tr><td><b>S'+(i+1)+'</b></td><td class="'+cl+'">'+fm(L)+'</td><td>'+fm(me)+'</td><td><span class="sp">'+fm(rc)+'</span><small>'+holder+'</small></td>'+
   '<td>'+(dm==null?'–':(isRec||dm<0.0005?'<span class="sp">★</span>':'<span class="neg">+'+dm.toFixed(3)+'</span>'))+'</td></tr>';}
 const idealMe=okMe?sumMe:null;
 h+='<tr><td colspan="2"><b>Idéal</b></td><td>'+(idealMe==null?'–':fmtLap(idealMe))+'</td><td><span class="sp">'+fmtLap(sumRec)+'</span></td><td>'+(idealMe==null?'–':(idealMe-sumRec<0.0005?'<span class="sp">★</span>':'<span class="neg">+'+(idealMe-sumRec).toFixed(3)+'</span>'))+'</td></tr></table>';
 return h+'<div class="note"><span class="sp">Violet</span> = record de la séance · <span class="sg">vert</span> = meilleur du pilote · Écart = meilleur du pilote − record. ★ = détient le record.</div>';}
// ➜ Résumé compact des arrêts (sous l'analyse des gommes) : temps perdu et place si on s'arrête maintenant (vert/VSC/SC) + arrêts réels.
function pitSummary(P,st2,tot){
 let h='<div class="ch" style="margin-top:8px">Si arrêt maintenant</div>';
 h+=P?'<div class="pitl">'+P.list.map((g,i)=>'<span class="'+(i===P.act?'hl':'')+'">'+g.n+' −'+g.loss.toFixed(1)+' s → P'+g.place+'</span>').join(' · ')+'</div>':'<div class="note">Pilote hors course.</div>';
 h+='<div class="ch" style="margin-top:6px">Arrêts réels</div>';
 h+=st2.length?'<div class="pitl">'+st2.map(s=>'T'+s.lap+(s.status!=='GREEN'?' '+s.status:'')+' · '+s.lane.toFixed(1)+' s'+(s.loss==null?'':' (−'+s.loss.toFixed(1)+')')).join(' · ')+'</div>':'<div class="note">Aucun arrêt.</div>';
 return h;}
let PITH='';
// ➜ Meilleur tour d'un pilote à un instant donné (None si aucun tour chronométré).
function bestOf(k,t){const d=lapsDone(k,t),a=D.lapTimes[k];let m=null;for(let j=0;j<d;j++){const v=a[j];if(v!=null&&(m==null||v<m))m=v;}return m;}
// ➜ Panneaux du mode essais / qualifs : classement au meilleur tour, fiche pilote, liste de ses tours, usure.
function sideTimed(S,t,st){
 const now=performance.now();if(now-lastSide<150)return;lastSide=now;
 const bests=S.map(s=>QR?QR.map[s.k].best:bestOf(s.k,t)),lb=bests.find((b,i)=>b!=null&&!(QR&&QR.map[S[i].k].out)),fi=S.findIndex(s=>s.k===FOC);
 const lbest=bests.find((b,i)=>b!=null&&!(QR&&QR.map[S[i].k].out));
 $('lb').innerHTML=S.map((s,i)=>{const k=s.k,lap=Math.min(lapsDone(k,t)+1,D.totalLaps),b=bests[i],qx=QR?QR.map[k]:null;
  const g=qx?qx.gap:(b!=null&&lbest!=null?b-lbest:null),gp=b==null?'':(g==null||g===0?'':'+'+g.toFixed(3));
  return '<div class="row'+(k===FOC?' f':'')+(qx&&qx.out?' qo':(qx&&qx.danger?' qd':''))+'" data-k="'+k+'" title="'+D.full[k]+' · '+D.team[k]+'"><span class="ps">'+(i+1)+'</span><span class="bar" style="background:'+D.colors[k]+'"></span><span class="nm">'+D.drivers[k]+'</span>'+tyreBadge(k,lap)+'<span class="tm">'+(b==null?'–':fmtLap(b))+'</span><span class="gp2">'+gp+'</span></div>';}).join('');
 const done=lapsDone(FOC,t),lap=Math.min(done+1,D.totalLaps),letter=D.tyres[FOC][lap-1]||'?',comp=L2N[letter]||'',age=D.ages[FOC][lap-1];
 const lts=D.lapTimes[FOC],best=bests[fi],lt=done>0?lts[done-1]:null,sb=secBests(t,FOC),lr=done>0?D.sec[FOC][done-1]:null;
 const secHtml=lr?'<span class="secs">'+lr.map((v,i)=>v==null?'<span>–</span>':'<span class="'+(v<=sb.all[i]+0.0005?'sp':(v<=sb.me[i]+0.0005?'sg':'sy'))+'">'+v.toFixed(3)+'</span>').join('')+'</span>':'–';
 const nl=lts.slice(0,done).filter(v=>v!=null).length;
 $('c1').innerHTML='<div class="dh"><span class="sw" style="background:'+D.colors[FOC]+'"></span><div><div class="dn">'+D.full[FOC]+'</div><div class="ds">'+D.team[FOC]+'</div></div><div class="pos">'+(best==null?'–':'P'+(fi+1))+'</div></div>'+(QR&&QR.map[FOC].out?'<div class="note" style="color:#e5484d;margin:0 0 4px">Éliminé en '+D.q.seg.find(x=>x.i===QR.map[FOC].seg).n+'</div>':(QR&&QR.map[FOC].danger?'<div class="note" style="color:#ff8a8e;margin:0 0 4px">En zone d\'élimination</div>':''))+
  '<div class="kv"><span>Pneu</span><b>'+(comp?tyreBadge(FOC,lap)+' '+comp.charAt(0)+comp.slice(1).toLowerCase()+' · '+(age??'–')+' tours':'–')+'</b></div>'+
  '<div class="kv"><span>Meilleur tour</span><b>'+fmtLap(best)+'</b></div>'+
  '<div class="kv"><span>Écart au P1</span><b>'+(best==null||lb==null?'–':(best===lb?'Référence':'+'+(best-lb).toFixed(3)+' s'))+'</b></div>'+
  '<div class="kv"><span>Dernier tour</span><b>'+fmtLap(lt)+(lt!=null&&best!=null&&lt>best?' <span style="color:#e5484d">(+'+(lt-best).toFixed(3)+')</span>':'')+'</b></div>'+
  '<div class="kv"><span>Tours chronométrés</span><b>'+nl+'</b></div>';
 let h='<div class="ch">Tours de '+D.drivers[FOC]+' <small>· les plus récents d\'abord</small></div><table class="tt"><tr><th>Tour</th><th>Temps</th><th>Gomme</th><th>vs meilleur</th></tr>';
 let c=0;for(let j=done-1;j>=0&&c<14;j--,c++){const v=lts[j];if(v==null){h+='<tr><td>T'+(j+1)+'</td><td colspan="3" style="color:var(--mut)">tour de rentrée / sortie / annulé</td></tr>';continue;}
  const isB=v===best,isS=v===lb,dl=best==null?null:v-best,L=D.tyres[FOC][j]||'?';
  h+='<tr><td>T'+(j+1)+(D.q&&D.q.lapSeg[FOC][j]!=null?'<small> Q'+(D.q.lapSeg[FOC][j]+1)+'</small>':'')+'</td><td style="'+(isS?'color:#b36cff;font-weight:700':(isB?'color:#3fb950;font-weight:700':''))+'">'+fmtLap(v)+'</td><td><span class="tyre" style="border-color:'+(TY[L]||TY['?'])+';color:'+(TY[L]||TY['?'])+';background:'+(TY[L]||TY['?'])+'22">'+L+'</span></td><td>'+(dl==null||dl===0?'–':'<span class="neg">+'+dl.toFixed(3)+'</span>')+'</td></tr>';}
 $('c3').innerHTML=h+'</table><div class="note">Violet = meilleur de la séance · vert = meilleur du pilote.</div>';$('c2').innerHTML=sectorCard(t);
 drawTyre(lap,comp,age||1);fitFrame();
}
// ➜ Met à jour le classement et les cartes d'infos (pilote, arrêt, analyse).
function side(S,t,st,P){
 if(D.timed)return sideTimed(S,t,st);
 const now=performance.now();if(now-lastSide<150)return;lastSide=now;
 const lead=S.find(s=>!isOut(s.k,t))||S[0],fi=S.findIndex(s=>s.k===FOC),F=S[fi],out=isOut(FOC,t);
 $('lb').innerHTML=S.map((s,i)=>{const k=s.k,o=isOut(k,t),lap=Math.min(lapsDone(k,t)+1,D.totalLaps),g=lead.cum-s.cum;
  const gap=o?'OUT':(k===lead.k?'Leader':'+'+gapLaps(g));
  return '<div class="row'+(k===FOC?' f':'')+(o?' out':'')+'" data-k="'+k+'" title="'+D.full[k]+' · '+D.team[k]+'"><span class="ps">'+(i+1)+'</span><span class="bar" style="background:'+
   (o?GREY:D.colors[k])+'"></span><span class="nm">'+D.drivers[k]+'</span>'+(o?'':tyreBadge(k,lap))+'<span class="gp">'+gap+'</span></div>';}).join('');
 const done=lapsDone(FOC,t),lap=Math.min(done+1,D.totalLaps),letter=D.tyres[FOC][lap-1]||'?',comp=L2N[letter]||'',age=D.ages[FOC][lap-1];
 const times=D.lapTimes[FOC].slice(0,done).filter(v=>v!=null),best=times.length?Math.min(...times):null;
 const lt=done>0?D.lapTimes[FOC][done-1]:null,pv=done>1?D.lapTimes[FOC][done-2]:null;
 const l5=times.slice(-5),avg=l5.length?l5.reduce((a,b)=>a+b,0)/l5.length:null;
 const stops=D.pits[FOC].filter(([a,b])=>b<=t).length;
 const a=S[fi-1],b=S[fi+1],ga=a&&!isOut(a.k,t)?(a.cum-F.cum):null,gb=b&&!isOut(b.k,t)?(F.cum-b.cum):null;
 const gl=out?'OUT':(FOC===lead.k?'Leader':'+'+gapLaps(lead.cum-F.cum));
 const sb=secBests(t,FOC),lr=done>0?D.sec[FOC][done-1]:null;
 const secHtml=lr?'<span class="secs">'+lr.map((v,i)=>v==null?'<span>–</span>':'<span class="'+(v<=sb.all[i]+0.0005?'sp':(v<=sb.me[i]+0.0005?'sg':'sy'))+'">'+v.toFixed(3)+'</span>').join('')+'</span>':'–';
 const dlt=(lt!=null&&pv!=null)?' <span style="color:'+(lt<pv?'#3fb950':'#e5484d')+'">('+(lt-pv>=0?'+':'')+(lt-pv).toFixed(2)+')</span>':'';
 $('c1').innerHTML='<div class="dh"><span class="sw" style="background:'+D.colors[FOC]+'"></span><div><div class="dn">'+D.full[FOC]+
  '</div><div class="ds">'+D.team[FOC]+' · '+(D.grid[FOC]?'départ P'+D.grid[FOC]:'départ stand')+'</div></div><div class="pos">'+(out?'OUT':'P'+(fi+1))+'</div></div>'+
  '<div class="kv"><span>Pneu</span><b>'+(comp?tyreBadge(FOC,lap)+' '+comp.charAt(0)+comp.slice(1).toLowerCase()+' · '+(age??'–')+' tours':'–')+'</b></div>'+
  '<div class="kv"><span>Arrêts effectués</span><b>'+stops+'</b></div>'+
  '<div class="kv"><span>Écart au leader</span><b>'+gl+'</b></div>'+
  '<div class="kv"><span>Devant</span><b>'+(ga==null?'–':D.drivers[a.k]+' '+gapLaps(ga))+'</b></div>'+
  '<div class="kv"><span>Derrière</span><b>'+(gb==null?'–':D.drivers[b.k]+' '+gapLaps(gb))+'</b></div>'+
  '<div class="kv"><span>Dernier tour</span><b>'+fmtLap(lt)+dlt+'</b></div>'+
  '<div class="kv"><span>Meilleur tour</span><b>'+fmtLap(best)+'</b></div>'+
  '<div class="kv"><span>Rythme (5 derniers)</span><b>'+fmtLap(avg)+'</b></div>';
 // arrêts : projection + réels
 const st2=D.stops[FOC]||[],tot=st2.reduce((q,s)=>q+(s.loss||0),0);let h='<div class="ch">Si arrêt maintenant <small>· estimation</small></div>';
 if(P){h+=P.list.map((g,i)=>'<div class="pr'+(i===P.act?' act':'')+'"><span>'+g.n+'</span><b>−'+g.loss.toFixed(1)+' s</b><b class="pl">P'+g.place+'</b></div>').join('')+
   '<div class="note">Actuel : P'+(P.fi+1)+(P.act?' · tarif '+P.list[P.act].n+' appliqué (piste neutralisée)':'')+'</div>';}
 else h+='<div class="note">Pilote hors course.</div>';
 h+='<div class="ch" style="margin-top:8px">Arrêts réels <small>· voie des stands · perte</small></div>';
 h+=st2.length?st2.map(s=>'<div class="kv"><span>T'+s.lap+(s.status!=='GREEN'?' · '+s.status:'')+'</span><b>'+s.lane.toFixed(1)+' s · '+(s.loss==null?'–':'−'+s.loss.toFixed(1)+' s')+'</b></div>').join('')+
   '<div class="kv"><span>Temps perdu (vert)</span><b>'+(st2.some(s=>s.loss!=null)?tot.toFixed(1)+' s':'–')+'</b></div>':'<div class="note">Aucun arrêt.</div>';
 $('c2').innerHTML=sectorCard(t);PITH=h;
 // analyse par gomme, synchronisée sur le tour et le pilote courants
 STK=st;$('c3').innerHTML=tyreAdvice(lap,comp,age||1,st,t,out,lt)+stratPlan(S,t,lap,comp,age||1,st,out)+pitSummary(P,st2,tot);
 drawTyre(lap,comp,age||1);
}
// ➜ Agrandit le cadre Streamlit à la hauteur du contenu pour que les cartes ne soient plus coupées.
let _fh=0;function fitFrame(){try{const h=Math.ceil(document.documentElement.scrollHeight)+12;if(Math.abs(h-_fh)>4&&window.frameElement){_fh=h;window.frameElement.style.height=h+'px';}}catch(e){}}
// ➜ Formate un compte à rebours (jours, h:min:s).
function fmtCD(ms){ms=Math.max(0,ms);const s=Math.floor(ms/1000),d=Math.floor(s/86400),h=Math.floor(s%86400/3600),m=Math.floor(s%3600/60),x=s%60;
 const p=v=>String(v).padStart(2,'0');return (d>0?d+' j ':'')+p(h)+':'+p(m)+':'+p(x);}
// ➜ Écran d'attente du direct : prochaine séance, compte à rebours, prévision.
function drawWaiting(){ctx.clearRect(0,0,W,H);ctx.textAlign='center';ctx.textBaseline='middle';
 $('title').textContent=D.title||'Direct';$('clk').textContent='';
 const nx=D.next;
 if(nx&&!liveErr){const left=nx.startMs-Date.now(),cx=W/2,cy=H/2;
  ctx.fillStyle='#7d8696';ctx.font='700 13px Segoe UI,system-ui';ctx.fillText(left>0?'PROCHAINE SÉANCE':'SÉANCE EN COURS DE DÉMARRAGE',cx,cy-110);
  ctx.fillStyle='#f5c542';ctx.font='800 38px Segoe UI,system-ui';ctx.fillText(nx.session,cx,cy-68);
  ctx.fillStyle='#e6e9ef';ctx.font='700 20px Segoe UI,system-ui';ctx.fillText(nx.event,cx,cy-28);
  ctx.fillStyle='#7d8696';ctx.font='14px Segoe UI,system-ui';ctx.fillText(nx.location+' · '+nx.country,cx,cy-2);
  ctx.fillStyle='#e6e9ef';ctx.font='800 54px Consolas,monospace';ctx.fillText(left>0?fmtCD(left):'00:00:00',cx,cy+52);
  ctx.fillStyle='#7d8696';ctx.font='13px Segoe UI,system-ui';
  ctx.fillText(new Date(nx.startMs).toLocaleString('fr-FR',{weekday:'long',day:'numeric',month:'long',hour:'2-digit',minute:'2-digit'}),cx,cy+96);
  const fq=D.forecast&&D.forecast.reduce((b,x)=>(!b||Math.abs(x.ms-nx.startMs)<Math.abs(b.ms-nx.startMs))?x:b,null);
  if(fq&&Math.abs(fq.ms-nx.startMs)<4*3600e3){ctx.fillStyle='#58a6ff';ctx.font='600 14px Segoe UI,system-ui';
   ctx.fillText('Prévision : '+Math.round(fq.temp)+' °C · pluie '+fq.rain+' % · vent '+Math.round(fq.wind)+' km/h · humidité '+fq.hum+' %',cx,cy+122);ctx.fillStyle='#7d8696';ctx.font='13px Segoe UI,system-ui';}
  if(!fq&&D.forecast===null){ctx.fillStyle='#7d8696';ctx.fillText('Prévisions météo indisponibles pour le moment',cx,cy+122);}
  ctx.fillText(D.waitMsg||'',cx,cy+148);
  $('st').textContent='EN ATTENTE';$('st').style.color='#7d8696';$('st').style.borderColor='#232933';return;}
 ctx.fillStyle='#7d8696';ctx.font='600 16px Segoe UI,system-ui';ctx.fillText(liveErr||D.waitMsg||'En attente des données du direct…',W/2,H/2-12);
 ctx.font='13px Segoe UI,system-ui';ctx.fillText('Le service de données démarre avec la page (ou lancez python live_worker.py).',W/2,H/2+14);
 $('st').textContent='EN ATTENTE';$('st').style.color='#7d8696';$('st').style.borderColor='#232933';}
// ➜ Dessine une image complète de l'interface.
function frame(){
 if(D.waiting||N===0){drawWaiting();return;}
 const t=D.t0+sim,st=statusAt(t),S=[];for(let k=0;k<N;k++)S.push(pos(k,sim));
 if(D.timed&&D.q){QR=qRank(t);const o={};QR.res.forEach((x,i)=>{o[x.k]=i;});S.sort((a,b)=>o[a.k]-o[b.k]);}
 else if(D.timed){QR=null;const bk={};S.forEach(q=>{bk[q.k]=bestOf(q.k,t);});S.sort((a,b)=>(bk[a.k]==null?1e9+a.k:bk[a.k])-(bk[b.k]==null?1e9+b.k:bk[b.k]));}
 else S.sort((a,b)=>(isOut(b.k,t)?-1000+b.cum:b.cum)-(isOut(a.k,t)?-1000+a.cum:a.cum));
 const P=D.timed?null:projection(S,t,st);
 drawStage(S,t,st,P);drawWind(S,t);drawTL(t,S);side(S,t,st,P);{const nw=performance.now();if(nw-(drawWx.__l||0)>300){drawWx.__l=nw;drawWx(t);}}
 $('title').textContent=D.title;$('st').textContent=LBL[st];$('st').style.color=COL[st];$('st').style.borderColor=COL[st];
 $('clk').textContent='⏱ '+fmtClock(sim);
 $('qpill').style.display='none';
 if(document.activeElement!==$('lapin'))$('lapin').value=curLap();
}
// ➜ Boucle d'animation (60 images/s) qui fait avancer le temps.
function loop(ts){
 if(last===null)last=ts;const dt=Math.min((ts-last)/1000,0.1);last=ts;
 if(playing&&!seeking){const sp=(LIVE&&follow)?(D.liveSpeed||1):speed;sim=Math.min(maxT,sim+dt*sp);
  if(sim>=maxT&&!LIVE){playing=false;sync();}}
 frame();requestAnimationFrame(loop);
}
// ---------- direct : réception des mises à jour ----------
let liveVer=null,liveErr='';
// ➜ Intègre de nouvelles données reçues du direct sans perdre l'affichage.
function ingest(nd){
 const fk=D.drivers&&D.drivers[FOC];
 D=nd;N=D.drivers.length;maxT=Math.max(0,(D.n-1)*D.step);buildLS();B1=D.sectors[0];B2=D.sectors[1];bounds();setLapTot();applyMode();fillDrv();
 const fi=D.drivers.indexOf(fk);FOC=fi>=0?fi:Math.min(FOC,Math.max(0,N-1));
 for(const k in cmpCache)delete cmpCache[k];
 if(follow){const target=Math.max(0,maxT-(D.liveDelay||0));if(sim<target-8*(D.liveSpeed||1)||sim>target+2)sim=target;}
 lastSide=0;sync();}
// ➜ Interroge régulièrement le service local pour obtenir les données du direct.
function poll(){fetch(LIVE.url+'?t='+Date.now(),{cache:'no-store'}).then(r=>r.json()).then(j=>{liveErr='';
  if(j.version!==liveVer){liveVer=j.version;ingest(j);}}).catch(e=>{liveErr='Pas de connexion au flux direct ('+LIVE.url+')';});}
if(LIVE){poll();setInterval(poll,LIVE.every||4000);}
requestAnimationFrame(loop);
</script></body></html>
"""

_TYRE = {"SOFT": "S", "MEDIUM": "M", "HARD": "H", "INTERMEDIATE": "I", "WET": "W"}


# ➜ Pour un pilote, renvoie une valeur par tour (gomme, âge du pneu, temps au tour…).
def _per_lap(rd, drv, col, fn, default=None):
    out = [default] * rd.total_laps
    g = rd.laps[rd.laps["Driver"] == drv]
    for ln, v in zip(g["LapNumber"], g[col]):
        i = int(ln) - 1
        if 0 <= i < len(out) and pd.notna(v):
            out[i] = fn(v)
    return out


# ➜ Gomme de chaque tour d'un pilote ; les tours sans gomme dans les données reprennent celle de leur relais (même train de pneus).
def _tyres_filled(rd, drv):
    out = _per_lap(rd, drv, "Compound", lambda v: _TYRE.get(str(v).upper(), "?"), "?")
    g = rd.laps[rd.laps["Driver"] == drv]
    if "Stint" in g.columns:
        stint = {}
        for ln, st in zip(g["LapNumber"], g["Stint"]):
            if pd.notna(st):
                stint[int(ln) - 1] = int(st)
        known = {}
        for i, c in enumerate(out):
            if c != "?" and i in stint:
                known.setdefault(stint[i], c)
        for i, c in enumerate(out):
            if c == "?" and i in stint and stint[i] in known:
                out[i] = known[stint[i]]
    last = "?"                                 # sans info de relais : on prolonge la dernière gomme connue jusqu'au prochain arrêt
    pit_laps = set(int(x) - 1 for x in g.loc[g["PitInTime"].notna(), "LapNumber"]) if "PitInTime" in g.columns else set()
    for i, c in enumerate(out):
        if c != "?":
            last = c
        elif last != "?":
            out[i] = last
        if i in pit_laps:
            last = "?"
    return out


# ➜ Pour un pilote, renvoie les temps de secteur S1/S2/S3 de chaque tour.
def _sectors_per_lap(rd, drv):
    """[[s1, s2, s3] par tour] en secondes (None si absent)."""
    out = [[None, None, None] for _ in range(rd.total_laps)]
    g = rd.laps[rd.laps["Driver"] == drv]
    cols = ["Sector1Time", "Sector2Time", "Sector3Time"]
    if not all(c in g.columns for c in cols):
        return out
    for _, r in g.iterrows():
        i = int(r["LapNumber"]) - 1
        if 0 <= i < len(out):
            out[i] = [None if pd.isna(r[c]) else round(r[c].total_seconds(), 3) for c in cols]
    return out


# ➜ Transforme la course en dictionnaire JSON que le navigateur lit pour tout dessiner.

# ➜ Retire les relevés météo aberrants (capteur à 0, pics) : ils deviennent « manquants » et ne sont plus tracés.
def _clean_wx(w):
    if not w:
        return w
    import statistics
    out = dict(w)
    for key, tol in (("air", 10), ("track", 15), ("press", 40), ("hum", 45)):
        v = w.get(key)
        if not v:
            continue
        ok = [x for x in v if x is not None and x > 0]
        if not ok:
            continue
        med = statistics.median(ok)
        out[key] = [x if (x is not None and x > 0 and abs(x - med) <= tol) else None for x in v]
    return out

# ➜ Données de qualification (segments, tours par segment, éliminés) mises dans l'ordre des pilotes pour le navigateur.
def _quali_payload(rd, names):
    q = getattr(rd, "quali", None)
    if not q:
        return None
    n = int(rd.total_laps)
    lap_seg = []
    for d in names:
        arr = [None] * n
        for ln, sg in q["lapSeg"].get(d, {}).items():
            if 0 <= ln - 1 < n:
                arr[ln - 1] = sg
        lap_seg.append(arr)
    return dict(seg=q["seg"], lapSeg=lap_seg, elim=[int(q["elim"].get(d, 0)) for d in names], adv=q["adv"])


def build_payload(rd, focus: str | None = None, pit_loss: float = 21.0, models: dict | None = None) -> dict:
    """Dictionnaire de données du tableau de bord (sérialisable en JSON).

    models : {gomme: TyreModel} issu de strategy.fit_tyre_models (usure par gomme).
    """
    names = rd.drivers
    clean = clean_laps(rd.laps)
    med = float(clean["lap_s"].median()) if len(clean) else 90.0
    stops = pit_stops_by_driver(rd.laps)
    models = models or {}
    data = dict(
        title=rd.title,
        focus=names.index(focus) if focus in names else 0,
        t0=float(rd.t[0]),
        step=float(rd.t[1] - rd.t[0]),
        n=int(len(rd.t)),
        totalLaps=int(rd.total_laps),
        totalKnown=bool(getattr(rd, "total_known", True)),
        medLap=round(med, 2),
        pitLoss=round(float(pit_loss), 2),
        neu=dict(NEUTRAL_FACTOR),
        fuel=FUEL_EFFECT_S_PER_LAP,
        models={str(c): dict(base=round(m.base, 4), deg=round(m.deg, 5)) for c, m in models.items()},
        drivers=names,
        full=[getattr(rd, "full", {}).get(d, d) for d in names],
        team=[getattr(rd, "team", {}).get(d, "") for d in names],
        grid=[getattr(rd, "grid", {}).get(d, 0) for d in names],
        colors=[rd.colors[d] for d in names],
        p=[np.round(rd.progress[d], 4).tolist() for d in names],
        cum=[np.round(rd.cum[d], 3).tolist() for d in names],
        xy=[np.round(rd.xy[d]).astype(int).tolist() for d in names],
        ref=np.round(rd.ref_xy[::8]).astype(int).tolist(),
        pits=[[[round(a, 1), round(b, 1)] for a, b in rd.pit_windows.get(d, [])] for d in names],
        status=[[round(a, 1), round(b, 1), lab] for a, b, lab in rd.status],
        lapEnd=[np.round(rd.lap_end[d], 1).tolist() for d in names],
        outT=[None if rd.out_t.get(d) is None else round(rd.out_t[d], 1) for d in names],
        stops=[stops.get(d, []) for d in names],
        tyres=[_tyres_filled(rd, d) for d in names],
        ages=[_per_lap(rd, d, "TyreLife", lambda v: int(v)) for d in names],
        lapTimes=[_per_lap(rd, d, "LapTime", lambda v: round(v.total_seconds(), 3)) for d in names],
        sectors=[round(float(x), 4) for x in getattr(rd, "sectors", (1 / 3, 2 / 3))],
        sec=[_sectors_per_lap(rd, d) for d in names],
        wx=_clean_wx(getattr(rd, "weather", None)),
        rot=getattr(rd, "rotation", None),
        timed=bool(getattr(rd, "timed", False)),
        q=_quali_payload(rd, names),
        clock=getattr(rd, 'clock', None),
        pitlane=getattr(rd, 'pit_lane', None),
        forecast=None,
    )
    return data


# ➜ Insère ces données dans le modèle HTML : page autonome du mode replay.
def build_html(rd, focus: str | None = None, pit_loss: float = 21.0, models: dict | None = None, lang: str = "fr") -> str:
    """Page HTML autonome (données incluses) pour st.components.html (mode replay)."""
    data = build_payload(rd, focus, pit_loss, models)
    return localize(_TEMPLATE.replace("__DATA__", json.dumps(data, separators=(",", ":"))), lang)


# ➜ Données vides « en attente » (avec prochaine séance et prévisions) pour le direct.
def skeleton_payload(title: str = "Direct", msg: str = "En attente des données du direct…", next_session: dict | None = None,
                     forecast: list | None = None) -> dict:
    """Données minimales : le tableau de bord affiche « en attente » jusqu'au premier envoi."""
    return dict(
        title=title, waiting=True, waitMsg=msg, version=0, focus=0, t0=0.0, step=2.0, n=0, totalLaps=0,
        totalKnown=False, medLap=90.0, pitLoss=21.0, neu=dict(NEUTRAL_FACTOR), fuel=FUEL_EFFECT_S_PER_LAP,
        models={}, drivers=[], full=[], team=[], grid=[], colors=[], p=[], cum=[], xy=[], ref=[[0, 0], [1, 1]],
        pits=[], status=[], lapEnd=[], outT=[], stops=[], tyres=[], ages=[], lapTimes=[],
        sectors=[1 / 3, 2 / 3], sec=[], liveSpeed=1.0, liveDelay=0.0, next=next_session, wx=None, rot=None, timed=False, q=None, clock=None, pitlane=None, forecast=forecast)


# ➜ Page HTML du mode direct : elle interroge le service local et se met à jour seule.
def build_live_html(url: str, every_ms: int = 4000, lang: str = "fr") -> str:
    """Page du mode direct : interroge `url` (live_worker.py) et se met à jour toute seule."""
    data = skeleton_payload()
    data["live"] = dict(url=url, every=every_ms)
    return localize(_TEMPLATE.replace("__DATA__", json.dumps(data, separators=(",", ":"))), lang)
