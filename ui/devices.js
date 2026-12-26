function editor(open){
 $('edit').hidden=!open
 $('add').setAttribute('aria-expanded',String(open))
}
$('add').onclick=()=>{
 if(!$('edit').hidden){$('edit').reset();return}
 $('notice').textContent='';editor(true);$('mac').focus()
}
const labels={recent:'Atividade recente',quiet:'Sem atividade recente',unknown:'Sem confirmação',unavailable:'Coleta indisponível'}
const changes={observed:'Primeira observação ARP',first:'Primeira atividade confirmada',confirmed:'Atividade confirmada',quiet:'Sem atividade recente',return:'Atividade retomada',ip:'IPv4 observado mudou'}
let activityVersion=0
function resetActivity(){
 activityVersion++
 for(const id of ['deviceTitle','timeline','activityStatus'])$(id).replaceChildren()
 $('older').hidden=true
 $('older').onclick=null
}
$('closeActivity').onclick=()=>$('activity').close()
$('activity').onclose=resetActivity
async function showActivity(device,before){
 if(!before){
  resetActivity()
  $('deviceTitle').textContent=[device.name||device.hostname,device.mac].filter(Boolean).join(' · ')
  $('activity').showModal()
 }
 const current=++activityVersion
 $('activityStatus').textContent='Consultando histórico…'
 $('older').hidden=true
 try{
  const q=new URLSearchParams({mac:device.mac})
  if(before)q.set('before',before)
  const page=await call('/api/v1/activity?'+q)
  if(current!==activityVersion||!session)return
  $('activityStatus').textContent=page.rows.length||before?'':'Nenhuma atividade registrada neste período.'
  for(const [id,ts,kind,ips] of page.rows){
   const li=node('li','',$('timeline'))
   node('strong',changes[kind]||kind,li)
   node('small',date(ts),li)
   if(ips)node('code',ips.split(',').join(', '),li)
  }
  $('older').textContent='Ver anteriores'
  $('older').hidden=!page.next
  $('older').onclick=()=>showActivity(device,page.next)
 }catch(e){
  if(current!==activityVersion)return
  $('activityStatus').textContent='Histórico indisponível.'
  $('older').hidden=false
  $('older').textContent='Tentar novamente'
  $('older').onclick=()=>showActivity(device,before)
 }
}
function renderDevices(devices){
 const admin=session.role==='admin'
 metric('deviceCount',devices.length);metric('pending',devices.filter(d=>!d.trusted).length)
 $('inventory').textContent=devices.length?'':'Nenhum dispositivo observado ou cadastrado.'
 $('audit').replaceChildren()
 if(devices.length){
  const header=node('div','',$('inventory'),'inventoryHead')
  for(const title of ['Dispositivo e rede','Confiança','Último registro','Ações'])node('span',title,header)
 }
 for(const d of devices){
  const row=node('div','',$('inventory'),'item')
  node('div','',row,'tile').innerHTML='<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="M3 4h18v13H3zM12 17v3m-4 0h8"/></svg>'
  row.dataset.trust=String(Number(d.trusted))
  row.dataset.mac=d.mac
  const identity=node('span','',row,'identity')
  const profileLink=node('button','',identity,'profileLink secondary')
  node('strong',d.name||d.hostname||'Sem nome',profileLink)
  node('span','Ver perfil →',profileLink)
  profileLink.onclick=()=>showProfile(d.mac)
  const signal=d.presence||{state:'unknown'}
  const line=node('small',labels[signal.state]||labels.unknown,identity,'signal')
  line.dataset.state=signal.state
  if(signal.confirmed)node('small','Última confirmação: '+date(signal.confirmed),identity)
  node('small',d.hostname?'Hostname: '+d.hostname+' · '+date(d.hostname_seen):
   d.ips?.length?'Hostname não identificado':'Hostname aguardando IP',identity)
  node('code','MAC '+d.mac,identity)
  node('code',d.ips?.length?'Último IPv4: '+d.ips.join(', '):'IPv4 ainda não observado',identity)
  node('small',d.local?'MAC local · fabricante indeterminado':d.vendor?'Fabricante provável: '+d.vendor:'Fabricante não identificado',identity)
  node('b',d.trusted?'Conhecido':'Em revisão',row,d.trusted?'':'review')
  node('small',d.seen?'Registro ARP · '+date(d.seen):'Sem registro ARP',row)
  node('button','Atividade',row).onclick=()=>showActivity(d)
  if(admin)node('button','Editar',row).onclick=()=>{
   editor(true);$('notice').textContent='';$('mac').value=d.mac;$('mac').readOnly=true;$('name').value=d.name;$('trust').value=Number(d.trusted);revision=d.revision;$('name').focus()
  }
  node('button','Alterações',row).onclick=()=>action(async()=>{
   const list=await call('/api/v1/audit?mac='+d.mac)
   if(!session)return
   $('audit').textContent='Alterações de '+d.mac+(list.length?'':' · nenhuma alteração registrada')
   for(const [ts,actor,name,trust,rev] of list)node('div',date(ts)+' · '+actor+' · '+name+' · '+(trust?'Conhecido':'Em revisão')+' · v'+rev,$('audit'),'item')
   $('audit').scrollIntoView({block:'nearest'})
  })
 }

 filterDevices()
}
function filterDevices(){
 const filter=$('trustFilter').value
 let count=0
 for(const row of $('inventory').querySelectorAll('.item')){
  row.hidden=!!filter&&row.dataset.trust!==filter
  if(!row.hidden)count++
 }
 $('deviceHint').textContent=filter&&!count?'Nenhum dispositivo com esta classificação.':''
 $('inventory').classList.toggle('cards',$('layout').value==='cards')
}
$('trustFilter').onchange=$('layout').onchange=filterDevices
$('edit').onreset=()=>{revision=0;$('mac').readOnly=false;editor(false)}
$('edit').onkeydown=e=>{
 if(e.key==='Escape'){$('edit').reset();$('add').focus()}
}
$('edit').onsubmit=e=>{e.preventDefault();action(async()=>{
 await call('/api/v1/devices',{mac:$('mac').value.trim(),name:$('name').value,trusted:$('trust').value==='1',revision})
 $('edit').reset();$('notice').textContent='Cadastro salvo.';await load()
})}
