import fs from 'node:fs'
const root=new URL('../.claude/worktrees/ai-rl-bot/',import.meta.url)
const get=f=>JSON.parse(fs.readFileSync(new URL(f,root)))
// Expose private helpers in memory, without changing the saved engine or policy.
const src=new URL('engine/dist-m5/bot/movectl.js',root)
const code=fs.readFileSync(src,'utf8').replace(/from "(\.\.?\/[^"]+)"/g,(_,p)=>'from "'+new URL(p,src).href+'"')
const {Mover,frame,Snapshot,getClock,setClock,makePolicy,load,bits,FEATS,PATCH}=await import('data:text/javascript;base64,'+Buffer.from(code+'\nexport {Mover,frame,Snapshot,getClock,setClock,makePolicy,load,bits}').toString('base64'))
const policy=makePolicy(get('bot/runs/m1c/round3.json'))
const {data}=JSON.parse(fs.readFileSync(new URL('replay.json',import.meta.url)))
const targets=JSON.parse(fs.readFileSync(new URL('splice.json',import.meta.url))).filter(a=>a.changed===1&&a.atEnd&&!a.win)
const rows=[]
for(const [level,v] of Object.entries(data)){
 if(!v.selected)continue
 const {route,lens,moves}=get('bot/results/macrosearch_'+v.selected+'/'+level+'.json')
 const b=load(level),ms=[new Mover(b,0),new Mover(b,1)]
 const won=()=>!!b.lv.getChildByName('ender')
 const save=()=>{const snap=new Snapshot().capture([b.host]),clock=getClock();return ()=>{snap.restore();setClock(clock)}}
 let k=0
 for(const [i,len] of lens.entries()){
  const start=save(),from=ms.map(m=>m.place())
  for(let j=k;j<k+len;j++)frame(b.lv,route[j])
  const end=save(),sig=ms[0].sig(),to=ms.map(m=>m.place()),valid=ms.map((m,s)=>to[s]>=0&&m.at(to[s],sig))
  for(const side of [0,1]){
   const mask=side?56:7
   if(!route.slice(k,k+len).some(key=>key&mask))continue
   if(!targets.some(a=>a.level===level&&a.i===i&&a.side===side))continue
   const row={level,i,k,len,side,move:moves[i],from:from[side],to:to[side],valid:valid[side]}
   rows.push(row)
   if(!row.valid||row.from===row.to)continue
   start()
   const f=new Float32Array(FEATS),p=new Uint8Array(PATCH),m=ms[side]
   let hit=false,delta=0
   for(let j=0;j<len;j++){
    let key=0
    if(!hit){m.features(row.to,j,f,p);key=bits(side,policy(f,p))}
    if(key!==(route[k+j]&mask)){delta++;row.offset=k+j;row.replacement=(route[k+j]&~mask)|key}
    frame(b.lv,(route[k+j]&~mask)|key)
    if(!hit&&m.at(row.to,sig)){hit=true;row.first=j+1}
   }
   row.changed=delta
   row.hit=hit
   row.atEnd=m.at(row.to,sig);const fork=save()
   for(let j=k+len;j<route.length&&!won()&&!m.dead;j++)frame(b.lv,route[j])
   row.win=won()
   if(delta!==1||!row.atEnd)throw Error('mismatch')
   if(row.win)throw Error('unexpected win')
   row.actions=[]
   for(const actor of [side,1-side]){
    const roleMask=actor?56:7
    for(let action=0;action<6;action++){
     fork()
     const j=k+len
     const edit=(route[j]&~roleMask)|bits(actor,action)
     frame(b.lv,edit)
     for(let u=j+1;u<route.length&&!won()&&!m.dead;u++)frame(b.lv,route[u])
     if(won())row.actions.push({actor,action,edit})
     if(edit===route[j]&&won())throw Error('control drift')
    }
   }
   fork()
   if(!delta&&!row.win)throw Error('control '+level+' '+i)
   end()
  }
  k+=len
 }
 if(!won())throw Error(level)
 console.log(level,rows.length)
}
fs.writeFileSync(new URL('repair.json',import.meta.url),JSON.stringify(rows,null,2))


