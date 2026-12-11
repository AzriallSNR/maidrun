
import sys; sys.argv=['x','__none__']
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'make_maid_frames.py')).read().split("designs=json.load")[0])
from PIL import Image
import os
os.makedirs(ROOT+'/sprites/viruses',exist_ok=True)
spec={'ground':(4,96,['p1','p2','hit','dead']),'brute':(3,120,['move1','move2','dead']),'flyer':(3,116,['fly1','fly2','dead'])}
sheet=Image.new('RGBA',(512,384),(0,0,0,0))
out={}
for row,(n,(cnt,tw,names)) in enumerate(spec.items()):
    k=key(f'{ROOT}/viruses/gen/{n}.jpg'); cs=[k.crop(b) for b in split(k,cnt)]
    sc=tw/cs[0].width
    for c in cs:
        if c.width*sc>124: sc=124/c.width
        if c.height*sc>124: sc=124/c.height
    frames=[]
    for nm,c in zip(names,cs):
        w,h=c.width*sc,c.height*sc
        if n=='ground' and nm=='p1': w,h=w*1.12,h*0.84; nm='move1'
        if n=='ground' and nm=='p2': w,h=w*0.88,h*1.10; nm='move2'
        w=min(w,126); h=min(h,126)
        c=c.resize((round(w),round(h)),Image.LANCZOS)
        f=Image.new('RGBA',(128,128),(0,0,0,0))
        yb=128 if n!='flyer' or nm=='dead' else 128-int((128-h)/2)
        f.alpha_composite(c,((128-c.width)//2, yb-c.height))
        f.save(f'{ROOT}/sprites/viruses/{n}_{nm}.png'); frames.append(nm)
        sheet.alpha_composite(f,(len(frames)*128-128,row*128))
    out[n]=frames
sheet.save(ROOT+'/build_assets/spritesheet_viruses.png')
bg=Image.new('RGBA',(512+20,384+20),(12,14,34,255)); bg.alpha_composite(sheet,(10,10)); bg.save(ROOT+'/sprites/contact_sheet_viruses.png')
print(out)
