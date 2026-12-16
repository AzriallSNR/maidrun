
import json, glob, os, statistics as S
D='/workspace/sonic/maidrun-build-d2d3d6d7/work/v043-autopilot'
ids=['mara','kira','lyra','sera','iris','hera','aria','vess','suki','lexi','taka','kurumi','red','gray']
out={}
for b in ('base','new'):
  for m in ids:
    p=os.path.join(D,'%s-%s.json'%(b,m))
    if not os.path.exists(p): continue
    d=json.load(open(p)); rows=d['rows']
    cl=[r for r in rows if r['victory']]
    fr=[sum(f['frames'] for f in r['folders']) for r in cl]
    nd=[sum(f['nodes'] for f in r['folders']) for r in cl]
    pk=[max(f['peak'] for f in r['folders']) for r in cl]
    pka=[S.mean(f['peak'] for f in r['folders']) for r in cl]
    fails=[(r['seed'],r['fail']) for r in rows if not r['victory']]
    out[(b,m)]=dict(n=len(rows),clear=len(cl),frames=round(S.mean(fr)) if fr else None,nodes=round(S.mean(nd)) if nd else None,peak=round(S.mean(pka),1) if pka else None,peakmax=round(max(pk)) if pk else None,fails=fails,secs=d['secs'])
for b in ('base','new'):
  cs=[out[(b,m)]['clear'] for m in ids if (b,m) in out]
  avg=S.mean(cs) if cs else 0
  print(b,'avg clear %.2f'%avg)
  for m in ids:
    if (b,m) in out:
      o=out[(b,m)]; flag='' if abs(o['clear']-avg)<=2 else '  <-- outside 2 of avg'
      print('  %-7s clear %2d/%d  frames %6s  nodes %7s  peak(avg/folder) %5s max %s  fails %s%s'%(m,o['clear'],o['n'],o['frames'],o['nodes'],o['peak'],o['peakmax'],o['fails'],flag))
json.dump({'%s-%s'%k:v for k,v in out.items()},open(os.path.join(D,'summary.json'),'w'),indent=1)
