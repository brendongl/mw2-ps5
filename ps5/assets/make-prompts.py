#!/usr/bin/env python3
"""Generate DualSense glyphs for an owned decoded atlas; no game assets distributed."""
import os
# The label font: DejaVu Sans Bold. MW2_PS5_FONT names the builder bundle's copy.
FONT=os.environ.get('MW2_PS5_FONT') or '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
import argparse,json,pathlib
from PIL import Image,ImageDraw,ImageFont
p=argparse.ArgumentParser();p.add_argument('atlas',type=pathlib.Path);p.add_argument('regions',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=False)
def icon(code,w,h):
 s=4;im=Image.new('RGBA',(w*s,h*s));d=ImageDraw.Draw(im);W,H=im.size
 white=(245,245,245,255);dark=(30,32,36,245);edge=(160,165,174,255)
 m=max(2*s,min(W,H)//12);stroke=max(2*s,min(W,H)//13)
 if code in (1,2,3,4):
  side=min(W,H);cx,cy=W/2,H/2;r=side/2-m
  d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=dark,outline=edge,width=s);r*=.52
  if code==1:
   d.line((cx-r,cy-r,cx+r,cy+r),fill=white,width=stroke);d.line((cx+r,cy-r,cx-r,cy+r),fill=white,width=stroke)
  elif code==2:d.ellipse((cx-r,cy-r,cx+r,cy+r),outline=white,width=stroke)
  elif code==3:d.rectangle((cx-r,cy-r,cx+r,cy+r),outline=white,width=stroke)
  else:d.line([(cx,cy-r*1.15),(cx+r*1.05,cy+r*.85),(cx-r*1.05,cy+r*.85),(cx,cy-r*1.15)],fill=white,width=stroke,joint='curve')
 elif code in (20,21,22,23):
  # Four separate DualSense direction buttons; highlight the indicated direction.
  for direction,box in [('up',(.38,.08,.62,.38)),('down',(.38,.62,.62,.92)),('left',(.08,.38,.38,.62)),('right',(.62,.38,.92,.62))]:
   selected=direction=={20:'up',21:'down',22:'left',23:'right'}[code]
   d.rounded_rectangle(tuple(v*(W if i%2==0 else H) for i,v in enumerate(box)),radius=s,fill=white if selected else dark,outline=edge,width=s)
 elif code==14:
  d.rounded_rectangle((m,m,W-m,H-m),radius=2*s,fill=dark,outline=edge,width=s)
  for y in [.33,.5,.67]:d.line((W*.28,H*y,W*.72,H*y),fill=white,width=2*s)
 elif code==15:
  d.rounded_rectangle((m,H*.22,W-m,H*.78),radius=3*s,fill=dark,outline=white,width=s)
  for x in [.35,.5,.65]:d.ellipse((W*x-s,H*.47,W*x+s,H*.47+2*s),fill=edge)
 else:
  label={5:'L1',6:'R1',18:'L2',19:'R2',16:'L',17:'R',188:'L3',189:'R3'}[code]
  d.rounded_rectangle((m,m,W-m,H-m),radius=3*s,fill=dark,outline=edge,width=s)
  size=int(min(H*.62,W*.73/len(label)*1.6));f=ImageFont.truetype(FONT,size)
  box=d.textbbox((0,0),label,font=f);d.text(((W-(box[2]-box[0]))/2-box[0],(H-(box[3]-box[1]))/2-box[1]),label,font=f,fill=white)
 return im.resize((w,h),Image.Resampling.LANCZOS)
im=Image.open(a.atlas).convert('RGBA');seen={};report=[]
for r in json.loads(a.regions.read_text()):
 if r['font']=='fonts/consoleFont':continue
 box=tuple(r['bounds']);code=r['code']
 if box in seen:
  assert seen[box]==code,'conflicting atlas glyph aliases'
  continue
 seen[box]=code;x,y,x1,y1=box;w,h=x1-x,y1-y
 assert w>=20 and h>=20
 im.paste(icon(code,w,h),(x,y));report.append({'code':code,'bounds':box})
(a.output/'gamefonts.rgba').write_bytes(im.tobytes());im.save(a.output/'gamefonts-preview.png')
button=icon(1,32,32);(a.output/'button-a.rgba').write_bytes(button.tobytes());button.save(a.output/'button-a-preview.png')
(a.output/'regions.json').write_text(json.dumps(report,indent=2)+'\n')
print('generated',len(report),'unique PlayStation glyph regions and standalone Cross')
