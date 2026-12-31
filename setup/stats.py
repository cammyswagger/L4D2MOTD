from pathlib import Path
import subprocess,sys
def stats(path,video):
    cmd=['bin/ffmpeg.exe','-v','error','-i',path,'-vf',('fps=8,' if video else '')+'scale=96:54,format=yuv444p','-f','rawvideo','pipe:1']
    result=subprocess.check_output(cmd)
    n=96*54
    for i in range(0,len(result),3*n):
        frame=result[i:i+3*n]
        a=[]
        for k in range(3):
            samples=frame[n*k:n*(k+1)]
            m=sum(samples)/n
            a.append((round(m,1),round((sum((s-m)**2 for s in samples)/n)**0.5,1)))
        print(i//(3*n),a)
for name in sys.argv[1:]:
    print(name)
    if Path(f'library/{name}-input.png').exists():stats(f'library/{name}-input.png',False)
    stats(f'outputs/{name}.mp4',True)
