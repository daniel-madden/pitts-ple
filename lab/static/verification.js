let vvInventory, vvTimer, busy=false
const suiteLabels={quick:'Quick smoke',offline:'Standard offline',qualification:'Full offline qualification',stress:'Stress and resilience',scenario:'PEQB scenario',browser:'Browser walkthrough',simulation:'Model simulation',mutation:'Mutation testing'}
function fill(select,items){
 select.replaceChildren(...items.map(k=>new Option(suiteLabels[k]||k,k)))
}
function setFamily(){
 const families=vvInventory.families
 fill($('#family'),Object.keys(families).filter(k=>families[k][0]===$('#discipline').value))
 $('#family').onchange=()=>$('#brief').textContent=families[$('#family').value][1]
 $('#family').onchange()
}
function initVV(data){
 vvInventory=data
 fill($('#vvSuite'),data.suites)
 fill($('#behavior'),data.profiles)
 fill($('#fault'),data.faults)
 fill($('#discipline'),[...new Set(Object.values(data.families).map(x=>x[0]))])
 $('#discipline').onchange=setFamily
 setFamily()
 data.cases.forEach(id=>$('#vvCase').add(new Option(id,id)))
 $('#vvSuite').onchange=()=>{
  const name=$('#vvSuite').value
  $('#vvCase').value=''
  $('#caseBox').hidden=['scenario','mutation'].includes(name)
  $('#scenario').hidden=name!=='scenario'
 }
 $('#vvSuite').onchange()
}
function percent(c){
 const x=c?.owned
 return x?.num_statements?(100*x.covered_lines/x.num_statements).toFixed(1)+'% lines · '+(100*x.covered_branches/x.num_branches).toFixed(1)+'% branches':'Unmeasured'
}
async function launchVV(config){
 if(busy)return
 busy=true
 $('#vvStart').disabled=true
 try{await api('vv/start',config)}
 finally{busy=false;await refreshVV()}
}
$('#vvForm').onsubmit=e=>{
 e.preventDefault()
 const config=Object.fromEntries(new FormData(e.target))
 if($('#vvCase').value)config.cases=[$('#vvCase').value]
 launchVV(config)
}
function vvEntry(row,previous){
 const node=el('details','')
 node.append(el('summary',row.kind+' · '+row.state+' · '+new Date(1000*row.started).toLocaleString()+' · '+(row.commit||'unknown').slice(0,8)))
 if(row.qualification)node.append(el('pre',Object.entries(row.qualification).map(([k,v])=>k+' · '+v).join('\n')))
 const failed=r=>(r?.results||[]).filter(x=>['failed','survived','invalid','timed out'].includes(x.status)).map(x=>x.id)
 const ids=failed(row)
 if(previous){
  const prior=failed(previous)
  node.append(el('p','Previous '+(previous.commit||'unknown').slice(0,8)+' · '+percent(previous.coverage)+' · '+JSON.stringify(previous.counts)+'\nNew failures: '+(ids.filter(k=>!prior.includes(k)).join(', ')||'none')+' · Resolved: '+(prior.filter(k=>row.results?.some(x=>x.id===k&&['passed','killed'].includes(x.status))).join(', ')||'none')))
 }
 node.append(el('pre',JSON.stringify(row.counts||{},null,2)+' · '+percent(row.coverage)+'\n'+JSON.stringify(row.resources||{})))
 for(const fmt of ['json','md']){
  const link=el('a',fmt==='md'?'Markdown report':'JSON report')
  link.href='/api/vv/report/'+row.id+'/'+fmt
  node.append(link,' ')
 }
 const replay=el('button',ids.length?'Replay failures':'Repeat run')
 replay.onclick=()=>launchVV({...row.config,...(ids.length&&!['scenario','mutation'].includes(row.config.suite)?{cases:ids}:{})})
 node.append(replay)
 for(const r of row.results||[]){
  const detail=el('details','')
  detail.append(el('summary',r.status+' · '+r.id+' · '+(r.duration??0)+' s'),el('pre',JSON.stringify(r,null,2)))
  node.append(detail)
 }
 return node
}
async function refreshVV(){
 clearTimeout(vvTimer)
 try{
  if(!vvInventory)initVV(await api('vv/inventory'))
  const rows=await api('vv/history'),last=rows[0],active=rows.find(r=>r.state==='running')
  const counts=last?.counts||{}
  const mutation=rows.find(r=>r.config.suite==='mutation'&&r.counts)?.counts
  const killed=mutation?.killed||0,total=killed+(mutation?.survived||0)
  const mutationSummary=total?killed+' / '+total+' detected · '+(100*killed/total).toFixed(1)+'%':'Unmeasured'
  grid('#vvSummary',{'Collected tests':vvInventory.cases.length,'Executed':last?.results?.length??'No report','Interrupted':rows.filter(r=>['interrupted','cancelled'].includes(r.state)).length,'Latest run':last?.state||'No runs','Passed / failed':(counts.passed||0)+' / '+(counts.failed||0),'Skipped / blocked':(counts.skipped||0)+' / '+(counts.blocked||0),'Latest coverage':percent(rows.find(r=>r.coverage)?.coverage),'Mutation outcomes':mutationSummary,'Official runtime':'Unverified'})
  $('#vvStart').disabled=busy||!!active
  $('#vvStop').disabled=!active
  $('#vvStop').onclick=async()=>{await api('cancel/'+active.id,{});await refreshVV()}
  $('#vvProgress').textContent=active?'Running · '+Math.floor(Date.now()/1000-active.started)+' s\n'+active.events.slice(-8).join('\n'):(last?.state==='cancelled'?'Cancelled · worker stopped':last?.diagnostic||'Idle · cancellation available only during execution. Individual selection overrides the suite.')
  $('#vvRows').replaceChildren(...rows.filter(r=>r.state!=='running').map((r,i,all)=>vvEntry(r,all.slice(i+1).find(old=>JSON.stringify(old.config)===JSON.stringify(r.config)))))
  if(active){vvTimer=setTimeout(refreshVV,900);return}
  const check=await api('plan',{action:'validate'})
  $('#vvValidate').disabled=!!check.blocked.length
  $('#vvOfficial').textContent=[check.command.join(' '),...check.blocked,'Results appear in Submission and Results. Runtime requires verified unmetered gates.'].join(' · ')
 }catch(error){
  $('#vvProgress').textContent='Unavailable · '+error.message+' · Refresh to retry.'
  $('#vvStart').disabled=true
 }
}
$('#vvRefresh').onclick=refreshVV
$('#vvValidate').onclick=async()=>{await api('execute',{action:'validate'});show(1);await runs()}
$('#vvRuntime').onclick=()=>{show(1);$('#plan').elements.action.value='check';$('#plan').requestSubmit()}
