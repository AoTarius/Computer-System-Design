// Values use board seconds. UI controls display the four intervals in ms.
const motionFields = {
  startLevel: ['起笔阈值', 2.8, 2, 5, .1],
  stopLevel: ['收笔阈值下限', 1.65, .7, 2.6, .05],
  pause: ['收笔停顿', .28, .22, .8, .01],
  guard: ['复位保护', .20, .10, .50, .01],
  returnPause: ['复位结束停顿', .18, .10, .45, .01],
  skipAfter: ['无复位等待', .90, .35, 1.6, .05],
}
const motionKey='airwrite.motion.v1'
function motionSettings(values={}) {
  const config={}
  for(const [key,[,initial,min,max]] of Object.entries(motionFields)){
    const n=values[key] ?? initial
    if(!Number.isFinite(n)||n<min||n>max)throw Error('参数超出范围')
    config[key]=n
  }
  if(config.startLevel<=config.stopLevel)throw Error('起笔阈值需高于收笔阈值下限')
  if(config.skipAfter<config.guard)throw Error('无复位等待不能短于复位保护')
  return config
}
async function sharedRequest(path, payload) {
  const options = {signal:AbortSignal.timeout(5000),cache:'no-store'}
  if(payload!==undefined) Object.assign(options,{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)
  })
  const res=await fetch(path,options)
  if(!res.ok)throw Error('本地计算器服务不可用')
  const data=await res.json()
  if(data.error)throw Error(data.error)
  return data
}

// Send each sensor sample once. The local Python service owns the detector state.
class MotionDetector {
  constructor(after, settings, keepHistory=false) {
    this.config=motionSettings(settings)
    Object.assign(this,this.config)
    this.keepHistory=keepHistory
    this.cursor=this.last=after
    this.history=[]
    this.state='settle'
    this.quiet=null
  }
  async feed(rows) {
    const end=Math.min(...['gyro','accel'].map(s=>rows.findLast(r=>r[1]===s)?.[0]??-Infinity))
    if(!Number.isFinite(end)||end<this.cursor-.15||rows.at(-1)[0]-end>.15)
      throw Error('传感器不同步，请重新启动自动输入。')
    const added=rows.filter(r=>r[0]>this.cursor&&r[0]<=end).sort((a,b)=>a[0]-b[0])
    if(!added.length)return []
    const {events,history,...state}=await sharedRequest('/motion',{
      rows:added,start:this.cursor,token:this.token,config:this.config
    })
    Object.assign(this,state)
    this.cursor=end
    for(const [t,power,phase,onset] of history){
      if(phase==='writing'&&this.history.at(-1)?.[2]!=='writing'){
        for(let i=this.history.length-1;i>=0&&this.history[i][0]>=onset;i--)
          this.history[i][2]='writing'
      }
      this.history.push([t,power,phase])
    }
    while(!this.keepHistory&&this.history.length&&this.history[0][0]<this.last-5)this.history.shift()
    return events
  }
}
if(typeof module!=='undefined')module.exports={MotionDetector,motionSettings,sharedRequest}
