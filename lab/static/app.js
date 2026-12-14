const $=q=>document.querySelector(q), el=(tag,text)=>{let n=document.createElement(tag);n.textContent=text;return n}
const titles=['Setup','Evaluation','Results','Test Lab','Submission']
function show(i){
 $('output').textContent=''
 if(i===3)refreshVV()
 document.querySelectorAll('section').forEach((n,j)=>n.hidden=i!==j)
 document.querySelectorAll('nav button').forEach((n,j)=>n.setAttribute('aria-current',i===j))
 $('h1').textContent=titles[i]
}
titles.forEach((t,i)=>{let b=el('button',t);b.onclick=()=>show(i);$('nav').append(b)})
show(0)
async function api(path,data){
 const r=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Pitts':'1'},body:JSON.stringify(data)})
 if(!r.ok)throw Error((await r.json()).detail)
 return r.json()
}
window.onunhandledrejection=e=>$('output').textContent=e.reason.message
function grid(id,obj){
 const dl=el('dl','')
 for(let [k,v] of Object.entries(obj)){let d=el('div','');d.append(el('dt',k),el('dd',v??'Unknown'));dl.append(d)}
 $(id).replaceChildren(dl)
}
async function load(){
 const {host,settings,tasks,models,dataset,canProbe}=await api('status')
 renderSetup(tasks,settings,dataset,canProbe,models)
 grid('#host',host)
 grid('#summary',{Application:"Ready",Dataset:dataset,Evaluator:host.PLE,Docker:host.Docker,Harbor:host.Harbor,Agent:settings.agent||'Offline',Judge:settings.judge||'Unset',Submission:'Pending'})
 for(let [k,v] of Object.entries(settings))$('#settings').elements[k].value=v
}
$('#next').onclick=()=>show(1)
$('#settings').onsubmit=async e=>{e.preventDefault();$('output').textContent=await api('settings',Object.fromEntries(new FormData(e.target)));await load()}
load()

async function runs(){
 const rows=await api('runs'), active=rows.find(r=>r.state==='running')
 const measured=rows.filter(r=>r.measurement);grid('#progress',{'Active job':active?.id||'None','Latest local PLE preview':measured.find(r=>r.measurement.score!=null)?.measurement.score,'Measured tasks':new Set(measured.flatMap(r=>Object.entries(r.measurement.tasks).filter(([,v])=>v.score!=null).map(([k])=>k))).size})
 if(!active)research()
 if(!active)await studies(rows)
 if(!active)submission()
 $('#demo').disabled=!!active
 $('#cancel').disabled=!active
 $('#cancel').onclick=async()=>{await api('cancel/'+active.id,{});await runs()}
 $('#live').textContent=rows.length?describe(rows[0]):'No runs yet.'
 $('#history').replaceChildren(...rows.map(r=>{
 const a=el('article',describe(r)),d=el('details','')
 d.append(el('summary','Configuration and evidence'),el('pre',JSON.stringify(r,null,2)));a.append(d);return a
 }))
 if(!rows.length)$('#history').textContent='No runs yet.'
 $('#next').textContent=active?'Monitor evaluation →':rows.length?'Review results →':'Open evaluation →'
 $('#next').onclick=()=>show(active||!rows.length?1:2)
}
function describe(r){return [r.kind,r.state,r.id.slice(0,8),new Date(r.started*1000).toLocaleString(),(r.seconds??Math.floor(Date.now()/1000-r.started))+' s',...r.events].join(' · ')}
$('#demo').onclick=async()=>{await api('demo?limit='+Number($('#limit').value),{});await runs()}
window.addEventListener('DOMContentLoaded',runs)
setInterval(()=>{if(!$('#cancel').disabled)runs()},700)

function renderSetup(tasks,c,dataset,allowed,models){
 $("#models").replaceChildren(...models.map(m=>new Option(m,m)));$("#models").onchange=()=>{$("#target").href="/api/target/"+$("#models").value;$("#target").hidden=!models.length};$("#models").onchange()
 $('#auth').textContent=dataset
 $('#probe').disabled=!allowed
 $('#why').textContent=allowed?'Sends one tool request to each local gate.':'Set free-local authorization, matching ports and both keys, then save a self-hosted profile.'
 $('#profile').textContent=[c.mode||'offline',c.agent||'No agent',c.judge||'No judge',Object.keys(tasks).length+' public tasks'].join(' · ')
 const list=$('#catalog')
 if(!list.options.length)Object.entries(tasks).forEach(([id,domain],i)=>list.add(new Option(id+' · '+domain,id,false,!i)))
 $('#execute').disabled=true
}
$('#verify').onclick=async()=>{
 const token=$('#hf').value;$('#hf').value=''
 $('output').textContent=await api('access',{token})
 await load()
}
$('#probe').onclick=async()=>{$('output').textContent=await api('probe',{})}
$('#plan').oninput=()=>{$('#execute').disabled=true}
$('#plan').onsubmit=async e=>{
 e.preventDefault()
 $('#execute').disabled=true
 const f=new FormData(e.target), data={...Object.fromEntries(f),tasks:f.getAll('tasks'),export:f.has('export'),cancel_test:f.has('cancel_test')}
 data.rebuild=f.has('rebuild'); data.no_smoke=f.has('no_smoke')
 const {command,blocked}=await api('plan',data)
 $('#preview').textContent=[command.join(' '),...blocked].join('\n')
 $('#execute').disabled=!!blocked.length
 $('#execute').onclick=async()=>{
  $('#execute').disabled=true
  await api('execute',data)
  await runs()
 }
}

async function research(){
 const {notes,rubric,groups}=await api('research')
 const select=$('#group'),previous=select.value
 select.replaceChildren(...groups.map(g=>new Option(g.label,g.id)))
 if(groups.some(g=>g.id===previous))select.value=previous
 if(!groups.length)select.add(new Option('No complete evaluations',''))
 select.onchange=$('#metric').onchange=()=>{
  const path='/api/figure/'+select.value+'/'+$('#metric').value
  $('#chart').hidden=$('#svg').hidden=!select.value
  if(select.value){$('#chart').src=path;$('#svg').href=path}
  $('#cost').textContent='Score versus cost and cost frontier unavailable without measured costs.'
 }
 select.onchange()
 if(!$('#rubric').length)rubric.forEach(k=>$('#rubric').add(new Option(k,k)))
 $('#notebook').replaceChildren(...notes.map(n=>el('article',n.topic+' · '+n.category+' — '+n.body)))
 grid('#evidence',Object.fromEntries(rubric.map(k=>[k,notes.filter(n=>n.category===k).length+' notes · review required'])))
}
$('#notes').onsubmit=async e=>{
 e.preventDefault()
 $('output').textContent=await api('notes',Object.fromEntries(new FormData(e.target)))
 e.target.elements.body.value=''
 await research()
}
async function submission(){
 grid('#checks',await api('submission'))
 const lines=[]
 for(const action of ['validate','artifacts']){
  const {command,blocked}=await api('plan',{action})
  lines.push(command.join(' '),...blocked)
  const button=$('#'+action)
  button.disabled=!!blocked.length
  button.onclick=async()=>{await api('execute',{action});show(1);await runs()}
 }
 $('#kit').textContent=lines.join('\n')
}
