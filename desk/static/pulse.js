if(document.getElementById('overview')){
 const get=id=>document.getElementById(id)
 const range=get('range'),keys=[...get('key').children],slices=[...document.querySelectorAll('.slice')]
 const motion=matchMedia('(prefers-reduced-motion: reduce)')
 const day=86400000,iso=t=>new Date(t).toISOString().slice(0,10)
 const date=(t,opts)=>new Date(t).toLocaleDateString('en-GB',{timeZone:'UTC',...opts})
 const short=t=>date(t,{day:'numeric',month:'short'})
 const frames=new WeakMap()
 function count(node,value){
  cancelAnimationFrame(frames.get(node))
  const from=Number(node.textContent), start=performance.now()
  function step(t){
   const k=motion.matches||document.body.dataset.motion==='quiet'?1:Math.min(1,Math.max(0,(t-start)/750))
   node.textContent=Math.round(from+(value-from)*(1-(1-k)**3))
   if(k<1)frames.set(node,requestAnimationFrame(step))
  }
  step(start)
 }
 let filter=''
 function summary(){
  if(document.body.dataset.tab!=='overview')return
  const today=Date.parse(new Intl.DateTimeFormat('sv-SE',{timeZone:'Africa/Lagos'}).format(new Date()))
  const size=Math.abs(Number(range.value)),future=Number(range.value)<0
  const first=today-(future?0:size-1)*day
  const posts=[...document.querySelectorAll('#entries article')].map(el=>({
   el,date:Date.parse(el.dataset.day),jobs:[...el.querySelectorAll('.result')]
  }))
  const values=Array(size).fill(0), totals=Object.fromEntries(keys.map(k=>[k.dataset.key,0]))
  let previous=0
  for(const post of posts){
   const index=(post.date-first)/day
   for(const {dataset:j} of post.jobs){
    if(future?j.state!=='scheduled':j.state!=='published'&&!(j.state==='linking'&&['ig','threads','x'].includes(j.platform)))continue
    if(index>=0&&index<size){
     totals[j.platform]++
     if(!filter||filter===j.platform)values[index]++
    }else if(index<0&&index>=-size&&(!filter||filter===j.platform))previous++
   }
  }
  const total=Object.values(totals).reduce((a,b)=>a+b,0),n=values.reduce((a,b)=>a+b,0)
  count(get('volume'),n)
  count(get('aggregate'),total)
  get('metric').textContent=(filter?keys.find(k=>k.dataset.key===filter).getAttribute('aria-label')+' · ':'')+(future?'Scheduled':'Published')
  get('delta').textContent=future?'Including today':(n>previous?'+':'')+(n-previous)+' vs prior '+size+' days'
  get('interval').textContent=short(first)+' – '+short(first+(size-1)*day)
  get('all').hidden=!filter
  let offset=0
  keys.forEach((key,i)=>{
   const p=key.dataset.key,v=totals[p],part=total?100*v/total:0
   count(key.querySelector('b'),v)
   key.setAttribute('aria-pressed',String(p===filter))
   slices[i].setAttribute('stroke-dasharray',Math.max(0,part-Math.min(1.1,part*.15))+' 100')
   slices[i].setAttribute('stroke-dashoffset',-offset)
   slices[i].classList.toggle('muted',!!filter&&filter!==p)
   offset+=part
  })
  const peak=Math.max(...values,1)
  const plot=get('plot'),axis=get('axis')
  plot.dataset.empty=n?'':filter?'No deliveries for this channel':future?'Nothing scheduled for this week':'Published posts will appear here'
  plot.replaceChildren()
  axis.replaceChildren()
  plot.classList.toggle('dense',size>7)
  const point=get('point')
  point.textContent=n?'Peak · '+peak:'No deliveries'
  values.forEach((v,i)=>{
   const t=first+i*day,button=document.createElement('button'),bar=document.createElement('i')
   const desc=short(t)+' · '+v+(v===1?' delivery':' deliveries')
   button.setAttribute('aria-label',desc)
   button.className=v===peak?'peak':''
   if(!v)button.className='zero'
   bar.style.height=v?Math.max(2,100*v/peak)+'%':'2px'
   bar.style.animationDelay=(i*280/size)+'ms'
   button.append(bar)
   const inspect=()=>{
    plot.querySelector('.picked')?.classList.remove('picked')
    button.classList.add('picked')
    point.textContent=desc
   }
   button.onfocus=button.onpointerenter=button.onclick=inspect
   plot.append(button)
   if(size===7||i%4===0){
    const tag=document.createElement('span')
    tag.textContent=size===7?date(t,{weekday:'short'}):date(t,{day:'numeric',month:'short'})
    axis.append(tag)
   }
  })
  const match=(post,type)=>post.jobs.some(j=>type==='attention'?['failed','manual','review','reconnect','late'].includes(j.dataset.state):type===j.dataset.state)
  for(const stat of document.querySelectorAll('.stat'))count(stat.querySelector('b'),posts.filter(p=>match(p,stat.dataset.filter)).length)
  const list=get('upcoming')
  list.replaceChildren()
  for(const {jobs,el,date:t} of posts.filter(p=>match(p,'scheduled')).slice(0,3)){
   const items=jobs.filter(j=>j.dataset.state==='scheduled')
   const a=document.createElement('a'),time=document.createElement('time'),caption=document.createElement('span'),icons=document.createElement('div')
   a.href='#'+el.id
   time.textContent=short(t)+' · '+el.querySelector('h2').textContent.split(' ')[0]
   caption.textContent=items[0].querySelector('p').textContent||'Media post'
   for(const item of items)icons.append(item.querySelector('svg').cloneNode(true))
   a.append(time,caption,icons)
   list.append(a)
  }
  if(!list.children.length)list.textContent='No scheduled posts. Save a draft and confirm its time in Planner.'
 }
 keys.forEach(key=>{
  key.setAttribute('aria-label',key.firstElementChild.nextElementSibling.nextSibling.textContent.trim())
  key.onclick=()=>{filter=filter===key.dataset.key?'':key.dataset.key;summary()}
 })
 get('all').onclick=()=>{filter='';summary()}
 range.onchange=summary
 document.addEventListener('overview',summary)
 requestAnimationFrame(()=>requestAnimationFrame(summary))
}
