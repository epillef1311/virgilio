const caseURL='/api/v1/incidents'
const caseStatus={open:'Aberto',investigate:'Em investigação',resolve:'Resolvido',dismiss:'Falso positivo'}
const caseActions={open:'Abrir incidente',attach:'Vincular a incidente existente',investigate:'Iniciar investigação',note:'Adicionar nota',resolve:'Resolver',dismiss:'Marcar como falso positivo'}
const logLabels={open:'Abertura',attach:'Evidência adicionada',investigate:'Investigação iniciada',note:'Nota',resolve:'Resolução',dismiss:'Falso positivo'}
const caseNumber=id=>'INC-'+String(id).padStart(5,'0')
let caseVersion=0,caseListVersion=0,currentCase,sourceEvent
function resetCase(){
 caseVersion++
 currentCase=sourceEvent=null
 $('caseForm').reset()
 for(const id of ['caseLog','caseError','caseTitle','caseDescription','caseAction'])$(id).replaceChildren()
}
function caseFields(){
 const mode=$('caseAction').value
 $('titleField').hidden=$('severityField').hidden=$('caseName').disabled=mode!=='open'
 $('linkField').hidden=$('linkNumber').disabled=mode!=='attach'
 $('linkNumber').required=mode==='attach'
 const closing=['resolve','dismiss'].includes(mode)
 $('caseNote').required=closing||mode==='note'
 $('noteLabel').textContent=closing?'Justificativa obrigatória':mode==='note'?'Nota obrigatória':'Nota opcional'
 $('caseSave').textContent=caseActions[mode]||'Salvar'
}
function caseForm(modes){
 $('caseForm').hidden=session.role!=='admin'||!modes.length
 $('caseAction').replaceChildren()
 for(const mode of modes)node('option',caseActions[mode],$('caseAction')).value=mode
 caseFields()
}
function startCase(event){
 resetCase()
 sourceEvent=event
 $('caseTitle').textContent='Registrar incidente'
 $('caseDescription').textContent=event.code+' · '+date(event.ts)+' · '+(event.mac||'')
 $('caseName').value=event.msg.slice(0,120)
 $('caseSeverity').value=({Info:'Baixa',Revisar:'Média','Atenção':'Alta','Crítico':'Crítica'})[event.level]||'Média'
 caseForm(['open','attach'])
 $('caseDialog').showModal()
}
function renderCase(c){
 currentCase=c
 sourceEvent=null
 $('caseForm').reset()
 $('caseTitle').textContent=caseNumber(c.id)+' · '+c.title
 $('caseDescription').textContent=(c.rule?'Automático':'Manual')+' · '+caseStatus[c.status]+' · Severidade '+c.severity.toLowerCase()
 $('caseLog').replaceChildren()
 for(const entry of c.timeline){
  const li=node('li','',$('caseLog'))
  node('strong',logLabels[entry.action]+' · '+entry.actor,li)
  node('small',date(entry.ts),li)
  if(entry.event!=null){
   node('p',entry.message,li)
   node('small',[entry.code,entry.level,entry.mac,date(entry.event_ts)].filter(Boolean).join(' · '),li)
   if(entry.mac)node('button','Ver dispositivo',li,'secondary').onclick=()=>{
    $('trustFilter').value=''
    filterDevices()
    navigateTo('devices')
    const row=[...$('inventory').children].find(el=>el.dataset.mac===entry.mac)
    if(row){row.tabIndex=-1;row.focus()}
    else $('deviceHint').textContent='Dispositivo ausente do inventário atual.'
   }
  }
  if(entry.note)node('p',entry.note,li)
 }
 const modes=['note','resolve','dismiss']
 if(c.status==='open')modes.unshift('investigate')
 caseForm(['open','investigate'].includes(c.status)?modes:[])
}
let appliedCases=''
async function listCases(before){
 const token=++caseListVersion
 const params=new URLSearchParams(before?appliedCases:{status:$('caseFilter').value,text:$('caseText').value.trim(),
  severity:$('severityFilter').value,origin:$('originFilter').value})
 if(before)params.set('before',before)
 const page=await call(caseURL+'?'+params)
 if(!session||token!==caseListVersion)return
 if(!before){
  appliedCases=params.toString()
  $('caseRows').replaceChildren()
 }
 $('caseHint').textContent=page.rows.length||before?'':$('caseFilter').value?'Nenhum incidente neste estado.':
  $('caseText').value||$('originFilter').value||$('severityFilter').value?'Nenhum incidente com esses filtros.':session.role==='admin'?'Nenhum incidente. Selecione “Incidente” em um evento para abrir o primeiro caso.':'Nenhum incidente registrado.'
 for(const c of page.rows){
  const row=node('div','',$('caseRows'),'item')
  const info=node('span','',row)
  node('strong',caseNumber(c.id)+' · '+c.title,info)
  node('small',[c.rule?'Automático':'Manual',c.code,c.mac,c.evidence+(c.evidence===1?' evidência':' evidências'),date(c.updated)].filter(Boolean).join(' · '),info)
  node('b',c.severity,row,c.severity==='Baixa'?'':c.severity==='Média'?'review':'alert')
  node('small',caseStatus[c.status],row)
  node('button','Ver caso',row).onclick=()=>openCase(c.id)
 }
 $('caseMore').hidden=!page.next
 $('caseMore').onclick=()=>action(()=>listCases(page.next))
}
$('caseClose').onclick=()=>$('caseDialog').close()
$('caseDialog').onclose=resetCase
$('caseAction').onchange=caseFields
$('caseFilter').onchange=()=>action(()=>listCases())
$('caseForm').onsubmit=async e=>{
 e.preventDefault()
 const version=caseVersion
 const data={action:$('caseAction').value,note:$('caseNote').value.trim()}
 $('caseSave').disabled=true
 $('caseError').textContent=''
 try{
  if(sourceEvent)Object.assign(data,{event:sourceEvent.id,ts:sourceEvent.ts})
  if(data.action==='open')Object.assign(data,{title:$('caseName').value,severity:$('caseSeverity').value})
  else{
   const target=currentCase||await call(caseURL+'?id='+$('linkNumber').valueAsNumber)
   if(!session||version!==caseVersion)return
   if(!['open','investigate'].includes(target.status))throw Error('O incidente já está encerrado.')
   Object.assign(data,{id:target.id,revision:target.revision})
  }
  const saved=await call(caseURL,data)
  if(!session)return
  if(version===caseVersion){renderCase(saved);$('caseDialog').scrollTop=0}
  await Promise.all([listCases(),loadOverview(),loadCenter(),isTrail()?loadTrail():null,activePage==='behavior'?loadBehavior():null])
 }catch(err){
  if(session&&version===caseVersion)$('caseError').textContent=err.message
  if(!session)$('error').textContent=err.message
 }finally{$('caseSave').disabled=false}
}

function openCase(id){
 return action(async()=>{
  const version=++caseVersion
  const data=await call(caseURL+'?id='+id)
  if(!session||version!==caseVersion)return
  resetCase();renderCase(data);$('caseDialog').showModal()
 })
}
$('caseSearch').onsubmit=e=>{e.preventDefault();action(()=>listCases())}
$('resetCases').onclick=()=>{
 $('caseFilter').value=''
 $('caseSearch').reset()
 action(()=>listCases())
}
