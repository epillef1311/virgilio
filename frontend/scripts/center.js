const centerPath='/api/v1/center'
const reportFields={
 eventos:'Registros de eventos',informativos:'Informativos',revisar:'Revisar',
 atencao:'Atenção',criticos:'Críticos',abertos:'Incidentes abertos',
 resolvidos:'Resolvidos',descartados:'Falsos positivos'
}
let centerPage=null,centerVersion=0,onlyUnread=false,periodDays=1,shown=6
let desktopEnabled=false,desktopNotice

function setBrowserAlerts(enabled){
 desktopEnabled=enabled
 desktopNotice?.close()
 $('browserAlerts').setAttribute('aria-pressed',String(enabled))
 $('browserAlerts').textContent=enabled?'Desativar avisos':'Ativar avisos no navegador'
 $('browserHint').textContent=enabled?'Avisos ativos nesta aba até sair ou recarregar.':
  'Avisos genéricos enquanto esta aba estiver aberta e autenticada.'
}
$('browserAlerts').onclick=async()=>{
 if(desktopEnabled)return setBrowserAlerts(false)
 const user=session
 try{
  if(!window.Notification)throw Error()
  const permission=await Notification.requestPermission()
  if(!session||session!==user)return
  if(permission==='granted')setBrowserAlerts(true)
  else $('browserHint').textContent='Permissão não concedida. Os alertas continuam disponíveis no painel.'
 }catch{
  $('browserHint').textContent='Avisos indisponíveis neste navegador. Use a Central.'
 }
}
function notifyChanges(page){
 if(!desktopEnabled||!centerPage)return
 const old=new Set(centerPage.items.map(item=>item.key))
 if(!page.items.some(item=>!item.read&&!old.has(item.key)))return
 try{
  desktopNotice?.close()
  desktopNotice=new Notification('VIRGILIO',{body:'Há novas notificações na Central.',tag:'sentinel-alerts',icon:farol.href})
  desktopNotice.onclick=()=>{
   if(session){window.focus();navigateTo('center')}
   desktopNotice.close()
  }
 }catch{
  setBrowserAlerts(false)
  $('browserHint').textContent='Avisos indisponíveis. Os alertas continuam na Central.'
 }
}
function resetCenter(){
 centerVersion++
 centerPage=null
 onlyUnread=false
 shown=6
 periodDays=1
 setBrowserAlerts(false)
 $('bellCount').hidden=true
 $('bellCount').textContent=''
 $('unreadItems').textContent='Não lidas'
 for(const id of ['feed','period','reportTotals','coverage','centerStatus'])$(id).replaceChildren()
 $('csvDownload').disabled=$('jsonDownload').disabled=$('markAll').disabled=true
 $('moreAlerts').hidden=true
}
function selectUnread(value){
 onlyUnread=value
 shown=6
 renderAlerts()
}
$('allItems').onclick=()=>selectUnread(false)
$('unreadItems').onclick=()=>selectUnread(true)
$('moreAlerts').onclick=()=>{shown+=6;renderAlerts()}
$('markAll').onclick=()=>readAlerts(centerPage.items.filter(x=>!x.read).map(x=>x.key))

function visit(item){
 if(item.kind==='case'){
  navigateTo('incidents')
  openCase(item.case)
 }else if(item.kind==='event'){
  $('filters').reset()
  $('level').value=item.level
  $('code').value=item.source||''
  $('start').value=$('end').value=new Date(item.ts*1000).toISOString().slice(0,10)
  navigateTo('events')
  action(()=>events())
 }else{
  renderPeriods(item.level==='daily'?1:7,item.end)
  $('period').focus()
 }
}
function renderAlerts(){
 const items=centerPage?.items||[]
 const count=items.filter(item=>!item.read).length
 $('unreadItems').textContent='Não lidas · '+count
 $('bellCount').textContent=count
 $('bellCount').hidden=!count
 $('markAll').disabled=!count
 $('allItems').setAttribute('aria-pressed',String(!onlyUnread))
 $('unreadItems').setAttribute('aria-pressed',String(onlyUnread))
 const list=items.filter(item=>!onlyUnread||!item.read)
 $('moreAlerts').hidden=list.length<=shown
 $('feed').textContent=list.length?'':onlyUnread?'Tudo lido.':'Nenhum alerta nos últimos sete dias.'
 for(const item of list.slice(0,shown)){
  const row=node('article','',$('feed'),item.read?'':'unread')
  const title=node('div','',row,'row')
  const report=item.kind==='report'
  const incident=item.kind==='case'
  const origin=item.source&&[...$('code').options].find(option=>option.value===item.source)?.textContent
  const label=report?'Relatório '+(item.level==='daily'?'diário':'semanal')+' disponível':
   incident?'Incidente aberto · '+caseNumber(item.case):origin?'Alerta · '+origin:'Evento de segurança'
  node('strong',label,title)
  if(!report)node('b',item.level,title,['Alta','Crítica','Crítico','Atenção'].includes(item.level)?'urgent':'')
  node('small',(item.read?'Lida':'Não lida')+' · '+date(item.ts),row)
  const tools=node('div','',row,'tools')
  node('button',report?'Ver relatório':incident?'Ver caso':'Ver eventos do dia',tools,'secondary').onclick=()=>visit(item)
  if(!item.read)node('button','Marcar como lida',tools,'secondary').onclick=()=>readAlerts([item.key])
 }
}
function periodLabel(ts){
 return new Date(ts*1000).toLocaleDateString('pt-BR',{timeZone:'UTC'})
}
function renderPeriods(days,end){
 periodDays=days
 $('daily').setAttribute('aria-pressed',String(days===1))
 $('weekly').setAttribute('aria-pressed',String(days===7))
 const select=$('period')
 select.replaceChildren()
 for(const row of centerPage?.reports||[]){
  if(row.days!==days)continue
  const start=periodLabel(row.end-days*86400)
  const option=node('option',days===1?start:start+' – '+periodLabel(row.end-1),select)
  option.value=row.end
  if(row.end===Number(end))option.selected=true
 }
 select.disabled=!select.length
 if(!select.length)node('option','Nenhum período disponível',select).value=''
 showReport()
}
function selectedReport(){
 return centerPage?.reports.find(r=>r.days===periodDays&&r.end===Number($('period').value))
}
function showReport(){
 const report=selectedReport()
 $('csvDownload').disabled=$('jsonDownload').disabled=!report
 $('reportTotals').replaceChildren()
 $('coverage').textContent=report?({
  full:'Houve coleta em todos os intervalos de 5 minutos.',
  partial:'Cobertura parcial. Os totais incluem apenas os registros disponíveis.',
  unknown:'Sem histórico de cobertura. Os totais podem estar incompletos.'
 })[report.coverage]:'Aguardando o fechamento de um período com dados.'
 if(!report)return
 for(const [key,label] of Object.entries(reportFields)){
  const row=node('div','',$('reportTotals'),'row')
  node('span',label,row)
  node('strong',report.totals[key],row)
 }
}
$('jumpReport').onclick=()=>(periodDays===1?$('daily'):$('weekly')).focus()
$('daily').onclick=()=>renderPeriods(1)
$('weekly').onclick=()=>renderPeriods(7)
$('period').onchange=showReport

function downloadReport(format){
 const report=selectedReport()
 if(!report||!session)return
 // Build a new object with a fixed schema. Never serialize the response or DOM.
 const totals={}
 for(const key of Object.keys(reportFields)){
  const n=report.totals[key]
  if(!Number.isSafeInteger(n)||n<0)throw Error('Contagem inválida. Atualize a Central.')
  totals[key]=n
 }
 const csv=format==='csv'
 const text=csv?Object.keys(totals).join(',')+'\r\n'+Object.values(totals).join(',')+'\r\n':JSON.stringify(totals,null,2)
 const url=URL.createObjectURL(new Blob([text],{type:csv?'text/csv;charset=utf-8':'application/json'}))
 const link=document.createElement('a')
 link.href=url
 link.download='relatorio-'+(periodDays===1?'diario':'semanal')+'.'+format
 link.click()
 setTimeout(()=>URL.revokeObjectURL(url),30000)
}
for(const fmt of ['csv','json'])$(fmt+'Download').onclick=()=>action(()=>downloadReport(fmt))

function applyCenter(page){
 notifyChanges(page)
 const end=$('period').selectedIndex>0?$('period').value:null
 const changed=JSON.stringify(page)!==JSON.stringify(centerPage)
 centerPage=page
 $('centerStatus').textContent=''
 if(changed){
  renderAlerts()
  renderPeriods(periodDays,end)
 }
}
async function loadCenter(){
 const version=++centerVersion
 try{
  const page=await call(centerPath)
  if(session&&version===centerVersion)applyCenter(page)
 }catch{
  if(!session||version!==centerVersion)return
  $('centerStatus').textContent=centerPage?'Não foi possível atualizar. Exibindo a última consulta.':'Central indisponível. Tente atualizar.'
 }
}
function readAlerts(keys){
 if(!keys.length)return
 action(async()=>{
  const current=session
  const page=await call(centerPath+'/read',{keys})
  if(session===current){
   centerVersion++
   applyCenter(page)
  }
 })
}
