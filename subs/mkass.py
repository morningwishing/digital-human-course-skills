import re,sys
FONT2={'zh':'Noto Sans SC','en':'Noto Sans SC','ja':'Noto Sans JP','ko':'Noto Sans KR'}
def t(s):
    m=re.match(r'(\d+):(\d+):(\d+)[,.](\d+)',s); h,mi,sec,ms=map(int,m.groups()); return f"{h}:{mi:02d}:{sec:02d}.{ms//10:02d}"
def build(srt,lg):
    blocks=[b.strip().split('\n') for b in open(srt,encoding='utf-8').read().strip().split('\n\n')]
    head=f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans SC,46,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,3.2,1.2,2,140,140,46,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev=[]
    for b in blocks:
        a,e=[x.strip() for x in b[1].split('-->')]
        zh=b[2]; sec=b[3] if len(b)>3 else ''
        txt=zh+(r"\N{\fn%s\fs36\b0\c&H8AC9E3&}%s"%(FONT2[lg],sec) if sec else '')
        ev.append(f"Dialogue: 0,{t(a)},{t(e)},Default,,0,0,0,,{txt}")
    return head+'\n'.join(ev)+'\n'
if __name__=='__main__':
    lg,srt,out=sys.argv[1:4]; open(out,'w',encoding='utf-8-sig').write(build(srt,lg))
