
import numpy as np, json, os, sys
from PIL import Image, ImageFilter
from scipy import ndimage
import os
ROOT=os.environ.get('MAIDRUN_WORK', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'work'))
def key(path):
    im=np.asarray(Image.open(path).convert('RGB')).astype(np.float32)
    border=np.concatenate([im[:8].reshape(-1,3), im[-8:].reshape(-1,3), im[:,:8].reshape(-1,3), im[:,-8:].reshape(-1,3)])
    bg=np.median(border,axis=0)
    r,g,b=im[...,0],im[...,1],im[...,2]
    gx=g-np.maximum(r,b); bggx=bg[1]-max(bg[0],bg[2])
    a=1-np.clip((gx-bggx*0.25)/(bggx*0.55),0,1)
    m=np.maximum(r,b); g2=np.where(g>m, m+(g-m)*0.15, g)
    rgb=np.stack([r,g2,b],-1)
    mask=a>0.5
    lab,n=ndimage.label(mask)
    sizes=ndimage.sum(mask,lab,range(1,n+1))
    keep=np.isin(lab,[i+1 for i,s in enumerate(sizes) if s>=25])
    a=np.where(ndimage.binary_dilation(keep,iterations=2),a,0)
    alpha=np.asarray(Image.fromarray((a*255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))).astype(np.float32)
    return Image.fromarray(np.dstack([rgb,alpha]).clip(0,255).astype(np.uint8),'RGBA')
def split(img,n):
    a=np.asarray(img)[...,3]>40
    # smooth columns a bit so stray pixels don't create separate runs
    cols=a.sum(0)>2
    runs=[];inrun=False
    for x,c in enumerate(cols):
        if c and not inrun: s=x;inrun=True
        if not c and inrun: runs.append([s,x]);inrun=False
    if inrun: runs.append([s,len(cols)])
    runs=[r for r in runs if r[1]-r[0]>=4 or True]
    while len(runs)>n:
        gaps=[runs[i+1][0]-runs[i][1] for i in range(len(runs)-1)]
        # prefer merging tiny runs
        widths=[r[1]-r[0] for r in runs]
        i=int(np.argmin(gaps)); runs[i]=[runs[i][0],runs[i+1][1]]; del runs[i+1]
    if len(runs)<n: raise SystemExit(f'only {len(runs)} groups found, need {n}: {path}')
    boxes=[]
    for s,e in runs:
        rows=np.where(a[:,s:e].any(1))[0]; boxes.append((s,int(rows[0]),e,int(rows[-1])+1))
    return boxes
def place(c,W,H,centre='lower'):
    f=Image.new('RGBA',(W,H),(0,0,0,0))
    a=np.asarray(c)[...,3].astype(float); h,w=a.shape
    part=a[int(h*0.35):] if centre=='lower' else a
    cx=(part.sum(0)*np.arange(w)).sum()/max(part.sum(),1)
    ox=int(round(W/2-cx)); ox=max(0,min(W-w,ox))
    f.alpha_composite(c,(ox,H-h)); return f
designs=json.load(open(ROOT+'/maids/designs.json'))
MAID_FRAMES=['stand','run1','run2','run3','run4','jump','attack','hurt','front','cast1','cast2']
os.makedirs(ROOT+'/sprites/maids',exist_ok=True); os.makedirs(ROOT+'/build_assets',exist_ok=True)
report={}
only=sys.argv[1:] or list(designs)
for name in only:
    A=key(f'{ROOT}/maids/gen/{name}_A.jpg'); B=key(f'{ROOT}/maids/gen/{name}_B.jpg')
    Cimg=key(f'{ROOT}/maids/gen/{name}_C.jpg')
    crops=[A.crop(b) for b in split(A,5)]+[B.crop(b) for b in split(B,4)]+[Cimg.crop(b) for b in split(Cimg,2)]
    def fit(cs,target_h):
        sc=target_h/cs[0].height
        for c in cs:
            if c.width*sc>124: sc=124/c.width
            if c.height*sc>250: sc=250/c.height
        return sc
    sA=fit(crops[:5],150); sB=fit([crops[8]]+crops[5:8],152)
    # cast frames: wind-up scaled to the stand frame's on-screen height, release uses the same scale
    sC=(crops[0].height*sA)/crops[9].height
    for c in crops[9:11]:
        if c.width*sC>124: sC=124/c.width
    scales=[sA]*5+[sB]*4+[sC]*2
    sheet=Image.new('RGBA',(128*len(MAID_FRAMES),256),(0,0,0,0))
    info=[]
    for i,(fn,c) in enumerate(zip(MAID_FRAMES,crops)):
        scale=scales[i]; c=c.resize((max(1,round(c.width*scale)),max(1,round(c.height*scale))),Image.LANCZOS)
        f=place(c,128,256,'all' if fn in ('attack','hurt','cast1','cast2') else 'lower')
        f.save(f'{ROOT}/sprites/maids/{name}_{fn}.png'); sheet.alpha_composite(f,(i*128,0)); info.append(c.size)
    sheet.save(f'{ROOT}/build_assets/spritesheet_maid_{name}.png')
    report[name]={'sA':round(sA,3),'sB':round(sB,3),'sC':round(sC,3),'sizes':info[9:]}
print(json.dumps(report))
