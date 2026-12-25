from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import math,subprocess
from pathlib import Path
W,H=720,1280
gold='#ffcf38';white='#f6f7ee';cyan='#72e8ef';muted='#a3afbf';ink='#0b1524'
@lru_cache(None)
def font(n):
    return ImageFont.truetype('DejaVuSans-Bold.ttf',n)
def text(x,y,s,n,color=white,limit=585):
    while font(n).getlength(s)>limit:n-=1
    d.text((x,y),s,font=font(n),anchor='mm',fill=color)
def box(x,y,w,h,c,r=8):
    bounds = tuple(round(v) for v in (x, y, x+w, y+h))
    left, top, right, bottom = bounds
    size = min(right-left, bottom-top)
    if size < 1:
        return
    # Leave room for Pillow's inner rectangle even on early animation frames.
    radius = min(r, (size-2)//2)
    if radius < 1:
        d.rectangle(bounds, fill=c)
    else:
        d.rounded_rectangle(bounds, radius=radius, fill=c)
def car(x,y,c,speed):
    x=int(x)
    for k in range(3):
        length=20+speed*(10+k*8)
        d.line((x-14-length,y+8*k,x-14,y+8*k),c,2)
    d.polygon([(x,y),(x+40,y-9),(x+73,y-42),(x+145,y-42),(x+187,y-9),(x+226,y),(x+233,y+28),(x+4,y+28)],fill=c)
    box(x,y,232,31,c,10)
    d.polygon([(x+55,y-9),(x+79,y-36),(x+105,y-36),(x+105,y-9)],fill=ink)
    d.polygon([(x+111,y-36),(x+141,y-36),(x+176,y-9),(x+111,y-9)],fill=ink)
    box(x+211,y+4,18,6,white,2)
    box(x+1,y+4,12,8,'#fc5b41',2)
    for a in [x+44,x+186]:
        d.ellipse((a-24,y+4,a+24,y+52),fill='#060b11',outline=muted,width=2)
        for k in range(5):
            angle=t*speed*5+k*math.tau/5
            d.line((a,y+28,a+14*math.cos(angle),y+28+14*math.sin(angle)),white,4)
        d.ellipse((a-5,y+23,a+5,y+33),fill=c)
def lane(y,speed,c):
    box(42,y+55,616,36,'#233348',4)
    for k in range(6):
        x=54+(k*100-t*speed*110)%600
        d.line((x,y+73,min(x+38,650),y+73),muted,3)
    car(120+speed*27+16*math.sin(t*1.7),y,c,speed)
    text(515,y-6,str(speed*36),65,c)
    text(515,y+36,'km/h',24)
def blocks(n,start):
    size=76
    for j in range(n*n):
        x=346+(j%n-(n-1)/2)*size
        y=605+(j//n-(n-1)/2)*size
        f=min(1,max(0,(t-start-.09*j)*5))
        box(x-33,y-33,66,66,'#263448')
        if f:box(x-33*f,y-33*f,66*f,66*f,gold)
caps=[(0,'Two identical cars.'),(1.6,'One is going|twice as fast.'),(3.8,'How much more energy'),(5.5,'do its brakes|have to handle?'),(7.4,'If you guessed double,'),(9,'watch the yellow squares.'),(11,'At 36 kilometers per hour,'),(13.5,'this car carries|50 kilojoules'),(15.6,'of kinetic energy.'),(17,'At 72, it carries 200.'),(20,'That’s four times|the energy.'),(22,'Here’s why.'),(23,'Speed appears twice|in the equation.'),(25.7,'Double it, and you get|two times two.'),(28.5,'So what happens at|triple the speed?'),(31.7,'Nine times the energy.')]
p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','720x1280','-r','30','-i','-','-i','speed.wav','-c:v','libx264','-preset','veryfast','-crf','17','-threads','4','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','OneBoltLater02.mp4'],stdin=subprocess.PIPE)
for frame in range(34*30):
    t=frame/30
    im=Image.new('RGB',(W,H),ink)
    d=ImageDraw.Draw(im)
    for x in range(0,720,40):
        d.line((x,0,x,1280),'#101d2d')
    for y in range(0,1280,40):d.line((0,y,720,y),'#101d2d')
    text(346,92,'ONE BOLT LATER     /     PHYSICS   02',21,gold)
    if t<7.4:
        text(346,218,'2× SPEED',88)
        text(346,316,'2× ENERGY?',84,gold)
        lane(490,1,cyan);lane(695,2,gold)
        text(346,845,'1,000 kg each   •   ideal braking',26,muted)
    elif 23<=t<28.5:
        text(346,226,'THE MATH',64,gold)
        text(346,390,'E = ½ m v²',82)
        text(346,520,'v × v',80,cyan)
        if t>=25.4:text(346,667,'2 × 2 = 4',86,gold)
        text(346,795,'Same mass   •   double speed',29,muted)
    else:
        n=1 if t<17 else 2 if t<28.5 else 3
        quiz=28.5<=t<31.7
        text(346,196,'1,000 kg   /   KINETIC ENERGY',31,muted)
        lane(335,n,gold if n>1 else cyan)
        if quiz:text(346,601,'?',154,gold)
        else:blocks(n,7.6 if n==1 else 17 if n==2 else 31.7)
        text(346,798,'1 square = 50 kJ' if t<11 else 'HOW MANY kJ?' if quiz else str(n*n*50)+' kJ',67,gold)
    for k,s in enumerate(next(s for a,s in reversed(caps) if t>=a).split('|')):
        text(346,932+k*57,s,44,white,548)
    text(346,1075,'AI narration   •   Illustrative model',20,muted)
    d.line((68,1120,68+545*t/34,1120),gold,5)
    p.stdin.write(im.tobytes())
p.stdin.close()
if p.wait():raise RuntimeError('Render failed')
