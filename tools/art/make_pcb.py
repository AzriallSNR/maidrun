import os
WORK=os.environ.get('MAIDRUN_WORK', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'work'))

from PIL import Image, ImageDraw
import random, os
S=4; T=128*S
OUT=WORK+'/sprites/pcb'; os.makedirs(OUT,exist_ok=True)
SUB=(14,58,44); SUB2=(11,46,36); MASK_EDGE=(8,32,26)
COP=(196,122,58); COPH=(232,168,96); GOLD=(222,180,74); GOLDH=(255,226,140)
OUTL=(6,18,14); GLOW=(90,255,220)
def r(v): return int(v*S)
def base(fill=SUB):
    im=Image.new('RGBA',(T,T),fill+(255,)); return im, ImageDraw.Draw(im)
def trace_h(d,y,x0,x1,w=7):
    d.rectangle([r(x0),r(y-w/2),r(x1),r(y+w/2)],fill=COP); d.rectangle([r(x0),r(y-w/2),r(x1),r(y-w/2+2)],fill=COPH)
def trace_v(d,x,y0,y1,w=7):
    d.rectangle([r(x-w/2),r(y0),r(x+w/2),r(y1)],fill=COP); d.rectangle([r(x-w/2),r(y0),r(x-w/2+2),r(y1)],fill=COPH)
def pad(d,x,y,rad=9,hole=True):
    d.ellipse([r(x-rad),r(y-rad),r(x+rad),r(y+rad)],fill=GOLD,outline=OUTL,width=r(1.5))
    d.ellipse([r(x-rad+3),r(y-rad+2),r(x+rad-5),r(y)],fill=GOLDH)
    if hole: d.ellipse([r(x-3.5),r(y-3.5),r(x+3.5),r(y+3.5)],fill=(10,20,16))
def chip(d,x,y,w,h):
    for i in range(int(w//10)):
        px=x+6+i*10
        d.rectangle([r(px),r(y-5),r(px+4),r(y+h+5)],fill=(200,200,210))
    d.rounded_rectangle([r(x),r(y),r(x+w),r(y+h)],radius=r(3),fill=(28,30,38),outline=OUTL,width=r(2))
    d.rectangle([r(x+3),r(y+3),r(x+w-3),r(y+6)],fill=(50,54,66))
    d.ellipse([r(x+5),r(y+h-10),r(x+10),r(y+h-5)],fill=(70,74,90))
def cap(d,x,y):
    d.rounded_rectangle([r(x),r(y),r(x+18),r(y+10)],radius=r(2),fill=(170,120,70),outline=OUTL,width=r(1.5))
    d.rectangle([r(x),r(y),r(x+4),r(y+10)],fill=(210,210,220)); d.rectangle([r(x+14),r(y),r(x+18),r(y+10)],fill=(210,210,220))
def top_band(d):
    # walkable surface: gold edge-connector rail with glowing top line
    d.rectangle([0,0,T,r(22)],fill=(16,70,52))
    for i in range(8):
        x=i*16+3
        d.rounded_rectangle([r(x),r(5),r(x+10),r(20)],radius=r(2),fill=GOLD,outline=OUTL,width=r(1))
        d.rectangle([r(x+2),r(6),r(x+4),r(18)],fill=GOLDH)
    d.rectangle([0,0,T,r(3)],fill=GLOW)
    d.rectangle([0,r(3),T,r(5)],fill=(40,170,140))
    d.rectangle([0,r(22),T,r(25)],fill=MASK_EDGE)
def body_traces(d,variant=0):
    trace_h(d,46,0,128); trace_h(d,92,0,128)
    if variant==0:
        trace_v(d,40,46,92); pad(d,40,46); pad(d,40,92); pad(d,96,70,7)
        trace_h(d,70,96,128,5)
    else:
        trace_v(d,88,46,128); pad(d,88,46); pad(d,24,92,7); cap(d,52,62)
def side(d,left=True):
    x0,x1=(0,r(6)) if left else (T-r(6),T)
    d.rectangle([x0,0,x1,T],fill=OUTL)
    # bevel
    xx=(r(6),r(9)) if left else (T-r(9),T-r(6))
    d.rectangle([xx[0],r(3),xx[1],T],fill=(30,100,78))
def save(im,name): im.resize((128,128),Image.LANCZOS).save(f'{OUT}/{name}.png')
im,d=base(); top_band(d); body_traces(d,0); save(im,'pcbMid')
im,d=base(); top_band(d); body_traces(d,1); save(im,'pcbMid2')
im,d=base(); top_band(d); body_traces(d,0); side(d,True); save(im,'pcbLeft')
im,d=base(); top_band(d); body_traces(d,1); side(d,False); save(im,'pcbRight')
im,d=base(SUB2); trace_h(d,46,0,128); trace_h(d,92,0,128); trace_v(d,64,0,128); pad(d,64,46); pad(d,64,92); save(im,'pcbFill')
im,d=base(SUB2); trace_h(d,46,0,128); trace_h(d,92,0,128); chip(d,30,56,68,26); save(im,'pcbFillChip')
# preview strip
names=['pcbLeft','pcbMid','pcbMid2','pcbMid','pcbRight','pcbFill','pcbFillChip']
strip=Image.new('RGBA',(128*len(names)+16,160),(13,16,53,255))
for i,n in enumerate(names): strip.alpha_composite(Image.open(f'{OUT}/{n}.png'),(8+i*128,16))
strip.save(WORK+'/sprites/contact_sheet_pcb.png')
sheet=Image.new('RGBA',(768,128),(0,0,0,0))
for i,n in enumerate(['pcbLeft','pcbMid','pcbMid2','pcbRight','pcbFill','pcbFillChip']): sheet.alpha_composite(Image.open(f'{OUT}/{n}.png'),(i*128,0))
sheet.save(WORK+'/build_assets/spritesheet_pcb.png')
# 60px game-scale preview
g=Image.new('RGBA',(480,90),(13,16,53,255))
seq=['pcbLeft','pcbMid','pcbMid2','pcbMid','pcbMid2','pcbRight']
for i,n in enumerate(seq): g.alpha_composite(Image.open(f'{OUT}/{n}.png').resize((60,60),Image.LANCZOS),(20+i*60,20))
g.resize((960,180),Image.NEAREST).save(WORK+'/sprites/pcb_gamescale_x2.png')
print('ok')
