;(()=>{
 const root=document.querySelector('#inbox')
 if(!root)return
 const by=id=>document.getElementById(id),demo=root.dataset.demo==='1'
 const panelNames=['talk','alerts','style']
 const labels={comments:'New comments',agent:'Agent activity',published:'Published posts & replies',attention:'Needs attention',manual:'Manual reminders'}
 const companions=['Pip','Orbit','Bloom']
 const defaults={routes:{comments:'Pip',agent:'Orbit',published:'Bloom',attention:'Pip',manual:'Orbit'},color:'peach',layout:'open',motion:'full',phrases:[]}
 let prefs=structuredClone(defaults),current,view='talk',seen=null,state={live:false,enabled:false,items:[],events:[],sync:[]},toastTimer,pending=false,loaded=demo
 const drafts=new Map()
 const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n}
 const button=(label,action)=>{const n=el('button',label);n.type='button';n.onclick=action;return n}
 const status=text=>by('studioStatus').textContent=text
 const date=stamp=>new Date(stamp*1000).toLocaleString('en-GB',{timeZone:'Africa/Lagos',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})+' WAT'
 function dot(name){
  const n=el('span',null,'mascot '+name)
  n.setAttribute('aria-hidden','true')
  const face=el('i',null,'face')
  face.append(el('b'),el('b'))
  n.append(el('i',null,'halo'),el('i',null,'orb'),face)
  return n
 }
 function notify(who,what){
  if(who==='Off')return
  const t=by('toast')
  t.replaceChildren(dot(who),el('strong',who),el('span',what))
  t.hidden=false
  clearTimeout(toastTimer)
  toastTimer=setTimeout(()=>t.hidden=true,3900)
 }
 by('toast').onclick=()=>by('toast').hidden=true
 if(demo){
  const stamp=Math.floor(Date.now()/1000)
  state.items=[['ada.frames','That light is beautiful. What time did you start filming?'],['sol.studio','From the ferry. Do you plan the shot or wait for the light?'],['ife.creates','Can you show us how you made the camera move?']].map(([author,body],i)=>({
   id:i+1,p:i===1?'threads':'ig',author,body,stamp:stamp-120-i*356,subject:i===1?'Where do you watch the sunrise?':'First light on the ridge.',origin_id:i===1?'second':'first',remote:'m'+i,done:0
  }))
  state.events=[['comments','New comment from @ada.frames'],['agent','Agent scheduled #12'],['manual','Ready to post in TikTok'],['published','Instagram · Published']].map(([kind,detail],i)=>({id:4-i,kind,detail,stamp:stamp-120-i*587}))
  try{const stored=JSON.parse(localStorage.getItem('QFold.preview.v1'));if(stored){prefs=stored.prefs;state=stored.state}}catch{}
 }
 function previewSave(){try{localStorage.setItem('QFold.preview.v1',JSON.stringify({prefs,state}))}catch{status('Changes last for this tab only.')}}
 function activate(){
  const part=location.hash.slice(1).split('/')
  if(demo)document.body.dataset.tab=part[0]==='inbox'?'inbox':'home'
  if(part[0]!=='inbox')return
  by('toast').hidden=true
  root.classList.remove('readingThread')
  view=panelNames.includes(part[1])?part[1]:'talk'
  for(const id of panelNames)by(id).hidden=id!==view
  root.querySelectorAll('[data-panel]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.panel===view)))
  window.scrollTo(0,0)
  if(loaded)paint()
 }
 root.querySelectorAll('[data-panel]').forEach(b=>b.onclick=()=>location.hash='inbox/'+b.dataset.panel)
 window.addEventListener('hashchange',activate)
 async function post(action,data={}){
  if(demo){
   const item=state.items.find(m=>m.id===data.id)
   if(action==='reply'){item.reply=data.body;item.delivery='simulated';item.done=1}
   if(action==='done'||action==='open')item.done=Number(action==='done')
   previewSave()
   return true
  }
  const result=await fetch('/studio/'+action,{method:'POST',body:new URLSearchParams({csrf:root.dataset.csrf,...data})})
  if(result.redirected||result.status!==204)throw Error('Change not saved. Refresh and check your session, account and reply status.')
  return true
 }
 async function refresh(){
  if(demo)return
  const res=await fetch('/studio')
  if(!res.ok||res.redirected)throw Error('Session ended. Sign in again.')
  const next=await res.json()
  if(!loaded&&next.prefs)prefs=next.prefs
  const first=!loaded
  state=next
  loaded=true
  if(first){settings();apply();root.inert=false}
  const event=state.events.find(e=>e.id>seen&&prefs.routes[e.kind]!=='Off')
  if(seen!==null&&event&&document.body.dataset.tab!=='home')notify(prefs.routes[event.kind],event.detail)
  seen=state.events[0]?.id||0
  if(document.body.dataset.tab==='inbox'&&(first||!root.contains(document.activeElement)))paint()
 }
 async function write(action,data){
  try{await post(action,data);await refresh();paint();status('');return true}
  catch(err){status(err.message);return false}
 }
 function apply(){
  const b=document.body.dataset
  b.color=prefs.color;b.layout=prefs.layout;b.motion=prefs.motion
  root.querySelectorAll('[data-option]').forEach(node=>node.setAttribute('aria-pressed',String(prefs[node.dataset.option]===node.value)))
  by('motion').setAttribute('aria-checked',String(prefs.motion==='full'))
 }
 let queue=Promise.resolve()
 function save(){
  apply()
  const data=JSON.stringify(prefs)
  queue=queue.then(()=>post('prefs',{prefs:data})).then(()=>status(demo?'Saved on this device · Preview only':'Preferences saved')).catch(e=>status(e.message))
 }
 for(const who of companions){
  const b=button('',()=>notify(who,'This is how my alerts look.'))
  b.append(dot(who),el('span',who))
  by('crew').append(b)
 }
 function options(name,target,values){
  for(const [id,label] of Object.entries(values)){
   const b=button('',()=>{prefs[name]=id;save()})
   b.dataset.option=name;b.value=id
   const tile=el('i',null,id)
   if(name==='layout')tile.append(el('b'),el('b'),el('b'))
   b.append(tile,el('span',label))
   by(target).append(b)
  }
 }
 options('color','swatches',{peach:'Sunset',iris:'Iris',sea:'Lagoon',lime:'Lime',rose:'Rose',sky:'Sky'})
 options('layout','layouts',{open:'Roomy',compact:'Compact',focus:'No preview'})
 by('motion').onclick=()=>{prefs.motion=prefs.motion==='full'?'quiet':'full';save()}
 function settings(){
  const box=by('routing')
  box.replaceChildren()
  for(const [key,label] of Object.entries(labels)){
   const row=el('div',null,'setting'),select=el('select')
   select.setAttribute('aria-label',label)
   for(const name of [...companions,'Off'])select.add(new Option(name,name))
   select.value=prefs.routes[key]
   select.onchange=()=>{
    prefs.routes[key]=select.value
    row.firstChild.replaceWith(dot(select.value))
    save();feed()
    notify(select.value,label+' assigned.')
   }
   row.append(dot(select.value),el('strong',label),select)
   box.append(row)
  }
 }
 function feed(){
  const list=by('feed');list.replaceChildren()
  for(const evt of state.events){
   const who=prefs.routes[evt.kind]
   if(!who||who==='Off')continue
   const r=el('div',null,'event'),copy=el('div',evt.detail)
   copy.append(el('small',who+' · '+date(evt.stamp)))
   r.append(dot(who),copy);list.append(r)
  }
  if(!list.children.length)list.append(el('p','No alerts from your selected companions yet.'))
 }
 by('testNotice').onclick=()=>{
  const key=Object.keys(labels).find(k=>prefs.routes[k]!=='Off')
  if(!key)return status('Choose a companion for an alert first.')
  notify(prefs.routes[key],'Test · '+labels[key])
 }
 function paint(){
  if(view==='alerts')feed()
  if(view!=='talk')return
  const sync=by('syncStatus'),examples=by('examples')
  sync.textContent=state.live?(state.enabled?state.sync.map(x=>(x.p==='ig'?'Instagram':'Threads')+' · '+x.note).join(' / ')||'Waiting for comment worker':'Comment access is off. Enable COMMENTS and reconnect your accounts.'):'Dry run · Replies stay here. No platform receives them.'
  examples.hidden=state.live||demo||!!state.items.length
  const list=by('threadsList'),filter=by('inFilter').value
  const items=state.items.filter(m=>!m.mine&&(filter==='all'||!!m.done===(filter==='done')))
  if(!items.some(i=>i.id===current))current=items[0]?.id
  list.replaceChildren()
  for(const m of items){
   const b=button('',()=>{current=m.id;root.classList.add('readingThread');paint()})
   b.setAttribute('aria-pressed',String(m.id===current))
   b.append(el('strong','@'+m.author),el('small',(m.p==='ig'?'Instagram':'Threads')+' · '+(m.done?'Done':'Open')),el('span',m.body))
   list.append(b)
  }
  const item=items.find(m=>m.id===current)
  by('detail').hidden=!item
  if(!item){
   list.append(el('p','No comments in this view.'))
   root.classList.remove('readingThread')
   return
  }
  by('threadPlatform').textContent=item.p==='ig'?'Instagram':'Threads'
  by('resolve').textContent=item.done?'Reopen':'Mark done'
  by('topic').textContent=item.subject
  const timeline=by('timeline')
  timeline.replaceChildren()
  const related=state.items.filter(m=>m.p===item.p&&m.uid===item.uid&&m.origin_id===item.origin_id)
  function rootOf(m){
   for(let i=0;i<related.length&&m.parent;i++){
    const parent=related.find(x=>x.remote===m.parent)
    if(!parent)break
    m=parent
   }
   return m.remote
  }
  for(const m of related.filter(m=>rootOf(m)===rootOf(item)).sort((a,b)=>a.stamp-b.stamp)){
   const block=el('div',null,m.mine?'mine':'received')
   block.append(el('small',(m.mine?'You':'@'+m.author)+' · '+date(m.stamp)),el('div',m.body))
   timeline.append(block)
   if(m.reply&&!related.some(r=>r.remote===m.receipt)){
    const msg=el('div',null,'mine')
    msg.append(el('small','You · '+m.delivery),el('div',m.reply))
    timeline.append(msg)
   }
  }
  by('receipt').textContent=({review:'Delivery uncertain. Check the platform before taking any action.',failed:'Reply failed. Check account access and the original comment.',queued:'Queued for the server.',processing:'Threads is preparing the reply.',sending:'Awaiting provider confirmation.'})[item.delivery]||''
  by('editor').hidden=!!item.reply
  by('targetWho').textContent='Reply to @'+item.author
  by('answer').value=drafts.get(current)||''
  phrases();counter()
 }
 by('backList').onclick=()=>{recognition?.abort();root.classList.remove('readingThread')}
 by('inFilter').onchange=paint
 by('resolve').onclick=()=>write(state.items.find(m=>m.id===current).done?'open':'done',{id:current})
 by('examples').onclick=()=>write('sample')
 // Only start browser recognition when it explicitly supports an installed local model.
 const Speech=window.SpeechRecognition||window.webkitSpeechRecognition
 const hint=by('voiceHint'),fallback=hint.textContent
 let recognition
 by('dictate').onclick=async()=>{
  const mic=by('dictate')
  if(recognition){recognition.stop();return}
  hint.hidden=false
  hint.textContent=fallback
  answer.focus()
  const owner=current
  if(!Speech?.available||!('processLocally' in Speech.prototype))return
  try{
   const lang=navigator.language||'en-US'
   if(await Speech.available({langs:[lang],processLocally:true})!=='available'||owner!==current||view!=='talk')return
   const engine=new Speech()
   engine.lang=lang
   engine.processLocally=true
   if(engine.processLocally!==true)return
   engine.onresult=e=>{
    if(owner!==current||view!=='talk'||dialog.open)return
    const words=e.results[0][0].transcript
    answer.value+=(answer.value?' ':'')+words
    answer.oninput()
    hint.textContent='Check the transcript before sending.'
   }
   engine.onerror=()=>{hint.textContent=fallback}
   engine.onend=()=>{recognition=null;mic.textContent='Dictate'}
   engine.start()
   recognition=engine
   mic.textContent='Stop listening'
   hint.textContent='Listening on this device…'
  }catch{hint.textContent=fallback}
 }
 window.addEventListener('hashchange',()=>recognition?.abort())
 const answer=by('answer'),length=s=>new TextEncoder().encode(s).length
 function counter(){
  const n=length(answer.value.trim())
  by('remaining').textContent=n+' / 500 bytes'
  by('sendAnswer').disabled=!n||n>500
 }
 answer.oninput=()=>{drafts.set(current,answer.value);counter()}
 function phrases(){
  const wrap=root.querySelector('.phrases')
  wrap.replaceChildren()
  prefs.phrases.forEach((s,i)=>{
   const phrase=button(s,()=>{answer.setRangeText(s,answer.selectionStart,answer.selectionEnd,'end');answer.oninput();answer.focus()})
   const remove=button('×',()=>{prefs.phrases.splice(i,1);save();phrases()})
   remove.setAttribute('aria-label','Remove phrase '+(i+1))
   const row=el('div');row.append(phrase,remove);wrap.append(row)
  })
 }
 by('savePhrase').onclick=()=>{
  const text=answer.value.trim()
  if(!text||length(text)>500||prefs.phrases.length>=8||prefs.phrases.includes(text))return status('Write a new phrase first. Save up to eight phrases.')
  prefs.phrases.push(text);save();phrases()
 }
 const dialog=by('reviewReply')
 let reviewed
 by('sendAnswer').onclick=()=>{
  recognition?.abort()
  reviewed={id:current,body:answer.value.trim(),confirm:state.live?'send':'simulate'}
  by('reviewTitle').textContent=by('targetWho').textContent
  by('finalText').textContent=reviewed.body
  by('destination').textContent=state.live?'Public reply on '+by('threadPlatform').textContent+'. Your server will send this reply.':'Simulation only. This stays in QFold.'
  by('confirmed').textContent=state.live?'Confirm public reply':'Simulate reply'
  dialog.showModal()
 }
 by('revise').onclick=()=>dialog.close()
 by('confirmed').onclick=async()=>{
  if(pending)return
  pending=true;by('confirmed').disabled=true
  if(await write('reply',reviewed))drafts.delete(reviewed.id)
  dialog.close();pending=false;by('confirmed').disabled=false
 }
 if(demo){settings();apply()}
 else{
  root.inert=true
  const check=()=>refresh().catch(e=>status(e.message))
  check()
  setInterval(()=>{if(!document.hidden)check()},25000)
 }
 activate()
})()
