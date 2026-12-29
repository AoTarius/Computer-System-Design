// Use board timestamps, not browser polling intervals. Each sensor runs at ~30 Hz.
class MotionDetector {
  constructor(after) {
    this.cursor = after
    this.streams = {accel: [], gyro: []}
    this.state = 'settle'
    this.pause = .32
    this.guard = .20
    this.returnPause = .18
    this.skipAfter = .70
    this.earliest = after
    this.returnStart = null
    this.moved = false
    this.startLevel = 2.8
    this.stopLevel = 1.65
    this.burst = null
    this.levels = []
    this.history = []
    this.quiet = null
    this.onset = null
    this.last = after
  }

  // Largest per-axis deviation in driver units, relative to the quiet threshold.
  strength(rows, scale) {
    let peak = 0
    for (let k = 2; k <= 4; k++) {
      const mean = rows.reduce((s,r) => s+r[k],0)/rows.length
      const variance = rows.reduce((s,r) => s+(r[k]-mean)**2,0)/rows.length
      peak = Math.max(peak, Math.sqrt(variance)/scale)
    }
    return peak
  }

  feed(rows) {
    // Only consume the interval covered by both streams.
    const end = Math.min(...Object.keys(this.streams).map(s => rows.findLast(r=>r[1]===s)?.[0] ?? -Infinity))
    if (!Number.isFinite(end) || end < this.cursor-.15 || rows.at(-1)[0]-end>.15)
      throw Error('传感器不同步，请重新启动自动输入。')
    const events = []
    for (const row of rows.filter(r=>r[0]>this.cursor && r[0]<=end).sort((a,b)=>a[0]-b[0])) {
      const [t,s] = row, stream = this.streams[s]
      if (t-(stream.at(-1)?.[0] ?? this.cursor)>.12) throw Error('采样中断，请重新启动自动输入。')
      stream.push(row)
      while (stream[0][0]<t-.15) stream.shift()
      const {accel,gyro} = this.streams
      if (t-this.last<.025 || accel.length<4 || gyro.length<4) continue
      this.last = t
      const power = Math.max(this.strength(accel,250),this.strength(gyro,25))
      const event = this.step(t,power)
      if (event) events.push(event)
      this.history.push([t,power,this.state])
      while (this.history[0][0]<t-5) this.history.shift()
    }
    this.cursor = Math.max(this.cursor,end)
    return events
  }

  step(t,power) {
    if (this.state==='settle') {
      if (power<this.startLevel) this.quiet ??= t
      else this.quiet=null
      if (this.quiet!==null && t-this.quiet>=.22) this.state='waiting'
      return
    }
    if (this.state==='returning') {
      // Track motion even during the guard, but never start a stroke here.
      const elapsed=t-this.returnStart
      if (power>=this.startLevel) this.moved=true
      if (this.moved) {
        if (power<this.startLevel*.85) this.quiet ??= t
        else this.quiet=null
        if (elapsed<this.guard || this.quiet===null || t-this.quiet<this.returnPause) return
        // The next pre-roll may include the quiet tail, never the repositioning.
        this.earliest=this.quiet
      } else {
        if (elapsed<this.skipAfter) return
        this.earliest=this.returnStart
      }
      this.state='waiting'
      this.quiet=null
      return
    }
    if (this.state==='waiting') {
      if (power>=this.startLevel) this.onset ??= t
      if (power<this.startLevel*.8) this.onset=null
      if (this.onset!==null && t-this.onset>=.09) {
        this.state='writing'
        for (const point of this.history) {
          if (point[0]>=this.onset) point[2]='writing'
        }
        this.levels=[]
        this.quiet=this.burst=null
      }
      return
    }

    // Scale the release threshold to sustained motion, not a single peak.
    this.levels.push(power)
    const sorted=this.levels.slice().sort((a,b)=>a-b)
    const typical=sorted[Math.floor(.8*sorted.length)]
    const limit=Math.min(2.65,Math.max(this.stopLevel,typical*.29))
    if (power<limit) {
      this.quiet ??= t
      this.burst=null
    } else if (this.quiet!==null) {
      // A short tremor should not erase the pause accumulated so far.
      this.burst ??= t
      if (t-this.burst>=.09 || power>limit*2.2) this.quiet=null
    }
    // Once a pause starts, use its start time even if confirmation crosses the limit.
    const duration=(this.quiet ?? t)-this.onset
    if (this.quiet!==null && this.burst===null && t-this.quiet>=this.pause) {
      const start=Math.max(this.earliest,this.onset-.35)
      this.state='waiting'
      this.onset=null
      if (duration<.30) return {error:'动作太短，请重写。'}
      const seconds=this.quiet+.20-start
      this.state='returning'
      this.returnStart=t
      this.moved=false
      this.quiet=null
      return {start,seconds}
    }
    if (duration>6) {
      this.state='settle'
      this.quiet=this.onset=null
      return {error:'持续运动过久，已取消这一笔。'}
    }
  }
}
if(typeof module!=='undefined') module.exports={MotionDetector}
