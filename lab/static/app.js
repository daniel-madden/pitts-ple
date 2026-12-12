const $=q=>document.querySelector(q), el=(tag,text)=>{let n=document.createElement(tag);n.textContent=text;return n}
const titles=['Overview','Setup','Tasks and Runs','Results','Research','Submission']
function show(i){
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
 const {host,settings}=await api('status')
 grid('#host',host)
 grid('#summary',{Application:'Ready',Evaluator:host.PLE,Docker:host.Docker,Harbor:host.Harbor,Agent:settings.agent||'Offline',Judge:settings.judge||'Unset',Submission:'Pending'})
 for(let [k,v] of Object.entries(settings))$('#settings').elements[k].value=v
}
$('#next').onclick=()=>show(1)
$('#settings').onsubmit=async e=>{e.preventDefault();$('output').textContent=await api('settings',Object.fromEntries(new FormData(e.target)));await load()}
load()
