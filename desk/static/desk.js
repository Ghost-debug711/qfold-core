document.querySelector('#dismiss')?.addEventListener('click',e=>e.target.parentNode.remove())
for (const check of document.querySelectorAll('[name=to]')){
 const area=document.getElementById(check.value), text=area.querySelector('textarea')
 function update(){
  area.hidden=!check.checked
  const length=['threads','x','yt'].includes(check.value)?new TextEncoder().encode(text.value).length:[...text.value].length
  const max={ig:2200,threads:500,x:280,tt:2200,sub:40000,med:40000,red:40000,yt:5000,fb:2200,li:3000,pin:500,tg:document.querySelector("#preview :is(video,img)")?1024:4096}[check.value]
  const counter=area.querySelector('output')
  counter.textContent=length+' / '+max
  counter.classList.toggle('over',length>max)
 }
 check.onchange=text.oninput=update
 update()
}
const fileInput=document.querySelector('[type=file]')
if(fileInput){
 const preview=document.querySelector('#preview'), tools=document.querySelector('#tools')
 let objectUrl
 function render(file){
  if(objectUrl) URL.revokeObjectURL(objectUrl)
  if(file){
   const node=document.createElement(/\.mp4$/i.test(file.name)?'video':'img')
   objectUrl=URL.createObjectURL(file)
   node.src=objectUrl
   node.alt='Post preview'
   node.controls=node.playsInline=true
   preview.querySelector('video,img')?.remove()
   preview.append(node)
  }
  document.querySelector('#tg textarea').dispatchEvent(new Event('input'))
  tools.hidden=!preview.querySelector('video,img')
  tools.querySelector('span').textContent=file?.name||'Saved media'
 }
 render()
 fileInput.onchange=()=>{if(fileInput.files.length)render(fileInput.files[0])}
 document.querySelector('#clear').onclick=()=>{
  preview.querySelector('video,img')?.remove()
  const remove=preview.querySelector('input')
  if(remove)remove.checked=true
  fileInput.value=''
  render()
 }
 document.querySelector('#replace').onclick=()=>fileInput.click()
 const clock=new Intl.DateTimeFormat('en-GB',{timeZone:'Africa/Lagos',hour:'2-digit',minute:'2-digit'})
 const showTime=()=>document.querySelector('#clock').textContent='Lagos · '+clock.format(new Date())
 showTime()
 setInterval(showTime,10000)

 const proof=document.querySelector('#proof')
 const choose=proof.querySelector('select')
 function showProof(){
  const key=choose.value
  const node=preview.querySelector('video,img')
  const sample=proof.querySelector('#sample')
  sample.replaceChildren()
  if(node && key!=='x' && !document.querySelector('[name="'+key+'_title"]:is([name=red_title],[name=med_title])'))sample.append(node.cloneNode(true))
  const field=k=>document.querySelector('[name="'+k+'"]').value
  proof.querySelector('#extraProof').textContent=key==='yt'?[field('yt_title'),field('yt_visibility'),field('yt_audience')==='yes'?'Made for kids':field('yt_audience')==='no'?'General audience':'Choose audience'].join(' · '):key==='pin'?[field('pin_title'),'Board '+field('pin_board'),field('pin_link')].join(' · '):key==='li'?'Public profile':key==='fb'?'Facebook Page':key==='tg'?'Telegram channel':''
  proof.querySelector('p').textContent=document.querySelector('[name='+key+']').value||'No caption'
  const due=document.querySelector('[name=due]').value
  proof.querySelector('small').textContent=(due?due.replace('T',' ')+' WAT':'Unscheduled')+(document.querySelector('#'+key+' label[for] small')?' · Manual handoff':'')
 }
 choose.onchange=showProof
 const checks=[...document.querySelectorAll('[name=to]')]
 const review=document.querySelector('#review')
 // Reuse a caption only for selected destinations that are still blank.
 const selectedFields=()=>checks.filter(c=>c.checked&&!c.disabled)
   .map(c=>document.getElementById('caption_'+c.value))
 const shortcuts=checks.map(c=>{
  const field=document.getElementById('caption_'+c.value)
  const button=document.createElement('button'),feedback=document.createElement('small')
  button.className='fillCaptions'
  button.type='button'
  button.textContent='Copy to empty captions'
  button.hidden=true
  feedback.setAttribute('role','status')
  field.after(button,feedback)
  field.addEventListener('input',refreshShortcuts)
  button.onclick=()=>{
   const blanks=selectedFields().filter(f=>!f.value.trim())
   if(!field.value.trim()||!blanks.length)return
   for(const f of blanks){
    f.value=field.value
    f.dispatchEvent(new Event('input',{bubbles:true}))
   }
   feedback.textContent='Copied to '+blanks.length+' empty caption'+(blanks.length===1?'':'s')+'. Review each before saving.'
  }
  return {button,field,feedback}
 })
 function refreshShortcuts(){
  const empty=selectedFields().some(f=>!f.value.trim())
  for(const {button,field,feedback} of shortcuts){
   button.hidden=!empty||!field.value.trim()
   feedback.textContent=''
  }
 }
 function destinations(){
  refreshShortcuts()
  const enabled=checks.filter(el=>el.checked&&!el.disabled)
  document.querySelector('#count').textContent=enabled.length+' selected'
  review.disabled=!enabled.length
  choose.replaceChildren(...enabled.map(el=>new Option(el.parentElement.textContent.trim(),el.value)))
 }
 checks.forEach(el=>el.addEventListener('change',destinations))
 destinations()
 review.onclick=()=>{showProof();proof.showModal()}
 proof.onclose=()=>proof.querySelector('#sample').replaceChildren()
 function route(){
  const id=location.hash.slice(1)
  const tab=(!id||id==='home')?'home':id.startsWith('inbox')?'inbox':id==='overview'?'overview':(id==='connections'||id==='agent')?id:id==='queue'||id.startsWith('post')?'queue':'composer'
  document.body.dataset.tab=tab
  if(tab==="overview")document.dispatchEvent(new Event("overview"))
  document.querySelectorAll('nav a').forEach(a=>{
   if(a.hash==='#'+tab)a.setAttribute('aria-current','location')
   else a.removeAttribute('aria-current')
  })
  if(id.startsWith('post')){
   const post=document.getElementById(id)
   if(post){
    resetFilters()
    if(post.dataset.active==='no')statusSelect.value='past'
    draw()
    post.scrollIntoView({block:'nearest'})
   }
  }else window.scrollTo(0,0)
 }
 window.addEventListener('hashchange',route)

 document.addEventListener('submit',e=>{
  if(e.target.matches('form[action$="/cancel"],form[action^="/disconnect/"],form[action^="/stop/"]')&&!confirm(e.submitter.textContent.trim()+'?'))e.preventDefault()
 })
 const entries=document.querySelector('#entries')
 const statusSelect=document.querySelector('#status'), platform=document.querySelector('#platform')
 const useDate=document.querySelector('#useDate')
 useDate.onclick=()=>{
  const due=document.querySelector('[name=due]')
  const time=due.value.slice(11)||'12:00'
  due.value=selected+'T'+time
  location.hash='composer'
  requestAnimationFrame(()=>{due.scrollIntoView({block:'center'});due.focus({preventScroll:true})})
 }
 const days=document.querySelector('#days'), results=document.querySelector('#results')
 const dayMs=86400000
 const iso=d=>new Date(d).toISOString().slice(0,10)
 const today=()=>Date.parse(new Intl.DateTimeFormat('sv-SE',{timeZone:'Africa/Lagos'}).format(new Date()))
 for(const preset of document.querySelectorAll('[data-tomorrow]'))preset.onclick=()=>{
  const due=document.querySelector('[name=due]')
  due.value=iso(today()+dayMs)+'T'+preset.dataset.tomorrow
  due.dispatchEvent(new Event('change',{bubbles:true}))
 }
 const monday=d=>d-((new Date(d).getUTCDay()+6)%7)*dayMs
 const label=(d,options)=>new Date(d).toLocaleDateString('en-GB',{...options,timeZone:'UTC'})
 let start=monday(today()), selected=''
 function resetFilters(){
  statusSelect.value=platform.value=selected=''
  start=monday(today())
 }
 function draw(){
  const counts={}
  let shown=0
  for(const article of entries.querySelectorAll('article')){
   const day=article.dataset.day
   const filter=statusSelect.value
   const match=(article.dataset.active==='no')===(filter==='past')&&
    [...article.querySelectorAll('.result')].some(({dataset:j})=>
     (!platform.value||j.platform===platform.value)&&
     (!filter||filter==='past'||filter===j.state||(filter==='attention'&&['review','failed','manual','reconnect'].includes(j.state))))
   if(match&&day)counts[day]=(counts[day]||0)+1
   article.hidden=!match||!!selected&&day!==selected
   if(!article.hidden)shown++
  }
  const end=start+6*dayMs
  document.querySelector('.period strong').textContent=label(start,{day:'numeric',month:'short'})+' – '+label(end,{day:'numeric',month:'short',year:'numeric'})
  days.replaceChildren()
  for(let i=0;i<7;i++){
   const d=start+i*dayMs,key=iso(d),count=counts[key]||0
   const button=document.createElement('button')
   button.type='button'
   button.setAttribute('aria-label',label(d,{dateStyle:'full'})+', '+count+' posts')
   button.setAttribute('aria-pressed',selected===key)
   if(d===today())button.classList.add('today')
   button.innerHTML='<span>'+label(d,{weekday:'short'})+'</span><strong>'+new Date(d).getUTCDate()+'</strong><i>'+('•'.repeat(Math.min(3,count)))+'</i>'
   button.onclick=()=>{selected=selected===key?'':key;draw();days.children[i].focus({preventScroll:true})}
   days.append(button)
  }
  useDate.hidden=!selected||Date.parse(selected)<today()
  useDate.textContent=document.querySelector('[name=due]').value?'Change post date':'Use date'
  const scope=selected?label(Date.parse(selected),{day:'numeric',month:'short'}):'All dates'
  results.textContent=scope+' · '+shown+(shown===1?' post':' posts')
  if(!shown)results.textContent+=entries.querySelector('article')?' · Try another filter.':' · Save a draft to start planning.'
 }
 document.querySelector('#reset').onclick=()=>{resetFilters();draw()}
 document.querySelector('#today').onclick=()=>{start=monday(today());selected=iso(today());draw()}
 for(const [id,dir] of [['prev',-1],['next',1]])document.getElementById(id).onclick=()=>{start+=dir*7*dayMs;selected=iso(start);draw()}
 document.querySelectorAll('[data-filter]').forEach(a=>a.onclick=()=>{
  resetFilters()
  statusSelect.value=a.dataset.filter
  draw()
 })
 platform.onchange=statusSelect.onchange=draw
 draw()
 route()
 document.querySelector('[name=due]').addEventListener('change',draw)
 const refresh=document.querySelector('#refresh')
 async function reload(){
  if(entries.contains(document.activeElement)||entries.querySelector('[name=link]')?.value)return
  try{
   const response=await fetch('/')
   if(response.redirected||!response.ok)throw Error()
   const updated=new DOMParser().parseFromString(await response.text(),'text/html').querySelector('#entries')
   if(!entries.contains(document.activeElement)&&![...entries.querySelectorAll('[name=link]')].some(el=>el.value)&&updated.innerHTML!==entries.innerHTML){
    entries.replaceChildren(...updated.childNodes)
    document.dispatchEvent(new Event("overview"))
    draw()
   }
   refresh.textContent='Updated ✓'
   setTimeout(()=>refresh.textContent='Refresh',1500)
  }catch{refresh.textContent='Retry ↻'}
 }
 refresh.onclick=reload
 setInterval(()=>{if(!document.hidden&&!proof.open)reload()},20000)
}
document.addEventListener('click',async e=>{
 const button=e.target.closest('.copy')
 if(!button)return
 try{
  await navigator.clipboard.writeText(button.parentNode.querySelector('p').textContent)
  button.textContent='Copied'
 }catch{button.textContent='Select caption to copy'}
})
if(fileInput){
 const drop=fileInput.closest('.drop')
 for(const event of ['dragenter','dragleave','drop']){
  fileInput.addEventListener(event,()=>drop.classList.toggle('drag',event==='dragenter'))
 }
}

const issue=document.querySelector('#issue')
if(issue){
 const dialog=document.querySelector('#keyDialog'), key=dialog.querySelector('input')
 const copy=async (button,text)=>{
  try{await navigator.clipboard.writeText(text);button.textContent='Copied'}
  catch{button.textContent='Select text';if(!dialog.open)getSelection().selectAllChildren(document.querySelector('.endpoint code'));if(dialog.open){key.type='text';key.select()}}
 }
 document.querySelector('#copyUrl').onclick=e=>copy(e.target,document.querySelector('.endpoint code').textContent)
 document.querySelector('#copyKey').onclick=e=>copy(e.target,key.value)
 document.querySelector('#doneKey').onclick=()=>dialog.close()
 dialog.onclose=()=>{key.value='';location.reload()}
 document.querySelector('#checkAgent').onclick=e=>{e.preventDefault();location.reload()}
 issue.onsubmit=async e=>{
  e.preventDefault()
  if(!confirm('Issue '+(issue.elements.scope.value==='schedule'?'scheduling and reminder':'reminder-only')+' access? This revokes any previous key.'))return
  const button=issue.querySelector('button')
  button.disabled=true
  try{
   const response=await fetch(issue.action,{method:'POST',body:new FormData(issue)})
   if(!response.ok)throw Error()
   key.value=(await response.json()).token
   dialog.showModal()
  }catch{issue.querySelector('[role=status]').textContent='Could not retrieve a key. Refresh and try again.'}
  finally{button.disabled=false}
 }
}
