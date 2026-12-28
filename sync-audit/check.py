from pathlib import Path
import ast, json, hashlib
here=Path(__file__).resolve().parent
root=here.parent
work=root/'.claude/worktrees/ai-rl-bot'
bot=work/'bot'
base=json.loads((bot/'results/baseline.json').read_text())
tree=ast.parse((bot/'evaluate.py').read_text())
func=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='gate')
exec(compile(ast.Module([func],type_ignores=[]),'evaluate.py','exec'))
eps=[e for e in base['episodes'] if e['group']=='scripted' and e['level']=='adventure-1']
print('style/side/delay',len(set((e['partner'],e['side'],e['delay']) for e in eps)))
row=base['summary']['levels']['adventure-1']['scripted']
only={'summary':{'aggregate':{'scripted':{'mean_completion':row['completion'],'mean_ci':row['ci']}},'levels':{'adventure-1':{'scripted':row}}}}
print('1-level self comparison',gate(only,base))
print('zero CIs',sum(v['scripted']['ci']==[0,0] for v in base['summary']['levels'].values()))
home=Path.home()
notes=[]
for w in [work,work.parent/'ai-rl-bot-nav',work.parent/'env-speed',root]:
 for pat in ['bot/*.md','bot/plans/*.md','bot/results/**/*.md','bot/runs/*/*.md','docs/AI_BOT*.md','docs/SYNC*.md','docs/*Bot Playbook*','FIRE*SYNC*.md','ML-Research/**/*.md']:
  notes.extend(w.glob(pat))
for pat in ['Downloads/SYNC*.md','Downloads/*Bot Playbook*','Downloads/SYNC_Academy/*.md','.claude/projects/*fireboy*/memory/rl*.md','.claude/projects/*fireboy*/memory/solo*.md']:
 notes.extend(home.glob(pat))
for f in (home/'.claude/plans').glob('*.md'):
 if any(x in f.read_text(errors='replace') for x in ['ai-rl-bot','FBWG_','SYNC_RL','Plan v3: the bot plan']):notes.append(f)
rows=[]
for f in sorted(set(notes)):
 h=hashlib.sha256(f.read_bytes()).hexdigest()
 rows.append((str(f.relative_to(home)),h))
print('notes',len(rows),len(set(h for f,h in rows)))
(here/'sources.tsv').write_text('Local path relative to home\tSHA256\n'+''.join(f'{p}\t{h}\n' for p,h in rows),encoding='utf8')

