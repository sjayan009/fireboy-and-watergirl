import fs from 'node:fs'
import {replay} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/macrosearch.js'
const {probes}=JSON.parse(fs.readFileSync(new URL('replay.json',import.meta.url)))
const rows=[]
for(const {level,guide,q,k,type,fire,water,both} of probes){
 if(type!=='boundary')continue
 const [m,n]=level.split('-')
 const {route:a}=JSON.parse(fs.readFileSync(new URL('../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_'+guide+'/'+level+'.json',import.meta.url)))
 for(const [side,keep,mask] of [['fire',fire,7],['water',water,56]]){
  const wins=[keep?0:null,both?12:null].filter(v=>v!==null)
  if(!keep&&!both)for(const d of [3,6,9]){
   const keys=Array.from({length:a.length+12},(_,j)=>j<k?a[j]:((j<k+12?0:a[j-12])&mask)|((j<k+d?0:a[j-d])&~mask))
   if(replay(m,+n,keys).won)wins.push(d)
  }
  rows.push({level,q,k,side,wins})
 }
}
fs.writeFileSync(new URL('response.json',import.meta.url),JSON.stringify(rows,null,2))
