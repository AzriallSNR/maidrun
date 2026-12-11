
import re, shutil, os, json, glob
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.path.abspath(os.path.join(HERE,'..','..'))
WORK=os.environ.get('MAIDRUN_WORK', os.path.join(REPO,'work'))
SRC=os.path.join(REPO,'tools','base','original_index.html')
DST_DIR=os.environ.get('MAIDRUN_OUT', os.path.join(WORK,'web-build'))
s=open(SRC,encoding='utf-8').read()
count=0
def rep(old,new,n=1):
    global s,count
    c=s.count(old)
    if c!=n: raise SystemExit(f'expected {n} got {c} for: {old[:90]!r}')
    s=s.replace(old,new); count+=1
D=json.load(open(os.path.join(REPO,'tools','art','designs.json')))
THEME={'mara':'#b46bff','kira':'#2ee59d','lyra':'#c9a2ff','sera':'#ff3b5c','iris':'#2fd3d3','hera':'#ff8a1f','aria':'#d9a45b','vess':'#3fd0b5','suki':'#ff3344','lexi':'#ff4d6d','taka':'#3aa8ff','kurumi':'#ff1f4b'}
maids=[{'id':k,'name':v['display'],'role':v['role'],'theme':v.get('theme',THEME.get(k,'#00e5ff'))} for k,v in D.items()]
exec(''.join(open(os.path.join(HERE,f'patch_parts{i}.py'),encoding='utf-8').read() for i in range(1,10)))
s=s.replace('@@MAIDS_JSON@@', json.dumps(maids, ensure_ascii=False)).replace('@@BUILD_VER@@','20261211f')
if os.path.exists(DST_DIR): shutil.rmtree(DST_DIR)
os.makedirs(DST_DIR+'/assets/Spritesheets')
for f in ['spritesheet_items.png','spritesheet_hud.png']:
    shutil.copy(os.path.join(REPO,'game','assets','Spritesheets',f), DST_DIR+'/assets/Spritesheets/')
for f in (glob.glob(os.path.join(WORK,'build_assets','*.png')) or [p for p in glob.glob(os.path.join(REPO,'game','assets','Spritesheets','*.png')) if 'items' not in p and 'hud' not in p]): shutil.copy(f, DST_DIR+'/assets/Spritesheets/')
open(DST_DIR+'/index.html','w',encoding='utf-8').write(s)
open(DST_DIR+'/game.html','w',encoding='utf-8').write(s)
open(DST_DIR+'/nginx.conf','w').write('server {\n  listen 80;\n  server_name _;\n  root /usr/share/nginx/html;\n  index index.html;\n  # always revalidate so browsers pick up new builds (etag keeps it cheap)\n  add_header Cache-Control "no-cache" always;\n  location / { try_files $uri $uri/ =404; }\n}\n')
open(DST_DIR+'/Dockerfile','w').write('FROM nginx:alpine\nCOPY nginx.conf /etc/nginx/conf.d/default.conf\nCOPY index.html game.html /usr/share/nginx/html/\nCOPY assets /usr/share/nginx/html/assets\nEXPOSE 80\n')
print('replacements', count, 'lines', s.count('\n'))
