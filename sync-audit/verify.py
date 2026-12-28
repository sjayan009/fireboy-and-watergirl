from pathlib import Path
import hashlib, json, collections
h=Path(__file__).resolve().parent
b=h.parent/'.claude/worktrees/ai-rl-bot'
get=lambda f:json.loads((h/f).read_text())
s=get('splice.json')
t=get('stop-control.json')
assert len(s)==len(t)==823
assert all((x['level'],x['side'],x['i'])==(y['level'],y['side'],y['i']) for x,y in zip(s,t))
pairs=[(x,y) for x,y in zip(s,t) if 'hit'in x]
assert len(pairs)==714
assert sum(x['atEnd'] and y['atEnd'] and not x['win'] and y['win'] for x,y in pairs)==205
assert sum(x['atEnd'] and not x['win'] for x,y in pairs)==268
assert sum(x['win'] for x,y in pairs)==201 and sum(y['win'] for x,y in pairs)==621
assert sum(x['hit'] for x,y in pairs)==555 and sum(x['atEnd'] for x,y in pairs)==444
assert sum(x['atEnd'] and x['changed']==1 for x,y in pairs)==64
assert sum(x['changed']==0 for x,y in pairs)==73
assert len({x['level'] for x,y in pairs if x['atEnd'] and not x['win']})==20
rep=get('repair.json')
assert len(rep)==36 and sum(bool(x['actions']) for x in rep)==8
assert sum(any(a['actor']!=x['side'] for a in x['actions']) for x in rep)==1
assert all(x['changed']==1 and not x['win'] for x in rep)
c=get('coverage.json')
assert sum(x['won'] for x in c['wins'].values())==14
assert [i for i,v in enumerate(c['splits']) if v==19]==list(range(1432,1445))
d=get('replay.json')
assert len({l for l,v in d['data'].items() if v.get('selected') or v['baseline']['won'] or l in c['wins']})==23
for tpe,expected in [('boundary',(53,28,2,27)),('inside',(44,14,0,30))]:
 p=[(r[side],r['both']) for r in d['probes'] for side in ['fire','water'] if r['type']==tpe]
 assert (sum(x for x,y in p),sum(y for x,y in p),sum(y and not x for x,y in p),sum(x and not y for x,y in p))==expected
rows=[x for r in get('controller.json').values() for x in r['rows']]
assert collections.Counter((x['replan'],x['controller']) for x in rows)=={(1,1):879,(1,0):68,(0,1):44,(0,0):9}
paths=[b/'bot/runs/m1c/round3.json',*b.glob('bot/runs/m1c/moves/*.json'),*b.glob('engine/dist-m5/**/*.js'),*b.glob('engine/dist-m1c/**/*.js'),*b.glob('bot/runs/search32/goexplore/*/demo.json')]
for name in ['baseline','m1','m2gate','m2gate_noengine']:
 paths.extend(b.glob('bot/results/macrosearch_'+name+'/*.json'))
(h/'inputs.sha256').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(b).as_posix()+'\n' for f in sorted(paths)))
print('Verified counts and hashed',len(paths),'local inputs')
