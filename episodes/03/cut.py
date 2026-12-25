import subprocess as sp,hashlib
from pathlib import Path
assert hashlib.sha256(Path('mars.mp4').read_bytes()).hexdigest()=='ec60dfbabaf4727c34df96edca18e8ca5af5df6440cd76df8ceddf20831b07d3'
# end time, source in, source rate, crop width height x y, camera
shots=[
(1.6,172,1,'696:1072:140:2','SKY CRANE  /  ROVER'),
(4.1,175.6,1,'294:522:370:556','DESCENT STAGE'),
(6.7,31.5,1.4,'504:896:712:2','HEAT SHIELD'),
(8.5,109,3,'504:896:782:2','JEZERO CRATER'),
(10.3,13.07,1,'426:758:1230:150','PARACHUTE'),
(12.1,15.2,1,'426:758:1230:150','PARACHUTE'),
(14.1,19.5,1,'426:758:304:150','PARACHUTE   /   SLOW MOTION'),
(17.2,141,5,'504:896:748:2','DESCENT   /   5×'),
(19.2,169.55,1,'696:1072:140:2','SKY CRANE  /  ROVER'),
(21.3,171.55,1,'306:544:312:4','LOOKING UP'),
(24.4,171,1,'696:1072:140:2','SKY CRANE  /  ROVER'),
(26.5,174.1,1,'294:522:364:556','LOOKING DOWN'),
(29.3,176.2,1,'306:544:314:4','LOOKING UP'),
(31.3,177.8,1,'696:1072:140:2','SKY CRANE  /  ROVER'),
(33.7,179.8,1,'294:522:362:556','DESCENT STAGE'),
(37.4,182.2,.92,'696:1072:140:2','TOUCHDOWN   /   SLOWED'),
(39.1,185.61,.51,'294:522:418:556','RELEASE   /   SLOWED'),
(41,187.54,.46,'448:796:812:78','ROVER   /   SLOWED'),
(44,188.42,.56,'448:796:802:78','FLYAWAY   /   SLOWED')]
def run(*a):sp.run(['ffmpeg','-nostdin','-v','error','-y',*a],check=True)
prev=0
for i,(end,src,rate,crop,title) in enumerate(shots):
    n=round((end-prev)*30)
    prev=end
    name=f'cut{i:02}.mp4'
    if Path(name).exists():continue
    filters=f'crop={crop},setpts=(PTS-STARTPTS)/{rate},fps=30,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,eq=contrast=1.065:saturation=1.09'
    if i==18:filters+=',eq=contrast=1.35:brightness=0.025'
    if i==18:filters+=',fade=t=out:st=2.72:d=0.28'
    run('-ss',str(src),'-i','mars.mp4','-an','-vf',filters,'-frames:v',str(n),'-c:v','libx264','-preset','veryfast','-threads','4','-crf','16','-pix_fmt','yuv420p',name)
Path('clips.txt').write_text(''.join(f'file cut{i:02}.mp4\n' for i in range(len(shots))))
