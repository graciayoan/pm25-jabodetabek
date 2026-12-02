"use strict";
/* Logika dasbor PM2.5 Jabodetabek. Data dimuat oleh data/data.js (dibuat build_site.py). */
const D = window.PM25_DATA;

/* ---------- format ---------- */
const nf = d => new Intl.NumberFormat('id-ID',{minimumFractionDigits:d,maximumFractionDigits:d});
const F0=nf(0),F1=nf(1),F2=nf(2),F3=nf(3);
const fx=(v,d=1)=>v==null||Number.isNaN(v)?'-':[F0,F1,F2,F3][d].format(v);
const pct=(v,d=0)=>v==null||Number.isNaN(v)?'-':[F0,F1][d].format(v*100)+'%';
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const DL=new Intl.DateTimeFormat('id-ID',{weekday:'long',day:'numeric',month:'long',year:'numeric',timeZone:'UTC'});
const DS=new Intl.DateTimeFormat('id-ID',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
const DD=new Intl.DateTimeFormat('id-ID',{day:'numeric',month:'short',timeZone:'UTC'});
const DM=new Intl.DateTimeFormat('id-ID',{month:'short',year:'numeric',timeZone:'UTC'});
const DMY=new Intl.DateTimeFormat('id-ID',{month:'long',year:'numeric',timeZone:'UTC'});
const SHORT={'Jakarta Barat-Pusat-Utara':'Jkt Barat-Pusat-Utara','Jakarta Selatan':'Jkt Selatan','Jakarta Timur':'Jkt Timur','Tangerang Selatan':'Tangsel','Kota Tangerang':'Kota Tangerang'};

let M,C,N,S,START,TEST;
const st={i:0,mapv:'aktual',dayv:'aktual',city:0,sort:{k:'pm',d:-1},calMonth:null,page:0};

const dateOf=i=>new Date(START+i*864e5);
const iso=i=>dateOf(i).toISOString().slice(0,10);
const idxOf=s=>{const [y,m,d]=s.split('-').map(Number);return Math.round((Date.UTC(y,m-1,d)-START)/864e5)};
const thr=()=>M.thr;
const P=(c,i)=>{const a=S.pa[c][i];return a==null?null:a/10000};
const MODEL='SVM-RBF Skenario A';
const ISPU=v=>v==null?null:v<=50?'Baik':v<=100?'Sedang':v<=200?'Tidak Sehat':v<=300?'Sangat Tidak Sehat':'Berbahaya';
const PM=(c,i)=>S.pm[c][i];
// status aktual dari Label_Aktual notebook (PM2.5 > 55 dari nilai penuh, bukan nilai yang dibulatkan untuk tampilan)
const act=(c,i)=>S.lab[c][i];
const prd=(c,i)=>{const p=P(c,i);return p==null?null:(p>=thr()?1:0)};
const zone=p=>p==null?null:(p>=thr()?'Tinggi':p>=Math.min(.33,thr())?'Waspada':'Rendah');
const outc=(a,p)=>a==null||p==null?null:(a===p?'ok':a===1?'miss':'fa');
const OUT={ok:'Tepat',miss:'Terlewat',fa:'Alarm palsu'};
const ICON={1:'▲',0:'●'};
const WORD={1:'Bahaya',0:'Aman'};
const nm=c=>C[c];

/* warna */
const RAMP=['#FCEAE7','#F6C2BA','#EC8B7F','#D8473A','#B3261E','#7A170F'];
function hex2rgb(h){return [1,3,5].map(k=>parseInt(h.slice(k,k+2),16))}
function rampColor(t){
  if(t==null||Number.isNaN(t))return '#EEF1F3';
  t=Math.max(0,Math.min(1,t));const x=t*(RAMP.length-1),k=Math.min(RAMP.length-2,Math.floor(x)),f=x-k;
  const a=hex2rgb(RAMP[k]),b=hex2rgb(RAMP[k+1]);
  return 'rgb('+a.map((v,j)=>Math.round(v+(b[j]-v)*f)).join(',')+')';
}
// skala bertingkat untuk sel bertuliskan angka: tiap kelas diuji kontrasnya dengan teks di atasnya
const STEPS=[[.2,'#FCEAE7',0],[.4,'#F6C2BA',0],[.6,'#EC8B7F',0],[.8,'#C6372B',1],[.95,'#A8221A',1],[1.01,'#6E140E',1]];
const step=v=>v==null?['#EEF1F3',0]:(STEPS.find(s=>v<s[0])||STEPS[5]).slice(1);
const stColor=a=>a==null?'#EEF1F3':a?'#B3261E':'#007E5A';

/* ---------- tooltip ---------- */
const tip=document.getElementById('tip');
function showTip(html,x,y){tip.innerHTML=html;tip.classList.add('on');tip.setAttribute('aria-hidden','false');
  const r=tip.getBoundingClientRect();let L=x+14,T=y+14;
  if(L+r.width>innerWidth-8)L=x-r.width-14; if(T+r.height>innerHeight-8)T=y-r.height-14;
  tip.style.left=Math.max(8,L)+'px';tip.style.top=Math.max(8,T)+'px';}
function hideTip(){tip.classList.remove('on');tip.setAttribute('aria-hidden','true')}
document.addEventListener('pointerover',e=>{const t=e.target.closest('[data-tip]');if(t)showTip(t.dataset.tip,e.clientX,e.clientY)});
document.addEventListener('pointermove',e=>{const t=e.target.closest('[data-tip]');if(t)showTip(t.dataset.tip,e.clientX,e.clientY);else if(!e.target.closest('canvas'))hideTip()});
document.addEventListener('focusin',e=>{const t=e.target.closest('[data-tip]');if(t){const r=t.getBoundingClientRect();showTip(t.dataset.tip,r.left+r.width/2,r.bottom)}});
document.addEventListener('focusout',hideTip);
document.addEventListener('keydown',e=>{if(e.key==='Escape'){hideTip();const d=document.querySelector('.navmenu[open]');if(d){d.open=false;d.querySelector('summary').focus()}}});
document.addEventListener('scroll',hideTip,{passive:true});

/* ---------- svg helpers ---------- */
const W=el=>Math.max(260,Math.floor(el.clientWidth||600));
function niceMax(v){if(v<=0)return 1;const p=Math.pow(10,Math.floor(Math.log10(v))),n=v/p;return (n<=1?1:n<=2?2:n<=2.5?2.5:n<=5?5:10)*p}
function ticks(max,n=4){const s=niceMax(max/n);const t=[];for(let v=0;v<=max+1e-9;v+=s)t.push(+v.toFixed(6));return t}
const tipOf=lines=>esc('')+lines.join('<br>');

/* =================== RENDER: HERO =================== */
function renderMap(){
  const el=document.getElementById('map');
  if(!D.geo){el.innerHTML='<div class="state"><strong>Peta tidak tersedia</strong>Berkas batas wilayah jabodetabek_11_unit.geojson tidak ada saat halaman dibangun. Letakkan berkas itu di folder data/paket_final lalu jalankan ulang build_site.py.</div>';return}
  const g=D.geo,i=st.i;let s='';
  g.regions.forEach(r=>{
    const c=C.indexOf(r.name);if(c<0)return;
    const pm=PM(c,i),a=act(c,i),p=P(c,i),pr=prd(c,i);
    const fill=st.mapv==='aktual'?stColor(a):rampColor(p);
    const t=[`<b>${esc(r.name)}</b>`,`PM2.5: ${fx(pm)} µg/m³ (${a==null?'tidak ada data':WORD[a]})`,
      `Probabilitas Bahaya: ${p==null?'-':fx(p,2)}`, `Prediksi: ${pr==null?'-':WORD[pr]}${outc(a,pr)?', '+OUT[outc(a,pr)].toLowerCase():''}`];
    const lbl=st.mapv==='aktual'?(pm==null?'-':fx(pm,0)+' '+ICON[a]):(p==null?'-':fx(p,2)+(pr?' ▲':''));
    s+=`<path class="region${c===st.city?' sel':''}" d="${r.d}" fill="${fill}" fill-rule="evenodd" tabindex="0" role="button" data-c="${c}" data-tip="${esc(t.join('<br>'))}" aria-label="${esc(r.name)}: PM2.5 ${fx(pm)} mikrogram per meter kubik, ${a==null?'tidak ada data':WORD[a]}. Buka rincian wilayah."></path>`;
  });
  // label dibuat sekitar 11-12 px di layar: nama + nilai bila peta lebar, nilai saja bila sedang, tanpa label di ponsel
  const rw=Math.max(1,(el.clientWidth||600)),k=(g.w+12)/rw,mode=rw>=600?'full':rw>=440?'value':'none';
  if(mode!=='none')g.regions.forEach(r=>{const c=C.indexOf(r.name);if(c<0)return;const pm=PM(c,i),a=act(c,i),p=P(c,i),pr=prd(c,i);
    const lbl=st.mapv==='aktual'?(pm==null?'-':fx(pm,0)+' '+ICON[a]):(p==null?'-':fx(p,2)+(pr?' ▲':''));
    s+=mode==='full'?`<text class="mlabel" style="font-size:${10.5*k}px;stroke-width:${3*k}px" x="${r.lx}" y="${r.ly-2*k}" text-anchor="middle">${esc(SHORT[r.name]||r.name)}<tspan class="v" style="font-size:${12*k}px" x="${r.lx}" dy="${13*k}">${lbl}</tspan></text>`
      :`<text class="mlabel" style="font-size:${12*k}px;stroke-width:${3*k}px" x="${r.lx}" y="${r.ly+4*k}" text-anchor="middle">${lbl}</text>`});
  el.dataset.mode=mode;
  el.innerHTML=`<svg viewBox="-6 -6 ${g.w+12} ${g.h+12}" role="group" aria-label="Peta ${C.length} unit wilayah Jabodetabek">${s}</svg>`;
  el.querySelectorAll('.region').forEach(p=>{
    const go=()=>{selectCity(+p.dataset.c);document.getElementById('wilayah').scrollIntoView()};
    p.addEventListener('click',go);
    p.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();go()}});
  });
  const lg=document.getElementById('map-legend');
  const hintTxt=el.dataset.mode==='none'?'<span>Ketuk wilayah untuk melihat nilainya. Daftar lengkap ada di tabel Peringkat.</span>':el.dataset.mode==='value'?'<span>Arahkan atau ketuk wilayah untuk melihat namanya.</span>':'';
  lg.innerHTML=hintTxt+(st.mapv==='aktual'
    ?`<span class="sw"><i style="background:#B3261E"></i>▲ Bahaya, di atas 55 µg/m³</span><span class="sw"><i style="background:#007E5A"></i>● Aman, 55 µg/m³ atau kurang</span><span class="sw"><i style="background:#EEF1F3;border:1px solid #CBD3D8"></i>Tidak ada data</span>`
    :`<span>Probabilitas Bahaya menurut model</span><span class="sw">0 <span class="ramp" aria-hidden="true"><b style="left:${thr()*100}%"></b></span> 1</span><span>Garis hitam: ambang ${fx(thr(),2)}. ▲ diprediksi Bahaya.</span>`);
}

function renderSummary(){
  const el=document.getElementById('summary'),i=st.i;
  const rows=C.map((_,c)=>({c,pm:PM(c,i),a:act(c,i),p:P(c,i),pr:prd(c,i)}));
  const valid=rows.filter(r=>r.a!=null);
  if(!valid.length){el.innerHTML=`<div class="state"><strong>PM2.5 acuan tidak tersedia</strong>Tidak ada nilai PM2.5 pada ${DL.format(dateOf(i))}. Pilih tanggal lain.</div>`;return}
  const nB=valid.filter(r=>r.a===1).length, withP=rows.filter(r=>r.pr!=null&&r.a!=null);
  const nPred=rows.filter(r=>r.pr===1).length, nOk=withP.filter(r=>r.pr===r.a).length;
  const mean=valid.reduce((s,r)=>s+r.pm,0)/valid.length;
  const top=valid.slice().sort((x,y)=>y.pm-x.pm)[0], low=valid.slice().sort((x,y)=>x.pm-y.pm)[0];
  el.innerHTML=`
    <div><div class="big num">${nB}<small> dari ${valid.length}</small></div>
    <p class="lead">wilayah berstatus Bahaya pada ${DL.format(dateOf(i))}.</p></div>
    <p class="muted">Rata-rata ${fx(mean)} µg/m³. Tertinggi ${esc(top.c!=null?nm(top.c):'')} ${fx(top.pm)} µg/m³, terendah ${esc(nm(low.c))} ${fx(low.pm)} µg/m³.</p>
    <div class="chart" id="strip"></div>
    <div><p class="small" style="font-weight:600">Jumlah wilayah Bahaya, 14 hari sampai tanggal ini</p><div class="chart" id="last14"></div></div>
    <div class="agree">
      <div><b class="num">${nPred}</b><span>wilayah diprediksi Bahaya oleh model</span></div>
      <div><b class="num">${withP.length?nOk:'-'}<small style="font-size:16px;color:var(--ink2)">${withP.length?' / '+withP.length:''}</small></b><span>prediksi tepat</span></div>
      <div><b class="num">${withP.filter(r=>r.a===1&&r.pr===0).length}</b><span>hari Bahaya terlewat</span></div>
    </div>`;
  renderStrip(document.getElementById('strip'),valid);
  renderLast14(document.getElementById('last14'));
}
function renderLast14(el){
  const w=W(el),i0=Math.max(0,st.i-13),n=st.i-i0+1,H=96,top=16,h1=56,bw=w/14;let s='';
  for(let k=0;k<n;k++){const j=i0+k;let b=0,v=0;C.forEach((_,c)=>{const a=act(c,j);if(a!=null){v++;b+=a}});
    const hh=v?h1*b/C.length:0,x=k*bw+bw*.12,y=top+h1-hh;
    s+=`<rect x="${x}" y="${top}" width="${bw*.76}" height="${h1}" rx="3" fill="#EEF1F3"/>`;
    if(hh)s+=`<rect x="${x}" y="${y}" width="${bw*.76}" height="${hh}" rx="3" fill="#B3261E"/>`;
    s+=`<text x="${x+bw*.38}" y="${y-4}" text-anchor="middle" class="tick" style="fill:#14222B">${v?b:'-'}</text>`;
    s+=`<rect x="${k*bw}" y="0" width="${bw}" height="${H}" fill="transparent" data-j="${j}" data-tip="${esc('<b>'+DL.format(dateOf(j))+'</b><br>'+(v?b+' dari '+v+' wilayah Bahaya':'Tidak ada data'))}"/>`;
    if(k===0||k===n-1||j===st.i)s+=`<text x="${x+bw*.38}" y="${H-4}" text-anchor="middle" class="tick"${j===st.i?' style="fill:#14222B;font-weight:600"':''}>${DD.format(dateOf(j))}</text>`;}
  el.innerHTML=`<svg width="${w}" height="${H}" role="img" aria-label="Jumlah wilayah Bahaya selama 14 hari terakhir">${s}</svg>`;
  el.querySelectorAll('[data-j]').forEach(r=>r.addEventListener('click',()=>setDate(+r.dataset.j)));
}

/* strip plot: tiap wilayah satu titik pada sumbu PM2.5, garis 55 sebagai acuan */
function renderStrip(el,rows){
  const w=W(el),h=96,l=8,r=8,max=Math.max(120,niceMax(Math.max(...rows.map(d=>d.pm))*1.05));
  const x=v=>l+(w-l-r)*v/max, y0=40;
  const sorted=rows.slice().sort((a,b)=>a.pm-b.pm),lanes=[];
  sorted.forEach(d=>{const px=x(d.pm);let k=0;while(lanes[k]!=null&&px-lanes[k]<16)k++;lanes[k]=px;d.lane=k});
  let s=`<rect x="${l}" y="18" width="${x(M.ugm3)-l}" height="44" fill="#DDF0E8"/><rect x="${x(M.ugm3)}" y="18" width="${w-r-x(M.ugm3)}" height="44" fill="#F9E1DD"/>`;
  s+=`<line x1="${x(M.ugm3)}" x2="${x(M.ugm3)}" y1="10" y2="70" stroke="#14222B" stroke-width="2" stroke-dasharray="5 4"/>`;
  s+=`<text x="${x(M.ugm3)+6}" y="12" class="tick" fill="#14222B">55 µg/m³</text>`;
  ticks(max,4).forEach(t=>{s+=`<text x="${x(t)}" y="88" text-anchor="middle" class="tick">${fx(t,0)}</text>`});
  sorted.forEach(d=>{const cy=y0+(d.lane%3-1)*12;
    s+=`<circle cx="${x(d.pm)}" cy="${cy}" r="7" fill="${stColor(d.a)}" stroke="#fff" stroke-width="2" data-tip="${esc('<b>'+nm(d.c)+'</b><br>'+fx(d.pm)+' µg/m³, '+WORD[d.a])}"/>`});
  el.innerHTML=`<svg width="${w}" height="${h}" role="img" aria-label="Sebaran PM2.5 ${rows.length} wilayah terhadap batas 55. ${rows.filter(d=>d.a).length} wilayah di atas batas.">${s}</svg><p class="small muted">PM2.5 tiap wilayah (µg/m³). Kiri garis putus-putus: Aman. Kanan: Bahaya.</p>`;
}

/* =================== RENDER: PERINGKAT =================== */
function renderRank(){
  const el=document.getElementById('rank'),i=st.i;
  const rows=C.map((_,c)=>{const a=act(c,i),pr=prd(c,i);return{c,name:nm(c),pm:PM(c,i),a,p:P(c,i),pr,o:outc(a,pr),ws:S.ws[c][i],rain:S.rain[c][i],blh:S.blh[c][i]}});
  if(rows.every(r=>r.pm==null&&r.p==null)){el.innerHTML='<div class="state"><strong>Tidak ada data untuk tanggal ini</strong>Pilih tanggal lain di bagian atas.</div>';return}
  const k=st.sort.k,d=st.sort.d;
  rows.sort((x,y)=>{const a=x[k],b=y[k];if(a==null&&b==null)return 0;if(a==null)return 1;if(b==null)return -1;return (typeof a==='string'?a.localeCompare(b):a-b)*d});
  const byPm=rows.filter(r=>r.pm!=null).slice().sort((x,y)=>y.pm-x.pm);const rk=new Map(byPm.map((r,j)=>[r.c,j+1]));
  const max=Math.max(150,...rows.map(r=>r.pm||0));
  const H=(key,label,cls='')=>{const on=k===key;return `<th class="${cls}" ${on?`aria-sort="${d<0?'descending':'ascending'}"`:''}><button type="button" data-k="${key}">${label}<span aria-hidden="true">${on?(d<0?'↓':'↑'):''}</span></button></th>`};
  let b='';
  rows.forEach(r=>{
    const w=r.pm==null?0:Math.min(100,r.pm/max*100);
    b+=`<tr><td class="rank num">${rk.get(r.c)||'-'}</td>
      <td><button type="button" class="cityb" data-c="${r.c}">${esc(r.name)}</button></td>
      <td><div class="pmcell"><span class="v num">${fx(r.pm)}</span><span class="minibar" aria-hidden="true"><i style="width:${w}%;background:${stColor(r.a)}"></i><span class="t55" style="left:${M.ugm3/max*100}%"></span></span></div></td>
      <td>${r.a==null?'<span class="badge bn">Tidak ada data</span>':`<span class="badge b${r.a}"><span aria-hidden="true">${ICON[r.a]}</span>${WORD[r.a]}</span>`}</td>
      <td><div class="meter"><span class="v num">${r.p==null?'-':fx(r.p,2)}</span><span class="minibar" aria-hidden="true"><i style="width:${(r.p||0)*100}%;background:${rampColor(r.p)}"></i><span class="t55" style="left:${thr()*100}%"></span></span><span class="z">${zone(r.p)||''}</span></div></td>
      <td>${r.o?`<span class="out ${r.o}">${OUT[r.o]}</span>`:'<span class="muted">-</span>'}</td>
      <td class="r num">${fx(r.ws)}</td><td class="r num">${fx(r.rain)}</td><td class="r num">${fx(r.blh,0)}</td></tr>`});
  el.innerHTML=`<table><caption class="sr-only">Peringkat wilayah pada ${DL.format(dateOf(i))}</caption><thead><tr>
    <th>#</th>${H('name','Wilayah')}${H('pm','PM2.5 (µg/m³)')}${H('a','Status aktual')}${H('p','Probabilitas Bahaya')}${H('o','Hasil model')}${H('ws','Angin (m/s)','r')}${H('rain','Hujan (mm)','r')}${H('blh','Lapisan batas (m)','r')}</tr></thead><tbody>${b}</tbody></table>`;
  el.querySelectorAll('th button').forEach(btn=>btn.addEventListener('click',()=>{const kk=btn.dataset.k;st.sort=st.sort.k===kk?{k:kk,d:-st.sort.d}:{k:kk,d:kk==='name'?1:-1};renderRank();el.querySelector(`th button[data-k="${kk}"]`).focus()}));
  el.querySelectorAll('.cityb').forEach(btn=>btn.addEventListener('click',()=>{selectCity(+btn.dataset.c);document.getElementById('wilayah').scrollIntoView();document.getElementById('citysel').focus({preventScroll:true})}));
}

/* =================== RENDER: WILAYAH =================== */
const COMPASS=['utara','timur laut','timur','tenggara','selatan','barat daya','barat','barat laut'];
function med(arr){const v=arr.filter(x=>x!=null).sort((a,b)=>a-b);return v.length?v[Math.floor(v.length/2)]:null}
let MED=null;
function renderCity(){
  const c=st.city,i=st.i,pm=PM(c,i),a=act(c,i),p=P(c,i),pr=prd(c,i),o=outc(a,pr);
  const sb=document.getElementById('statusblock');
  const opts=C.map((n,k)=>`<option value="${k}"${k===c?' selected':''}>${esc(n)}</option>`).join('');
  sb.innerHTML=`<div class="statusblock s${a==null?'n':a} on-dark">
    <div><label for="citysel" class="sr-only">Pilih wilayah</label><select id="citysel">${opts}</select></div>
    <p class="sub">${DL.format(dateOf(i))}</p>
    <div><span class="pmbig num">${pm==null?'-':fx(pm)}</span> <span class="unit">µg/m³ PM2.5</span></div>
    <div class="word"><span aria-hidden="true">${a==null?'':ICON[a]+' '}</span>${a==null?'Tidak ada data':WORD[a]}</div>
    <p class="sub">${pm==null?'Nilai PM2.5 acuan tidak tersedia untuk hari ini.':a?`${fx(pm/M.ugm3,1)} kali baku mutu harian 55 µg/m³.`:`${fx(M.ugm3-pm)} µg/m³ di bawah baku mutu harian 55 µg/m³.`}</p>
    <p class="sub">${S.ispu[c][i]==null?'':`ISPU PM2.5 ${fx(S.ispu[c][i],0)}, kategori ${ISPU(S.ispu[c][i])}.`}</p>
    <p class="model">Model: probabilitas Bahaya ${p==null?'tidak tersedia (hari pertama data)':`<b class="num">${fx(p,2)}</b>, zona ${zone(p)}, diprediksi ${WORD[pr]}`}${o?`. Hasil: ${OUT[o].toLowerCase()}.`:'.'}</p>
  </div>`;
  document.getElementById('citysel').addEventListener('change',e=>{selectCity(+e.target.value);document.getElementById('citysel').focus()});

  const wd=S.wd[c][i],ws=S.ws[c][i];
  const arrow=wd==null?'':`<svg width="14" height="14" viewBox="0 0 18 18" aria-hidden="true"><g transform="rotate(${wd+180} 9 9)"><path d="M9 2v13M4 7l5-5 5 5" fill="none" stroke="#14222B" stroke-width="2"/></g></svg>`;
  const dirTxt=wd==null?'':'dari '+COMPASS[Math.round(wd/45)%8];
  document.getElementById('weather').innerHTML=`<div class="wx">
    <div><span>Suhu</span><b class="num">${fx(S.t[c][i])} °C</b></div>
    <div><span>Kelembapan</span><b class="num">${fx(S.rh[c][i],0)}%</b></div>
    <div><span>Hujan</span><b class="num">${fx(S.rain[c][i])} mm</b></div>
    <div><span>Angin ${dirTxt} ${arrow}</span><b class="num">${fx(ws)} m/s</b></div>
    <div><span>Lapisan batas atmosfer</span><b class="num">${fx(S.blh[c][i],0)} m</b></div></div>`;

  renderHist(c,i);
  renderCalendar();

  if(!MED){MED={};['no2','co','o3','hcho','aod'].forEach(k=>MED[k]=C.map((_,cc)=>med(S[k][cc])))}
  const sat=[['aod','AOD (kekeruhan partikel)','',3],['no2','NO₂ kolom','µmol/m²',1],['co','CO kolom','mmol/m²',2],['o3','O₃ kolom','mmol/m²',1],['hcho','HCHO kolom','µmol/m²',0]];
  let tb='';sat.forEach(([k,lab,u,d])=>{const v=S[k][c][i],m=MED[k][c];let note;
    if(v==null)note='<span class="muted">Tidak terpantau, kemungkinan tertutup awan</span>';
    else{const r=v/m;note=r>1.25?'Jauh di atas biasanya':r>1.05?'Sedikit di atas biasanya':r<.8?'Jauh di bawah biasanya':r<.95?'Sedikit di bawah biasanya':'Mendekati biasanya'}
    tb+=`<tr><td>${lab}</td><td class="r num nowrap">${v==null?'-':fx(v,d)+' <span class="muted small">'+u+'</span>'}</td><td class="r num">${fx(m,d)}</td><td>${note}</td></tr>`});
  document.getElementById('sat').innerHTML=`<table><caption class="sr-only">Pengamatan satelit</caption><thead><tr><th>Pengamatan satelit</th><th class="r">Hari ini</th><th class="r">Median wilayah ini</th><th>Dibanding biasanya</th></tr></thead><tbody>${tb}</tbody></table><p class="small muted" style="padding:10px 12px">Median dihitung dari seluruh hari yang terpantau di wilayah ini. Satelit tidak bisa mengukur saat langit berawan.</p>`;

  document.getElementById('advice').innerHTML=a==null?'<b>Status tidak bisa ditentukan</b>Tidak ada nilai PM2.5 acuan pada tanggal ini.'
    :a?'<b>Melewati baku mutu harian</b>Pada hari seperti ini, panduan kualitas udara umumnya menyarankan kelompok sensitif (anak, lansia, ibu hamil, penderita asma atau penyakit jantung) mengurangi aktivitas berat di luar ruangan. Nilai ini berasal dari model CAMS, jadi periksa juga stasiun pemantau terdekat.'
    :'<b>Di bawah baku mutu harian</b>PM2.5 hari ini tidak melewati 55 µg/m³. Baku mutu harian bukan batas aman mutlak: orang yang sangat sensitif tetap bisa merasakan dampak pada kadar yang lebih rendah.';
}

function renderHist(c,i){
  const el=document.getElementById('hist'),w=W(el),i0=Math.max(0,i-59),n=i-i0+1;
  const vals=[];for(let j=i0;j<=i;j++)vals.push({j,pm:PM(c,j),a:act(c,j),p:P(c,j)});
  const have=vals.filter(v=>v.pm!=null);
  const nb=have.filter(v=>v.a===1).length;
  document.getElementById('hist-title').textContent=`PM2.5 harian ${nm(c)}, ${n} hari sampai ${DS.format(dateOf(i))}`;
  document.getElementById('hist-find').textContent=have.length?`${nb} dari ${have.length} hari berstatus Bahaya. Baris bawah menunjukkan probabilitas Bahaya menurut model.`:'Tidak ada nilai PM2.5 pada rentang ini.';
  const l=40,r=58,top=8,h1=170,gap=26,h2=22,H=top+h1+gap+h2+24;
  const max=niceMax(Math.max(80,...have.map(v=>v.pm))*1.05),bw=(w-l-r)/n,y=v=>top+h1-h1*v/max;
  let s='';
  ticks(max,4).forEach(t=>{s+=`<line x1="${l}" x2="${w-r}" y1="${y(t)}" y2="${y(t)}" stroke="#E7EBED"/><text x="${l-6}" y="${y(t)+4}" text-anchor="end" class="tick">${fx(t,0)}</text>`});
  vals.forEach((v,k)=>{const x=l+k*bw,g=Math.max(1,bw*.18);
    const tp=esc(`<b>${DL.format(dateOf(v.j))}</b><br>PM2.5 ${fx(v.pm)} µg/m³${v.a==null?'':', '+WORD[v.a]}<br>Probabilitas model: ${v.p==null?'-':fx(v.p,2)}`);
    if(v.pm!=null){const yy=y(v.pm);s+=`<rect x="${x+g/2}" y="${yy}" width="${bw-g}" height="${top+h1-yy}" rx="${Math.min(2,bw/4)}" fill="${stColor(v.a)}" data-tip="${tp}" data-j="${v.j}"/>`}
    else s+=`<rect x="${x+g/2}" y="${top+h1-6}" width="${bw-g}" height="6" fill="#EEF1F3" data-tip="${tp}" data-j="${v.j}"/>`;
    s+=`<rect x="${x+g/2}" y="${top+h1+gap}" width="${bw-g}" height="${h2}" fill="${rampColor(v.p)}" data-tip="${tp}" data-j="${v.j}"/>`;
    if(v.j===i)s+=`<rect x="${x}" y="${top-4}" width="${bw}" height="${h1+gap+h2+8}" fill="none" stroke="#14222B" stroke-width="1.5"/>`;
  });
  s+=`<line x1="${l}" x2="${w-r}" y1="${y(M.ugm3)}" y2="${y(M.ugm3)}" stroke="#14222B" stroke-width="2" stroke-dasharray="5 4"/><text x="${w-r+6}" y="${y(M.ugm3)+4}" class="tick" style="fill:#14222B">55 µg/m³</text>`;
  s+=`<text x="${w-r+6}" y="${top+h1+gap+15}" class="tick">model</text>`;
  const step=Math.ceil(n/(w<500?4:7));
  vals.forEach((v,k)=>{if((n-1-k)%step===0)s+=`<text x="${l+k*bw+bw/2}" y="${H-4}" text-anchor="middle" class="tick">${DD.format(dateOf(v.j))}</text>`});
  el.innerHTML=`<svg width="${w}" height="${H}" role="img" aria-label="Grafik batang PM2.5 harian ${esc(nm(c))}, ${nb} hari Bahaya dari ${have.length}.">${s}</svg>`;
  el.querySelectorAll('[data-j]').forEach(b=>b.addEventListener('click',()=>setDate(+b.dataset.j)));
}

function renderCalendar(){
  const el=document.getElementById('calendar'),c=st.city;
  const sel=dateOf(st.i);let m=st.calMonth||{y:sel.getUTCFullYear(),m:sel.getUTCMonth()};st.calMonth=m;
  const first=Date.UTC(m.y,m.m,1),days=new Date(Date.UTC(m.y,m.m+1,0)).getUTCDate();
  const lead=(new Date(first).getUTCDay()+6)%7;
  const i0=Math.round((first-START)/864e5);
  const canPrev=i0>0,canNext=i0+days<N;
  let cells=[],nb=0,nd=0;for(let k=0;k<lead;k++)cells.push('<td></td>');
  for(let d=1;d<=days;d++){const j=i0+d-1;
    if(j<0||j>=N){cells.push(`<td><button type="button" disabled aria-label="${d}, di luar rentang data"><b>${d}</b></button></td>`);continue}
    const pm=PM(c,j),a=act(c,j);if(a!=null){nd++;nb+=a}
    cells.push(`<td><button type="button" class="${a==null?'':'c'+a}${j===st.i?' sel':''}" data-j="${j}" aria-label="${DL.format(dateOf(j))}: ${pm==null?'tidak ada data':fx(pm)+' mikrogram, '+WORD[a]}"${j===st.i?' aria-current="date"':''}><b>${d}</b><span class="num">${pm==null?'-':fx(pm,0)}${a?' ▲':''}</span></button></td>`)}
  while(cells.length%7)cells.push('<td></td>');
  let rows='';for(let k=0;k<cells.length;k+=7)rows+='<tr>'+cells.slice(k,k+7).join('')+'</tr>';
  el.innerHTML=`<div class="calhead"><button type="button" id="cal-prev" aria-label="Bulan sebelumnya"${canPrev?'':' disabled'}><svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3 5 8l5 5" fill="none" stroke="currentColor" stroke-width="2"/></svg></button>
    <div style="text-align:center"><p class="ctitle">${DMY.format(new Date(first))}</p><p class="small muted">${nd?`${nb} dari ${nd} hari Bahaya`:'Tidak ada data bulan ini'}</p></div>
    <button type="button" id="cal-next" aria-label="Bulan berikutnya"${canNext?'':' disabled'}><svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="m6 3 5 5-5 5" fill="none" stroke="currentColor" stroke-width="2"/></svg></button></div>
    <table class="cal"><caption class="sr-only">Kalender PM2.5 ${esc(nm(c))}</caption><thead><tr>${['Sen','Sel','Rab','Kam','Jum','Sab','Min'].map(x=>`<th scope="col" class="small muted">${x}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>
    <p class="small muted" style="margin-top:8px">Angka di bawah tanggal: PM2.5 (µg/m³). ▲ menandai hari Bahaya. Klik tanggal untuk membukanya.</p>`;
  el.querySelectorAll('button[data-j]').forEach(b=>b.addEventListener('click',()=>{setDate(+b.dataset.j,true);const nb2=document.querySelector(`#calendar button[data-j="${b.dataset.j}"]`);if(nb2)nb2.focus()}));
  const mv=dm=>{let y=m.y,mm=m.m+dm;if(mm<0){mm=11;y--}if(mm>11){mm=0;y++}st.calMonth={y,m:mm};renderCalendar();document.getElementById(dm<0?'cal-prev':'cal-next').focus()};
  document.getElementById('cal-prev').addEventListener('click',()=>mv(-1));
  document.getElementById('cal-next').addEventListener('click',()=>mv(1));
}

/* =================== RENDER: TREN =================== */
let MONTHS=null;
function monthIndex(){if(MONTHS)return MONTHS;const ms=[];let cur=null;
  for(let i=0;i<N;i++){const d=dateOf(i),key=d.getUTCFullYear()*12+d.getUTCMonth();if(!cur||cur.key!==key){cur={key,y:d.getUTCFullYear(),m:d.getUTCMonth(),i0:i,i1:i};ms.push(cur)}else cur.i1=i}
  return MONTHS=ms}

function renderHeat(){
  const ms=monthIndex(),el=document.getElementById('heat');
  const grid=C.map((_,c)=>ms.map(mo=>{let n=0,b=0;for(let i=mo.i0;i<=mo.i1;i++){const a=act(c,i);if(a!=null){n++;b+=a}}return n?b/n:null}));
  const tot=C.map((_,c)=>{let n=0,b=0;for(let i=0;i<N;i++){const a=act(c,i);if(a!=null){n++;b+=a}}return b/n});
  const order=C.map((_,c)=>c).sort((a,b)=>tot[b]-tot[a]);
  const yrs=[];ms.forEach(mo=>{const l=yrs[yrs.length-1];if(l&&l.y===mo.y)l.n++;else yrs.push({y:mo.y,n:1})});
  let head='<tr><th class="rowh" rowspan="2" scope="col">Wilayah</th>'+yrs.map(y=>`<th colspan="${y.n}" scope="colgroup" class="yr" style="text-align:left">${y.y}</th>`).join('')+'<th rowspan="2" scope="col">Semua</th></tr><tr>'+ms.map(mo=>`<th scope="col" class="${mo.m===0?'yr':''}">${DM.format(new Date(Date.UTC(mo.y,mo.m,1))).split(' ')[0].slice(0,3)}</th>`).join('')+'</tr>';
  let body='';
  order.forEach(c=>{body+=`<tr><th class="rowh" scope="row">${esc(nm(c))}</th>`+ms.map((mo,k)=>{const v=grid[c][k];
    const [bg,dk]=step(v);return `<td class="${dk?'dk':''}${mo.m===0?' yr':''}" style="background:${bg}" data-tip="${esc('<b>'+nm(c)+'</b>, '+DMY.format(new Date(Date.UTC(mo.y,mo.m,1)))+'<br>'+pct(v)+' hari Bahaya')}">${v==null?'':Math.round(v*100)}</td>`}).join('')+`<td class="${step(tot[c])[1]?'dk':''}" style="background:${step(tot[c])[0]};font-weight:600">${Math.round(tot[c]*100)}</td></tr>`});
  const lab=['kurang dari 20%','20-39%','40-59%','60-79%','80-94%','95% atau lebih'];
  el.innerHTML=`<table class="hm"><caption class="sr-only">Persentase hari Bahaya per wilayah per bulan</caption><thead>${head}</thead><tbody>${body}</tbody></table>
    <div class="legend" style="padding:10px 0 0">${STEPS.map((s,k)=>`<span class="sw"><i style="background:${s[1]};border:1px solid #DEE4E7"></i>${lab[k]}</span>`).join('')}</div>`;
  // temuan: bulan terparah dan teringan (rata-rata semua wilayah)
  const avg=ms.map((_,k)=>{const v=order.map(c=>grid[c][k]).filter(x=>x!=null);return v.reduce((a,b)=>a+b,0)/v.length});
  const kmax=avg.indexOf(Math.max(...avg)),kmin=avg.indexOf(Math.min(...avg));
  const lbl=k=>DMY.format(new Date(Date.UTC(ms[k].y,ms[k].m,1)));
  document.getElementById('hm-find').textContent=`${nm(order[0])} paling sering Bahaya (${pct(tot[order[0]])} hari), ${nm(order[order.length-1])} paling jarang (${pct(tot[order[order.length-1]])}). Bulan terparah rata-rata ${C.length} wilayah: ${lbl(kmax)} (${pct(avg[kmax])}); teringan: ${lbl(kmin)} (${pct(avg[kmin])}). Angka di sel adalah persen.`;
}

function renderDaily(){
  const el=document.getElementById('daily'),w=W(el),rowH=18,l=w<600?92:132,top=20,h=top+rowH*C.length+26;
  const tot=C.map((_,c)=>{let n=0,b=0;for(let i=0;i<N;i++){const a=act(c,i);if(a!=null){n++;b+=a}}return b/n});
  const order=C.map((_,c)=>c).sort((a,b)=>tot[b]-tot[a]);
  el.innerHTML=`<div style="position:relative"><canvas id="dcv" height="${h}" aria-label="Kalender harian status PM2.5 ${C.length} wilayah. Gunakan pilihan tanggal dan wilayah di atas untuk membaca nilai satu hari." role="img"></canvas></div>`;
  const cv=el.querySelector('canvas'),dpr=window.devicePixelRatio||1;cv.width=w*dpr;cv.height=h*dpr;cv.style.height=h+'px';
  const g=cv.getContext('2d');g.scale(dpr,dpr);g.font='12px Inter, system-ui, sans-serif';
  const cw=(w-l-8)/N;
  order.forEach((c,r)=>{const y=top+r*rowH;g.fillStyle='#14222B';g.textAlign='right';g.textBaseline='middle';
    g.fillText(w<600?(SHORT[nm(c)]||nm(c)):nm(c),l-8,y+rowH/2);
    for(let i=0;i<N;i++){g.fillStyle=st.dayv==='aktual'?stColor(act(c,i)):rampColor(P(c,i));g.fillRect(l+i*cw,y+1,Math.max(cw,1),rowH-2)}});
  const xi=i=>l+i*cw;
  g.fillStyle='#4A5862';g.textAlign='center';g.textBaseline='alphabetic';
  monthIndex().forEach(mo=>{if(mo.m===0||mo.m===6){g.fillRect(xi(mo.i0),top+rowH*C.length,1,6);g.fillText(DM.format(new Date(Date.UTC(mo.y,mo.m,1))),xi(mo.i0),h-6)}});
  g.strokeStyle='#14222B';g.lineWidth=1.5;g.setLineDash([4,3]);g.beginPath();g.moveTo(xi(TEST),6);g.lineTo(xi(TEST),top+rowH*C.length);g.stroke();g.setLineDash([]);
  g.textAlign='left';g.fillStyle='#14222B';g.fillText('periode uji',xi(TEST)+4,14);g.textAlign='right';g.fillText('periode latih',xi(TEST)-4,14);
  g.fillStyle='#14222B';g.fillRect(xi(st.i)-1,top-2,2,rowH*C.length+4);
  const pick=e=>{const r=cv.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;const i=Math.floor((x-l)/cw),row=Math.floor((y-top)/rowH);
    if(i<0||i>=N||row<0||row>=C.length)return null;return{i,c:order[row]}};
  cv.onmousemove=e=>{const p=pick(e);if(!p){hideTip();return}const pm=PM(p.c,p.i),a=act(p.c,p.i),pp=P(p.c,p.i);
    showTip(`<b>${esc(nm(p.c))}</b><br>${DL.format(dateOf(p.i))}<br>PM2.5 ${fx(pm)} µg/m³${a==null?'':', '+WORD[a]}<br>Probabilitas model: ${pp==null?'-':fx(pp,2)}`,e.clientX,e.clientY)};
  cv.onmouseleave=hideTip;
  cv.onclick=e=>{const p=pick(e);if(p){st.city=p.c;setDate(p.i)}};
}

function renderMonthly(){
  const el=document.getElementById('monthly'),w=W(el),ms=monthIndex(),l=40,r=10,top=12,h1=200,H=top+h1+30;
  const pts=ms.map(mo=>{const per=C.map((_,c)=>{let s=0,n=0;for(let i=mo.i0;i<=mo.i1;i++){const v=PM(c,i);if(v!=null){s+=v;n++}}return n?s/n:null}).filter(v=>v!=null);
    return{mo,mean:per.reduce((a,b)=>a+b,0)/per.length,lo:Math.min(...per),hi:Math.max(...per)}});
  const max=niceMax(Math.max(...pts.map(p=>p.hi))*1.05),x=k=>l+(w-l-r)*(k+.5)/pts.length,y=v=>top+h1-h1*v/max;
  let s=`<rect x="${x(ms.findIndex(m=>m.i1>=TEST))-(w-l-r)/pts.length/2}" y="${top}" width="${w-r-(x(ms.findIndex(m=>m.i1>=TEST))-(w-l-r)/pts.length/2)}" height="${h1}" fill="#F1F4F5"/>`;
  s+=`<text x="${w-r-4}" y="${top+14}" text-anchor="end" class="tick">periode uji</text>`;
  ticks(max,4).forEach(t=>{s+=`<line x1="${l}" x2="${w-r}" y1="${y(t)}" y2="${y(t)}" stroke="#E7EBED"/><text x="${l-6}" y="${y(t)+4}" text-anchor="end" class="tick">${fx(t,0)}</text>`});
  s+=`<path d="M${pts.map((p,k)=>x(k)+','+y(p.hi)).join('L')}L${pts.map((p,k)=>x(k)+','+y(p.lo)).reverse().join('L')}Z" fill="#C9D3D9" opacity=".7"/>`;
  s+=`<line x1="${l}" x2="${w-r}" y1="${y(M.ugm3)}" y2="${y(M.ugm3)}" stroke="#B3261E" stroke-width="2" stroke-dasharray="5 4"/><text x="${l+4}" y="${y(M.ugm3)-6}" class="tick" style="fill:#7A170F">55 µg/m³</text>`;
  s+=`<path d="M${pts.map((p,k)=>x(k)+','+y(p.mean)).join('L')}" fill="none" stroke="#14222B" stroke-width="2"/>`;
  pts.forEach((p,k)=>{s+=`<circle cx="${x(k)}" cy="${y(p.mean)}" r="3" fill="${p.mean>M.ugm3?'#B3261E':'#007E5A'}"/>`;
    s+=`<rect x="${x(k)-(w-l-r)/pts.length/2}" y="${top}" width="${(w-l-r)/pts.length}" height="${h1}" fill="transparent" data-tip="${esc('<b>'+DMY.format(new Date(Date.UTC(p.mo.y,p.mo.m,1)))+'</b><br>Rata-rata '+fx(p.mean)+' µg/m³<br>Wilayah terendah '+fx(p.lo)+', tertinggi '+fx(p.hi))}"/>`;
    if(p.mo.m===0||k===0)s+=`<text x="${x(k)}" y="${H-6}" text-anchor="middle" class="tick">${DM.format(new Date(Date.UTC(p.mo.y,p.mo.m,1)))}</text>`});
  el.innerHTML=`<svg width="${w}" height="${H}" role="img" aria-label="Garis rata-rata PM2.5 bulanan dengan rentang antarwilayah">${s}</svg><p class="small muted">Garis: rata-rata ${C.length} wilayah. Pita abu-abu: rentang rata-rata bulanan wilayah terendah sampai tertinggi.</p>`;
  const over=pts.filter(p=>p.mean>M.ugm3).length;
  document.getElementById('month-find').textContent=`${over} dari ${pts.length} bulan punya rata-rata di atas 55 µg/m³. Puncaknya ${DMY.format(new Date(Date.UTC(pts.reduce((a,b)=>b.mean>a.mean?b:a).mo.y,pts.reduce((a,b)=>b.mean>a.mean?b:a).mo.m,1)))} (${fx(Math.max(...pts.map(p=>p.mean)))} µg/m³).`;
}

function binStats(key,edges){
  const out=edges.slice(0,-1).map((lo,k)=>({lo,hi:edges[k+1],n:0,b:0}));
  for(let c=0;c<C.length;c++)for(let i=0;i<N;i++){const a=act(c,i),v=S[key][c][i];if(a==null||v==null)continue;
    const bin=out.find(o=>v>=o.lo&&v<o.hi);if(bin){bin.n++;bin.b+=a}}
  return out}
function renderBins(){
  const defs=[['ws','Kecepatan angin (m/s)',[0,1,1.5,2,2.5,99],v=>Number.isInteger(v)?fx(v,0):fx(v,1)],['rain','Curah hujan harian (mm)',[0,1,5,20,999],v=>fx(v,0)],['blh','Lapisan batas atmosfer (m)',[0,300,400,500,99999],v=>fx(v,0)]];
  const el=document.getElementById('bins');el.innerHTML=defs.map((d,k)=>`<div class="panel pad"><p class="ctitle">${d[1]}</p><div class="chart" id="bin${k}"></div></div>`).join('');
  const res=defs.map(([key,,edges,f],k)=>{const bins=binStats(key,edges);const box=document.getElementById('bin'+k),w=W(box),H=190,l=34,top=16,h1=130,bw=(w-l)/bins.length;
    const lab=o=>o.lo===0?`< ${f(o.hi)}`:o.hi>=999?`≥ ${f(o.lo)}`:`${f(o.lo)}-${f(o.hi)}`;
    let s='';[0,.5,1].forEach(t=>{const y=top+h1-h1*t;s+=`<line x1="${l}" x2="${w}" y1="${y}" y2="${y}" stroke="#E7EBED"/><text x="${l-6}" y="${y+4}" text-anchor="end" class="tick">${t*100}%</text>`});
    bins.forEach((o,j)=>{const v=o.n?o.b/o.n:0,y=top+h1-h1*v,x=l+j*bw+bw*.14;
      s+=`<rect x="${x}" y="${y}" width="${bw*.72}" height="${top+h1-y}" rx="3" fill="${rampColor(v)}" data-tip="${esc(lab(o)+'<br>'+pct(v)+' hari Bahaya dari '+fx(o.n,0)+' wilayah-hari')}"/>`;
      s+=`<text x="${x+bw*.36}" y="${y-5}" text-anchor="middle" class="tick" style="fill:#14222B;font-weight:600">${pct(v)}</text>`;
      s+=`<text x="${x+bw*.36}" y="${H-28}" text-anchor="middle" class="tick">${lab(o)}</text><text x="${x+bw*.36}" y="${H-12}" text-anchor="middle" class="tick">n ${fx(o.n,0)}</text>`});
    box.innerHTML=`<svg width="${w}" height="${H}" role="img" aria-label="Persentase hari Bahaya menurut ${defs[k][1]}">${s}</svg>`;return bins});
  const wsb=res[0],v0=wsb[0].b/wsb[0].n,v1=wsb[wsb.length-1].b/wsb[wsb.length-1].n;
  const rb=res[1],r0=rb[0].b/rb[0].n,r1=rb[rb.length-1].b/rb[rb.length-1].n;
  document.getElementById('bins-find').textContent=`Saat angin di bawah 1 m/s, ${pct(v0)} hari berstatus Bahaya; saat angin 2,5 m/s atau lebih, hanya ${pct(v1)}. Hari kering (hujan di bawah 1 mm) Bahaya ${pct(r0)}, hari hujan lebat (20 mm atau lebih) ${pct(r1)}. Tinggi batang: persentase hari Bahaya dalam kelompok itu.`;
}

function renderRegionSum(){
  const rows=C.map((_,c)=>{let s=0,n=0,b=0,run=0,best=0,bestEnd=-1,wv=-1,wi=-1;
    for(let i=0;i<N;i++){const v=PM(c,i);if(v==null){run=0;continue}s+=v;n++;if(v>M.ugm3){b++;run++;if(run>best){best=run;bestEnd=i}}else run=0;if(v>wv){wv=v;wi=i}}
    return{c,mean:s/n,frac:b/n,b,n,best,bestEnd,wv,wi}}).sort((a,b)=>b.frac-a.frac);
  let t='';rows.forEach(r=>{t+=`<tr><td><button type="button" class="cityb" data-c="${r.c}">${esc(nm(r.c))}</button></td><td class="r num">${fx(r.mean)}</td>
    <td><div class="pmcell"><span class="v num">${pct(r.frac)}</span><span class="minibar" aria-hidden="true"><i style="width:${r.frac*100}%;background:${rampColor(r.frac)}"></i></span></div></td>
    <td class="r num">${fx(r.b,0)}</td><td class="r num">${r.best} hari</td><td>${r.bestEnd<0?'-':DS.format(dateOf(r.bestEnd-r.best+1))+' s.d. '+DS.format(dateOf(r.bestEnd))}</td>
    <td class="r num">${fx(r.wv)}</td><td><button type="button" class="cityb" data-c="${r.c}" data-j="${r.wi}">${DS.format(dateOf(r.wi))}</button></td></tr>`});
  const el=document.getElementById('regionsum');
  el.innerHTML=`<table><caption style="padding:16px 12px 6px"><b style="color:var(--ink);font-size:16px">Ringkasan seluruh periode per wilayah</b><br>Rentetan terpanjang: hari Bahaya berturut-turut tanpa jeda. Klik tanggal hari terburuk untuk membukanya.</caption>
    <thead><tr><th>Wilayah</th><th class="r">Rata-rata PM2.5 (µg/m³)</th><th>Hari Bahaya</th><th class="r">Jumlah hari Bahaya</th><th class="r">Rentetan terpanjang</th><th>Waktu rentetan</th><th class="r">PM2.5 tertinggi</th><th>Hari terburuk</th></tr></thead><tbody>${t}</tbody></table>`;
  el.querySelectorAll('.cityb').forEach(b=>b.addEventListener('click',()=>{st.city=+b.dataset.c;if(b.dataset.j)setDate(+b.dataset.j);else selectCity(+b.dataset.c);document.getElementById('wilayah').scrollIntoView()}));
}

/* =================== RENDER: MODEL =================== */
function evalSet(filter){
  let tp=0,fp=0,fn=0,tn=0;const pairs=[];
  for(let c=0;c<C.length;c++)for(let i=TEST;i<N;i++){if(filter&&!filter(c,i))continue;const a=act(c,i),p=P(c,i);if(a==null||p==null)continue;const pr=p>=thr()?1:0;
    if(a&&pr)tp++;else if(!a&&pr)fp++;else if(a&&!pr)fn++;else tn++;pairs.push([p,a])}
  const prec=tp+fp?tp/(tp+fp):null,rec=tp+fn?tp/(tp+fn):null,f1=prec!=null&&rec!=null&&prec+rec?2*prec*rec/(prec+rec):null;
  const den=Math.sqrt((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn)),mcc=den?(tp*tn-fp*fn)/den:null;
  let auc=null;const np=pairs.filter(x=>x[1]).length,nn=pairs.length-np;
  if(np&&nn){pairs.sort((a,b)=>a[0]-b[0]);let rank=0,sumPos=0,k=0;while(k<pairs.length){let j=k;while(j<pairs.length&&pairs[j][0]===pairs[k][0])j++;const avg=(k+1+j)/2;for(let q=k;q<j;q++)if(pairs[q][1])sumPos+=avg;k=j}auc=(sumPos-np*(np+1)/2)/(np*nn)}
  return{tp,fp,fn,tn,n:tp+fp+fn+tn,prec,rec,f1,mcc,auc,acc:(tp+tn)/(tp+fp+fn+tn),pairs}}

function renderModel(){
  const e=evalSet();
  document.getElementById('model-scope').textContent=`Model ${MODEL}, ambang probabilitas ${fx(thr(),2)}. Dihitung pada periode uji ${DS.format(dateOf(TEST))} sampai ${DS.format(dateOf(N-1))} (${fx(e.n,0)} wilayah-hari), yaitu hari yang tidak dilihat model saat dilatih.`;
  document.getElementById('kpis').innerHTML=`<div><span>Hari Bahaya yang tertangkap (recall)</span><b class="num">${pct(e.rec,1)}</b><span>${fx(e.fn,0)} hari Bahaya terlewat dari ${fx(e.tp+e.fn,0)}.</span></div>
    <div><span>Peringatan yang benar (precision)</span><b class="num">${pct(e.prec,1)}</b><span>${fx(e.fp,0)} alarm palsu.</span></div>
    <div><span>MCC</span><b class="num">${fx(e.mcc,3)}</b><span>0 berarti menebak acak, 1 sempurna.</span></div>
    <div><span>ROC-AUC</span><b class="num">${fx(e.auc,3)}</b><span>Peluang hari Bahaya diberi skor lebih tinggi daripada hari Aman.</span></div>`;
  const P2=v=>pct(v,1);
  document.getElementById('cm').innerHTML=`<p class="ctitle">Matriks kebingungan</p><p class="cfind">Baris: kenyataan. Kolom: tebakan model. Akurasi ${P2(e.acc)}, F1 ${fx(e.f1,3)}.</p>
    <div class="tscroll"><table class="cm"><caption class="sr-only">Matriks kebingungan model</caption><thead><tr><th></th><th scope="col">Diprediksi Aman</th><th scope="col">Diprediksi Bahaya</th></tr></thead><tbody>
    <tr><th scope="row">Aktual Aman</th><td class="ok"><b class="num">${fx(e.tn,0)}</b><span>tepat Aman</span></td><td class="bad"><b class="num">${fx(e.fp,0)}</b><span>alarm palsu</span></td></tr>
    <tr><th scope="row">Aktual Bahaya</th><td class="bad"><b class="num">${fx(e.fn,0)}</b><span>terlewat</span></td><td class="ok"><b class="num">${fx(e.tp,0)}</b><span>tertangkap</span></td></tr></tbody></table></div>`;
  renderProbHist(e);renderMonthModel();renderPerModel();renderCompare();renderImp();renderBoot();renderSeason();
}

function renderProbHist(e){
  const el=document.getElementById('hist2'),w=W(el),nb=20,l=56,r=8,ph=70,gap=22,top=6,H=top+ph*2+gap+30;
  const bins=[0,1].map(a=>{const b=new Array(nb).fill(0);e.pairs.forEach(([p,y])=>{if(y===a)b[Math.min(nb-1,Math.floor(p*nb))]++});return b});
  const max=Math.max(...bins[0],...bins[1]),bw=(w-l-r)/nb,x=p=>l+(w-l-r)*p;let s='';
  [[1,'Aktual Bahaya','#B3261E'],[0,'Aktual Aman','#007E5A']].forEach(([a,lab,col],k)=>{const y0=top+k*(ph+gap);
    s+=`<text x="${l-6}" y="${y0+ph/2}" text-anchor="end" class="tick" style="fill:#14222B">${a?'▲':'●'} ${a?'Bahaya':'Aman'}</text>`;
    s+=`<line x1="${l}" x2="${w-r}" y1="${y0+ph}" y2="${y0+ph}" stroke="#CBD3D8"/>`;
    bins[a].forEach((v,j)=>{const hh=ph*v/max;s+=`<rect x="${l+j*bw+1}" y="${y0+ph-hh}" width="${bw-2}" height="${hh}" fill="${col}" data-tip="${esc(lab+'<br>Probabilitas '+fx(j/nb,2)+' s.d. '+fx((j+1)/nb,2)+': '+fx(v,0)+' wilayah-hari')}"/>`})});
  s+=`<line x1="${x(thr())}" x2="${x(thr())}" y1="${top-2}" y2="${top+ph*2+gap+2}" stroke="#14222B" stroke-width="2" stroke-dasharray="5 4"/><text x="${x(thr())+4}" y="${top+ph+gap-6}" class="tick" style="fill:#14222B">ambang ${fx(thr(),2)}</text>`;
  [0,.25,.5,.75,1].forEach(t=>{s+=`<text x="${x(t)}" y="${H-8}" text-anchor="middle" class="tick">${fx(t,2)}</text>`});
  const hb=e.pairs.filter(q=>q[1]===1),ha=e.pairs.filter(q=>q[1]===0);
  const fb=hb.filter(q=>q[0]>=.9).length/hb.length,fa=ha.filter(q=>q[0]<.1).length/ha.length;
  el.innerHTML=`<svg width="${w}" height="${H}" role="img" aria-label="Histogram probabilitas untuk hari Bahaya dan hari Aman">${s}</svg><p class="small muted">${pct(fb)} hari Bahaya mendapat probabilitas 0,90 atau lebih; ${pct(fa)} hari Aman di bawah 0,10. Sumbu datar: probabilitas Bahaya; di kanan garis putus-putus model menyebut Bahaya.</p>`;
}

function renderMonthModel(){
  const ms=monthIndex().filter(m=>m.i1>=TEST),el=document.getElementById('monthmodel'),w=W(el),l=44,r=110,top=12,h1=180,H=top+h1+30;
  const pts=ms.map(mo=>{let tp=0,fn=0,fp=0,tn=0;for(let c=0;c<C.length;c++)for(let i=Math.max(mo.i0,TEST);i<=mo.i1;i++){const a=act(c,i),pr=prd(c,i);if(a==null||pr==null)continue;if(a&&pr)tp++;else if(a)fn++;else if(pr)fp++;else tn++}
    return{mo,rec:tp+fn>=5?tp/(tp+fn):null,far:fp+tn>=5?fp/(fp+tn):null,nb:tp+fn,na:fp+tn}});
  const x=k=>l+(w-l-r)*(k+.5)/pts.length,y=v=>top+h1-h1*v;let s='';
  [0,.25,.5,.75,1].forEach(t=>{s+=`<line x1="${l}" x2="${w-r}" y1="${y(t)}" y2="${y(t)}" stroke="#E7EBED"/><text x="${l-6}" y="${y(t)+4}" text-anchor="end" class="tick">${t*100}%</text>`});
  const line=(key,col,dash)=>{let d='',pen=false;pts.forEach((p,k)=>{if(p[key]==null){pen=false;return}d+=(pen?'L':'M')+x(k)+','+y(p[key]);pen=true});
    return `<path d="${d}" fill="none" stroke="${col}" stroke-width="2"${dash?' stroke-dasharray="6 4"':''}/>`+pts.map((p,k)=>p[key]==null?'':`<circle cx="${x(k)}" cy="${y(p[key])}" r="4" fill="${col}" stroke="#fff" stroke-width="1.5"/>`).join('')};
  s+=line('rec','#B3261E',false)+line('far','#4A5862',true);
  const last=(key)=>{for(let k=pts.length-1;k>=0;k--)if(pts[k][key]!=null)return{k,v:pts[k][key]};return null};
  const lr=last('rec'),lf=last('far');
  if(lr)s+=`<text x="${x(lr.k)+10}" y="${y(lr.v)+4}" class="tick" style="fill:#7A170F;font-weight:600">Bahaya tertangkap</text>`;
  if(lf)s+=`<text x="${x(lf.k)+10}" y="${y(lf.v)+4}" class="tick" style="fill:#14222B;font-weight:600">Alarm palsu</text>`;
  pts.forEach((p,k)=>{s+=`<rect x="${x(k)-(w-l-r)/pts.length/2}" y="${top}" width="${(w-l-r)/pts.length}" height="${h1}" fill="transparent" data-tip="${esc('<b>'+DMY.format(new Date(Date.UTC(p.mo.y,p.mo.m,1)))+'</b><br>Bahaya tertangkap: '+(p.rec==null?'terlalu sedikit hari Bahaya ('+p.nb+')':pct(p.rec)+' dari '+p.nb+' hari')+'<br>Alarm palsu: '+(p.far==null?'terlalu sedikit hari Aman ('+p.na+')':pct(p.far)+' dari '+p.na+' hari Aman'))}"/>`;
    s+=`<text x="${x(k)}" y="${H-6}" text-anchor="middle" class="tick">${DM.format(new Date(Date.UTC(p.mo.y,p.mo.m,1))).split(' ')[0]}</text>`});
  el.innerHTML=`<svg width="${w}" height="${H}" role="img" aria-label="Garis persentase hari Bahaya tertangkap dan alarm palsu per bulan">${s}</svg><div class="legend"><span class="sw"><i style="background:#B3261E;height:3px"></i>Bahaya tertangkap: persen hari Bahaya yang diprediksi Bahaya</span><span class="sw"><i style="background:#4A5862;height:3px"></i>Alarm palsu: persen hari Aman yang diprediksi Bahaya</span></div>`;
  const val=pts.filter(p=>p.rec!=null),wr=val.reduce((a,b)=>b.rec<a.rec?b:a,val[0]);
  document.getElementById('mm-find').textContent=wr?`Bulan dengan tangkapan terendah: ${DMY.format(new Date(Date.UTC(wr.mo.y,wr.mo.m,1)))}, hanya ${pct(wr.rec)} dari ${wr.nb} hari Bahaya tertangkap. Titik tidak digambar bila hari Bahaya atau Aman kurang dari 5.`:'';
}

function renderPerModel(){
  const rows=C.map((_,c)=>({c,...evalSet((cc)=>cc===c)})).sort((a,b)=>(b.mcc??-2)-(a.mcc??-2));
  let t='';rows.forEach(r=>{t+=`<tr><td><button type="button" class="cityb" data-c="${r.c}">${esc(nm(r.c))}</button></td><td class="r num">${fx(r.n,0)}</td><td class="r num">${pct((r.tp+r.fn)/r.n)}</td>
    <td><div class="pmcell"><span class="v num">${pct(r.rec)}</span><span class="minibar" aria-hidden="true"><i style="width:${(r.rec||0)*100}%;background:#B3261E"></i></span></div></td>
    <td class="r num">${pct(r.prec)}</td><td class="r num">${fx(r.fn,0)}</td><td class="r num">${fx(r.fp,0)}</td><td class="r num">${fx(r.mcc,3)}</td><td class="r num">${fx(r.auc,3)}</td></tr>`});
  const el=document.getElementById('permodel');
  el.innerHTML=`<table><caption style="padding:16px 12px 6px"><b style="color:var(--ink);font-size:16px">Ketepatan model per wilayah</b><br>Periode uji. Diurutkan dari MCC tertinggi; wilayah di bawah paling sulit ditebak.</caption>
    <thead><tr><th>Wilayah</th><th class="r">Hari uji</th><th class="r">Hari Bahaya</th><th>Bahaya tertangkap</th><th class="r">Precision</th><th class="r">Terlewat</th><th class="r">Alarm palsu</th><th class="r">MCC</th><th class="r">ROC-AUC</th></tr></thead><tbody>${t}</tbody></table>`;
  el.querySelectorAll('.cityb').forEach(b=>b.addEventListener('click',()=>{selectCity(+b.dataset.c);document.getElementById('wilayah').scrollIntoView()}));
}

function hbars(el,items,{max=1,fmt=v=>fx(v,3),color=()=>'#9AA8B1',label='nilai'}={}){
  const w=W(el),rowH=30,l=Math.min(170,w*.42),H=items.length*rowH+8;let s='';
  items.forEach((it,k)=>{const y=k*rowH+4,bw=(w-l-60)*Math.max(0,it.v)/max;
    s+=`<text x="${l-8}" y="${y+rowH/2+1}" text-anchor="end" class="tick" style="fill:#14222B${it.hl?';font-weight:600':''}">${esc(it.n)}</text>`;
    s+=`<rect x="${l}" y="${y+5}" width="${Math.max(1,bw)}" height="${rowH-10}" rx="3" fill="${color(it)}"/>`;
    s+=`<text x="${l+bw+6}" y="${y+rowH/2+1}" class="tick" style="fill:#14222B">${fmt(it.v)}</text>`});
  el.innerHTML=`<svg width="${w}" height="${H}" role="img" aria-label="Diagram batang ${esc(label)}">${s}</svg>`;
}
function renderCompare(){
  const t=D.research.models,ci=t.cols.indexOf('MCC'),ni=t.cols.indexOf('Model'),ri=t.cols.indexOf('Peran');
  const items=t.rows.map(r=>({n:r[ni],v:r[ci],peran:r[ri],hl:r[ri]==='utama'})).sort((a,b)=>b.v-a.v);
  hbars(document.getElementById('compare'),items,{color:it=>it.hl?'#B3261E':it.peran==='lag'?'#4A5862':'#B8C3CA',label:'MCC model pembanding'});
  document.getElementById('compare').insertAdjacentHTML('beforeend','<div class="legend"><span class="sw"><i style="background:#B3261E"></i>Model utama (satelit + cuaca)</span><span class="sw"><i style="background:#B8C3CA"></i>Pembanding dasar</span><span class="sw"><i style="background:#4A5862"></i>Memakai PM2.5 kemarin (batas atas)</span></div><p class="small muted">Persistensi dan Skenario B butuh nilai PM2.5 kemarin, yang tidak tersedia di wilayah tanpa pemantauan. Keduanya dipakai sebagai batas atas, bukan pesaing langsung.</p>');
}
function renderImp(){
  const box=document.getElementById('impbox');
  if(!D.imp){box.innerHTML='<div class="state"><strong>Data fitur penting tidak ada</strong>Salin kepentingan_fitur.csv dari output notebook ke folder data, lalu jalankan ulang build_site.py.</div>';return}
  const NAME={WindSpeed_ms:'Kecepatan angin',u_Wind_ms:'Angin timur-barat',v_Wind_ms:'Angin utara-selatan',Pressure_hPa:'Tekanan udara',BLH_max_m:'Lapisan batas maks.',BLH_mean_m:'Lapisan batas rata-rata',RH_pct_lag1:'Kelembapan kemarin',RH_pct:'Kelembapan',O3_Mean:'Ozon (O₃)',WindSpeed_ms_lag1:'Angin kemarin',Precip_mm:'Hujan',Precip_3d:'Hujan 3 hari',DryDay:'Hari kering',WindDir_cos:'Arah angin (cos)',WindDir_sin:'Arah angin (sin)',Temp_C_lag1:'Suhu kemarin',Temp_C:'Suhu',NO2_Mean:'NO₂',AOD_Mean:'AOD'};
  hbars(document.getElementById('imp'),D.imp.map(d=>({n:NAME[d.f]||d.f,v:d.v})),{max:Math.max(...D.imp.map(d=>d.v)),color:()=>'#4A5862',label:'kepentingan fitur'});
}
function cellOf(v){return v==null?'':typeof v==='number'?fx(v,3):esc(String(v).replace(/−/g,'minus'))}
function renderBoot(){
  const t=D.research.boot;
  document.getElementById('boot').innerHTML=`<table><caption style="padding:16px 12px 6px"><b style="color:var(--ink);font-size:16px">Apakah selisihnya nyata?</b><br>Tabel 4.6 paket final: bootstrap blok per tanggal dengan selang kepercayaan 95%, dan uji McNemar. Selisih nyata bila batas bawah dan atasnya bertanda sama.</caption>
    <thead><tr>${t.cols.map((c,k)=>`<th class="${k?'r':''}">${k?esc(c):'Ukuran'}</th>`).join('')}</tr></thead><tbody>${t.rows.map(r=>'<tr>'+r.map((v,k)=>`<td class="${k?'r num':''}">${cellOf(v)}</td>`).join('')+'</tr>').join('')}</tbody></table>`;
}
function renderSeason(){
  const t=D.research.season;
  document.getElementById('season').innerHTML=`<table><caption style="padding:16px 12px 6px"><b style="color:var(--ink);font-size:16px">Ketepatan per musim</b><br>Tabel 4.10 paket final, periode uji. Di musim kemarau hampir semua hari Bahaya, sehingga MCC turun tajam walau recall tinggi.</caption>
    <thead><tr>${t.cols.map((c,k)=>`<th class="${k>1?'r':''}">${esc(c)}</th>`).join('')}</tr></thead><tbody>${t.rows.map(r=>'<tr>'+r.map((v,k)=>`<td class="${k>1?'r num':''}">${k===2?fx(v,0):k===3?fx(v,1)+'%':cellOf(v)}</td>`).join('')+'</tr>').join('')}</tbody></table>`;
}

/* =================== RENDER: DATA =================== */
const PAGE=25;
function dataRows(){
  const fc=document.getElementById('f-city').value,fr=document.getElementById('f-from').value,to=document.getElementById('f-to').value,
    fs=document.getElementById('f-st').value,fo=document.getElementById('f-out').value;
  const i0=fr?Math.max(0,idxOf(fr)):0,i1=to?Math.min(N-1,idxOf(to)):N-1;const cs=fc==='all'?C.map((_,c)=>c):[+fc];const out=[];
  for(let i=i1;i>=i0;i--)for(const c of cs){const a=act(c,i),pr=prd(c,i),o=outc(a,pr);
    if(fs!=='all'&&String(a)!==fs)continue;if(fo!=='all'&&o!==fo)continue;out.push({i,c,a,pr,o})}
  return{out,bad:i0>i1}}
function renderData(){
  const {out,bad}=dataRows(),el=document.getElementById('dtable'),pages=Math.max(1,Math.ceil(out.length/PAGE));st.page=Math.min(st.page,pages-1);
  const dl=document.getElementById('dl');dl.disabled=!out.length;dl.textContent=out.length?`Unduh CSV (${fx(out.length,0)} baris)`:'Unduh CSV';
  document.getElementById('pg-prev').disabled=st.page===0;document.getElementById('pg-next').disabled=st.page>=pages-1;
  document.getElementById('pg-info').textContent=out.length?`Halaman ${st.page+1} dari ${pages}`:'';
  if(!out.length){el.innerHTML=`<div class="state"><strong>${bad?'Rentang tanggal terbalik':'Tidak ada baris untuk saringan ini'}</strong>${bad?'Tanggal "dari" harus sebelum tanggal "sampai".':'Lebarkan rentang tanggal, pilih semua wilayah, atau ubah saringan status.'}</div>`;return}
  const rows=out.slice(st.page*PAGE,(st.page+1)*PAGE).map(r=>{const p=P(r.c,r.i);return `<tr><td class="num">${iso(r.i)}</td><td>${esc(nm(r.c))}</td><td class="r num">${fx(PM(r.c,r.i))}</td>
    <td>${r.a==null?'<span class="muted">-</span>':`<span class="badge b${r.a}"><span aria-hidden="true">${ICON[r.a]}</span>${WORD[r.a]}</span>`}</td><td class="r num">${p==null?'-':fx(p,3)}</td><td class="r num nowrap">${S.ispu[r.c][r.i]==null?'-':fx(S.ispu[r.c][r.i],0)+' <span class="muted small">'+ISPU(S.ispu[r.c][r.i])+'</span>'}</td><td>${r.pr==null?'-':WORD[r.pr]}</td>
    <td>${r.o?`<span class="out ${r.o}">${OUT[r.o]}</span>`:'-'}</td><td class="r num">${fx(S.ws[r.c][r.i])}</td><td class="r num">${fx(S.rain[r.c][r.i])}</td><td class="r num">${fx(S.blh[r.c][r.i],0)}</td><td>${r.i<TEST?'latih':'uji'}</td></tr>`}).join('');
  el.innerHTML=`<table><caption class="sr-only">Data harian</caption><thead><tr><th>Tanggal</th><th>Wilayah</th><th class="r">PM2.5 (µg/m³)</th><th>Status aktual</th><th class="r">Probabilitas Bahaya</th><th class="r">ISPU PM2.5</th><th>Prediksi</th><th>Hasil</th><th class="r">Angin (m/s)</th><th class="r">Hujan (mm)</th><th class="r">Lapisan batas (m)</th><th>Periode</th></tr></thead><tbody>${rows}</tbody></table>`;
}
function csvOf(){
  const {out}=dataRows(),head=['tanggal','wilayah','pm25_ugm3','ispu_pm25','kategori_ispu','status_aktual','probabilitas_bahaya','model','ambang','prediksi','hasil','angin_ms','hujan_mm','lapisan_batas_m','periode'];
  const q=v=>v==null?'':/[",\n]/.test(String(v))?'"'+String(v).replace(/"/g,'""')+'"':String(v);
  return [head.join(',')].concat(out.map(r=>[iso(r.i),nm(r.c),PM(r.c,r.i),S.ispu[r.c][r.i],ISPU(S.ispu[r.c][r.i])||'',r.a==null?'':WORD[r.a],P(r.c,r.i),MODEL,thr(),r.pr==null?'':WORD[r.pr],r.o?OUT[r.o]:'',S.ws[r.c][r.i],S.rain[r.c][r.i],S.blh[r.c][r.i],r.i<TEST?'latih':'uji'].map(q).join(','))).join('\n')}

/* =================== STATE =================== */
function setDate(i,keepCal){
  st.i=Math.max(0,Math.min(N-1,i));
  if(!keepCal){const d=dateOf(st.i);st.calMonth={y:d.getUTCFullYear(),m:d.getUTCMonth()}}
  syncControls();renderDay();
}
function selectCity(c){st.city=c;saveUrl();renderMap();renderCity()}
function syncControls(){
  document.getElementById('date').value=iso(st.i);
  document.getElementById('prev').disabled=st.i===0;document.getElementById('next').disabled=st.i===N-1;
  document.getElementById('note-train').classList.toggle('show',st.i<TEST);
}
function saveUrl(){try{const q=new URLSearchParams({tanggal:iso(st.i),wilayah:nm(st.city)});if(st.mapv!=='aktual')q.set('peta','prediksi');
  history.replaceState(null,'','?'+q.toString()+location.hash)}catch(e){/* file:// di beberapa peramban menolak replaceState */}}
function renderDay(){saveUrl();renderMap();renderSummary();renderRank();renderCity();renderDaily()}
function renderAll(){renderDay();renderHeat();renderMonthly();renderBins();renderRegionSum();renderModel();renderData()}

function init(){
  if(!D)throw new Error('berkas data/data.js tidak ditemukan atau gagal dimuat');
  if(!D.meta||!D.s)throw new Error('isi data/data.js tidak lengkap');
  M=D.meta;C=M.cities;N=M.n;S=D.s;const [y,m,d]=M.start.split('-').map(Number);START=Date.UTC(y,m-1,d);TEST=M.test;
  document.getElementById('period').textContent=`Model SVM kernel RBF, ${DS.format(dateOf(0))} sampai ${DS.format(dateOf(N-1))}`;
  document.getElementById('built').textContent=`Halaman dibangun ${M.built}. Ambang probabilitas Bahaya ${fx(M.thr,2)} (skor SVM minus 0,625 setelah kalibrasi Platt).`;
  let last=N-1;while(last>0&&C.every((_,c)=>PM(c,last)==null))last--;
  st.i=last;let best=0;C.forEach((_,c)=>{if((PM(c,last)??-1)>(PM(best,last)??-1))best=c});st.city=best;
  // tautan langsung: ?tanggal=YYYY-MM-DD&wilayah=Nama&peta=prediksi
  const q=new URLSearchParams(location.search);
  if(q.get('tanggal')){const j=idxOf(q.get('tanggal'));if(j>=0&&j<N)st.i=j}
  if(q.get('wilayah')&&C.includes(q.get('wilayah')))st.city=C.indexOf(q.get('wilayah'));
  if(q.get('peta')==='prediksi'){st.mapv='prediksi';document.getElementById('mvP').checked=true}
  const di=document.getElementById('date');di.min=iso(0);di.max=iso(N-1);
  di.addEventListener('change',()=>{if(di.value){const j=idxOf(di.value);if(j>=0&&j<N)setDate(j)}});
  document.getElementById('prev').addEventListener('click',()=>setDate(st.i-1));
  document.getElementById('next').addEventListener('click',()=>setDate(st.i+1));
  document.querySelectorAll('input[name=mapv]').forEach(r=>r.addEventListener('change',()=>{st.mapv=r.value;saveUrl();renderMap()}));
  document.querySelectorAll('input[name=dayv]').forEach(r=>r.addEventListener('change',()=>{st.dayv=r.value;renderDaily()}));
  document.querySelectorAll('.navlist a').forEach(a=>a.addEventListener('click',()=>{a.closest('details').open=false}));
  const fc=document.getElementById('f-city');fc.innerHTML='<option value="all">Semua wilayah</option>'+C.map((n,k)=>`<option value="${k}">${esc(n)}</option>`).join('');
  const ff=document.getElementById('f-from'),ft=document.getElementById('f-to');[ff,ft].forEach(x=>{x.min=iso(0);x.max=iso(N-1)});ff.value=iso(TEST);ft.value=iso(N-1);
  ['f-city','f-from','f-to','f-st','f-out'].forEach(id=>document.getElementById(id).addEventListener('change',()=>{st.page=0;renderData()}));
  document.getElementById('pg-prev').addEventListener('click',()=>{st.page--;renderData()});
  document.getElementById('pg-next').addEventListener('click',()=>{st.page++;renderData()});
  document.getElementById('dl').addEventListener('click',()=>{const b=new Blob(['﻿'+csvOf()],{type:'text/csv;charset=utf-8'}),u=URL.createObjectURL(b),a=document.createElement('a');
    a.href=u;a.download='pm25_jabodetabek_skenarioA.csv';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000)});
  syncControls();renderAll();
  let rt;let lastW=innerWidth;addEventListener('resize',()=>{clearTimeout(rt);rt=setTimeout(()=>{if(innerWidth!==lastW){lastW=innerWidth;renderAll()}},150)});
}
try{init()}catch(err){console.error(err);const box=document.getElementById('app-error');box.hidden=false;
  box.innerHTML=`<div class="panel state" style="margin-top:24px"><strong>Data halaman ini tidak bisa dibaca</strong>Bangun ulang halaman dengan <code>python web/build_site.py</code> dari folder pm25_dashboard. Pesan galat: ${esc(err.message)}</div>`;
  document.querySelectorAll('main section').forEach(s=>s.hidden=true)}
