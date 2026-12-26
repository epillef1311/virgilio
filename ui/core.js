const $=id=>document.getElementById(id), date=t=>new Date(t*1000).toLocaleString('pt-BR',{timeZone:'UTC'})+' UTC'
for(const zone of document.querySelectorAll('.hero,.welcome'))zone.prepend($('art').content.cloneNode(true))
function metric(id,n){
 $(id).textContent=n??'—'
 $(id).classList.toggle('warn',!!n&&['pending','failed'].includes(id))
}
let session,revision=0,cursor,query='',generation=0
function node(tag,text,parent,cls=''){
 const el=document.createElement(tag);el.textContent=text;el.className=cls;parent.append(el);return el
}
function clear(){
 $('rulesList').replaceChildren()
 resetViews()
 $('caseDialog').close()
 resetCase()
 $('caseRows').replaceChildren()
 $('caseHint').textContent=''
 $('activity').close()
 resetActivity()
 generation++;session=null;$('panel').hidden=true;$('entry').hidden=false
 for(const id of ['inventory','audit','events','chart','who','notice','total','ssh'])$(id).replaceChildren()
 $('edit').reset();$('login').reset();$('add').hidden=true
 for(const id of ['pending','deviceCount','accepted','failed'])metric(id,null)
}
async function call(path,data){
 const r=await fetch(path,data?{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':session?.csrf||''},body:JSON.stringify(data)}:{})
 if(r.status===401)clear()
 if(!r.ok){
  if(data&&path==='/api/v1/incidents'&&r.status===409)throw Error('Evento já vinculado ou incidente alterado. Atualize o painel antes de continuar.')
  throw Error(({400:'Confira os dados informados.',401:'Entre novamente ou verifique suas credenciais.',403:'Acesso negado.',409:'O cadastro mudou. Atualize antes de editar.',429:'Muitas tentativas. Aguarde um minuto.'})[r.status]||'Serviço indisponível. Tente atualizar.')
 }
 return r.json()
}
async function action(fn){
 $('error').textContent=''
 const btn=document.activeElement
 const busy=btn?.tagName==='BUTTON'
 if(busy){btn.disabled=true;btn.setAttribute('aria-busy','true')}
 try{await fn()}catch(e){$('error').textContent=e instanceof TypeError?'Sem conexão com o Hub. Tente novamente.':e.message}
 finally{if(busy){btn.disabled=false;btn.removeAttribute('aria-busy')}}
}
