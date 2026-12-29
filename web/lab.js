'use strict'
const $=id=>document.getElementById(id)
const symbols={plus:'+',minus:'−',multiply:'×',divide:'/',confirm:'~'}
const glyph=name=>symbols[name]||name
const normalize=s=>s.replace(/\s/g,'').replace(/-/g,'−').replace(/[xX*]/g,'×').replace(/÷/g,'/').replace(/[=～]/g,'~')
function accuracy(expected,actual){
  if(!expected)return '—'
  let prev=Array.from({length:actual.length+1},(_,i)=>i)
  for(const a of expected){
    const next=[prev[0]+1]
    for(let j=0;j<actual.length;j++)
      next.push(Math.min(prev[j+1]+1,next[j]+1,prev[j]+(a!==actual[j])))
    prev=next
  }
  return Math.max(0,100*(1-prev.at(-1)/expected.length)).toFixed(1)+'%'
}
function note(text,warn=false){
  $('notice').textContent=text
  $('notice').classList.toggle('warn',warn)
}
function settings(){
  return motionSettings(Object.fromEntries(Object.keys(motionFields).map(k=>[k,Number($(k).value)])))
}
function fill(config){
  for(const key in motionFields){
    $(key).value=config[key]
    $(key).oninput()
  }
}
for(const [key,[name,,min,max,step]] of Object.entries(motionFields)){
  const label=document.createElement('label')
  label.innerHTML='<div class="row">'+name+'<output></output></div>'
  const input=document.createElement('input')
  Object.assign(input,{id:key,type:'range',min,max,step})
  input.oninput=()=>{
    label.querySelector('output').textContent=max<2?Math.round(input.value*1000)+' ms':Number(input.value).toFixed(2)
    preview=null
    if(!current&&$('notice').classList.contains('warn'))note('参数已调整，可预览分笔效果。')
    if(current&&!recording)note('选项已调整，点击「用当前参数重跑」更新结果。')
  }
  label.append(input)
  $('controls').append(label)
}

// Each recording keeps the original analysis. Replays never overwrite it.
let current=null,detector=null,recording=false,busy=false,online=false,latest=0
let analysis=null,position=0,frame=0,selected=null,preview=null,job=0
const database=new Promise((resolve,reject)=>{
  const request=indexedDB.open('airwrite-lab',1)
  request.onupgradeneeded=()=>request.result.createObjectStore('sessions',{keyPath:'id'})
  request.onsuccess=()=>resolve(request.result)
  request.onerror=()=>reject(request.error)
})
async function store(action,arg){
  const db=await database
  return new Promise((resolve,reject)=>{
    const tx=db.transaction('sessions',action==='put'?'readwrite':'readonly')
    const request=tx.objectStore('sessions')[action](arg)
    tx.oncomplete=()=>resolve(request.result)
    tx.onabort=()=>reject(tx.error)
  })
}
function addOption(id){
  $('library').add(new Option(new Date(id).toLocaleString('zh-CN'),id),1)
}
store('getAllKeys').then(keys=>keys.forEach(addOption)).catch(()=>note('本地存储不可用，结束录制后请导出 JSON。',true))
fill(motionSettings())
sharedRequest('/settings').then(fill).catch(e=>note(e.message,true))
$('reset').onclick=()=>fill(motionSettings())
try {
  const old=localStorage.getItem(motionKey)
  if(old){
    const previous=motionSettings(JSON.parse(old))
    $('legacy').hidden=false
    $('legacy').onclick=()=>{fill(previous);note('已载入旧参数，点击保存后同步。')}
  }
}catch{}
$('save').onclick=async()=>{
  try{
    $('save').disabled=true
    await sharedRequest('/settings',settings())
    note('已写入共享配置。网页下次自动输入、开发板下次从 Mac 启动时生效。')
  }catch(e){note(e.message,true)}
  finally{$('save').disabled=false}
}
$('model').onchange=()=>{if(current)note('模型已调整，点击「用当前参数重跑」更新结果。')}
function buttons(){
  const locked=recording||busy, empty=!current||!current.rows.length
  $('record').disabled=busy||(!recording&&!online)
  $('record').textContent=recording?'结束录制':'开始录制'
  $('record').classList.toggle('stop',recording)
  for(const id of ['controls','reset','save','model','library','target'])$(id).disabled=locked
  for(const id of ['play','progress','rerun','export'])$(id).disabled=locked||empty
}
function sequence(result){
  return result.items.map(i=>i.top?.length?glyph(i.top[0][0]):'?').join('')
}
function stats(){
  const text=analysis?sequence(analysis):'',goal=normalize($('target').value)
  const times=analysis?.items.map(i=>i.ms).filter(Number.isFinite)||[]
  $('sequence').textContent=text||'—'
  $('elapsed').textContent=current?duration().toFixed(2)+' s':'—'
  $('accuracy').textContent=analysis?accuracy(goal,text):'—'
  $('mean').textContent=times.length?(times.reduce((a,b)=>a+b,0)/times.length).toFixed(2)+' ms':'—'
  $('base').replaceChildren()
  if(!current?.original)return
  const original=current.original, first=sequence(original)
  const restore=document.createElement('button')
  restore.textContent='载入原参数'
  restore.disabled=busy||recording
  restore.onclick=()=>{fill(original.config);$('model').value=original.variant}
  const variantName=id=>Array.from($('model').options).find(o=>o.value===id)?.textContent||id
  $('base').append('首次录制 · '+variantName(original.variant)+'　'+(first||'—')+'　'+accuracy(goal,first),restore)
  if(analysis.variant!==original.variant)$('base').append('　当前 · '+variantName(analysis.variant))
}
$('target').oninput=stats
function results(){
  $('results').replaceChildren()
  for(const [index,item] of (analysis?.items||[]).entries()){
    const tr=document.createElement('tr')
    const a=item.start-current.start
    const first=item.top?.[0]
    const cells=[index+1,a.toFixed(2)+' – '+(a+item.seconds).toFixed(2),
      first?glyph(first[0]):'?',first?(first[1]*100).toFixed(1)+'%':'—',
      item.error||item.top.slice(1).map(([n,p])=>glyph(n)+' '+(100*p).toFixed(0)+'%').join('　')||'无动作',
      item.ms!=null?item.ms.toFixed(2)+' ms':'—']
    for(const val of cells)tr.insertCell().textContent=val
    if(!first||first[1]<.4)tr.className='amber'
    tr.onclick=()=>{
      if(recording||busy)return
      pause()
      selected=item
      $('results').querySelectorAll('tr').forEach(r=>r.classList.toggle('active',r===tr))
      seek(a)
    }
    $('results').append(tr)
  }
  stats()
}
function duration(){return current?.rows.length?current.rows.at(-1)[0]-current.start:0}
function resetAnalysis(){
  detector=new MotionDetector(current.start,settings(),true)
  analysis={config:settings(),variant:$('model').value,items:[],rejected:[]}
  selected=null
  results()
}
async function classify(events,token){
  for(const event of events){
    if(token!==job)return
    if(event.error){analysis.rejected.push(event);continue}
    const {start,seconds}=event
    const rows=current.rows.filter(r=>r[0]>=start&&r[0]<start+seconds)
    const response=await fetch('/replay',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({start,seconds,rows,variant:analysis.variant}),signal:AbortSignal.timeout(5000)})
    if(!response.ok)throw Error('回放服务不可用')
    const prediction=await response.json()
    if(token!==job)return
    analysis.items.push({...event,...prediction})
    results()
  }
}
function summarize(){
  const n=analysis.rejected.length
  const partial=detector.state==='writing'
  const errors=analysis.items.filter(i=>i.error).length
  note('检测到 '+analysis.items.length+' 笔，过滤 '+n+' 段。'+(errors?'有 '+errors+' 段推理失败。':'')+
    (partial?'末笔尚未收笔，请录制到停顿完成。':'')+'低于 40% 的首选标橙，实验记录保留原始预测。',!!(partial||errors))
}
async function analyze(save=false,reason=''){
  pause()
  busy=true;buttons()
  const token=++job
  try{
    resetAnalysis()
    $('phase').textContent='重新分段中'
    const events=await detector.feed(current.rows)
    await classify(events,token)
    if(save)current.original=analysis
    summarize()
    if(reason)note(reason,true)
  }catch(e){note(e.message,true)}
  if(save){
    try{
      await store('put',current)
      addOption(current.id)
      $('library').value=current.id
    }catch{note('浏览器保存失败，请导出 JSON 备份。',true)}
  }
  busy=false
  $('phase').textContent='回放就绪'
  $('phase').className=''
  seek(duration())
  buttons();results()
}
$('rerun').onclick=()=>{
  try{settings();analyze()}catch(e){note(e.message,true)}
}
$('library').onchange=async()=>{
  pause()
  busy=true;buttons()
  try{
    if(!$('library').value){
      current=analysis=detector=selected=null
      $('target').value=''
      $('phase').textContent='实时预览'
      results();seek(0);note('填写目标算式后开始录制，也可以留空。')
      return
    }
    current=await store('get',Number($('library').value))
    $('target').value=current.goal
    if(current.original){fill(current.original.config);$('model').value=current.original.variant}
    await analyze()
  }catch(e){note(e.message,true)}
  finally{busy=false;buttons()}
}
$('export').onclick=()=>{
  const a=document.createElement('a')
  const blob=new Blob([JSON.stringify({...current,comparison:analysis,comparisonGoal:normalize($('target').value)})],{type:'application/json'})
  a.href=URL.createObjectURL(blob)
  a.download='airwrite-'+current.id+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function finish(reason=''){
  if(!recording)return
  recording=false
  if(!current.rows.length){
    ++job
    current=analysis=detector=null
    $('phase').textContent='实时预览'
    note(reason||'没有收到完整数据。',true);buttons();return
  }
  analyze(true,reason)
}
$('record').onclick=()=>{
  if(recording)return finish()
  try{settings()}catch(e){return note(e.message,true)}
  const goal=normalize($('target').value)
  if(/[^0-9+−×/~]/.test(goal))return note('目标仅支持数字、加减乘除和 ~。',true)
  pause()
  ++job
  current={id:Date.now(),start:latest,goal,rows:[]}
  recording=true
  resetAnalysis()
  $('library').value=''
  buttons()
  note('绿色时书写，橙色时复位。最后一笔确认后点结束，最长 120 秒。')
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)finish('页面隐藏，录制已停止。')})
document.addEventListener('keydown',e=>{if(e.key==='Escape')finish()})

function draw(){
  const cv=$('chart'),ctx=cv.getContext('2d'),w=cv.clientWidth,h=cv.clientHeight,d=devicePixelRatio
  if(cv.width!==Math.round(w*d)||cv.height!==Math.round(h*d)){cv.width=Math.round(w*d);cv.height=Math.round(h*d)}
  ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h)
  const rows=current?current.rows:preview?.rows||[]
  if(!rows.length)return
  const start=current?current.start:rows[0][0],end=rows.at(-1)[0]
  const span=Math.max(end-start,recording?5:.1)
  const x=t=>52+(w-62)*(t-start)/span
  const band=(h-24)/3, powerY=v=>band*(.93-.85*Math.min(1,Math.log1p(v)/3))
  ctx.font='11px monospace';ctx.fillStyle='#96a9bf';ctx.strokeStyle='#253448'
  const ticks=Math.max(3,Math.floor(w/95))
  for(let i=0;i<=ticks;i++){
    const t=span*i/ticks,px=x(start+t)
    ctx.fillRect(px,0,.3,h-22)
    ctx.fillText(t.toFixed(1),Math.min(px-8,w-30),h-6)
  }
  const history=(current?detector:preview?.detector)?.history||[]
  for(let i=1;i<history.length;i++){
    const [t,,phase]=history[i],prev=x(history[i-1][0])
    if(phase!=='writing'&&phase!=='returning')continue
    ctx.fillStyle=phase==='writing'?'#57ddc03d':'#ffab5255'
    let until=t
    while(i+1<history.length&&history[i+1][2]===phase)until=history[++i][0]
    ctx.fillRect(prev,0,x(until)-prev,h-24)
  }
  ctx.fillStyle='#afc3d9'
  ;['强度','ACC','GYR'].forEach((name,i)=>{
    ctx.fillText(name,8,band*(i+.5))
    ctx.beginPath();ctx.moveTo(0,(i+1)*band);ctx.lineTo(w,(i+1)*band);ctx.stroke()
  })
  function line(series,color){
    ctx.strokeStyle=color;ctx.beginPath()
    for(const [px,py] of series)ctx.lineTo(px,py)
    ctx.stroke()
  }
  const level=powerY(analysis?.config.startLevel??Number($('startLevel').value))
  ctx.setLineDash([5,4]);line([[52,level],[w,level]],'#90a3b8');ctx.setLineDash([])
  line(history.map(([t,v])=>[x(t),powerY(v)]),'#ecf2fb')
  for(const [j,name] of ['accel','gyro'].entries()){
    const series=rows.filter(r=>r[1]===name)
    if(!series.length)continue
    const axes=[2,3,4].map(k=>{
      const avg=series.reduce((sum,r)=>sum+r[k],0)/series.length
      return series.map(r=>r[k]-avg)
    })
    const scale=Math.max(j?120:1200,...axes.map(axis=>Math.max(...axis.map(Math.abs))))
    axes.forEach((axis,k)=>line(axis.map((v,i)=>[x(series[i][0]),band*(j+1.5-.43*v/scale)]),['#65e5cb','#7db2ff','#ffba76'][k]))
  }
  if(selected){
    ctx.strokeStyle='#fff';ctx.strokeRect(x(selected.start),1,x(selected.start+selected.seconds)-x(selected.start),h-26)
  }
  if(current&&!recording)line([[x(start+position),0],[x(start+position),h-24]],'#ffffff')
}
function seek(seconds){
  position=Math.max(0,Math.min(duration(),seconds))
  $('progress').max=duration()||1
  $('progress').value=position
  $('clock').textContent=position.toFixed(2)+' s'
  if(current&&!recording){
    const t=current.start+position
    const phase=detector?.history.findLast(r=>r[0]<=t)?.[2]
    const item=analysis?.items.find(i=>t>=i.start&&t<i.start+i.seconds)
    $('phase').textContent=phase==='returning'?'自由复位':phase==='writing'?'正在书写':'录制回放'
    if(item?.top?.length)$('phase').textContent+=' · '+glyph(item.top[0][0])
    $('phase').className=phase||''
  }
  draw()
}
function pause(){cancelAnimationFrame(frame);frame=0;$('play').textContent='播放'}
$('play').onclick=()=>{
  if(frame)return pause()
  if(position>=duration()-.01)position=0
  const start=performance.now()-position*1000
  $('play').textContent='暂停'
  function tick(){
    seek((performance.now()-start)/1000)
    if(position>=duration())pause()
    else frame=requestAnimationFrame(tick)
  }
  tick()
}
$('progress').oninput=()=>{pause();seek(Number($('progress').value))}
$('chart').onclick=e=>{
  if(!current||busy||recording)return
  pause();seek((e.offsetX-52)/($('chart').clientWidth-62)*duration())
}
window.addEventListener('resize',draw)
let lastPoll=0
async function poll(){
  try{
    const response=await fetch('/samples',{signal:AbortSignal.timeout(1500)})
    const {rows,age}=await response.json()
    const end=Math.min(...['gyro','accel'].map(s=>rows.findLast(r=>r[1]===s)?.[0]??-Infinity))
    online=age<.35&&Number.isFinite(end)&&rows.at(-1)[0]-end<.15
    latest=end
    if(online&&recording){
      const added=rows.filter(r=>r[0]>detector.cursor&&r[0]<=end).sort((a,b)=>a[0]-b[0])
      current.rows.push(...added)
      const token=job
      const events=await detector.feed(rows)
      if(token!==job)return setTimeout(poll,100)
      $('phase').className=detector.state
      $('phase').textContent={waiting:'等待书写',writing:'正在书写',returning:'自由复位',settle:'准备中'}[detector.state]
      seek(duration());stats()
      if(events.length)await classify(events,job)
      if(recording&&duration()>=120)finish('已到 120 秒，录制已保存。')
    }else if(online&&!current&&performance.now()-lastPoll>180){
      lastPoll=performance.now()
      const tail=rows.filter(r=>r[0]>=end-5)
      try{
        const scope=preview?.detector||new MotionDetector(tail[0][0],settings())
        await scope.feed(tail)
        preview={rows:tail,detector:scope}
        draw()
      }catch(e){
        preview=null
        note(e.message,true)
      }
    }
  }catch(e){
    online=false
    if(recording)finish('录制中断，已保留收到的数据。'+e.message)
  }
  if(!online&&recording)finish('传感器断开，录制已停止。')
  $('connection').textContent=online?'● 六轴已连接':'○ 等待传感器'
  $('connection').className=online?'mint':'amber'
  buttons()
  setTimeout(poll,recording?65:200)
}
poll()
