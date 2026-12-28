import fs from 'node:fs'
import {createHash} from 'node:crypto'
import {replay} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/macrosearch.js'
const dir=new URL('../.claude/worktrees/ai-rl-bot/bot/results/',import.meta.url)
const data={}, probes=[]
for(const guide of ['m2gate','m2gate_noengine','baseline','m1']){
 const folder=new URL('macrosearch_'+guide+'/',dir)
 for(const file of fs.readdirSync(folder).sort().filter(f=>/^[a-z]+-\d+\.json$/.test(f))){
  const r=JSON.parse(fs.readFileSync(new URL(file,folder)))
  const l=data[r.level]??={}
  const {won,expanded,simFrames,capped,verified,build,engineEdges}=r
  l[guide]={won,expanded,simFrames,capped,verified,build,engineEdges}
  if(!won)continue
  const [mode,n]=r.level.split('-'), a=r.route
  const run=keys=>replay(mode,+n,keys).won
  if(!run(a)) throw Error(file)
  l[guide].hash=createHash('sha256').update(Buffer.from(a)).digest('hex')
  if(l.selected||!guide.startsWith('m2'))continue
  l.selected=guide
  let t=0
  const starts=r.lens.map(len=>{let i=t;t+=len;return i})
  if(t!==a.length)throw Error('length '+file)
  for(const q of [.25,.50,.75]){
   const i=Math.floor(q*starts.length)
   for(const [type,k] of [['boundary',starts[i]],['inside',starts[i]+Math.floor(r.lens[i]/2)]]){
    const test=mask=>run(Array.from({length:a.length+12},(_,j)=>j<k?a[j]:((a[j]??0)&~mask)|((j<k+12?0:a[j-12])&mask)))
    probes.push({level:r.level,guide,q,type,k,fire:test(7),water:test(56),both:test(63)})
   }
  }
  console.log(r.level)
 }
}
fs.writeFileSync(new URL('replay.json',import.meta.url),JSON.stringify({data,probes},null,2))
