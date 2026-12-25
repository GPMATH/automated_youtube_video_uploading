"""One Bolt Later • Mars Climate Orbiter. Local render only."""
import sys, subprocess as sp, textwrap, tempfile, wave, random, math
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont

lines=["How did a unit conversion cost NASA a mission to Mars?","In nineteen ninety-nine, the Mars Climate Orbiter was approaching Mars.","Back on Earth, one program recorded tiny thruster impulses in pound-force seconds.","The navigation software expected newton-seconds.","One pound-force second equals about four point four five newton-seconds.","So the navigation team underestimated every one of those little pushes.","The errors added up. The spacecraft flew too low.","NASA never heard from it again."]
times=[0,3.8,8,13,16,21,25,29,32]
titles=['LOST AT MARS','SEPTEMBER 1999','RECORDED','EXPECTED','THE CONVERSION','IMPULSE','TOO LOW','SIGNAL LOST']
gold='#ffca35'
white='#fff7e6'
@lru_cache(None)
def font(size):
    return ImageFont.truetype('DejaVuSans-Bold.ttf',size)
def label(y,s,size,color=white):
    while font(size).getlength(s)>840:
        size-=1
    d.text((515,y),s,font=font(size),anchor='mm',fill=color)
def scratch(folder):
    path=folder+'/track.wav'
    with wave.open(path,'wb') as out:
        out.setparams((1,2,16000,0,'NONE',''))
        for i,line in enumerate(lines):
            n=round(16000*(times[i+1]-times[i]))
            raw=sp.check_output(['ffmpeg','-loglevel','error','-f','lavfi','-i',
                'flite=voice=slt:text='+line.replace(',', ' '),'-ar','16000','-f','s16le','-'])
            a=np.frombuffer(raw,'<i2')
            if len(a)>n:
                a=np.interp(np.linspace(0,len(a)-1,n),np.arange(len(a)),a).astype('<i2')
            out.writeframes(a.tobytes().ljust(n*2,b'\0'))
    return path

bg=Image.new('RGB',(1080,1920),'#091120')
d=ImageDraw.Draw(bg)
rng=random.Random(23)
for _ in range(650):
    x,y=rng.randrange(1080),rng.randrange(1920)
    d.ellipse((x,y,x+2,y+2),rng.choice(['#516079','#233553','#cdd9e7']))
# Shaded globe and contour bands
y,x=np.mgrid[-380:381,-380:381]/380
z=np.sqrt(np.clip(1-x*x-y*y,0,1))
b=np.clip(.22+.55*z-.52*x-.36*y+.06*np.sin(38*y+5*np.sin(7*x+3*z))+.03*np.sin(120*y+14*x),0,1)
mars=Image.fromarray(np.stack([255*b,112*b**2,64*b**2,255*(z>0)],2).astype('uint8'))
def probe(x,y):
    for k in (-1,1):
        for j in range(4):
            a=x+k*(42+31*j)
            d.rectangle((a-14,y-28,a+14,y+28),'#22588f','#9edfff',2)
            d.line((a-14,y,a+14,y),'#9edfff',2)
    d.rectangle((x-34,y-35,x+34,y+35),gold)
    d.line((x,y-35,x,y-70),white,5)
    d.chord((x-37,y-94,x+37,y-47),0,180,white)

with tempfile.TemporaryDirectory() as tmp:
    track=sys.argv[1] if len(sys.argv)>1 else scratch(tmp)
    proc=sp.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24',
        '-s','1080x1920','-r','30','-i','-','-i',track,'-af','apad','-t','32',
        '-c:v','libx264','-preset','veryfast','-threads','4','-crf','18','-pix_fmt','yuv420p',
        '-c:a','aac','-b:a','160k','-movflags','+faststart','OneBoltLater01.mp4'],stdin=sp.PIPE)
    for frame in range(960):
        t=frame/30
        i=max(j for j,v in enumerate(times) if t>=v)
        p=(t-times[i])/(times[i+1]-times[i])
        im=bg.copy()
        d=ImageDraw.Draw(im)
        label(155,'O N E   B O L T   L A T E R     /     01',32,gold)
        label(335,titles[i],99)
        if i in (0,1,6,7):
            im.paste(mars,(175,540),mars)
            d.arc((-200,470,1300,1230),185,355,gold,5)
            if i!=7:
                a=math.pi*(1.15+.7*p)
                probe(550+int(750*math.cos(a)),850+int((380 if i!=6 else 380-170*p)*math.sin(a)))
            else:
                d.line((145,875,890,875),white,4)
                label(960,'23 SEP 1999',46)
        elif i in (2,3):
            probe(515,675)
            label(880,['lbf · s','N · s'][i-2],178,gold)
            label(1080,['GROUND PROGRAM','NAVIGATION MODEL'][i-2],46)
            d.line((220,1160,220+590*p,1160),gold,7)
        else:
            label(605,'1 lbf · s  ≈  4.45 N · s',78,gold)
            for k,(name,length) in enumerate([('MODELED    1 N · s',155),('ACTUAL    4.45 N · s',690)]):
                yy=810+k*220
                d.text((160,yy),name,font=font(43),fill=white)
                d.rectangle((160,yy+80,160+length*min(1,p*3),yy+141),[white,gold][k])
        cues=[(0,"How did a unit conversion"),(1.6,"cost NASA a mission to Mars?"),
              (3.8,"In 1999, the Mars Climate Orbiter"),(6.4,"was approaching Mars."),
              (8,"Back on Earth, one program"),(9.8,"recorded tiny thruster impulses"),(11.45,"in pound-force seconds."),
              (13,"The navigation software"),(14.25,"expected newton-seconds."),
              (16,"One pound-force second"),(17.6,"equals about 4.45"),(19.55,"newton-seconds."),
              (21,"So the navigation team"),(22.3,"underestimated every one"),(23.7,"of those little pushes."),
              (25,"The errors added up."),(26.55,"The spacecraft flew too low."),(29,"NASA never heard from it again.")]
        part=next(s for start,s in reversed(cues) if t>=start).split()
        for k,row in enumerate(textwrap.wrap(' '.join(part),21)):
            label(1390+k*82,row,68,gold if k else white)
        d.rectangle((110,1630,110+810*t/32,1637),gold)
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError('Render failed')
