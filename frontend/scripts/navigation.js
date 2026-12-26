const themePicker=document.getElementById('theme')
themePicker.value=document.documentElement.dataset.theme
// Reuse the inline mark without fetching an image or changing the CSP.
const farol=document.getElementById('farol')
function updateFarol(){
 const logo=document.querySelector('.brand .logo')
 const color=getComputedStyle(logo).fill
 const svg=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80">
  <rect width="80" height="80" rx="16" fill="#10151d"/>
  <g transform="translate(8 8)" fill="${color}">${logo.innerHTML}</g></svg>`
 farol.href='data:image/svg+xml,'+encodeURIComponent(svg)
}
updateFarol()
themePicker.onchange=()=>{
 document.documentElement.dataset.theme=themePicker.value
 updateFarol()
 try{localStorage.setItem('sentinel.theme',themePicker.value)}catch{}
}
for(const area of document.querySelectorAll('.hero,.welcome')){
 const rain=document.createElement('div')
 rain.className='rain'
 rain.setAttribute('aria-hidden','true')
 for(let i=0;i<24;i++){
  const column=document.createElement('span')
  column.textContent='01カ7ト4ネ9シ0リ3ハ1ツ8キ2ア6'.repeat(2)
  column.style.animationDelay=-(i*3.71%4)+'s'
  rain.append(column)
 }
 area.append(rain)
}

const links=[...$('sections').querySelectorAll('a')]
const pages=[...document.querySelectorAll('[data-page]')]
const aliases={casePanel:'incidents',historyPanel:'events',filters:'events',rulesBox:'rules'}
const positions=new Map()
let activePage=''
history.scrollRestoration='manual'
function route(focus=true){
 if(!session)return
 const key=location.hash.slice(1)
 const target=pages.find(p=>p.dataset.page===(Object.hasOwn(aliases,key)?aliases[key]:key))||pages[0]
 if(activePage===target.dataset.page)return
 if($('caseDialog').open)$('caseDialog').close()
 caseVersion++
 $('activity').close()
 trailVersion++
 activePage=target.dataset.page
 if(focus&&isTrail())loadTrail()
 if(activePage==='behavior'&&focus)loadBehavior()
 if(activePage==='health'&&focus)loadHealth()
 if(activePage==='center'&&focus)loadCenter()
 for(const page of pages)page.hidden=page!==target
 for(const link of links){
  if(link.hash==='#'+(activePage==='profile'?'devices':activePage)){
   link.setAttribute('aria-current','page')
   document.title=link.textContent+' · VIRGILIO'
  }else link.removeAttribute('aria-current')
 }
 if(activePage==='profile')document.title='Perfil do dispositivo · VIRGILIO'
 $('toggleMenu').hidden=false
 $('collapse').hidden=false
 $('toggleMenu').setAttribute('aria-expanded','false')
 const heading=target.querySelector('h1,h2')
 heading.tabIndex=-1
 if(focus)heading.focus({preventScroll:true})
 scrollTo(0,positions.get(activePage)||0)
}
addEventListener('hashchange',()=>route())
function navigateTo(key){
 if(activePage===key)return
 positions.set(activePage,scrollY)
 history.pushState(null,'','#'+key)
 route()
}
document.addEventListener('click',e=>{
 const link=e.target.closest('a[href^="#"]')
 if(!link||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||e.button!==0)return
 e.preventDefault()
 navigateTo(link.hash.slice(1))
})
for(const link of links)link.title=link.textContent
$('collapse').onclick=()=>{
 const small=document.body.classList.toggle('compact')
 $('collapse').setAttribute('aria-pressed',String(small))
 $('collapse').setAttribute('aria-label',small?'Expandir navegação':'Recolher navegação')
 $('collapse').textContent=small?'»':'«'
}
$('toggleMenu').onclick=()=>{
 const button=$('toggleMenu')
 button.setAttribute('aria-expanded',String(button.getAttribute('aria-expanded')!=='true'))
}
$('sections').onclick=()=>$('toggleMenu').setAttribute('aria-expanded','false')
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&$('toggleMenu').getAttribute('aria-expanded')==='true'){
  $('toggleMenu').click()
  $('toggleMenu').focus()
 }
})
function reflectTheme(){
 for(const btn of $('palettes').children)btn.setAttribute('aria-pressed',String(btn.dataset.choice===themePicker.value))
}
for(const btn of $('palettes').children)btn.onclick=()=>{
 themePicker.value=btn.dataset.choice
 themePicker.dispatchEvent(new Event('change'))
}
themePicker.addEventListener('change',reflectTheme)
reflectTheme()
function resetViews(){
 resetTrail()
 resetCenter()
 clearBehavior()
 clearHealth()
 sourceReports={}
 $('activitySources').replaceChildren()
 $('sourceHealth').replaceChildren()
 appliedCases=query=''
 cursor=null
 activePage=''
 positions.clear()
 document.title='VIRGILIO · Segurança'
 $('toggleMenu').hidden=true
 $('collapse').hidden=true
 for(const id of ['counts','recent','services','week','levels','donut','collectors','deviceHint','collectorHealth','error'])$(id).replaceChildren()
 $('donut').style.background=''
 $('filters').reset()
 $('caseSearch').reset()
 $('caseFilter').value=$('trustFilter').value=''
 $('layout').value='list'
 $('caseMore').hidden=$('more').hidden=true
 metric('activeCases',null)
 caseListVersion++
}
