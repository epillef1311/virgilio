function renderHealth(s){
 const available=!!s.ts && s.ssh!=null
 $('collectorHealth').textContent=!s.ts?'Coleta indisponível':available&&s.ssh_status!=='partial'?'Monitoramento ativo':'Coleta parcial'
 $('overview').classList.toggle('unavailable',!available||s.ssh_status==='partial')
 metric('accepted',s.ssh_accepted);metric('failed',s.ssh)
 $('ssh').textContent=!s.ts?'Sem dados recentes do coletor.':s.ssh_status==='denied'?'SSH sem permissão de leitura':!available?'Falha ao consultar o journal':
 'SSH nos últimos 5 min'+(s.ssh_status==='partial'?' · contagem parcial':'')+' · Coleta às '+new Date(s.ts*1000).toLocaleTimeString('pt-BR',{timeZone:'UTC'})+' UTC'
}

function renderOverview({days,today,levels,states,recent}){
 metric('activeCases',(states.open||0)+(states.investigate||0))
 $('counts').replaceChildren()
 for(const [key,label] of Object.entries(caseStatus)){
  const button=node('button',label+' · '+(states[key]||0),$('counts'),'secondary')
  button.onclick=()=>{$('caseFilter').value=key;$('caseFilter').onchange()}
 }
 $('week').replaceChildren()
 const max=Math.max(1,...Object.values(days))
 for(let day=today-6;day<=today;day++){
  const n=days[day]||0
  const iso=new Date(day*86400000).toISOString().slice(0,10)
  const button=node('button','',$('week'))
  button.title='Ver eventos de '+iso
  node('strong',n,button)
  const bar=node('span','',button)
  bar.style.height=(80*n/max)+'px'
  node('small',iso.slice(8)+'/'+iso.slice(5,7),button)
  button.onclick=()=>{
   $('filters').reset()
   $('start').value=$('end').value=iso
   navigateTo('events')
   action(()=>events())
  }
 }
 const total=Object.values(levels).reduce((a,b)=>a+b,0)
 const colors={Info:'var(--data)',Revisar:'var(--teal)','Atenção':'var(--warn)','Crítico':'var(--alert)'}
 const slices=[]
 let start=0
 $('levels').replaceChildren()
 for(const [level,n] of Object.entries(levels)){
  const color=colors[level]||'var(--muted)'
  const label=node('div',level+' · '+n,$('levels'))
  label.style.borderColor=color
  slices.push(color+' '+start+'% '+(start+=100*n/total)+'%')
 }
 if(!total)$('levels').textContent='Nenhum evento'
 $('donut').style.background=total?'conic-gradient('+slices.join(',')+')':'var(--line)'
 $('donut').replaceChildren()
 node('b',total,$('donut'))
 $('recent').textContent=recent.length?'':'Nenhum incidente registrado.'
 for(const c of recent){
  const btn=node('button','',$('recent'),'secondary')
  const title=node('span',caseNumber(c.id)+' · '+c.title,btn)
  node('small',caseStatus[c.status],title)
  node('strong',c.severity,btn)
  btn.onclick=()=>{navigateTo('incidents');openCase(c.id)}
 }
}
function service(parent,name,value){
 const row=node('div','',$(parent),'row')
 node('span',name,row)
 node('strong',value,row)
}
let overviewVersion=0
async function loadOverview(auto=false){
 const current=session, version=++overviewVersion
 const [health,devices,summary,status]=await Promise.allSettled([
  call('/sentinel'),call('/api/v1/devices'),call('/api/v1/overview'),call('/status')
 ])
 if(!session||current!==session||version!==overviewVersion)return
 const s=health.value||{}
 renderHealth(s)
 $('collectors').replaceChildren()
 service('collectors','Última coleta',s.ts?date(s.ts):'Sem dados')
 service('collectors','VIRGILIO',$('collectorHealth').textContent)
 const sshState=({ok:'Ativo',denied:'Sem permissão',partial:'Parcial',error:'Falha'})[s.ssh_status]||'Sem dados'
 service('collectors','Coletor SSH',sshState)
 renderSources(summary.value?.activity)
 $('services').replaceChildren()
 service('services','Coletor SSH',sshState)
 ;['Jellyfin','qBittorrent','Samba'].forEach((name,i)=>{
  const up=status.value?.services?.[i]
  service('services',name,up==null?'Sem dados':up?'Disponível':'Indisponível')
 })
 if(devices.value){
  if(!auto||($('edit').hidden&&!$('audit').childElementCount&&activePage==='overview'))renderDevices(devices.value)
  else{
   metric('deviceCount',devices.value.length)
   metric('pending',devices.value.filter(d=>!d.trusted).length)
  }
 }else{
  metric('deviceCount',null);metric('pending',null)
  $('inventory').textContent='Não foi possível carregar os dispositivos.'
 }
 if(summary.value)renderOverview(summary.value)
 else{
  metric('activeCases',null)
  for(const id of ['counts','recent','week','levels','donut'])$(id).replaceChildren()
  $('donut').style.background=''
  $('recent').textContent=$('week').textContent='Dados indisponíveis'
 }
 if([health,devices,summary,status].some(r=>r.status==='rejected'))throw Error('Parte do painel está indisponível. Tente atualizar.')
}
let timer
function schedule(){
 clearInterval(timer)
 if($('interval').value==='0')return
 timer=setInterval(()=>{
  if(session&&activePage==='health'&&!document.hidden&&!$('trend').matches(':focus-within'))loadHealth()
  if(session&&activePage==='overview'&&!document.hidden&&!document.querySelector('dialog[open]')&&!document.querySelector('.dashboard :focus')){
   action(()=>loadOverview(true))
  }
 },Number($('interval').value)*1000)
}
$('interval').onchange=()=>{
 try{localStorage.setItem('sentinel.interval',$('interval').value)}catch{}
 schedule()
}
try{
 const stored=localStorage.getItem('sentinel.interval')
 if(['0','30','60'].includes(stored))$('interval').value=stored
}catch{}
schedule()
