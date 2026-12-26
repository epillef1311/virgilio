const sourceNames={jellyfin:'Jellyfin',samba:'Samba',debian:'Debian'}
const sourceStates={
 off:'Desativado',missing:'Aguardando relatório',stale:'Relatório vencido',
 denied:'Sem permissão de leitura',error:'Falha na coleta',empty:'Sem registros no journal',
 unknown:'Nenhum registro reconhecido',partial:'Coleta parcial',ok:'Coleta ativa'
}
const activityGroup=node('optgroup','',$('code'))
activityGroup.label='Autenticação e atividade'
for(const [key,name] of Object.entries(sourceNames)){
 node('option',name+' · atividade',activityGroup).value='auth_'+key
}
let sourceReports={}
function sourceText(report){
 if(!report)return 'Dados indisponíveis'
 const parts=[sourceStates[report.status]||'Dados indisponíveis']
 if(report.count!=null)parts.push(report.count===1?'1 ocorrência':report.count+' ocorrências')
 if(report.end)parts.push('até '+date(report.end))
 return parts.join(' · ')
}
function updateSourceHint(){
 const key=$('code').value.slice(5)
 $('sourceHealth').textContent=$('code').value.startsWith('auth_')?
  'Coleta atual (5 min) · '+sourceText(sourceReports[key])+' — Histórico agrupado por minuto.':''
}
function renderSources(reports){
 sourceReports=reports||{}
 $('activitySources').replaceChildren()
 for(const [key,name] of Object.entries(sourceNames)){
  const row=node('div','',$('activitySources'),'row')
  const info=node('div','',row)
  node('strong',name,info)
  node('small',sourceText(sourceReports[key]),info)
  const button=node('button','Ver eventos',row,'secondary')
  button.setAttribute('aria-label','Ver eventos de '+name)
  button.onclick=()=>{
   $('filters').reset()
   $('code').value='auth_'+key
   navigateTo('events')
   action(()=>events())
  }
 }
 updateSourceHint()
}
async function events(more=false){
 updateSourceHint()
 if(!more&&$('start').value&&$('end').value&&$('start').value>$('end').value)
  throw Error('Escolha uma data final igual ou posterior à inicial.')
 const current=++generation
 if(!more){
  const q=new URLSearchParams({text:$('eventText').value.trim(),level:$('level').value,code:$('code').value})
  for(const id of ['start','end'])if($(id).value)q.set(id,$(id).valueAsNumber/1000+(id==='end'?86400:0))
  query=q.toString()
 }
 const result=await call('/api/v1/events?'+query+(more?'&before='+cursor:''))
 if(current!==generation||!session)return
 if(!more)$('events').replaceChildren()
 const total=result.days.reduce((a,d)=>a+d[1],0)
 $('total').textContent=total?total+' eventos · por dia (UTC)':'Nenhum evento neste período'
 $('chart').replaceChildren()
 for(const [day,n] of result.days){
  const row=node('div',day.split('-').reverse().join('/'),$('chart'),'bar')
  row.tabIndex=0
  row.setAttribute('role','button')
  row.title='Filtrar por este dia'
  row.onclick=()=>{$('start').value=$('end').value=day;action(()=>events())}
  row.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();row.click()}}
  const bar=node('div','',node('div','',row,'track'),'fill')
  bar.style.width=(100*n/Math.max(...result.days.map(d=>d[1])))+'%'
  node('strong',n,row)
 }
 for(const [ts,id,level,msg,code,mac] of result.rows){
  const row=node('div','',$('events'),'item')
  node('b',level,row,level==='Info'?'':level==='Revisar'?'review':'alert');const detail=node('details','',row)
  node('summary',msg,detail)
  node('code','Evento '+id+' · '+code+(mac?' · '+mac:''),detail);node('small',code+' · '+date(ts),row)
  if(session.role==='admin')node('button','Incidente',row).onclick=()=>startCase({id,ts,msg,code,level,mac})
 }
 cursor=result.next;$('more').hidden=!cursor
}
$('filters').onsubmit=e=>{e.preventDefault();action(()=>events())}
$('resetEvents').onclick=()=>{$('filters').reset();action(()=>events())}
$('more').onclick=()=>action(()=>events(true))
