// The same seeded terrain at two exposures, drawn only when the viewport changes.
function paintValley(root){
 let width=0,height=0,resizeTimer
 const draw=()=>{
  if(!root.clientWidth||!root.clientHeight)return
  if(width===root.clientWidth && Math.abs(height-root.clientHeight)<90)return
  width=root.clientWidth;height=root.clientHeight
  const scale=Math.min(2,devicePixelRatio*1.25,2100/width,1950/height)
  const W=Math.ceil(width*scale),H=Math.ceil(height*scale),thin=W<H
  let seed
  const rand=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)/4294967296)
  function canvas(name){
   const c=root.querySelector('.'+name);c.width=W;c.height=H
   return c.getContext('2d')
  }
  function grad(c,y,h,colors){
   const g=c.createLinearGradient(0,y,0,h)
   colors.forEach((s,i)=>g.addColorStop(i/(colors.length-1),s))
   return g
  }
  function glow(c,x,y,r,col){
   const g=c.createRadialGradient(x,y,0,x,y,r)
   g.addColorStop(0,col);g.addColorStop(1,col.slice(0,7)+'00')
   c.fillStyle=g;c.fillRect(x-r,y-r,2*r,2*r)
  }
  function pine(c,x,y,h,color){
   const spread=(.1+rand()*.095)*h
   c.fillStyle=color
   c.beginPath()
   c.moveTo(x,y-h)
   const count=h>100?26:h>30?12:5
   for(let side of [-1,1]){
    const lean=rand()*.033
    for(let i=0;i<count;i++){
     const a=(side===-1?i+1:count-i)/count
     const v=y-h+a*h*.89
     const u=x+side*spread*Math.pow(a,.8)*(.57+.5*rand())+h*lean*(1-a)
     c.lineTo(x+(u-x)*.34,v-h*.067)
     if(h>55)c.lineTo(u+(x-u)*.28,v-h*.015)
     c.lineTo(u,v+h*(rand()-.32)*.076)
     c.lineTo(x+(u-x)*.65,v)
     c.lineTo(x+(u-x)*.75,v+h*.035)
    }
    if(side===-1){c.lineTo(x-h*.012,y+.03*h);c.lineTo(x+h*.012,y+.03*h)}
   }
   c.fill()
  }
  function ridge(points,amount){
   let ys=new Float32Array(W+1)
   function section(a,b,x,y,d){
    if(b-a<=1){ys[a]=x;ys[b]=y;return}
    const m=(a+b)>>1,z=(x+y)*.5+(rand()-.5)*d
    section(a,m,x,z,d*.62);section(m,b,z,y,d*.62)
   }
   let len=points.length-1
   for(let i=0;i<len;i++)section(Math.round(W*i/len),Math.round(W*(i+1)/len),points[i]*H/100,points[i+1]*H/100,amount*H)
   return ys
  }
  function fill(c,ys,color){
   c.fillStyle=color;c.beginPath();c.moveTo(0,H)
   for(let i=0;i<=W;i++)c.lineTo(i,ys[i])
   c.lineTo(W,H);c.fill()
  }
  seed=33
  const stars=canvas('constellations')
  for(let i=0;i<Math.round(W*H/1350);i++){
   const x=rand()*W,y=rand()*H*.73,r=Math.pow(rand(),6)*scale+.32
   stars.globalAlpha=.28+rand()*.67;stars.fillStyle=i%4?'#ffefdc':'#c7d8ff'
   stars.beginPath();stars.arc(x,y,r,0,7);stars.fill()
   if(r>scale && i%4===1)glow(stars,x,y,r*5,'#f5dbff70')
  }
  stars.globalAlpha=1
  // Broad ribbons of sunlit vapor. Fine noise is generated on a small tile.
  const vapor=canvas('vapor')
  for(let i=0;i<190;i++){
   let x=rand()*W,y=rand()*.54*H
   vapor.save();vapor.translate(x,y);vapor.rotate(-.035);vapor.scale(1,.018+rand()*.08)
   glow(vapor,0,0,W*(.03+rand()*.37),i%4?'#fff8df38':'#ba574720')
   vapor.restore()
  }
  const grit=root.querySelector('.grit')
  grit.width=grit.height=180
  const gc=grit.getContext('2d'),gd=gc.createImageData(180,180)
  for(let i=0;i<gd.data.length;i+=4){gd.data[i]=gd.data[i+1]=gd.data[i+2]=rand()*255;gd.data[i+3]=255}
  gc.putImageData(gd,0,0)
  const grain=canvas('texture')
  grain.fillStyle=grain.createPattern(grit,'repeat')
  grain.fillRect(0,0,W,H)
  const sunX=(thin?.74:.715)*W,lake=H*.754
  for(let night of [false,true]){
   seed=443
   const c=canvas(night?'lateRange':'earlyRange')
   const colors=night?['#505072','#373958','#292e4d','#232641','#181d34','#121832']:['#f7ad76','#df785c','#ad5360','#773657','#482945','#30203a']
   const profiles=[
    [54,56,61,59,62,65,61,64,66,61,58,60,54,51,56,49,46],
    [49,53,57,51,58,61,64,68,65,67,64,65,61,59,51,55,48],
    [56,60,57,61,62,66,68,65,68,72,70,68,64,65,58,56,61],
    [58,64,62,65,68,72,73,71,73,76,74,72,68,69,65,58,52],
    [61,64,69,68,72,73,74,76,78,79,77,74,73,72,70,68,64],
    [66,68,72,74,75,77,79,80,85,82,80,79,76,74,72,70,69]
   ]
   profiles.forEach((p,n)=>{
    const ys=ridge(p.map((v,i)=>thin&&n<3?v+3: v),n<3?.066:.023)
    const color=colors[n]
    fill(c,ys,grad(c,Math.min(...p)*.01*H,lake+10,[color,night?'#383354':'#ffba83']))
    if(n<3){
     c.save()
     c.clip()
     for(let x=0;x<W;x+=2+Math.floor(rand()*12)){
      let size=H*(.02+.10*rand())
      c.fillStyle=x>sunX?(night?'#bdb5e511':'#ffe59630'):'#321e4818'
      c.beginPath();c.moveTo(x,ys[x])
      for(let j=x;j<Math.min(x+size*.33,W);j+=2)c.lineTo(j,ys[j])
      c.lineTo(x+size*(x>sunX?-.67:.54),ys[x]+size)
      c.lineTo(x-size*.1,ys[x]+size*.45);c.fill()
     }
     c.restore()
    }else{
     for(let x=0;x<W;x+=Math.ceil(rand()*2))pine(c,x,ys[x]+1,(.002+rand()*.009)*(n-2)*H,color)
    }
    if(!night){
     c.save();c.clip()
     glow(c,sunX,H*.606,H*.32,'#ffca76b0');c.restore()
    }
   })
   // Reflect the distant shore and break up its silhouette with horizontal ripples.
   const water=grad(c,lake,H,[night?'#8c6793':'#ffe4a5',night?'#51466e':'#f69c70',night?'#28334f':'#af5473'])
   c.fillStyle=water;c.fillRect(0,lake,W,H-lake)
   c.save();c.beginPath();c.rect(0,lake,W,H-lake);c.clip()
   glow(c,sunX,lake,H*.23,night?'#e8d9fa38':'#fff7bcbf')
   for(let i=0;i<W*1.8;i++){
    let t=rand(),x=rand()*W,y=lake+t*t*.25*H
    c.fillStyle=rand()>.55?'#32254524':'#fff7e420'
    c.fillRect(x,y,rand()*W*.055,rand()*1.4)
   }
   for(let i=0;i<490;i++){
    let t=rand(),x=sunX+(rand()+rand()+rand()-1.5)*H*(.018+t*.09)
    c.fillStyle=night?'#fff7dc28':'#fff8cfa0'
    c.fillRect(x,lake+t*.22*H,(rand()*.03+.003)*W,rand()*1.9)
   }
   c.restore()
   const shore=night?['#1e2036','#101629','#0c1021']:['#5e304e','#40223d','#201931']
   for(let i=0;i<3;i++){
    let a=[.46,.27,.16][i],b=[.82,.87,.90][i],y=[.77,.807,.87][i]
    for(let side=0;side<2;side++){
     const length=side?1-b:a
     const edge=ridge([y*100-11,y*100-9,y*100-6,y*100-7,y*100-4,y*100-2,y*100],.021)
     c.save()
     if(side){c.translate(W,0);c.scale(-1,1)}
     c.beginPath();c.moveTo(0,y*H)
     for(let x=0;x<W*length;x++)c.lineTo(x,edge[Math.floor(x/length)])
     c.lineTo(W*length,y*H);c.fillStyle=shore[i];c.fill()
     for(let x=0;x<W*length;x+=2){
      let t=x/(W*length)
      pine(c,x,edge[Math.floor(t*W)]+2,(.008+.022*rand())*(i+1)*H*(1-t*.86),shore[i])
      const light=rand()<.042
      if(light){
       let yy=y*H-3-rand()*9
       if(!night)continue
       glow(c,x,yy,6,'#ffbd5aa0');c.fillStyle='#ffd593';c.fillRect(x,yy,1.8,1.5)
      }
     }
     c.restore()
    }
   }
  }
  const near=canvas('forest')
  seed=292
  for(let n=0;n<3;n++){
   const col=['#211b30','#161526','#0e101b'][n]
   const y=ridge([74,79,80,84,85,90,90,93,94,95,93,90,87,84,80,79,75].map(v=>v+n*4),.037)
   fill(near,y,col)
   for(let x=0;x<W;){
    let h=H*(.009+rand()*.048)*(n+1)*(.28+Math.pow(Math.abs(x/W-.5)*2,2)*1.3)
    pine(near,x,y[x]+h*.1,h,col)
    x+=Math.ceil(h*.06)
   }
  }
  for(let [x,h] of [[.018,.42],[.061,.28],[.101,.22],[.132,.17],[.855,.17],[.92,.27],[.96,.31],[.995,.48]]){
   pine(near,x*W,(.9+Math.min(x,1-x)*.25)*H,h*(thin?.65:1),'#0e101b')
  }
  const bluff=canvas('bluff')
  seed=911
  const crest=ridge([89,85,83,78,76,73,70,69,68,68,67,66,67,69,70,74,80],.026)
  fill(bluff,crest,'#111524')
  for(let x=0;x<W;x+=2)pine(bluff,x,crest[x]+2,H*(.006+rand()*.035*Math.abs(x/W-.5)*2),'#111524')
  for(let x=0;x<W;x+=4)pine(bluff,x,crest[x]+H*(.055+rand()*.048),H*(.03+rand()*.05),'#090e1b')
 }
 draw()
 new ResizeObserver(()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(draw,80)}).observe(root)
}

const story=document.querySelector('#story')
if(story){
 const local=css=>story.querySelector(css)
 const reduce=matchMedia('(prefers-reduced-motion: reduce)')
 const journey=local('.journey'),stops=[...journey.children],last=stops.length-1
 const help=document.querySelector('#answers'),lab=local('#sandbox'),select=local('#labStep')
 const clamp=x=>Math.max(0,Math.min(x,1))
 const smooth=x=>clamp(x)**2*(3-2*clamp(x))
 const set=(k,v)=>story.style.setProperty('--'+k,v)
 const film=()=>stops[active]?.querySelector('video')
 let active=-1,auto=false,travel=0,raf=0,timer=0,resume=false
 const covered=()=>!journey.clientHeight||document.hidden||!!document.querySelector('dialog[open]')
 function play(v=film()){
  if(!v||covered())return
  v.muted=true
  v.play().catch(err=>{
   if(v!==film()||err.name==='AbortError')return
   guided(false)
   v.parentElement.querySelector(v.error?'.openClip':'.startClip').hidden=false
  })
 }
 function guided(on){
  auto=on
  story.classList.toggle('guided',on)
  journey.classList.toggle('guiding',on)
  clearTimeout(timer)
 }
 function holdPage(){
  clearTimeout(timer)
  if(auto&&!covered()&&(active===1||active===last-1))timer=setTimeout(()=>go(active+1,true),active===1?4700:5200)
 }
 function change(index){
  const old=film()
  if(old)old.pause()
  active=index
  story.dataset.scene=index===0?'start':index===last?'end':index===1?'routes':index===last-1?'devices':'demo'
  story.dataset.page=index
  const v=film()
  if(v){
   if(!v.readyState)v.load()
   else v.currentTime=0
   if(auto||!reduce.matches)play(v)
   else v.parentElement.querySelector('.startClip').hidden=false
  }
  holdPage()
  if(active===last)guided(false)
  const next=stops[index+1]?.querySelector('video')
  if(next&&!next.readyState)next.preload='auto'
 }
 function render(){
  raf=0
  if(!journey.clientHeight){film()?.pause();clearTimeout(timer);return}
  const t=clamp(journey.scrollTop/(journey.scrollHeight-journey.clientHeight))*last
  const index=Math.round(t)
  if(!travel&&index!==active)change(index)
  const v=film()
  const drift=auto&&!reduce.matches&&v?.duration?clamp(v.currentTime/v.duration)*.48*clamp(1-Math.abs(t-active)):0
  const k=reduce.matches?index:t
  const p=(k+drift)/last
  const camera=smooth(k)*smooth(last-k)
  set('p',p)
  set('camera',camera)
  set('lift',smooth(k-1)*smooth(last-k))
  set('pan',camera*Math.cos(k*.72-1.5))
  set('dusk',smooth(p/.55))
  set('deep',smooth((p-.37)/.57))
  set('fall',smooth(p/.58))
  set('stars',smooth((p-.36)/.48))
  set('headline',1-smooth(k))
  set('finish',smooth(k-last+1))
  set('shift',Math.max(-1,Math.min(1,1-k)))
  story.classList.toggle('evening',p>.43)
  stops.forEach((el,i)=>el.style.setProperty('--pass',reduce.matches?0:Math.max(-1,Math.min(1,i-t))))
 }
 function update(){if(!raf)raf=requestAnimationFrame(render)}
 function free(){
  cancelAnimationFrame(travel);travel=0
  guided(false)
  journey.classList.remove('travelling')
  update()
 }
 function go(n,run=false){
  free()
  guided(run)
  const goal=Math.min(last,Math.max(0,n))
  const from=journey.scrollTop,top=stops[goal].offsetTop
  const start=performance.now(),duration=reduce.matches?0:Math.min(1800,880+Math.abs(top-from)/journey.clientHeight*140)
  journey.classList.add('travelling')
  if(goal!==active)film()?.pause()
  const origin=active
  function tick(now){
   const amt=duration?clamp((now-start)/duration):1
   journey.scrollTop=from+(top-from)*smooth(amt)
   if(amt<1)travel=requestAnimationFrame(tick)
   else{
    travel=0
    journey.classList.remove('travelling')
    if(origin===goal&&run)change(goal)
   }
   render()
  }
  travel=requestAnimationFrame(tick)
 }
 journey.addEventListener('scroll',update,{passive:true})
 // The floating header is a sibling, so forward wheel input over it to the page.
 local('.storytop').addEventListener('wheel',e=>{
  if(auto||e.ctrlKey||e.target.closest('select'))return
  e.preventDefault()
  if(travel)free()
  journey.scrollTop+=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?journey.clientHeight:1)
 },{passive:false})
 journey.addEventListener('wheel',e=>{
  if(e.ctrlKey)return
  if(auto)e.preventDefault()
  else if(travel)free()
 },{passive:false})
 journey.addEventListener('touchstart',()=>{if(travel&&!auto)free()},{passive:true})
 document.addEventListener('keydown',e=>{
  if(covered())return
  if(e.key==='Escape'){free();return}
  if(e.target.closest('input,select,textarea'))return
  const change={ArrowDown:1,ArrowRight:1,PageDown:1,ArrowUp:-1,ArrowLeft:-1,PageUp:-1}
  if(change[e.key]){e.preventDefault();go(active+change[e.key])}
 })
 new ResizeObserver(update).observe(journey)
 reduce.addEventListener('change',update)
 for(const el of story.querySelectorAll('.chapter')){
  const v=el.querySelector('video'),pause=el.querySelector('.pauseFilm')
  const cues=[...el.querySelectorAll('[data-timecode]')]
  const state=()=>{
   pause.classList.toggle('stopped',v.paused)
   pause.setAttribute('aria-label',v.paused?'Play clip':'Pause clip')
  }
  state()
  for(const ev of ['playing','pause'])v.addEventListener(ev,state)
  v.addEventListener('timeupdate',()=>{
   const stamp=v.currentTime
   el.style.setProperty('--played',stamp/v.duration||0)
   cues.forEach((b,i)=>b.setAttribute('aria-current',stamp>=+b.dataset.timecode&&(!cues[i+1]||stamp<+cues[i+1].dataset.timecode)))
   if(v===film()&&auto)update()
  })
  const start=el.querySelector('.startClip'),open=el.querySelector('.openClip')
  start.onclick=()=>play(v)
  v.addEventListener('playing',()=>{start.hidden=true;open.hidden=true})
  v.addEventListener('error',()=>{start.hidden=true;open.hidden=false;if(v===film())free()})
  v.addEventListener('ended',()=>{if(auto&&v===film()&&!travel)go(active+1,true)})
  pause.onclick=()=>v.paused?play(v):v.pause()
  v.onclick=()=>pause.click()
  el.querySelector('.restartFilm').onclick=()=>{v.currentTime=0;play(v)}
  el.querySelector('.tryHere').onclick=()=>openLab(+el.dataset.stepIndex)
  for(const b of cues)b.onclick=()=>{v.currentTime=+b.dataset.timecode;play(v)}
 }
 local('.startTour').onclick=()=>go(1,true)
 local('.begin').onclick=()=>go(2,true)
 local('.free').onclick=free
 local('.replay').onclick=()=>go(0)
 local('.hold').onclick=e=>{
  free()
  e.currentTarget.textContent=local('.belts').classList.toggle('hold')?'Resume motion':'Pause motion'
 }
 for(const b of story.querySelectorAll('[data-route]'))b.onclick=()=>{
  if(+b.dataset.route>=0)openLab(+b.dataset.route)
  else{local('.faqOpen').click();document.querySelector('#answers details:last-of-type').open=true}
 }
 function freeze(){resume=!!film()&&!film().paused;film()?.pause();clearTimeout(timer)}
 function unfreeze(){if(resume)play();resume=false;holdPage()}
 function practice(n){
  select.selectedIndex=n
  const examples=lab.querySelectorAll('.example')
  examples.forEach((s,i)=>s.hidden=i!==n)
  local('#backStep').disabled=n===0
  local('#nextStep').firstChild.nodeValue=n===examples.length-1?'Finish ':'Next '
 }
 select.onchange=()=>practice(select.selectedIndex)
 local('#nextStep').onclick=()=>select.selectedIndex===select.length-1?lab.close():practice(select.selectedIndex+1)
 local('#backStep').onclick=()=>practice(select.selectedIndex-1)
 local('.exit').onclick=()=>lab.close()
 lab.onclose=unfreeze
 help.onclose=unfreeze
 function openLab(index){freeze();practice(index);lab.showModal()}
 story.querySelectorAll('.tryNow').forEach(b=>b.onclick=e=>{e.preventDefault();openLab(0)})
 document.addEventListener('visibilitychange',()=>document.hidden?freeze():unfreeze())
 for(const b of story.querySelectorAll('[data-format]')){
  b.onclick=()=>{freeze();chooseMovie(b.dataset.format==='wide');tour.showModal();movie.play().catch(()=>{})}
 }
 document.querySelector('#tour').addEventListener('close',()=>{if(!help.open)unfreeze()})
 document.querySelector('#owner')?.addEventListener('close',unfreeze)
 story.querySelectorAll('.signin').forEach(b=>b.addEventListener('click',freeze))
 paintValley(local('.land'))
 render()
 // All examples run in memory, independently of the owner's private workspace.
 const scene=name=>local('[data-name="'+name+'"]')
 const all=(node,css)=>[...node.querySelectorAll(css)]
 const press=button=>all(button.parentElement,'button').forEach(b=>b.setAttribute('aria-pressed',String(b===button)))
 function preview(){
  const platform=local('[data-preview][aria-pressed=true]').dataset.preview
  local('.captionResult').textContent=local('[data-caption="'+platform+'"]').value.trim()||'No caption'
 }
 function chart(button){
  const counts=button.dataset.chart.split(',').map(Number)
  const bars=local('.spark')
  bars.replaceChildren(...counts.map(value=>{
   const bar=document.createElement('i')
   bar.style.height=Math.max(2,value*100/3)+'%'
   bar.title=String(value)
   return bar
  }))
  local('.total').textContent=counts.reduce((sum,v)=>sum+v,0)+(button.textContent.startsWith('Next')?' scheduled':' delivered')
 }
 chart(local('[data-chart]'))
 all(story,'[data-caption]').forEach(input=>input.oninput=preview)
 local('.faqOpen').onclick=()=>{freeze();help.showModal()}
 story.addEventListener('click',async e=>{
  const b=e.target.closest('button')
  if(!b)return
  const d=b.dataset
  if(d.go!==undefined)go(+d.go)
  if(d.step!==undefined)practice(+d.step)
  if(b.matches('.demoConnect')){
   b.dataset.initial??=b.textContent
   const connected=b.getAttribute('aria-pressed')!=='true'
   b.setAttribute('aria-pressed',String(connected))
   b.textContent=connected?'Connected':b.dataset.initial
   if(b.closest('[data-name=Results]'))scene('Results').querySelector('.demoBody small').textContent=connected?'Threads can resume delivery.':'Only the Threads connection needs attention.'
  }
  if(b.closest('.demoSwitch'))press(b)
  if(d.preview)preview()
  if(d.hour){
   all(story,'[data-time]').forEach(t=>t.textContent=d.hour+' WAT')
   all(story,'[data-simulate]').forEach(el=>el.resetExample?.())
  }
  if(d.scope)local('.scopeResult').textContent=d.scope
  if(d.chart)chart(b)
  if(d.device){
   local('.deviceResult').textContent=d.device
   local('.device').classList.toggle('phone',b.textContent==='Mobile')
  }
  if('simulate' in d){
   if(b.resetExample){b.resetExample();return}
   const states=all(b.closest('.example'),'[data-state]')
   const before=states.map(el=>el.textContent),label=b.textContent
   b.disabled=true
   b.textContent='Checking draft…'
   const timer=setTimeout(()=>{
    states.forEach(el=>el.textContent='Scheduled')
    b.disabled=false
    b.textContent='Reset example'
   },reduce.matches?0:600)
   b.resetExample=()=>{
    clearTimeout(timer)
    b.textContent=label
    b.disabled=false
    states.forEach((el,i)=>el.textContent=before[i])
    delete b.resetExample
   }
  }
  if('copy' in d){
   const text=b.previousElementSibling
   try{await navigator.clipboard.writeText(text.textContent);b.textContent='Copied'}
   catch{getSelection().selectAllChildren(text);b.textContent='Copy selected text'}
   setTimeout(()=>b.textContent='Copy sample caption',2500)
  }
 })
}
const tour=document.querySelector('#tour'), movie=tour.querySelector('video')
document.querySelectorAll('.playTour').forEach(button=>button.addEventListener('click',()=>{
 tour.showModal()
 movie.play().catch(()=>{})
}))
tour.querySelector('.exit').onclick=()=>tour.close()
tour.onclose=()=>movie.pause()
const owner=document.querySelector('#owner')
if(owner){
 document.querySelectorAll('.signin').forEach(link=>link.onclick=e=>{
  e.preventDefault()
  owner.showModal()
  owner.querySelector('input[type=password]').focus()
 })
 owner.querySelector('.exit').onclick=()=>owner.close()
}
const format=tour.querySelector('select'), desktopTour=matchMedia('(min-width:951px)')
const phoneMovie=movie.getAttribute('src'), phonePoster=movie.poster
function chooseMovie(wide){
 format.value=wide?'wide':'tour'
 tour.classList.toggle('wide',wide)
 movie.poster=wide?movie.dataset.poster:phonePoster
 movie.src=wide?movie.dataset.wide:phoneMovie
 const download=tour.querySelector('.downloadGuide')
 download.href=movie.src
 download.download=wide?'QFold-desktop.mp4':'QFold-phone.mp4'
 if(tour.open)movie.play().catch(()=>{})
}
format.onchange=()=>chooseMovie(format.value==='wide')
function defaultMovie(){

 if(!tour.open)chooseMovie(desktopTour.matches)
}
desktopTour.addEventListener('change',defaultMovie)
defaultMovie()
