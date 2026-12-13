import os,subprocess,sys
from faster_whisper import WhisperModel
S=sys.argv[1]; m=WhisperModel("large-v3",device="cpu",compute_type="int8")
for lg in ('ja','ko'):
    for t0,t1 in ((0,12),(80,100)):
        subprocess.run(["ffmpeg","-v","error","-y","-ss",str(t0),"-t",str(t1-t0),"-i",os.environ.get("COURSE_ROOT",".")+f"/units/2/out/2.{lg}.mp4","-ac","1","-ar","16000",f"{S}/c.wav"],check=True)
        segs,_=m.transcribe(f"{S}/c.wav",language=lg,beam_size=5,condition_on_previous_text=False)
        print(lg,t0,'|',' / '.join(f"{s.start+t0:.1f} {s.text.strip()}" for s in segs),flush=True)
