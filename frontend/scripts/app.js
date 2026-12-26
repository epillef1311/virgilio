async function load(){
 session=await call('/api/session')
 $('entry').hidden=true;$('panel').hidden=false
 const admin=session.role==='admin'
 $('who').textContent=session.user+' · '+(admin?'Administrador':'Leitura')
 $('add').hidden=!admin;editor(false)
 route(false)
 $('panel').setAttribute('aria-busy','true')
 try{
  await Promise.all([loadOverview(),isTrail()?loadTrail():null,events(),listCases(),loadRules(),loadCenter(),activePage==='behavior'?loadBehavior():null,activePage==='health'?loadHealth():null])
 }finally{$('panel').removeAttribute('aria-busy')}
}
$('login').onsubmit=e=>{e.preventDefault();action(async()=>{
 await call('/api/login',{user:$('user').value,password:$('password').value})
 $('password').value='';await load()
})}
$('logout').onclick=()=>action(async()=>{await call('/api/logout',{});clear()})
$('refresh').onclick=()=>action(async()=>{
 if(!$('edit').hidden||document.querySelector('#rulesList [data-dirty]')){
  if(!confirm('Descartar as edições não salvas e atualizar?'))return
 }
 $('edit').reset()
 await load()
})
setInterval(async()=>{
 if(!session)return
 await loadCenter()
},30000)
window.addEventListener('pageshow',()=>{clear();action(async()=>{const r=await fetch('/api/session');if(r.ok)await load()})})
