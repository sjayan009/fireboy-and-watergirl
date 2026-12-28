import fs from 'node:fs'
import {replay} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/macrosearch.js'
const {data}=JSON.parse(fs.readFileSync(new URL('replay.json',import.meta.url)))
const refs=new URL('../.claude/worktrees/ai-rl-bot/bot/runs/search32/goexplore/',import.meta.url)
const wins={}
for (const level of Object.keys(data)){
 const f=new URL(level+'/demo.json',refs)
 if(!fs.existsSync(f))continue
 const [m,n]=level.split('-')
 wins[level]=replay(m,+n,JSON.parse(fs.readFileSync(f)).frames)
}
const splits=[]
for(let i=0;i<=1500;i++){
 const solved=Object.keys(data).filter(l=>{
  const {m2gate:a,m2gate_noengine:b}=data[l]
  return (a.won&&a.expanded<=i)||(b.won&&b.expanded<=1500-i)
 })
 splits.push(solved.length)
}
console.log('referees',Object.keys(wins).length,Object.values(wins).filter(w=>w.won).length)
console.log('split counts',splits.reduce((a,n)=>(a[n]=(a[n]||0)+1,a),{}))
fs.writeFileSync(new URL('coverage.json',import.meta.url),JSON.stringify({wins,splits}))
