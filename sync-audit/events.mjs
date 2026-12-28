import {buildLevel,firstFrame,frame} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/frame.js'
import {PartnerHistory,STATE_NAMES,STATE_FLOATS,readState} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/state.js'
import fs from 'node:fs'
const changes={}
for(const [l,g] of [['puzzle-5','baseline'],['adventure-11','m2gate_noengine'],['adventure-7','m2gate_noengine'],['adventure-12','ref'],['adventure-14','ref']]){
 const path=g==='ref'?'runs/search32/goexplore/'+l+'/demo.json':'results/macrosearch_'+g+'/'+l+'.json'
 const r=JSON.parse(fs.readFileSync(new URL('../.claude/worktrees/ai-rl-bot/bot/'+path,import.meta.url)))
 const [m,n]=l.split('-'),b=buildLevel(m,+n),s=new Float32Array(STATE_FLOATS),hist=new PartnerHistory()
 firstFrame(b,0)
 const events=changes[l]=[],v=k=>s[STATE_NAMES.indexOf(k)]
 let old=''
 for(const [i,key] of (r.route??r.frames).entries()){
  frame(b.lv,key)
  readState(b.lv,b.host,b.table,0,hist,b.nav,s)
  const on=STATE_NAMES.filter((k,j)=>/^(lever|pusher)\d+$/.test(k)&&(k.startsWith('lever')?s[j]>0:s[j]>=0.5)).join(',')
  if(i===0||on!==old||v('won'))events.push({frame:i+1,on,won:v('won')})
  old=on
  if(v('won'))break
 }
 console.log(l,events.length,events.slice(0,5))
}
fs.writeFileSync(new URL('events.json',import.meta.url),JSON.stringify(changes,null,2))

