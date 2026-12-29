const assert=require('node:assert/strict')
const {MotionDetector}=require('../web/motion.js')
const d=new MotionDetector(0)
function run(start,end,level){
 const events=[]
 for(let i=start;i<end;i++){
  const event=d.step(i/30,level)
  if(event)events.push(event)
 }
 return events
}
assert.deepEqual(run(0,20,4),[]) // picking up the board
assert.equal(d.state,'settle')
run(20,40,0)
assert.equal(d.state,'waiting')
run(40,54,3)
assert.deepEqual(run(54,63,0),[]) // internal pause
run(63,78,3)
const [gesture]=run(78,100,0)
assert.ok(Math.abs(gesture.start-(40/30-.35))<1e-6)
assert.ok(Math.abs(gesture.seconds-(38/30+.55))<1e-6)
assert.deepEqual(run(100,150,0),[])
run(150,156,4)
assert.ok(run(156,180,0)[0].error)
assert.ok(run(180,380,4)[0].error)
assert.equal(d.state,'settle')
assert.throws(()=>new MotionDetector(0).feed([[1,'gyro',0,0,0],[1,'accel',0,0,0]]),/中断/)
// Natural holding, followed by a short spike during release.
run(380,400,1.4)
assert.equal(d.state,'waiting')
run(400,452,9)
run(452,457,1.9)
run(457,459,3.1)
const release=run(459,465,1.9)
assert.equal(release.length,1)
assert.ok(release[0].seconds<2.4)
assert.deepEqual(run(465,530,1.7),[])
run(530,657,5)
assert.ok(run(657,673,1.3)[0].seconds>4)
console.log('motion OK')

// Reposition immediately, keep moving beyond the no-motion deadline, then write.
const sequence=new MotionDetector(0)
const strokes=[]
let tick=0
function hold(frames,power){
 for(let i=0;i<frames;i++){
  const e=sequence.step(++tick/30,power)
  if(e)strokes.push(e)
 }
}
hold(15,0)
hold(32,6)
hold(11,0)
assert.equal(sequence.state,'returning')
hold(32,9)
assert.equal(sequence.state,'returning')
hold(4,0)
assert.equal(sequence.state,'returning')
hold(8,7)
const endOfReturn=tick/30
hold(7,0)
assert.equal(sequence.state,'waiting')
hold(30,6)
hold(11,0)
assert.equal(strokes.length,2)
assert.ok(strokes[1].start>endOfReturn)
assert.equal(sequence.state,'returning')
hold(18,0)
assert.equal(sequence.state,'returning')
hold(5,0)
assert.equal(sequence.state,'waiting')
assert.equal(strokes.length,2)
console.log('reposition and skip OK')

const {motionSettings}=require('../web/motion.js')
assert.throws(()=>motionSettings({pause:.1}))
assert.throws(()=>motionSettings({startLevel:2,stopLevel:2.2}))
assert.throws(()=>motionSettings({skipAfter:.35,guard:.4}))
const custom=new MotionDetector(0,{pause:.5},true)
const frames=Array.from({length:240},(_,i)=>['gyro','accel'].map(s=>[(i+1)/30,s,0,0,0])).flat()
custom.feed(frames)
assert.equal(custom.pause,.5)
assert.ok(custom.history.at(-1)[0]-custom.history[0][0]>7)
const normal=new MotionDetector(0)
normal.feed(frames)
assert.ok(normal.history.at(-1)[0]-normal.history[0][0]<=5)
console.log('lab settings and history OK')
