let behaviorVersion=0
function clearBehavior(){
 behaviorVersion++
 for(const key of ['Time','Days','Metrics','Devices','Alerts'])$('pattern'+key).replaceChildren()
 $('patternBar').style.width='0%'
}
function patternRow(parent,title,value,hint,high=false){
 const article=node('article','',$(parent))
 if(high)article.dataset.high=''
 const line=node('div','',article,'row')
 node('b',title,line)
 node('strong',value,line)
 node('small',hint,article)
 return article
}
function renderBehavior(data){
 $('patternTime').textContent=data.ts?(data.stale?'Amostra vencida · ':'Atualizado · ')+date(data.ts):'Aguardando a primeira coleta'
 const days=data.metrics.cpu?.days||0
 $('patternDays').textContent=days+' / 14 dias'
 $('patternBar').style.width=days/14*100+'%'
 const labels={cpu:'CPU',ram:'Memória',disk:'Variação do disco',...sourceNames}
 for(const [key,name] of Object.entries(sourceNames))labels['auth_'+key]='Autenticações · '+name
 for(const [key,m] of Object.entries(data.metrics)){
  const unit=key==='disk'?' GiB/24 h':['cpu','ram'].includes(key)?'%':''
  const fmt=n=>n.toLocaleString('pt-BR',{maximumFractionDigits:1})+unit
  const hint=m.value===null?(key==='disk'?'Aguardando amostras com 24 h de intervalo':sourceStates[m.status]||'Sem dados'):
   m.usual===null?'Aprendendo · '+m.days+' de 7 dias':
   (m.high?'Acima do habitual · ':'')+'Mediana '+fmt(m.usual)+' em '+m.days+' dias'
  patternRow('patternMetrics',labels[key],m.value===null?'—':fmt(m.value),hint,m.high)
 }
 if(!data.devices.length)$('patternDevices').textContent='Nenhum dispositivo observado.'
 for(const d of data.devices){
  const s=d.score
  const level=s===null?(d.days<7?'Aprendendo':'Presença indisponível'):s>=75?'Alto':s>=50?'Suspeito':s>=25?'Atenção':'Baixo'
  patternRow('patternDevices',d.name||d.mac,s===null?'—':s+' / 100',level+' · '+d.days+' dias observados'+(d.name?' · '+d.mac:''),s>=25)
 }
 if(!data.alerts.length)$('patternAlerts').textContent=data.stale?'Sem coleta atual para avaliar.':'Nenhum desvio registrado no período.'
 for(const a of data.alerts){
  const row=patternRow('patternAlerts',a.msg,a.case?caseStatus[a.status]:'',date(a.ts)+(a.mac?' · '+a.mac:''))
  if(a.case)node('button',caseNumber(a.case),row,'secondary').onclick=()=>openCase(a.case)
  else if(session.role==='admin')node('button','Investigar',row,'secondary').onclick=()=>startCase({...a,code:'behavior',level:'Atenção'})
 }
}
async function loadBehavior(){
 const version=++behaviorVersion
 try{
  const data=await call('/api/v1/behavior')
  if(!session||version!==behaviorVersion)return
  clearBehavior()
  renderBehavior(data)
 }catch{
  if(!session||version!==behaviorVersion)return
  clearBehavior()
  $('patternTime').textContent='Falha ao consultar o comportamento. Use Atualizar para tentar novamente.'
 }
}
