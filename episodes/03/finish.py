from cut import *
cues=[(0,'See those|cables?'),(1.42,'In a few seconds,'),(2.65,'they’re going|to be cut.'),(4.1,'This is actual|footage'),(5.85,'from the landing'),(6.7,'of Perseverance|on Mars.'),(8.5,'Now, look at that|parachute.'),(10.5,'It’s enormous.'),(12,'And even with it|wide open,'),(14.1,'the rover was still|falling'),(15.7,'way too fast.'),(17,'So the crew|back on Earth'),(19,'had packed a|flying crane.'),(21.2,'Watch what happens'),(22.7,'when we switch|cameras.'),(24.4,'We’re looking down|at the rover.'),(26.55,'Now we’re on|the rover,'),(28,'looking up.'),(29.3,'Those rockets|stay up there.'),(31.3,'Only the wheels|have to land.'),(33.6,'The instant|the wheels touch,'),(35.65,'the cables|snap free.'),(37.4,'And the crane?'),(38.9,'Watch the top|of the frame.'),(40.95,'')]
head='''[Script Info]
PlayResX: 720
PlayResY: 1280
ScaledBorderAndShadow: yes
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Liberation Sans,62,&H00FFFFFF,&H00FFFFFF,&H00181716,&H80000000,-1,0,0,0,100,100,0,0,1,3,2,5,0,0,0,1
Style: Info,Liberation Sans,22,&H00FFFFFF,&H00FFFFFF,&H00181716,&H90000000,-1,0,0,0,100,100,1,0,1,1,1,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
def stamp(t):return f'0:00:{t:05.2f}'
def add(a,b,sty,x,y,s):
    global head
    head+=f'Dialogue: 0,{stamp(a)},{stamp(b)},{sty},,0,0,0,,{{\\pos({x},{y})}}{s}\n'
for (a,s),(b,_) in zip(cues,cues[1:]):
    s=s.replace('|',r'\N{\c&H0052DEFF&}')
    add(a,b,'Sub',335,306 if 19<=a<21 or 26.55<=a<29.3 else 914,r'{\fad(40,40)}'+s)
prev=0
for i,(end,src,rate,crop,title) in enumerate(shots):
    if i<17:add(prev,end,'Info',338,136,'MARS   /   18 FEB 2021' if i<2 else ('HEAT SHIELD   /   1.4×' if i==2 else 'JEZERO CRATER   /   3×' if i==3 else title))
    prev=end
add(39.1,43.8,'Info',337,1060,'FLYAWAY   /   SLOW MOTION')
add(0,43.8,'Info',335,1102,r'{\fs18\fsp0}Courtesy NASA/JPL-Caltech   •   AI narration + recreated sound')
add(41.2,43.8,'Info',335,945,r'{\fad(160,280)\fs26\fsp3}ONE BOLT LATER')
Path('sky.ass').write_text(head)
run('-f','concat','-i','clips.txt','-i','sky.wav','-i','fx.wav','-vf','ass=sky.ass',
    '-filter_complex','[1:a]highpass=f=75,acompressor=threshold=0.055:ratio=3:attack=8:release=130,volume=15dB[v];[2:a]highpass=f=45,volume=-6dB,afade=t=out:st=43:d=1[s];[v][s]amix=inputs=2:normalize=0,alimiter=limit=0.88:level=0,loudnorm=I=-16:LRA=8:TP=-1.5[a]',
    '-map','0:v','-map','[a]','-c:a','aac','-b:a','160k','-ar','48000','-c:v','libx264','-preset','veryfast','-threads','4','-crf','17','-t','44','Perseverance.mp4')
