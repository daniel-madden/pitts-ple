const design = $('#design')
function template(){
  const f=design.elements, demo=f.mode.value==='synthetic'
  f.question.value=demo?'Does one targeted correction change capacity accuracy?':'Does PITTS improve on minimal under matched conditions?'
  f.hypothesis.value=demo?'A conversion error can be repaired. A resistant response remains wrong.':'PITTS increases the selected-task mean.'
  f.limitations.value=demo?'Scripted controls only. Repeated inputs are dependent.':'Local development preview. Model builds and hidden performance are unknown.'
  $('#controls').textContent=demo?'Three scripted cistern cases · same initial outputs · 0 vs 1 repair · independently scored in litres. No inference.':'Uses the selected cohort, agent, judge, parallelism, export and timeout below. Run each arm separately through preflight.'
  $('#register').textContent=demo?'Register and run synthetic pair':'Register development comparison'
}
design.elements.mode.onchange=template
template()
design.onsubmit=async event=>{
  event.preventDefault()
  const data=Object.fromEntries(new FormData(design))
  data.trials=Number(data.trials)
  if(data.mode==='development'){
    const f=new FormData($('#plan'))
    data.plan={...Object.fromEntries(f),tasks:f.getAll('tasks'),export:f.has('export'),experiment:''}
  }
  $('#register').disabled=true
  try{
    const d=await api('evidence/design',data)
    if(d.mode==='synthetic'){
      await api('evidence/launch/'+d.id,{})
      show(2)
    }
    await runs()
    if(d.mode==='development'){
      $('#experiment').value=d.id
      $('#execute').disabled=true
      $('#plan').elements.harness.value='minimal'
      $('output').textContent='Design saved. Run preflight for minimal, then PITTS.'
    }
  }finally{$('#register').disabled=false}
}
function fold(label,body){
  const d=el('details','')
  d.append(el('summary',label),body)
  return d
}
function reviewForm(item,info){
  const f=el('form','')
  function field(key,label,values,required=true){
    const l=el('label',label)
    const input=el(values?'select':'textarea','')
    if(values)for(const v of values)input.add(new Option(v,v))
    if(key==='causes')input.multiple=true
    input.name=key
    input.required=required
    input.maxLength=key==='case'?3500:key==='reviewer'?120:1200
    l.append(input)
    f.append(l)
  }
  field('run','Supporting run',item.runs)
  field('task','Task',item.design.tasks)
  field('category','Rubric criterion',info.rubric.map(x=>x.criterion))
  field('observation','Observed finding or claim')
  field('causes','Possible failures · select multiple',info.failures,false)
  field('hypothesis','Suspected cause',null,false)
  field('contrary','Contrary evidence or unknown')
  field('limitations','Scope and limitations')
  field('assessment','Researcher assessment',['untested hypothesis','preliminary observation','demonstrated within scope'])
  field('case','Engineering case · requirements, assumptions, boundaries, calculation, tools, checks, deliverables and corrections',null,false)
  field('reviewer','Reviewer attribution · self-reported, no approval',null,false)
  f.append(el('button','Record observation'))
  f.onsubmit=async event=>{
    event.preventDefault()
    const data=new FormData(f)
    await api('evidence/review',{...Object.fromEntries(data),experiment:item.design.id,causes:data.getAll('causes')})
    await runs()
  }
  return f
}
function entry(item,info){
  const d=item.design, m=item.summary, box=el('div','')
  const synthetic=d.mode==='synthetic'
  box.className='study'
  box.append(el('small',(synthetic?'Synthetic · scripted only':'Development · selected tasks')+' / '+d.id.slice(0,8)+(d.parent?' · replay of '+d.parent.slice(0,8):'')),el('h3',d.question))
  if(m){
    const n=x=>x.toFixed(4)
    box.append(el('p',d.arms[0]+' '+n(m.baseline)+' → '+d.arms[1]+' '+n(m.candidate)+' · Δ '+n(m.delta)+' · relative '+(m.relative_percent===null?'undefined':n(m.relative_percent)+'%')))
    box.append(el('small',m.tasks+' tasks × '+m.trials+(m.trials===1?' trial · ':' trials · ')+m.pairs+' pairs · trial Δ sample SD '+(m.trial_delta_sample_sd??'unavailable')))
    const table=el('table','')
    for(const row of [['Trial','Task','Base','Candidate','Δ'],...item.paired.map(p=>[p.trial,p.task,n(p.baseline),n(p.candidate),n(p.delta)])]){
      const tr=table.insertRow()
      for(const value of row)tr.insertCell().textContent=value
    }
    box.append(fold('Paired task differences',table))
  }else box.append(el('p','Comparison withheld · '+item.blockers.join(' · ')))
  const detail=x=>el('pre',JSON.stringify(x,null,2))
  box.append(fold('Registered design and provenance',detail(d)),fold('Task evidence and measurements',detail(item.samples)))
  if(item.resources){
    const details=el('div','')
    for(const r of item.resources){
      details.append(el('p',r.arm+' · '+r.tasks+' observations · summed task seconds '+(r.task_seconds?.toFixed(5)??'unknown')+' · input + output tokens '+(r.reported_tokens??'unknown')))
    }
    details.append(el('p','Nondominated on score and reported tokens · '+(item.token_frontier?.join(', ')??'insufficient token evidence')+'. Dollar comparison unavailable.'))
    box.append(fold('Computational budget',details))
  }
  if(item.runs.length){
    box.append(fold('Claims and case studies · '+item.reviews.length,detail(item.reviews)),fold('Add research observation',reviewForm(item,info)))
    const replay=el('button','Reproduce experiment')
    replay.onclick=async()=>{
      replay.disabled=true
      try{
        await api('evidence/reproduce/'+d.id,{})
        await runs()
      }finally{replay.disabled=false}
    }
    const link=el('a','Export this experiment')
    link.href='/api/evidence/package/'+d.id
    box.append(replay,link)
  }
  return box
}
async function studies(rows){
  const info=await api('evidence')
  const select=$('#experiment'), prior=select.value
  select.replaceChildren(new Option('Exploratory',''))
  for(const {design:d} of info.items)if(d.mode==='development')select.add(new Option(d.id.slice(0,8)+' · '+d.question,d.id))
  if([...select.options].some(x=>x.value===prior))select.value=prior
  $('#studies').replaceChildren(...info.items.map(x=>entry(x,info)))
  if(!info.items.length)$('#studies').textContent='No registered studies. Start a synthetic pair in Evaluation.'
  $('#allStudies').hidden=!rows.length&&!info.items.length
  $('#readiness').replaceChildren(...info.rubric.map(r=>fold(r.criterion+' · '+r.linked.length+' linked development studies',el('p',[r.action,...r.linked].join(' · ')))))
  const complete=info.items.filter(i=>i.design.mode==='development'&&i.summary)
  const baseline=rows.filter(r=>r.config?.action==='evaluate'&&r.config.harness==='minimal'&&r.state==='complete'&&r.measurement?.score!=null)
  const steps=[['Configure',0,'Verify access and probe both gates'],['Baseline',1,baseline.length+' completed minimal runs'],['Experiment',1,complete.length+' matched development studies'],['Analyze',2,'Review paired task evidence'],['Improve',2,'Record failures and contrary evidence'],['Qualify',3,'Run VVQL and official checks'],['Submit',4,'Blocked · resolve rules and review artifacts']]
  $('#steps').replaceChildren(...steps.map(([label,i,tip])=>{
    const b=el('button',label)
    b.title=tip
    b.onclick=()=>{show(i);$('output').textContent=tip}
    return b
  }))
}
$('#draft').oninput=e=>{
  const count=(e.target.value.match(/\S+/g)||[]).length
  $('#words').textContent=count+' / 2,000 words'+(count>2000?' · shorten before submission':'')
}
