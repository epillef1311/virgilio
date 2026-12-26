const ruleURL='/api/v1/rules'
function ruleField(parent,caption,control){
 const label=node('label',caption,parent)
 label.append(control)
 return control
}
function showRules(config){
 const admin=session.role==='admin'
 $('rulesList').replaceChildren()
 for(const r of Object.values(config)){
  const form=node('form','',$('rulesList'))
  form.dataset.rule=r.rule
  form.oninput=()=>{form.dataset.dirty='true'}
  const toggle=node('label','',form,'switch')
  const enabled=node('input','',toggle)
  enabled.type='checkbox';enabled.checked=r.enabled;enabled.disabled=!admin
  toggle.append(r.title)
  const count=ruleField(form,'Limite',document.createElement('input'))
  Object.assign(count,{type:'number',min:1,max:r.maximum,value:r.threshold,required:true,disabled:!admin||r.maximum===1})
  const minutes=ruleField(form,'Janela (min)',document.createElement('input'))
  const fixed=r.rule==='ssh'||r.rule==='keys'
  Object.assign(minutes,{type:'number',min:fixed?0:1,max:1440,value:r.window/60,required:true,disabled:!admin||fixed})
  const level=ruleField(form,'Severidade',document.createElement('select'))
  for(const value of ['Baixa','Média','Alta','Crítica'])node('option',value,level)
  level.value=r.severity;level.disabled=!admin
  const save=admin?node('button','Salvar',form):null
  const info=node('small','',form,'ruleInfo')
  info.setAttribute('role','status')
  function stamp(rule){
   const source=rule.rule==='ssh'?'Janela fixa do coletor SSH. ':rule.rule==='keys'?'Imediata, após a primeira referência. ':''
   info.textContent=source+(rule.updated?'Versão '+rule.revision+' · '+rule.actor+' · '+date(rule.updated):'Configuração inicial')
  }
  stamp(r)
  form.onsubmit=async e=>{
   e.preventDefault()
   if(!admin)return
   save.disabled=true
   info.textContent='Salvando…'
   try{
    const result=await call(ruleURL,{rule:r.rule,revision:r.revision,enabled:enabled.checked,
     threshold:count.valueAsNumber,window:minutes.valueAsNumber*60,severity:level.value})
    Object.assign(r,result[r.rule])
    delete form.dataset.dirty
    stamp(r)
    info.textContent='Regra salva. '+info.textContent
   }catch(err){
    info.textContent=err.message
    if(!session)$('error').textContent=err.message
   }finally{save.disabled=false}
  }
 }
}
async function loadRules(){
 const current=session
 const config=await call(ruleURL)
 if(current===session)showRules(config)
}
