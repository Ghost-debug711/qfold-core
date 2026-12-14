// All homepage interaction is local. Owner actions stay in the authenticated app.
;(()=>{
 const page=document.getElementById('welcome')
 if(!page)return
 const $=s=>page.querySelector(s),all=s=>[...page.querySelectorAll(s)]
 const scene=document.getElementById('story'),body=document.body
 const reduce=matchMedia('(prefers-reduced-motion: reduce)')
 const active=()=>body.dataset.tab==='home'&&!body.classList.contains('touring')
 const clamp=x=>Math.max(0,Math.min(1,x))
 const smooth=x=>clamp(x)**2*(3-2*clamp(x))
 const set=(k,v)=>scene.style.setProperty('--'+k,v)
 const press=(s,b)=>all(s).forEach(el=>el.setAttribute('aria-pressed',String(el===b)))
 const restart=node=>{if(!reduce.matches){node.getAnimations({subtree:true}).forEach(a=>{if(a.animationName==='qraise'){a.cancel();a.play()}})}}
 const menu=$('.qmenu'),links=$('#qlinks')
 const menuState=open=>{menu.setAttribute('aria-expanded',String(open));links.classList.toggle('open',open)}
 menu.onclick=()=>menuState(!links.classList.contains('open'))
 document.addEventListener('click',ev=>{if(!ev.target.closest('.qbar'))menuState(false)})
 for(const btn of all('[data-jump]'))btn.onclick=()=>{
  menuState(false)
  const section=$('#q-'+btn.dataset.jump)
  section.scrollIntoView({behavior:reduce.matches?'instant':'smooth',block:'start'})
  section.tabIndex=-1;section.focus({preventScroll:true})
 }
 let raf,returnY=0
 function paint(){
  raf=null
  if(!active())return
  const max=Math.max(1,page.scrollHeight-innerHeight)
  const p=clamp(scrollY/max),z=clamp(scrollY/innerHeight),night=document.documentElement.dataset.theme==='dark'
  set('p',p);set('fall',smooth(z*.66+p));set('stars',night?1:smooth((p-.34)/.43))
  set('deep',night?1:smooth((p-.22)/.66));set('dusk',smooth(z*.92))
  set('camera',reduce.matches?0:z*(1-smooth(p/.48))*.27)
  set('pan',0);set('finish',smooth((p-.87)/.12));set('headline',1-smooth(p/.75))
 }
 function schedule(){if(!raf)raf=requestAnimationFrame(paint)}
 window.addEventListener('scroll',schedule,{passive:true})
 window.addEventListener('resize',schedule)
 new MutationObserver(schedule).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']})
 new ResizeObserver(schedule).observe(page)
 paint()
 const appear=new IntersectionObserver(entries=>entries.forEach(e=>{
  if(e.isIntersecting){e.target.classList.add('visible');appear.unobserve(e.target)}
 }),{rootMargin:'0px 0px -3% 0px'})
 all('.qwrap').forEach(el=>{el.classList.add('qcome');appear.observe(el);el.addEventListener('focusin',()=>el.classList.add('visible'))})
 // Compose, review and simulate one sample without touching private media.
 const copy=$('#qcopy'),time=$('#qtime'),notice=$('.qnotice')
 const seed=[copy.value,'Lagos, would you spend ₦6,000 on a latte or make this at home?','My two-ingredient iced latte. Try it with oat milk too! #CoffeeTok']
 let caps=seed.slice(),feed=0,saved=false,scheduled=false,problem=false
 function inform(text,bad=false){notice.textContent=text;notice.classList.toggle('bad',bad)}
 function count(i){return i===1?new TextEncoder().encode(caps[i]).length:Array.from(caps[i]).length}
 function ready(){
  const invalid=caps.findIndex((c,i)=>count(i)>(i===1?500:2200)||i===1&&(c.match(/https?:\/\/\S+/gi)||[]).length>5)
  if(invalid>=0){showFeed(invalid);inform('Check the '+(invalid===1?'Threads caption. Use up to 500 bytes and five links.':(invalid===2?'TikTok':'Instagram')+' caption. Use up to 2,200 characters.'),true);return false}
  if(!time.value){inform('Select a Lagos time for the sample post.',true);time.focus();return false}
  return true
 }
 function update(){
  $('#qcount').textContent=count(feed)+(feed===1?' / 500 bytes':' / 2,200')
  $('#qcaption').textContent=caps[feed]||'Video without a caption'
  $('#qlabel').textContent=['Instagram','Threads','TikTok'][feed]+' caption'
  $('#qmanual').textContent=caps[2]||'No caption added'
  $('#qfirst').textContent=caps[feed]
  $('#qgrab').disabled=!caps[2].trim()
  $('#qcopyinfo').textContent='Try the sample file. Nothing posts from this page.'
  $('#qposttype').textContent=['Instagram Reel','Threads video','TikTok handoff'][feed]
  press('[data-hero]',all('[data-hero]')[feed])
  for(const el of all('[data-preview]'))el.hidden=Number(el.dataset.preview)!==feed
 }
 function showFeed(i){
  feed=i;copy.value=caps[i];press('[data-feed]',all('[data-feed]')[i]);update()
 }
 all('[data-feed]').forEach((b,i)=>b.onclick=()=>showFeed(i))
 copy.oninput=()=>{caps[feed]=copy.value;saved=false;update();inform('Editing a sample. No account is connected.')}
 function stamp(){
  const [hr,min]=time.value.split(':').map(Number)
  const value=time.value?(hr%12||12)+':'+String(min).padStart(2,'0')+(hr<12?' AM':' PM'):'Time pending'
  $('#qhour').textContent=$('#qhandofftime').textContent=value
  all('[data-clock]').forEach(el=>el.textContent=value+' WAT')
 }
 time.oninput=()=>{saved=false;stamp()}
 function stage(i){
  press('[data-stage]',all('[data-stage]')[i])
  all('.qstep').forEach((el,n)=>el.hidden=n!==i)
 }
 function compose(){
  stage(0)
  inform(scheduled?'Save your changes to replace the sample schedule with a draft.':'Sample content only. Nothing will be sent.')
 }
 function reviewDraft(){
  if(!ready()){stage(0);return}
  stage(1)
  stamp()
  $('#qreview').textContent=scheduled?'Two automatic posts and one manual handoff are queued.':'Check each caption before confirming. TikTok needs a final tap in its app.'
  $('#qconfirm').textContent=scheduled?'Simulate delivery':'Confirm schedule'
  inform(scheduled?'Scheduled in this demo only.':'Draft saved locally for this session. Nothing is queued.')
 }
 function result(){
  stage(2)
  const label=$('#qresult')
  label.textContent=problem?'Reconnect':'Published'
  label.style.color=problem?'var(--qaccent)':''
  $('#qerror').textContent=problem?'Restore sample':'Simulate expiry'
  inform(problem?'Reconnect Threads in Accounts. Instagram is already published.':'Simulated results only. No live post was created.',problem)
 }
 $('#qsave').onclick=()=>{if(ready()){saved=true;scheduled=false;problem=false;reviewDraft()}}
 $('#qconfirm').onclick=()=>{
  if(scheduled){result();return}
  scheduled=true;reviewDraft()
 }
 all('[data-peek]').forEach((b,i)=>b.onclick=()=>{showFeed(i);if(innerWidth<=760)$('.qpreview').scrollIntoView({block:'nearest'})})
 $('#qedit').onclick=()=>{compose();copy.focus({preventScroll:true})}
 $('#qerror').onclick=()=>{problem=!problem;result()}
 $('#qreset').onclick=()=>{caps=seed.slice();time.value='20:00';stamp();saved=scheduled=problem=false;showFeed(0);compose()}
 all('[data-stage]').forEach((b,i)=>b.onclick=()=>{
  if(!i){compose();return}
  if(!saved){compose();inform('Save your draft first to see it in Planner.',true);return}
  if(i===1||!scheduled){reviewDraft();if(i===2)inform('Confirm the sample schedule first.',true);return}
  result()
 })
 showFeed(0)
 const feature=$('#qfeature'),play=$('#qplay'),bar=$('.qstoryline i')
 const toggle=()=>feature.paused?feature.play().catch(()=>{}):feature.pause()
 play.onclick=toggle
 feature.onplay=()=>{play.classList.add('playing');play.setAttribute('aria-label','Pause recipe')}
 feature.onpause=()=>{play.classList.remove('playing');play.setAttribute('aria-label','Play recipe')}
 feature.ontimeupdate=()=>bar.style.width=(100*feature.currentTime/(feature.duration||9))+'%'
 new IntersectionObserver(([entry])=>{if(!entry.isIntersecting)feature.pause()}).observe(feature)
 all('[data-hero]').forEach((b,i)=>b.onclick=()=>{
  showFeed(i)
  if(!reduce.matches)$('#qfirst').animate([{opacity:0,transform:'translateY(5px)'},{opacity:1,transform:'none'}],{duration:320})
 })
 $('#qgrab').onclick=async()=>{
  const report=$('#qcopyinfo')
  report.textContent='Copying…'
  try{
   await navigator.clipboard.writeText(caps[2])
   report.textContent='Caption copied. Save the clip and finish in TikTok.'
  }catch{
   getSelection().selectAllChildren($('#qmanual'))
   report.textContent='Caption selected. Use Copy on your device.'
  }
 }
 $('#qhandoff').onclick=()=>{
  showFeed(2)
  $('.qpacket').scrollIntoView({block:'center',behavior:reduce.matches?'instant':'smooth'})
  $('#qgrab').focus({preventScroll:true})
 }
 const record=document.getElementById('qrecord'),demo=record.querySelector('video')
 const cues=[[0,'Choose the video and three channels.'],[4,'Write a caption for each audience.'],[9.8,'Set Friday at 8 PM in Lagos.'],[12,'Review the draft and confirm.'],[15.8,'QFold queues three destinations.'],[18.4,'Time jump · Two simulated posts, one handoff.'],[22,'Copy the caption. Download the MP4.'],[25.4,'Finish in TikTok, then confirm in Planner.']]
 demo.ontimeupdate=()=>{record.querySelector('p').textContent=cues.filter(([start])=>demo.currentTime>=start).at(-1)[1]}
 all('[data-workflow]').forEach(b=>b.onclick=()=>{
  feature.pause();preview.pause();record.showModal();demo.currentTime=0;demo.ontimeupdate();demo.play().catch(()=>{})
 })
 record.querySelector('button').onclick=()=>record.close()
 record.onclose=()=>demo.pause()
 $('.qlength').textContent='0:27'
 const reel=document.getElementById('qcinema'),short=reel.querySelector('video'),preview=$('.qplayer video')
 let step=0,pauseTimer
 const chapters=all('[data-clip]'),videos=Array.from(scene.querySelectorAll('.chapter video'))
 function clip(i){
  clearTimeout(pauseTimer)
  step=i
  const v=videos[[0,1,2,3,4,6][i]] // The optional agent chapter has a separate section.
  chapters.forEach((b,k)=>b.setAttribute('aria-expanded',String(k===i)))
  preview.pause();preview.poster=v.poster;preview.src=v.getAttribute('src')
  preview.setAttribute('aria-label',v.getAttribute('aria-label'))
  $('.qplayer').scrollIntoView({block:'nearest',behavior:reduce.matches?'instant':'smooth'})
  preview.play().catch(()=>{})
 }
 chapters.forEach((b,i)=>b.onclick=()=>clip(i))
 $('#qnext').onclick=()=>clip((step+1)%chapters.length)
 // A queued exit notification can arrive after a new chapter was selected.
 // Recheck the current viewport before pausing during a scroll.
 new IntersectionObserver(entries=>{
  clearTimeout(pauseTimer)
  const last=entries[entries.length-1]
  if(!last.isIntersecting){
   pauseTimer=setTimeout(()=>{
    const box=preview.getBoundingClientRect()
    if(box.bottom<=0||box.top>=innerHeight||!active())preview.pause()
   },300)
  }else if(last.intersectionRatio>=.45&&active()&&!document.hidden&&!reduce.matches&&
            !preview.ended&&!document.querySelector('dialog[open]'))preview.play().catch(()=>{})
 },{threshold:[0,.45]}).observe(preview)
 const film=short.getAttribute('src')
 function screen(recipe){
  feature.pause();preview.pause()
  short.src=recipe?feature.getAttribute('src'):film
  short.poster=recipe?feature.poster:$('.qhandle img').src
  const title=recipe?'Coconut iced latte':'Creator Day'
  reel.querySelector('strong').textContent=title
  reel.setAttribute('aria-label',title)
  reel.showModal();short.currentTime=0;short.play().catch(()=>{})
 }
 $('[data-reel]').onclick=()=>screen(false)
 $('#qwatch').onclick=()=>screen(true)
 reel.querySelector('button').onclick=()=>reel.close()
 reel.onclose=()=>short.pause()
 all('[data-screen]').forEach(b=>b.onclick=()=>scene.querySelector('[data-format="'+b.dataset.screen+'"]').click())
 all('[data-lab]').forEach(b=>b.onclick=()=>scene.querySelector('[data-route="'+b.dataset.lab+'"]').click())
 $('[data-guided]').onclick=()=>{
  returnY=scrollY;preview.pause();body.classList.add('touring')
  const journey=scene.querySelector('.journey')
  journey.scrollTop=0
  requestAnimationFrame(()=>{scene.querySelector('.begin').click();scene.querySelector('[data-exit-tour]').focus()})
 }
 function leave(){
  if(!body.classList.contains('touring'))return
  scene.querySelector('.free').click()
  videos.forEach(v=>v.pause())
  body.classList.remove('touring');window.scrollTo(0,returnY);schedule()
  $('[data-guided]').focus({preventScroll:true})
 }
 scene.querySelector('[data-exit-tour]').onclick=leave
 document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!document.querySelector('dialog[open]')){menuState(false);leave()}
 })
 window.addEventListener('hashchange',()=>{leave();schedule()})
 document.addEventListener('visibilitychange',()=>{if(document.hidden){short.pause();demo.pause();feature.pause();preview.pause()}})
 for(const b of all('[data-network]'))b.onclick=()=>{
  press('[data-network]',b)
  all('[data-guide]').forEach(g=>g.hidden=g.dataset.guide!==b.dataset.network)
  if(innerWidth<=760)$('.qdescriptions').scrollIntoView({block:'nearest',behavior:reduce.matches?'instant':'smooth'})
 }
 const requests=[
  ['Schedule my latte video on Instagram and Threads for Friday at 8 PM Lagos time.','I checked draft #12. Instagram and Threads are queued for Friday at 8 PM WAT.','2 scheduled','Scheduling access · Prepare the media in Compose before asking your agent.'],
  ['Did both versions of the latte post go out?','Instagram is published. Threads needs a new connection. Open Accounts to reconnect it.','1 needs attention','Scheduling access · Results come from the status of each destination.'],
  ['Remind me when my TikTok video is ready.','Your 8 PM latte video is ready. Open Planner to download the video and copy your caption. Finish in TikTok.','Manual handoff','Reminder access · Configure a recurring check and notifications in your external agent.']
 ]
 function ask(i){
  press('[data-ask]',all('[data-ask]')[i])
  ;['.qbubble','.qanswer','.qreceipt span','.qchatfoot'].forEach((sel,n)=>$(sel).textContent=requests[i][n])
  restart($('#qdialogue'))
 }
 all('[data-ask]').forEach((b,i)=>b.onclick=()=>ask(i));ask(0)
 const alerts=[['Pip · New comment','“Can I use oat milk?” on your Instagram latte post.'],['Orbit · Agent activity','Your agent scheduled the oat latte Reel for Saturday at 10 AM.'],['Bloom · Published','Your Reel is live on Instagram. Check the post in Planner.']]
 function buddy(i){
  press('[data-buddy]',all('[data-buddy]')[i])
  $('.qalert strong').textContent=alerts[i][0];$('.qalert p').textContent=alerts[i][1];restart($('.qalert'))
 }
 all('[data-buddy]').forEach((b,i)=>b.onclick=()=>buddy(i));buddy(0)
})()
