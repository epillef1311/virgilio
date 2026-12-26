const trailTitles={case:'Incidente',presence:'Presença',event:'Evento',alert:'Alerta'}
const decisions={open:'Aberto',investigate:'Investigação iniciada',note:'Nota adicionada',attach:'Evidência vinculada',resolve:'Resolvido',dismiss:'Falso positivo'}
let trailMode='',trailSelections={}
let trailVersion=0,trailCursor='',trailQuery='',profileMac=''
const isTrail=()=>activePage==='profile'||activePage==='timeline'
const trailHome=document.querySelector('[data-page="timeline"]')

function clearProfile(){
 $('profileGrid').hidden=true
 for(const id of ['profileFacts','profileAddresses','profileRisk','profileCases','profileName','profileStatus'])$(id).replaceChildren()
}
function resetTrail(){
 trailVersion++
 profileMac=trailCursor=trailQuery=''
 trailNames.clear()
 trailMode=''
 trailSelections={}
 clearProfile()
 $('trailFilters').reset()
 $('trailMac').length=1
 $('trailList').replaceChildren()
 $('trailStatus').textContent=''
 $('trailMore').hidden=true
}
function showProfile(mac){
 profileMac=mac
 positions.delete('profile')
 navigateTo('profile')
}
function renderProfile({device:d,risk,signals,cases,addresses}){
 $('profileGrid').hidden=false
 $('profileName').textContent=d.name||d.hostname||'Sem nome'
 const fact=(label,value)=>{
  const line=node('div','',$('profileFacts'),'row')
  node('small',label,line)
  node('strong',value,line)
 }
 fact('Cadastro',d.trusted?'Conhecido':'Em revisão')
 fact('MAC',d.mac)
 fact('Hostname',d.hostname||'Não identificado')
 fact('Fabricante provável',d.local?'Indeterminado · MAC local':d.vendor||'Não identificado')
 fact('Último IPv4',d.ips.join(', ')||'Sem registro')
 fact('Registro ARP',d.seen?date(d.seen):'Sem registro')
 fact('Presença',labels[d.presence.state]||labels.unknown)
 fact('Última confirmação',d.presence.confirmed?date(d.presence.confirmed):'Sem confirmação')
 if(!addresses.length)$('profileAddresses').textContent='Sem observações no período.'
 for(const a of addresses){
  const row=node('div','',$('profileAddresses'),'row')
  node('code',a.ips.split(',').join(', '),row)
  node('small',date(a.ts),row)
 }
 const s=risk.score
 const level=s===null?(risk.days<7?'Aprendendo':'Coleta indisponível'):s>=75?'Alto':s>=50?'Suspeito':s>=25?'Atenção':'Baixo'
 node('strong',(s===null?'':s+' / 100 · ')+level,$('profileRisk'))
 node('small',risk.days+' dias observados nos últimos 14 · mínimo de 7',$('profileRisk'))
 for(const a of signals)node('p',a.msg+(a.status==='dismiss'?' · falso positivo, excluído':'')+' · '+date(a.ts),$('profileRisk'))
 if(!signals.length)node('small','Sem sinais individuais registrados nas últimas 24 horas.',$('profileRisk'))
 if(!cases.length)$('profileCases').textContent='Nenhum incidente vinculado.'
 else node('small','Até 10 casos recentes com evidência deste dispositivo.',$('profileCases'))
 for(const c of cases){
  node('button',caseNumber(c.id)+' · '+c.title+' · '+caseStatus[c.status],$('profileCases'),'secondary').onclick=()=>openCase(c.id)
 }
}
function trailEntry(r,profile,names){
 const item=node('li','',$('trailList'))
 item.dataset.kind=r.kind
 const line=node('div','',item,'row')
 node('b',trailTitles[r.kind]+(r.level?' · '+r.level:''),line)
 node('small',date(r.ts),line)
 const title=r.kind==='presence'?changes[r.action]||r.action:r.kind==='case'?(decisions[r.action]||r.action)+' · '+r.message:r.message
 node('strong',title,item)
 if(r.kind==='presence'&&r.message)node('code',r.message.split(',').join(', '),item)
 const actions=node('div','',item,'tools')
 if(!profile&&r.mac&&names.has(r.mac)){
  node('button',names.get(r.mac)+' →',actions,'secondary').onclick=()=>showProfile(r.mac)
 }else if(!profile&&r.mac)node('code',r.mac,actions)
 if(r.case_id)node('button',caseNumber(r.case_id),actions,'secondary').onclick=()=>openCase(r.case_id)
 else if(['alert','event'].includes(r.kind)&&session.role==='admin'){
  node('button','Investigar',actions,'secondary').onclick=()=>startCase({id:r.ident,ts:r.ts,msg:r.message,code:r.action,level:r.level,mac:r.mac})
 }
}
let trailNames=new Map()
async function loadTrail(more=false){
 const version=++trailVersion
 const profile=activePage==='profile'
 const status=$('trailStatus')
 const list=$('trailList')
 const valid=()=>session&&version===trailVersion
 $('trailMore').hidden=true
 if(!more){
  clearProfile()
  list.replaceChildren()
  $('trailBox').hidden=profile&&!profileMac
  $('profileHistory').hidden=!profileMac
  if(profile&&!profileMac){
   $('profileStatus').textContent='Selecione um dispositivo no inventário para abrir o perfil.'
   return
  }
  if(trailMode!==activePage){
   trailSelections[trailMode]={days:$('trailDays').value,kind:$('trailKind').value}
   trailMode=activePage
   $('trailDays').value=trailSelections[trailMode]?.days||'7'
   $('trailKind').value=trailSelections[trailMode]?.kind||''
  }
  const host=profile?$('profileTrail'):trailHome
  host.append($('trailBox'))
  $('trailPicker').hidden=profile
  trailQuery=new URLSearchParams({days:$('trailDays').value,kind:$('trailKind').value,mac:profile?profileMac:$('trailMac').value}).toString()
 }
 status.textContent='Consultando histórico…'
 try{
  const [page,info]=await Promise.all([
   call('/api/v1/timeline?'+trailQuery+(more?'&before='+encodeURIComponent(trailCursor):'')),
   more?null:call(profile?'/api/v1/profile?'+new URLSearchParams({mac:profileMac}):'/api/v1/devices')
  ])
  if(!valid())return
  if(!more&&profile)renderProfile(info)
  if(!more&&!profile){
   const select=$('trailMac'),value=select.value
   select.length=1
   trailNames=new Map()
   for(const d of info){
    const name=d.name||d.hostname
    trailNames.set(d.mac,name||d.mac)
    node('option',name?name+' · '+d.mac:d.mac,select).value=d.mac
   }
   if(value&&!trailNames.has(value))node('option',value,select).value=value
   select.value=value
  }
  const count=list.children.length
  for(const row of page.rows)trailEntry(row,profile,trailNames)
  trailCursor=page.next
  status.textContent=list.children.length?list.children.length+' registros exibidos · UTC':'Nenhum registro para estes filtros.'
  $('trailMore').hidden=!page.next
  if(more&&list.children[count]){
   list.children[count].tabIndex=-1
   list.children[count].focus()
  }
 }catch{
  if(!valid())return
  status.textContent='Histórico indisponível. Tente novamente.'
  node('button','Tentar novamente',status,'secondary').onclick=()=>loadTrail(more)
 }
}
$('trailFilters').onsubmit=e=>{e.preventDefault();loadTrail()}
$('trailClear').onclick=()=>{$('trailDays').value='7';$('trailKind').value='';if(activePage==='timeline')$('trailMac').value='';loadTrail()}
$('trailMore').onclick=()=>loadTrail(true)
