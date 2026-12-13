import subprocess,numpy as np
import os
R=os.environ.get('COURSE_ROOT','.').rstrip('/')+'/'  # 项目根，默认当前目录
win={'开场半身':(0.7,10.3,(1180,200,440,520)),'讲解小窗':(10,106,(1660,90,190,190)),'对话前小窗':(138.2,144.2,(1660,90,190,190)),'结尾半身':(174.4,183.2,(1180,200,440,520))}
def series(mp4,t0,t1,b):
    x,y,w,h=b
    p=subprocess.run(['ffmpeg','-v','error','-ss',str(t0),'-t',str(t1-t0),'-i',mp4,'-vf',f'crop={w}:{h}:{x}:{y},format=gray','-f','rawvideo','-'],capture_output=True).stdout
    a=np.frombuffer(p,np.uint8).reshape(-1,h,w).astype(float); return np.abs(np.diff(a,axis=0)).mean((1,2))
for lg in ('zh','en','ja','ko'):
    mp4=R+('units/2/out/2.mp4' if lg=='zh' else f'units/2/out/2.{lg}.mp4'); row=[]
    for name,(t0,t1,b) in win.items():
        d=series(mp4,t0,t1,b); z=d<0.15
        runs=[];k=0
        for v in z:
            k=k+1 if v else 0
            if k==4: runs.append(1)
            elif k>4: pass
        # 最长连续静止帧
        mx=0;k=0
        for v in z:
            k=k+1 if v else 0; mx=max(mx,k)
        row.append(f'{name}:静止≥4帧段{len(runs)}个/最长{mx}帧/静止占{z.mean()*100:.0f}%')
    print(lg,' | '.join(row))
