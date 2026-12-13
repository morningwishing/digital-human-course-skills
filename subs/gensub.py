import json,sys
sys.path.insert(0,'tools')
from finish import ts
import os
R=os.environ.get('COURSE_ROOT','.').rstrip('/')+'/'  # 项目根，默认当前目录
tl=json.load(open(R+'units/2/prod/timeline.json',encoding='utf-8'))
C=json.load(open(R+'player/i18n/content.json',encoding='utf-8'))
caps=[c for c in tl['captions'] if not c.get('hidden')]
for lg in sys.argv[1:]:
    v={e['zh'].strip():e for e in json.load(open(R+f'animated/l6-{"full" if lg=="zh" else lg}/assets/audio/voice_{lg}.json',encoding='utf-8')) if 't0' in e}
    srt=[];vtt=['WEBVTT','']; miss=0
    for k,c in enumerate(caps,1):
        e=v.get(c['zh'].strip()); t0,t1=(e['t0'],e['t1']) if e else (c['t0'],c['t1'])
        miss+= e is None
        second=c.get('en') if lg in ('en','zh') else (C.get(c['zh'],{}).get(lg) or c.get('en'))
        lines=[x for x in (c['zh'],second) if x]
        srt+=[str(k),f"{ts(t0)} --> {ts(t1)}",*lines,'']; vtt+=[f"{ts(t0,'.')} --> {ts(t1,'.')}",*lines,'']
    d=R+('units/2/out/2.zh' if lg=='zh' else f'units/2/out/2.{lg}')
    old=open(d+'.srt',encoding='utf-8').read() if __import__('os').path.exists(d+'.srt') else ''
    new='\n'.join(srt)
    open(d+'.srt','w',encoding='utf-8').write(new); open(d+'.vtt','w',encoding='utf-8').write('\n'.join(vtt))
    print(lg,'未匹配到配音的字幕(对话原声)',miss,'条；与旧版相同' if old==new else '；已更新')
