import fs from 'node:fs'
import {replay} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/macrosearch.js'
const rows=JSON.parse(fs.readFileSync(new URL('repair.json',import.meta.url)))
let n=0
for (const r of rows){
 const [mode,num]=r.level.split('-')
 const {route}=JSON.parse(fs.readFileSync(new URL('../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_'+(r.level==='adventure-7'||r.level==='adventure-11'?'m2gate_noengine':'m2gate')+'/'+r.level+'.json',import.meta.url)))
 route[r.offset]=r.replacement
 if(replay(mode,+num,route).won)throw Error('failure mismatch')
 for(const a of r.actions){
  route[r.k+r.len]=a.edit
  if(!replay(mode,+num,route).won)throw Error('repair mismatch')
  n++
 }
}
console.log(rows.length,'failures reproduced from spawn and',n,'successful repairs reproduced from spawn')
