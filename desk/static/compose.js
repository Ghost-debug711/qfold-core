// Write once, adjust per channel, and see the result while typing.
const composeForm=document.querySelector('#composer form')
if(composeForm){
 const $=s=>composeForm.querySelector(s)
 const make=(tag,props={})=>Object.assign(document.createElement(tag),props)
 const channels=[...composeForm.querySelectorAll('[name=to]')].map(check=>{
  const p=check.value,panel=document.getElementById(p)
  return {p,check,panel,name:check.parentElement.title,icon:check.parentElement.querySelector('svg'),
   field:panel.querySelector('textarea'),counter:panel.querySelector('output')}
 })
 const chosen=()=>channels.filter(c=>c.check.checked&&!c.check.disabled)

 // Phones list only the chosen channels until the owner asks for the rest.
 const chips=$('.chips'),more=make('button',{type:'button',id:'moreChannels'})
 function expand(on){
  chips.classList.toggle('all',on)
  more.setAttribute('aria-expanded',on)
  more.textContent=on?'Done':'+ Add'
 }
 more.onclick=()=>expand(!chips.classList.contains('all'))
 chips.append(more)
 expand(false)

 // Shared caption
 const shared=make('div',{id:'shared',className:'cap'})
 const box=make('textarea',{id:'caption_all',rows:5,placeholder:'What do you want to say?'})
 box.setAttribute('aria-label','Caption for all channels')
 const hint=make('small',{id:'sharedHint'})
 shared.append(box,hint)
 const tabs=make('div',{id:'captionTabs'})
 tabs.setAttribute('role','tablist')
 tabs.setAttribute('aria-label','Caption by channel')
 $('.chips').after(tabs,shared)
 const own=new Set()

 const filled=channels.filter(c=>c.field.value.trim())
 const texts=new Set(filled.map(c=>c.field.value))
 if(texts.size===1&&filled.length===chosen().length)box.value=filled[0].field.value
 else filled.forEach(c=>own.add(c.p))

 // Why a channel is not ready yet. The server still makes the final check.
 const video=()=>!!$('#preview video'),image=()=>!!$('#preview img')
 const started=()=>!!(box.value.trim()||own.size||video()||image())
 function problem(c){
  if(c.counter.classList.contains('over'))return 'Caption is too long'
  if(['yt','tt'].includes(c.p)&&!video())return 'Add an MP4 video'
  if(['ig','pin'].includes(c.p)&&!video()&&!image())return 'Add a photo or video'
  for(const el of c.panel.querySelectorAll('input:not([type=checkbox]),select'))
   if(!el.value.trim()&&el.name!=='pin_link')return 'Fill in: '+el.getAttribute('aria-label')
  if(!c.field.value.trim()&&['threads','x','li','sub','med','red'].includes(c.p)&&!(c.p==='threads'&&(video()||image())))return 'Write a caption'
  return ''
 }

 let active='all'
 function show(key,focus){
  active=key==='all'||chosen().some(c=>c.p===key)?key:'all'
  shared.hidden=active!=='all'
  for(const c of channels)c.panel.hidden=c.p!==active
  draw()
  if(focus)document.getElementById('tab_'+active).focus()
 }
 function drawTabs(){
  const list=chosen(),keys=['all',...list.map(c=>c.p)]
  const existing=[...tabs.children].map(t=>t.dataset.key)
  if(existing.join()!==keys.join())tabs.replaceChildren(...keys.map(key=>{
   const c=channels.find(c=>c.p===key),tab=make('button',{type:'button',id:'tab_'+key})
   tab.dataset.key=key
   tab.setAttribute('role','tab')
   tab.setAttribute('aria-controls',c?key:'shared')
   if(c)tab.append(c.icon.cloneNode(true),make('span',{textContent:c.name}))
   else tab.append(make('span',{textContent:'All channels'}))
   tab.onclick=()=>show(key)
   return tab
  }))
  for(const tab of tabs.children){
   const c=channels.find(c=>c.p===tab.dataset.key),issue=c&&problem(c)
   const on=tab.dataset.key===active
   tab.setAttribute('aria-selected',on)
   tab.tabIndex=on?0:-1
   tab.classList.toggle('issue',!!issue&&started())
   tab.title=issue||(c&&own.has(c.p)?'Has its own caption':'')
  }
 }
 tabs.onkeydown=e=>{
  const step={ArrowRight:1,ArrowLeft:-1}[e.key]
  if(!step)return
  e.preventDefault()
  const all=[...tabs.children],i=all.findIndex(t=>t.dataset.key===active)
  show(all[(i+step+all.length)%all.length].dataset.key,true)
 }

 // Each channel can leave the shared caption and come back to it.
 for(const c of channels){
  c.note=make('div',{className:'capNote'})
  c.issue=make('small',{className:'issueText'})
  c.issue.setAttribute('role','status')
  c.back=make('button',{type:'button',className:'useShared',textContent:'Use the shared caption'})
  c.back.onclick=()=>{own.delete(c.p);fill(c);draw();c.field.focus()}
  c.note.append(c.issue,c.back)
  c.panel.append(c.note)
  c.field.rows=5
  c.field.addEventListener('input',e=>{
   if(!e.isTrusted&&c.filling)return
   if(c.field.value===box.value)own.delete(c.p);else own.add(c.p)
   draw()
  })
  c.panel.addEventListener('change',draw)
  c.panel.addEventListener('input',draw)
  c.check.addEventListener('change',()=>{
   if(c.check.checked&&!own.has(c.p))fill(c)
   show(c.check.checked&&active!=='all'?c.p:active)
  })
 }
 function fill(c){
  c.filling=true
  c.field.value=box.value
  c.field.dispatchEvent(new Event('input'))
  c.filling=false
 }
 box.oninput=()=>{for(const c of chosen())if(!own.has(c.p))fill(c);draw()}

 // Live preview
 const live=$('#live'),shot=live.querySelector('.shot')
 let source=null
 const titles={yt:'yt_title',pin:'pin_title',red:'red_title',med:'med_title'}
 const textOnly=['x','red','med']
 function draw(){
  const list=chosen()
  drawTabs()
  const custom=list.filter(c=>own.has(c.p)).map(c=>c.name)
  const byHand=list.filter(c=>c.check.parentElement.querySelector('small')).map(c=>c.name)
  hint.textContent=!list.length?'Choose a channel above to start.':[
   custom.length?'Not used by '+custom.join(', ')+', which '+(custom.length>1?'have their':'has its')+' own caption.':'',
   byHand.length?'You finish '+byHand.join(', ')+' by hand. QFold reminds you when it’s time.':''].filter(Boolean).join(' ')
  for(const c of channels){
   c.issue.textContent=started()?problem(c):''
   c.back.hidden=!own.has(c.p)||!box.value.trim()
  }
  const c=list.find(c=>c.p===active)||list[0]
  live.hidden=!c
  if(!c)return
  live.dataset.channel=c.p
  live.querySelector('i').replaceChildren(c.icon.cloneNode(true))
  live.querySelector('strong').textContent=live.dataset[c.p]||'Your account'
  const due=$('[name=due]').value
  live.querySelector('small').textContent=c.name+(due?', '+new Date(due+'Z').toLocaleString('en-GB',{timeZone:'UTC',weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'')
  const title=titles[c.p]&&composeForm.elements.namedItem(titles[c.p])
  live.querySelector('b').textContent=title?title.value||'Title':''
  const text=live.querySelector('p')
  text.textContent=c.field.value||'Your caption appears here'
  text.classList.toggle('blank',!c.field.value)
  const media=$('#preview video,#preview img'),key=media?media.src:''
  if(source!==key){
   source=key
   shot.replaceChildren()
   if(media){
    const copy=make(media.tagName.toLowerCase(),{src:media.src})
    if(copy.tagName==='VIDEO')Object.assign(copy,{muted:true,controls:true,playsInline:true})
    else copy.alt='Attached photo'
    shot.append(copy)
   }
  }
  shot.hidden=!media||textOnly.includes(c.p)
 }
 $('[name=due]').addEventListener('input',draw)
 $('[name=due]').addEventListener('change',draw)
 // The large live preview has the player, so the attachment stays a thumbnail there.
 const phone=matchMedia('(max-width:950px)')
 const player=()=>{const v=$('#preview video');if(v)v.controls=phone.matches}
 phone.addEventListener('change',player)
 new MutationObserver(player).observe($('#preview'),{childList:true})
 player()
 new MutationObserver(draw).observe($('#preview'),{childList:true})
 show('all')
}

const workerDown=document.querySelector('#workerDown')
if(workerDown)setInterval(async()=>{
 try{
  const r=await fetch('/worker')
  if(r.ok&&!r.redirected)workerDown.hidden=(await r.json()).alive
 }catch{}
},60000)
