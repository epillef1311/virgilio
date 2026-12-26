const diskLabels={
 ok:'SMART aprovado',warning:'Revisar indicadores',failed:'Falha SMART',standby:'Em repouso',
 unknown:'Estado não informado',error:'Erro de leitura',invalid:'Configuração inválida',
 missing:'smartctl ausente',denied:'Sem permissão',timeout:'Tempo esgotado'
}
const reportLabels={off:'Monitoramento SMART desativado',missing:'Aguardando relatório SMART',
 denied:'Relatório sem permissão de leitura',error:'Relatório inválido',stale:'Relatório SMART vencido'}
const fmt=(n,unit='')=>n==null?'Sem dados':n.toLocaleString('pt-BR',{maximumFractionDigits:1})+unit
const storagePct=v=>v?.used!=null&&v.used+v.free>0?100*v.used/(v.used+v.free):null
let resourceVersion=0
function clearHealth(){
 resourceVersion++
 for(const id of ['uptime','sampleStatus','resourceCards','availability','trend','diskHealth','volumes','hourDetail'])
  $(id).replaceChildren()
}
function meter(parent,pct){
 if(pct==null)return
 const bar=node('div','',parent,'usage')
 const fill=node('div','',bar)
 fill.style.width=Math.max(0,Math.min(100,pct))+'%'
}
function resourceCard(label,value,note,pct){
 const card=node('section','',$('resourceCards'))
 node('small',label,card)
 node('strong',value,card)
 node('small',note,card)
 meter(card,pct)
}
function renderTrend(hours){
 const hint='Média por hora · intervalos sem amostras ficam em branco.'
 $('hourDetail').textContent=hint
 hours.forEach(({cpu,ram},i)=>{
  const btn=node('button','',$('trend'))
  const detail='Há '+(24-i)+'–'+(23-i)+' h · CPU '+fmt(cpu,'%')+' · RAM '+fmt(ram,'%')
  btn.setAttribute('aria-label',detail)
  btn.onfocus=btn.onmouseenter=btn.onclick=()=>$('hourDetail').textContent=detail
  btn.onblur=btn.onmouseleave=()=>$('hourDetail').textContent=hint
  for(const n of [cpu,ram]){
   const bar=node('span','',btn)
   if(n!=null)bar.style.height='max(2px,'+n+'%)'
  }
 })
}
function renderHealthPage(data){
 const live=['ok','partial'].includes(data.status)
 const current=data.current||{}
 const status={ok:'Última amostra',partial:'Coleta parcial',stale:'Amostra vencida',empty:'Aguardando primeira coleta',error:'Falha na coleta de recursos'}
 $('sampleStatus').textContent=status[data.status]+(data.ts?' · '+date(data.ts):'')
 const {cpu,temp,ram,uptime,volumes=[],smart}=current
 if(live&&uptime!=null)$('uptime').textContent='Ligado há '+Math.floor(uptime/86400)+'d '+Math.floor(uptime/3600%24)+'h '+Math.floor(uptime/60%60)+'min'
 if(live){
  const pct=ram?.[1]?100*ram[0]/ram[1]:null
  const root=volumes[0]
  resourceCard('CPU',fmt(cpu,'%'),'Uso do processador',cpu)
  resourceCard('Temperatura',fmt(temp,' °C'),temp==null?'Sensor indisponível':temp>=85?'Temperatura elevada':'Processador')
  resourceCard('Memória RAM',fmt(pct,'%'),ram?fmt(ram[0])+' de '+fmt(ram[1],' GiB'):'',pct)
  resourceCard('Sistema',fmt(storagePct(root),'%'),root?.free!=null?fmt(root.free,' GiB livres'):'',storagePct(root))
 }
 renderTrend(data.hours)
 const fresh=live||data.status==='error'
 data.services.forEach(({up,total},i)=>{
  const item=node('div','',$('availability'),'measurement')
  const row=node('div','',item,'row')
  node('strong',['Jellyfin','qBittorrent','Samba'][i],row)
  const state=fresh?current.services?.[i]:null
  node('small',state==null?'Sem leitura atual':state?'Disponível':'Indisponível',row)
  node('span',total?fmt(up*100/total,'%')+' · '+up+'/'+total:'Sem verificações',item)
 })
 if(!fresh||!volumes.length)$('volumes').textContent='Sem dados recentes'
 else for(const v of volumes){
  const item=node('div','',$('volumes'),'measurement')
  const row=node('div','',item,'row')
  node('strong',v.label,row)
  node('b',fmt(storagePct(v),'%'),row)
  node('small',v.used==null?'Erro de leitura':fmt(v.used,' GiB em uso')+' · '+fmt(v.free,' GiB livres'),item)
  meter(item,storagePct(v))
 }
 if(!fresh||!smart)$('diskHealth').textContent='Sem dados recentes'
 else if(smart.status!=='ok')$('diskHealth').textContent=reportLabels[smart.status]||'Sem dados'
 else{
  node('small',date(smart.ts),$('diskHealth'))
  smart.disks.forEach((disk,i)=>{
   const item=node('div','',$('diskHealth'),'measurement')
   const row=node('div','',item,'row')
   node('strong','Disco '+(i+1),row)
   node('b',diskLabels[disk.status],row).dataset.disk=disk.status
   if(disk.temp!=null||disk.hours!=null)node('small','Temperatura '+fmt(disk.temp,' °C')+' · Uso '+fmt(disk.hours,' h'),item)
  })
 }
}
async function loadHealth(){
 const version=++resourceVersion
 if(!$('sampleStatus').textContent)$('sampleStatus').textContent='Carregando amostras…'
 try{
  const result=await call('/api/v1/health')
  if(!session||version!==resourceVersion)return
  clearHealth()
  renderHealthPage(result)
 }catch(e){
  if(!session||version!==resourceVersion)return
  clearHealth()
  $('sampleStatus').textContent='Falha ao consultar a saúde do servidor. Use Atualizar para tentar novamente.'
 }
}
