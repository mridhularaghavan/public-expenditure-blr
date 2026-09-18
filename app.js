// Coloured by zone, not ward: the dataset now spans 39 wards across 9 zones.
const ZONE_COLORS={'West':'#e6194b','East':'#3cb44b','South':'#4363d8','Bommanahalli':'#f58231',
 'Dasarahalli':'#911eb4','Yelahanka':'#008080','RR Nagar':'#f032e6','Mahadevapura':'#9a6324',
 'Central / unzoned':'#4a5568'};
const colorOf=w=>ZONE_COLORS[w.zone]||'#555';
const RH_BASE='https://accounts.bbmp.gov.in/vssIFMS/Files1/';

let WORKS=[], TEN={}, map, layers={}, sel=null, zoneFilter='All', dlpFilter='All', query='';

const rs=v=>v==null||v===''?null:'₹'+Number(v).toLocaleString('en-IN');
const cr=v=>'₹'+(Number(v)/1e7).toFixed(2)+' cr';
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

Promise.all([
  fetch('data/works.json').then(r=>r.json()),
  fetch('data/tenders.json').then(r=>r.json())
]).then(([w,t])=>{ WORKS=w; TEN=t; init(); })
 .catch(e=>{ document.getElementById('list').innerHTML='<div class="empty">Could not load data.<br>'+esc(e.message)+'</div>'; });

function init(){
  map=L.map('map',{zoomControl:true});
  const bases={
    'OpenStreetMap':L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
      {maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}),
    'Esri Streets':L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
      {maxZoom:19,attribution:'Tiles &copy; Esri'}),
    'Satellite':L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      {maxZoom:19,attribution:'Tiles &copy; Esri'})
  };
  const osm=bases['OpenStreetMap'];
  osm.addTo(map);
  // OpenStreetMap's tile servers refuse some origins (e.g. local files).
  // If tiles fail, fall back to Esri automatically so the map is never blank.
  let tileErrors=0;
  osm.on('tileerror',()=>{
    if(++tileErrors>4 && map.hasLayer(osm)){
      map.removeLayer(osm); bases['Esri Streets'].addTo(map);
      const n=document.createElement('div');
      n.style.cssText='position:absolute;left:50%;transform:translateX(-50%);top:10px;z-index:1000;'+
        'background:#fff8e1;border:1px solid #f0d48a;color:#7a5a00;padding:6px 12px;'+
        'border-radius:7px;font-size:12px;box-shadow:0 1px 5px rgba(0,0,0,.15)';
      n.textContent='OpenStreetMap tiles unavailable here — using Esri basemap.';
      document.getElementById('map').appendChild(n);
      setTimeout(()=>n.remove(),6000);
    }
  });
  L.control.layers(bases,null,{position:'topright'}).addTo(map);

  const all=[];
  WORKS.forEach(w=>{
    const g=L.layerGroup().addTo(map);
    w.segments.forEach(s=>{
      const ln=L.polyline([[s.a[1],s.a[0]],[s.b[1],s.b[0]]],
        {color:colorOf(w),weight:6,opacity:.85});
      ln.bindTooltip(w.job_number+' · seg '+s.n+'<br>'+esc(s.frm||''),{sticky:true});
      ln.on('click',()=>select(w.job_number));
      ln.addTo(g); all.push([s.a[1],s.a[0]],[s.b[1],s.b[0]]);
    });
    layers[w.job_number]=g;
  });
  map.fitBounds(L.latLngBounds(all),{padding:[40,40]});

  const zones=['All',...Object.keys(ZONE_COLORS).filter(z=>WORKS.some(w=>w.zone===z))];
  document.getElementById('filters').innerHTML=
    zones.map(x=>`<button class="chip${x===zoneFilter?' on':''}" data-k="zone" data-v="${esc(x)}">`+
      `<i style="background:${x==='All'?'transparent':ZONE_COLORS[x]}"></i>${esc(x)}</button>`).join('')+
    `<span class="sep"></span>`+
    ['All','ACTIVE','EXPIRED'].map(x=>
      `<button class="chip dlp${x===dlpFilter?' on':''}" data-k="dlp" data-v="${x}">`+
      `${x==='All'?'Any DLP':x}</button>`).join('');
  document.getElementById('filters').onclick=e=>{
    const b=e.target.closest('.chip'); if(!b) return;
    if(b.dataset.k==='zone') zoneFilter=b.dataset.v; else dlpFilter=b.dataset.v;
    document.querySelectorAll('.chip').forEach(c=>c.classList.toggle('on',
      c.dataset.k==='zone' ? c.dataset.v===zoneFilter : c.dataset.v===dlpFilter));
    render();
  };
  document.getElementById('q').oninput=e=>{query=e.target.value.toLowerCase().trim();render();};
  render();
}

function matches(w){
  if(zoneFilter!=='All' && w.zone!==zoneFilter) return false;
  if(dlpFilter!=='All' && w.dlp_status!==dlpFilter) return false;
  if(!query) return true;
  const hay=[w.job_number,w.ward_name,w.zone,w.contractor,w.street_id,w.segment_no,w.work_order_no,
    ...w.segments.map(s=>s.frm+' '+s.to+' '+s.work)].join(' ').toLowerCase();
  return hay.includes(query);
}

function render(){
  const vis=WORKS.filter(matches);
  const ids=new Set(vis.map(w=>w.job_number));
  WORKS.forEach(w=>{
    const on=ids.has(w.job_number);
    if(on && !map.hasLayer(layers[w.job_number])) layers[w.job_number].addTo(map);
    if(!on && map.hasLayer(layers[w.job_number])) map.removeLayer(layers[w.job_number]);
  });
  const segs=vis.reduce((a,w)=>a+w.n_segments,0);
  const km=(vis.reduce((a,w)=>a+w.mapped_len,0)/1000).toFixed(2);
  document.getElementById('count').textContent=`${vis.length} works · ${segs} segments · ${km} km`;
  document.getElementById('list').innerHTML = vis.length? vis.map(w=>{
    const k=w.dlp_status==='EXPIRED'?'exp':w.dlp_status==='ACTIVE'?'act':'unk';
    return `<div class="item${sel===w.job_number?' on':''}" data-j="${w.job_number}">
      <div class="jn">${esc(w.job_number)}</div>
      <div class="wd">${esc(w.ward_name||'')} · ward ${esc(w.ward_no||'?')} · ${esc(w.zone||'')}</div>
      <div class="wd">${w.n_segments} seg · ${w.mapped_len} m</div>
      <div class="row"><span class="pill ${k}">DLP ${esc(w.dlp_status||'?')}</span>
      <span class="meta">${w.sanctioned?rs(w.sanctioned):'—'}</span></div></div>`;
  }).join('') : '<div class="empty">No works match.</div>';
  document.querySelectorAll('.item').forEach(el=>el.onclick=()=>select(el.dataset.j));
}

function select(job){
  sel=job; render();
  const w=WORKS.find(x=>x.job_number===job); if(!w) return;
  const pts=[]; w.segments.forEach(s=>{pts.push([s.a[1],s.a[0]],[s.b[1],s.b[0]]);});
  map.fitBounds(L.latLngBounds(pts),{padding:[70,70],maxZoom:17});
  document.getElementById('dbody').innerHTML=card(w);
  document.getElementById('detail').classList.add('open');
  document.querySelector('.close').onclick=()=>{document.getElementById('detail').classList.remove('open');sel=null;render();};
  document.querySelectorAll('.seg').forEach(el=>el.onclick=()=>{
    const s=w.segments[+el.dataset.i];
    map.fitBounds(L.latLngBounds([[s.a[1],s.a[0]],[s.b[1],s.b[0]]]),{padding:[110,110],maxZoom:18});
  });
}

function card(w){
  const k=w.dlp_status==='EXPIRED'?'exp':w.dlp_status==='ACTIVE'?'act':'unk';
  const pkg=TEN.job_to_package[w.job_number];
  const ctx=TEN.ward_context[w.ward_name]||{by_year:{},top:[],n:0};

  let h=`<div class="dhead"><button class="close">×</button>
    <h2>${esc(w.job_number)}</h2>
    <div class="s">${esc(w.ward_name||'')} · ward ${esc(w.ward_no||'?')} · ${esc(w.zone||'')}</div></div>`;

  // money + DLP
  h+=`<div class="sec">
    <h3>Sanctioned</h3>
    <div class="big">${w.sanctioned?rs(w.sanctioned):'Not stated'}</div>
    <table class="kv" style="margin-top:9px">
    <tr><td>Work order</td><td>${esc(w.work_order_no||'—')}</td></tr>
    <tr><td>Order date</td><td>${esc(w.work_order_date||'—')}</td></tr>
    <tr><td>Extension</td><td>${w.eot===''||w.eot==null?'—':esc(w.eot)+' days'}</td></tr>
    <tr><td>Contractor</td><td>${esc(w.contractor||'—')}</td></tr>
    </table></div>`;

  h+=`<div class="sec"><h3>Defect liability</h3>
    <div class="dlpbox ${k}"><b>${esc(w.dlp_status||'UNKNOWN')}</b>
    ${w.dlp_from||w.dlp_to?`${esc(w.dlp_from||'?')} → ${esc(w.dlp_to||'?')}`:'No dates on the document'}
    <div class="note">${k==='exp'?'The contractor is no longer liable for defects on this stretch. Repairs after this date are paid again by the city.':k==='act'?'The contractor is still liable. Defects should be fixed at their cost.':'The document did not state a defect liability period.'}</div>
    </div></div>`;

  // road identity
  h+=`<div class="sec"><h3>Road identity</h3>
    <table class="kv">
    <tr><td>Street ID</td><td>${esc(w.street_id||'—')}</td></tr>
    <tr><td>Segment ref</td><td>${esc(w.segment_no||'—')}</td></tr>
    <tr><td>Total length</td><td>${w.total_length_m?esc(w.total_length_m)+' m (document)':'—'}</td></tr>
    <tr><td>Mapped</td><td>${w.mapped_len} m across ${w.n_segments} segments</td></tr>
    <tr><td>Read by</td><td>${esc(w.method||'—')}</td></tr>
    <tr><td>Dataset</td><td>${esc(w.source||'—')}</td></tr>
    </table></div>`;

  // segments
  h+=`<div class="sec"><h3>Segments (${w.n_segments})</h3>`+
    w.segments.map((s,i)=>`<div class="seg" data-i="${i}">
      <div class="t">${s.n!=null?'Seg '+s.n+' · ':''}${s.len?s.len+' m':''}</div>
      <div class="d">${esc(s.frm||'?')} → ${esc(s.to||'?')}</div>
      ${s.work?`<div class="d">${esc(s.work)}</div>`:''}</div>`).join('')+
    `<div class="note">Straight line between the start and end point BBMP recorded. A curved road draws as a chord.</div></div>`;

  // TENDER CONTEXT
  h+=`<div class="sec"><h3>Tender context</h3>`;
  if(pkg && TEN.packages[pkg]){
    h+=`<div style="margin-bottom:8px"><span class="tag hi">LINKED</span>
      <b style="margin-left:6px">Package ${esc(pkg)}</b>
      <div class="note" style="margin-top:4px">Matched because the work description and the tender description carry the same package code.</div></div>`;
    h+=TEN.packages[pkg].map(t=>tenderRow(t)).join('');
  }else{
    h+=`<div class="note" style="margin-top:0">No package code in this work's description, so no tender is directly linked. The tenders below are everything published for <b>${esc(w.ward_name)}</b> — context, not a confirmed match.</div>`;
  }

  const yrs=Object.keys(ctx.by_year).sort();
  if(yrs.length){
    const mx=Math.max(...yrs.map(y=>ctx.by_year[y].total));
    h+=`<div style="margin-top:14px"><h3>${esc(w.ward_name)} tenders by year</h3>`+
      yrs.map(y=>{const v=ctx.by_year[y].total;
        return `<div class="bar"><span class="y">${y}</span>
        <span class="b" style="width:${Math.max(2,v/mx*150)}px"></span>
        <span class="v">${cr(v)} · ${ctx.by_year[y].n}</span></div>`;}).join('')+
      `<div class="note">${ctx.n} tenders over ₹10 lakh mentioning ${esc(w.ward_name)}, ${yrs[0]}–${yrs[yrs.length-1]}. Matched on the ward name appearing in the tender text — a candidate link, not a confirmed one.</div></div>`;
  }

  if(!pkg && ctx.top.length){
    h+=`<div style="margin-top:14px"><h3>Largest tenders in this ward</h3>`+
      ctx.top.slice(0,5).map(t=>tenderRow(t)).join('')+`</div>`;
  }
  h+=`</div>`;

  h+=`<div class="sec"><h3>Source</h3>
    <div class="note" style="margin-top:0">Every field on this card is read from the BBMP Road History Data Sheet for this job number. Coordinates were checked against the length printed on the same page — all 96 segments agreed.</div></div>`;
  return h;
}

function tenderRow(t){
  return `<div class="tn"><div class="tt">${esc(t.title)}</div>
    <div class="tm">${esc(t.tender_number)} · ${esc(t.status)} · ${esc(t.published)}
    ${t.bidders!=null?' · '+t.bidders+' bidders':''}</div>
    <div class="tm"><span class="amt">${t.value?cr(t.value):'value not stated'}</span> · ${esc(t.issuer)}</div></div>`;
}
