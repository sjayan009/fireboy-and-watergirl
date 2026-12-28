import {execFileSync} from 'node:child_process'
import {writeFileSync} from 'node:fs'
const out={}
for(const l of ['adventure-7','puzzle-2','speed-3','adventure-14']){
 const r=JSON.parse(execFileSync(process.execPath,['engine/dist-m1c/bot/movectl.js','eval',l,'bot/runs/m1c/round3.json','250','121226'],{cwd:new URL('../.claude/worktrees/ai-rl-bot/',import.meta.url)}))
 console.log(l,r.rows.length,r.msPerDecision)
 out[l]=r
}
writeFileSync(new URL('controller.json',import.meta.url),JSON.stringify(out,null,2))
