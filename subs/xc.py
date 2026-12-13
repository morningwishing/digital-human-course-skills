import subprocess,numpy as np,wave
from scipy.signal import fftconvolve
import os
R=os.environ.get('COURSE_ROOT','.').rstrip('/')+'/'  # 项目根，默认当前目录
def load(p,sr=8000):
    return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','1','-ar',str(sr),'-f','s16le','-'],capture_output=True).stdout,np.int16).astype(float)
SR=8000
exp={'PIP-2-a':0.52,'PIP-2-b':138.014,'PIP-2-c':174.262}
for lg in ('zh','en','ja','ko'):
    mp4=R+('units/2/out/2.mp4' if lg=='zh' else f'units/2/out/2.{lg}.mp4'); a=load(mp4)
    for st,e in exp.items():
        n=load(R+f'animated/l6-{"full" if lg=="zh" else lg}/assets/audio/narration/{st}.wav')
        if st=='PIP-2-a': n=n[:int(30*SR)]   # 只用前 30 秒，避免过长
        n=n-n.mean(); 
        c=fftconvolve(a,n[::-1],mode='valid'); 
        # 局部归一化
        en=np.sqrt(fftconvolve(a**2,np.ones(len(n)),mode='valid')*np.sum(n**2))+1e-9
        r=c/en; i=int(np.argmax(r)); print(lg,st,'实际起点 %.3f 预期 %.3f 差 %+.0f ms 相关 %.2f'%(i/SR,e,(i/SR-e)*1000,r[i]))
