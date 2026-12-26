// This script is served only by the disposable demo.
;(()=>{
 const lab=$('lab'), choices=$('labChoices'), decision=$('labDecision')
 const next=$('labAdvance'), log=$('labLog'), status=$('labStatus'), note=$('labNote')
 let state, version=0, pending=false
 function show(d){
  const step=d.rows.length, incident=d.case, finished=['resolve','dismiss'].includes(incident?.status)
  const investigating=incident?.status==='investigate'
  state=d
  $('labWork').hidden=false
  for(const button of choices.children)button.setAttribute('aria-pressed',String(button.value===d.scenario))
  $('labQuestion').textContent=d.question
  Array.from($('labSteps').children).forEach((li,i)=>{
   li.classList.toggle('done',i<step)
   if(i+1===step)li.setAttribute('aria-current','step')
   else li.removeAttribute('aria-current')
  })
  log.replaceChildren()
  if(!step)node('li','Inicie a coleta para ver a primeira observação.',log)
  for(const row of d.rows){
   const li=node('li','',log)
   node('time',d.scenario==='behavior'?'Dia '+(1+Math.floor(row.offset/86400))+' · '+(row.offset%86400?'10h':'00h')+' UTC':'T + '+row.offset+' s',li)
   node('strong',row.label,li)
   if(!row.events.length){
    node('small',row.missing?'Sem dados. O contador não foi zerado.':'Sem novo evento',li)
   }
   for(const event of row.events){
    const linked=incident?.timeline.some(item=>item.event===event.id)
    node('small','#'+event.id+' · '+event.level+' · '+event.message+(linked?' · Vinculado':''),li)
   }
  }
  const box=$('labCase')
  box.replaceChildren()
  if(incident){
   node('strong',(incident.rule?'Automático':'Manual')+' · '+incident.severity+' · '+incident.title,box)
   const count=incident.timeline.filter(i=>i.event).length
   node('small',count+(count===1?' evidência':' evidências')+' · Revisão '+incident.revision,box)
  }else if(step===d.steps)node('strong','Alerta de comportamento · Abertura manual',box)
  if(d.scenario==='behavior'&&step)node('small',d.score===null?'Histórico insuficiente':'Risco atual · '+d.score+' pontos',box)
  const r=d.rule
  $('labRule').textContent=r?r.title+' · '+r.threshold+(r.window?' em '+r.window/60+' min':' mudança')+' · '+r.severity:'Presença fora do horário habitual'
  $('labExplain').textContent=d.explanation
  $('labGuide').textContent=d.guide
  next.hidden=investigating||finished
  next.textContent=!step?'Iniciar coleta':step<d.steps?'Avançar para etapa '+(step+1):incident?'Investigar incidente':'Abrir caso e investigar'
  decision.hidden=!investigating
  decision.reset()
  note.setCustomValidity('')
  const result=$('labResult')
  result.hidden=!finished
  result.replaceChildren()
  if(finished){
   const dismissed=incident.status==='dismiss'
   node('strong',dismissed?'Caso descartado':'Caso resolvido',result)
   node('p',incident.timeline.at(-1).note,result)
   node('small',dismissed?'Que evidência justificou o descarte? Revise se faltou confirmar a hipótese.':'Que verificação confirmaria a recuperação? Documente o resultado esperado.',result)
  }
  status.textContent=d.title+' · '+(finished?'Exercício concluído':investigating?'Em investigação':'Etapa '+step+' de '+d.steps)
 }
 async function run(scenario,step,command='',reason=''){
  if(pending)return
  const token=++version
  pending=true
  lab.setAttribute('aria-busy','true')
  try{
   const response=await call('/api/v1/lab',{scenario,step,action:command,note:reason})
   if(token!==version||!session)return
   show(response)
   if(!lab.hidden&&command)(command==='investigate'?note:$('labResult')).focus()
  }catch(error){
   if(token===version)status.textContent=error instanceof TypeError?'Falha na conexão. Tente reiniciar.':error.message
  }finally{
   if(token===version){pending=false;lab.removeAttribute('aria-busy')}
  }
 }
 for(const [key,label] of Object.entries({ssh:'Falhas SSH',network:'Dispositivos',keys:'Integridade',services:'Serviços',behavior:'Presença incomum'})){
  const button=node('button',label,choices,'secondary')
  button.value=key
  button.onclick=()=>{if(key!==state?.scenario)run(key,0)}
 }
 $('labReset').onclick=()=>run(state?.scenario||'ssh',0)
 next.onclick=()=>{
  const n=state.rows.length
  if(n<state.steps)run(state.scenario,n+1)
  else run(state.scenario,n,'investigate')
 }
 note.oninput=()=>note.setCustomValidity('')
 decision.onsubmit=e=>{
  e.preventDefault()
  if(!note.value.trim()){
   note.setCustomValidity('Explique sua decisão.')
   note.reportValidity()
   return
  }
  run(state.scenario,state.steps,e.submitter.value,note.value.trim())
 }
 function sync(){
  if(!session||$('panel').hidden){
   version++;pending=false;state=null
   lab.removeAttribute('aria-busy')
   $('labWork').hidden=true
   decision.reset()
   note.setCustomValidity('')
   for(const el of [log,status,$('labCase'),$('labResult'),$('labGuide')])el.replaceChildren()
  }else if(!lab.hidden&&!state&&!pending)run('ssh',0)
 }
 const observer=new MutationObserver(sync)
 for(const el of [lab,$('panel')])observer.observe(el,{attributes:true,attributeFilter:['hidden']})
})()
