#!/usr/bin/env python3
"""Original schematic DualSense artwork, aligned to the game's controller diagram."""
import os
# The label font: DejaVu Sans Bold. MW2_PS5_FONT names the builder bundle's copy.
FONT=os.environ.get('MW2_PS5_FONT') or '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
import argparse,pathlib
from PIL import Image,ImageDraw,ImageFont
p=argparse.ArgumentParser();p.add_argument('output',type=pathlib.Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
S=3
im=Image.new('RGBA',(512*S,512*S));d=ImageDraw.Draw(im)
def poly(points,fill,outline=None,width=1):
 pts=[(round(x*S),round(y*S)) for x,y in points];d.polygon(pts,fill=fill)
 if outline:d.line(pts+[pts[0]],fill=outline,width=width*S,joint='curve')
def ellipse(box,fill,outline=None,width=1):d.ellipse(tuple(int(x*S) for x in box),fill=fill,outline=outline,width=width*S)
def rect(box,fill,r=4,outline=None,width=1):d.rounded_rectangle(tuple(int(x*S) for x in box),radius=r*S,fill=fill,outline=outline,width=width*S)
def line(points,fill,width=2):d.line([(x*S,y*S) for x,y in points],fill=fill,width=width*S,joint='curve')
def text(x,y,s,size=16,fill='#eeeeef'):
 f=ImageFont.truetype(FONT,size*S);d.text((x*S,y*S),s,font=f,fill=fill,anchor='mm')
# Smooth cubic outline, sampled deterministically for a dependency-free build.
points=[(142,148)]
def curve(c1,c2,end):
 start=points[-1]
 for n in range(1,33):
  t=n/32;u=1-t;points.append((u**3*start[0]+3*u*u*t*c1[0]+3*u*t*t*c2[0]+t**3*end[0],u**3*start[1]+3*u*u*t*c1[1]+3*u*t*t*c2[1]+t**3*end[1]))
curve((100,145),(82,175),(68,226));curve((45,302),(40,382),(69,405));curve((88,423),(135,363),(157,340));curve((201,326),(311,326),(355,340));curve((377,363),(424,423),(443,405));curve((472,382),(467,302),(444,226));curve((430,175),(412,145),(370,148));curve((310,160),(202,160),(142,148))
rect((126,129,169,153),'#36383e',r=6);rect((343,129,386,153),'#36383e',r=6)
poly(points,'#e7e8ed','#a0a2aa',2)
# Dark central panel and two symmetric sticks.
poly([(174,230),(338,230),(355,337),(315,353),(197,353),(157,337)],'#272a31')
rect((187,164,325,226),'#343740',r=13,outline='#5594ca',width=2)
for x in range(201,318,8):
 for y in range(179,217,8):ellipse((x,y,x+1,y+1),'#656a74')
rect((159,176,170,195),'#343740',r=5);rect((341,176,352,195),'#343740',r=5)
for y in (182,186,190):line([(343,y),(350,y)],'#dddde0',1)
for cx in (195,314):
 ellipse((cx-34,271,cx+34,339),'#181a20','#696d77',2);ellipse((cx-26,279,cx+26,331),'#41454d','#818690',2)
 text(cx,305,'L' if cx==195 else 'R',17)
# D-pad upper left, in the DualSense position.
for b in [(126,204,142,229),(126,237,142,262),(105,225,130,241),(138,225,163,241)]:rect(b,'#40444c',r=4,outline='#858991')
# Right face controls retain the stock callout alignment.
for cx,cy in [(378,195),(410,225),(378,258),(345,225)]:ellipse((cx-14,cy-14,cx+14,cy+14),'#444851','#9499a2',1)
line([(378,186),(386,201),(370,201),(378,186)],'#eeeeef',2)
ellipse((403,218,417,232),None,'#eeeeef',2)
line([(371,251),(385,265)],'#eeeeef',2);line([(385,251),(371,265)],'#eeeeef',2)
rect((338,218,352,232),None,r=0,outline='#eeeeef',width=2)
text(148,149,'L2',11,fill='#22252a');text(364,149,'R2',11,fill='#22252a')
rect((246,244,266,257),'#d8dae0',r=5);rect((247,266,265,273),'#a6a8af',r=3)
body=im.resize((512,512),Image.Resampling.LANCZOS);body.save(a.output/'controller-preview.png');(a.output/'controller.rgba').write_bytes(body.tobytes())
# Preserve label anchor positions, redirect left-stick/D-pad and Options/touchpad callouts.
mask=Image.new('RGB',(512*S,512*S));draw=ImageDraw.Draw(mask)
paths=[[(98,131),(146,131)],[(83,157),(119,157)],[(414,131),(364,131)],[(426,157),(391,157)],[(442,204),(391,189)],[(454,239),(424,229)],[(459,268),(359,231)],[(462,293),(390,266)],[(55,233),(99,233),(195,305)],[(195,398),(175,360),(134,233)],[(314,370),(314,305)],[(214,91),(214,192),(256,205)],[(300,123),(321,150),(346,185)]]
for pts in paths:
 draw.line([(x*S,y*S) for x,y in pts],fill='white',width=2*S,joint='curve');x,y=pts[-1];draw.ellipse(((x-2)*S,(y-2)*S,(x+2)*S,(y+2)*S),fill='white')
mask=mask.resize((512,512),Image.Resampling.LANCZOS).convert('RGBA');mask.save(a.output/'callouts-preview.png');(a.output/'callouts.rgba').write_bytes(mask.tobytes())
for n in range(1,5):
 badge=Image.new('RGBA',(128,128));bd=ImageDraw.Draw(badge);bd.rounded_rectangle((8,8,120,120),radius=24,fill='#282c34',outline='#cbd0da',width=4);font=ImageFont.truetype(FONT,78);bd.text((64,64),str(n),font=font,anchor='mm',fill='white');badge=badge.resize((32,32),Image.Resampling.LANCZOS);(a.output/f'player{n}.rgba').write_bytes(badge.tobytes())

# The original player badge background is an Xbox Guide logo. Replace it too.
home=Image.new('RGBA',(256,256));hd=ImageDraw.Draw(home);hd.ellipse((10,10,246,246),fill='#242830',outline='#d5d9df',width=9)
f=ImageFont.truetype(FONT,100);hd.text((128,128),'PS',font=f,anchor='mm',fill='white')
home=home.resize((64,64),Image.Resampling.LANCZOS);home.save(a.output/'home-preview.png');(a.output/'home.rgba').write_bytes(home.tobytes())
