from pathlib import Path
import json,math,collections
h=Path(__file__).resolve().parent
read=lambda f: json.loads((h/f).read_text())
d=read('replay.json')
c=read('coverage.json')
resp=read('response.json')
assert len(d['data'])==32 and len(d['probes'])==120 and len(resp)==120
notes=['# All 32 levels','',
'Numbers are expansions at the first win in the stored main pass. A dash means no win in that pass. M0 hit the time cap on P4 and P8. ON and ALT are the two M2 settings. ALT retained 157 edges on A14. Ref denotes a separate search32 control that won again. M2 route metrics prefer ON, then ALT. Boundary and Inside count wins when only the indicated role is delayed, pooled over both roles and three cuts (out of six). Match counts simultaneous delays over all six cuts.','',
'Level | M0 | M1 | ON | ALT | Ref | Moves | Joint | Gems | Boundary | Inside | Match',
'---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:']
agg=collections.defaultdict(lambda:[0]*3)
for l,v in sorted(d['data'].items(),key=lambda p:(p[0].split('-')[0],int(p[0].split('-')[1]))):
 row=[l]+[str(v[g]['expanded']) if v[g]['won'] else '-' for g in ['baseline','m1','m2gate','m2gate_noengine']]+['yes' if c['wins'].get(l,{}).get('won') else '-']
 if 'selected' in v:
  r=read('../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_'+v['selected']+'/'+l+'.json')
  moves=r['moves']
  p=[x for x in d['probes'] if x['level']==l]
  row.extend([len(moves),sum(m.startswith('both:') for m in moves),f"{r['gems']}/{r['gemTotal']}"])
  row.extend(sum(x['fire']+x['water'] for x in p if x['type']==t) for t in ['boundary','inside'])
  row.append(sum(x['both'] for x in p))
  for x in p:
   role=moves[int(x['q']*len(moves))].split(':')[0]
   for side in ['fire','water']:
    a=agg[x['type'],'joint' if role=='both' else 'active' if role==side else 'idle']
    a[0]+=1
    a[1]+=x[side]
    a[2]+=x['both']
 else: row+=['-']*6
 notes.append(' | '.join(map(str,row)))
notes+=['','## Timing by macro label','','Cut | Delayed role | Cases | Continue | Match','---|---|---:|---:|---:']
for (t,m),a in sorted(agg.items()): notes.append(' | '.join(map(str,[t,m,*a])))
notes+=['','An idle role can have later inputs displaced. Match is counted once per delayed role here. The two roles share that outcome at a given cut.']
(h/'levels.md').write_text('\n'.join(notes)+'\n',encoding='utf8')
print('shorter rescues',sum(bool(x['wins']) and not set(x['wins'])&{0,12} for x in resp))
if not (h/'controller.json').exists():quit()
control=read('controller.json')
rows=sum([v['rows'] for v in control.values()],[])
assert len(rows)==1000
groups={l:v['rows'] for l,v in control.items()}
groups.update({'all':rows,'fire':[x for x in rows if x['who']==0],'water':[x for x in rows if x['who']==1]})
for a,b in [(1,5),(6,10),(11,20),(21,999)]:groups[f'{a}-{b} frames']=[x for x in rows if a<=x['frames']<=b]
lines=['# Round 3 on seed 121226','','Group | Starts | Both win | Expert only | Controller only | Neither | Conditional % | Wilson 95% | Mean policy ms','---|---:|---:|---:|---:|---:|---:|---:|---:']
for l,x in groups.items():
 k,e,s,f=[sum((r['replan'],r['controller'])==p for r in x) for p in [(1,1),(1,0),(0,1),(0,0)]]
 n=k+e
 if not n:continue
 p=k/n
 z=1.96
 mid=(p+z*z/(2*n))/(1+z*z/n)
 rad=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
 ms=round(control[l]['msPerDecision'],3) if l in control else '-'
 lines.append(f'{l} | {len(x)} | {k} | {e} | {s} | {f} | {p:.1%} | {mid-rad:.1%} to {mid+rad:.1%} | {ms}')
lines+=['','Frame bins use canonical move length. The conditional denominator is both wins plus expert only. Intervals treat attempts as independent for comparison with the original spike. Repeated moves and four fixed maps limit generalization.']
(h/'controller.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
