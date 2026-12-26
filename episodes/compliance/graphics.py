"""Generate substantive, source-linked documentary diagrams as safe ASS overlays.
The content, labels and measurements must be editorially verified, not invented.
"""
from __future__ import annotations
import math
from urllib.parse import urlsplit

KINDS={"context","comparison","mechanism","callout"}
PALETTES={
    "field_notes":("D5E6EE","4DDBC6"), "investigation":("E9E5D7","68C3FF"),
    "data_story":("E6EEF9","E6B35C"), "contrast":("F0E7DF","E194A8"),
    "mechanism":("DFF2E6","8CD8FF"), "cinematic":("F2ECE0","FFE4AA"),
}
def number(value):
    if type(value) not in (int,float) or not math.isfinite(value): raise ValueError("Invalid graphic number")
    return float(value)
def safe_text(s,n):
    if not isinstance(s,str) or not s.strip() or len(s)>n or any(ord(c)<32 for c in s): raise ValueError("Invalid graphic text")
    return s.replace("\\","／").replace("{","(").replace("}",")")
def validate_graphics(items,total,description):
    if not isinstance(items,list) or len(items)>30: raise ValueError("Invalid graphic list")
    prior_end=0
    for g in items:
        a,b=number(g["start"]),number(g["end"])
        if a<prior_end-.001 or b<=a or b>total+.01 or not 1.5<=b-a<=15: raise ValueError("Graphic timeline")
        prior_end=b
        kind=g["kind"]
        if kind not in KINDS: raise ValueError("Unsupported graphic kind")
        if g.get("anchor","right") not in ("left","right"):raise ValueError("Graphic anchor")
        safe_text(g["heading"],44)
        lines=g["lines"]
        if not isinstance(lines,list) or not 1<=len(lines)<=3: raise ValueError("Graphic labels")
        for line in lines: safe_text(line,42)
        url=g["source_ref"]
        if not isinstance(url,str) or urlsplit(url).scheme!="https" or not urlsplit(url).hostname or url not in description:raise ValueError("Graphic source must be cited in description")
        if kind=="comparison":
            values=g["values"]
            if len(lines)!=2 or not isinstance(values,list) or len(values)!=2 or min(map(number,values))<0 or max(map(number,values))<=0:raise ValueError("Comparison needs two comparable nonnegative values")
            safe_text(g["unit"],15)
        elif kind=="mechanism":
            if len(lines)<2: raise ValueError("Mechanism must have at least two linked steps")
        elif kind=="callout":
            point=g.get("point")
            if not isinstance(point,list) or len(point)!=2 or not .03<=number(point[0])<=.97 or not .26<=number(point[1])<=.68: raise ValueError("Callout point must be in safe visible picture area")
    return items
def stamp(t):
    t=round(t*100)
    return f"{t//360000}:{t//6000%60:02d}:{t//100%60:02d}.{t%100:02d}"
def ass_color(rgb):return "&H"+rgb[4:6]+rgb[2:4]+rgb[:2]+"&"
def ev(a,b,layer,body):
    return f"Dialogue: {layer},{stamp(a)},{stamp(b)},Graphic,,0,0,0,,{body}\n"
def text(a,b,x,y,value,size,color,bold=False,align=7):
    settings=f"\\an{align}\\pos({int(x)},{int(y)})\\fs{int(size)}\\b{1 if bold else 0}\\1c{ass_color(color)}\\bord0\\shad0"
    return ev(a,b,4,"{"+settings+"}"+safe_text(str(value),80))
def rect(a,b,x,y,w,h,color,alpha="00",layer=2):
    if w<1 or h<1:return ""
    return ev(a,b,layer,"{\\an7\\pos("+f"{int(x)},{int(y)}"+")\\p1\\bord0\\shad0\\1a&H"+alpha+"&\\1c"+ass_color(color)+"}"+f"m 0 0 l {int(w)} 0 {int(w)} {int(h)} 0 {int(h)}"+"{\\p0}")
def target(a,b,x,y,r,color):
    # Four corner brackets (non-obstructive and clearly distinguishable from source).
    out=""
    for dx,dy in [(-r,-r),(r,-r),(-r,r),(r,r)]:
        out+=rect(a,b,x+dx-(11 if dx>0 else 0),y+dy,22,3,color,layer=3)
        out+=rect(a,b,x+dx,y+dy-(11 if dy>0 else 0),3,22,color,layer=3)
    return out
def add_style(header):
    return header.replace("[Events]","Style: Graphic,Liberation Sans,32,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n[Events]")
def render_events(items,width,height,style="field_notes"):
    fg,accent=PALETTES.get(style,PALETTES["field_notes"])
    tall=height>width
    w=width-96 if tall else 720
    top=52 if tall else 40
    out=""
    for g in items:
        a,b=g["start"],g["end"];kind=g["kind"];lines=g["lines"]
        # NOAA and similar footage often carries an upper-left logo. Default to
        # the right in landscape; reviewer can choose left if that is safer.
        left=48 if tall or g.get("anchor","right")=="left" else width-w-48
        heading=g["heading"];h={"context":108+len(lines)*31,"comparison":205,"mechanism":94+len(lines)*43,"callout":108+len(lines)*31}[kind]
        out+=rect(a,b,left,top,w,h,"101C28","17")
        out+=rect(a,b,left,top,5,h,accent)
        out+=text(a,b,left+20,top+12,heading,29,accent,True)
        y=top+60
        if kind=="comparison":
            maximum=max(g["values"])
            for lab,val in zip(lines,g["values"]):
                out+=text(a,b,left+20,y,lab,23,fg,True)
                formatted=f"{val:g} {g['unit']}"
                out+=text(a,b,left+w-20,y,formatted,23,accent,True,9)
                out+=rect(a,b,left+20,y+31,w-40,13,"344657")
                out+=rect(a,b,left+20,y+31,(w-40)*val/maximum,13,accent,layer=3)
                y+=64
        elif kind=="mechanism":
            for i,label in enumerate(lines,1):
                out+=rect(a,b,left+20,y,32,31,accent,"00",3)
                out+=text(a,b,left+36,y+2,str(i),21,"101C28",True,8)
                out+=text(a,b,left+64,y+2,label,24,fg,True)
                if i<len(lines):out+=rect(a,b,left+35,y+31,3,12,accent,layer=3)
                y+=43
        else:
            for label in lines:
                out+=text(a,b,left+20,y,label,25,fg)
                y+=31
            if kind=="callout":
                point=g["point"];out+=target(a,b,point[0]*width,point[1]*height,28 if tall else 42,accent)
    return out

def wrap_caption(s,width=720):
    """Wrap at word boundaries; do not alter transcript/manifest text."""
    import textwrap
    # Regular Liberation Sans at 48 px in Shorts, 56 in landscape.
    # Keep visual lines conservative and leave a safe margin.
    limit=23 if width==720 else 46
    return "\n".join(line for part in s.splitlines() for line in textwrap.wrap(part,width=limit,break_long_words=True,break_on_hyphens=False))
def wrap_credit(s,width=720):
    import textwrap
    return "\n".join(textwrap.wrap(s,width=48 if width==720 else 90,break_long_words=True,break_on_hyphens=False))
