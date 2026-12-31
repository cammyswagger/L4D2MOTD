"""Decode generated test clips locally. No networking and no reference-media inputs."""
import json, re, statistics as stats, subprocess, sys
from pathlib import Path
import engine as e

def metrics(path):
    folder=path.is_dir()
    cmd=['-framerate','8','-start_number','0','-i',str(path/'f%03d.png')] if folder else ['-i',str(path)]
    cp=subprocess.run([e.FF,'-nostdin','-hide_banner','-threads','2',*cmd,
                       '-vf','scale=192:108:flags=area,format=rgb24','-an','-f','rawvideo','pipe:1'],
                       check=True,capture_output=True,creationflags=e.FLAGS)
    size=192*108*3
    assert cp.stdout and len(cp.stdout)%size==0
    frames=[cp.stdout[k:k+size] for k in range(0,len(cp.stdout),size)]
    luma=[];clip=[];chroma=[];dy=[]
    for x in frames:
        y=bytes((54*r+183*g+19*b)//256 for r,g,b in zip(x[::3],x[1::3],x[2::3]))
        if luma:dy.append(round(sum(abs(a-b) for a,b in zip(y,prev))/len(y),3))
        luma.append(round(sum(y)/len(y),2))
        clip.append(round(100*sum(v<=3 or v>=252 for v in x)/len(x),3))
        chroma.append(round(sum(max(c)-min(c) for c in zip(x[::3],x[1::3],x[2::3]))/len(y),2))
        prev=y
    return dict(frames=len(frames),luma=luma,channel_clip_pct=clip,chroma=chroma,
        pixel_delta=dy,peak_luma_change=round(max(abs(a-b) for a,b in zip(luma,luma[1:])),3),
        mean_clip_pct=round(stats.mean(clip),3),median_pixel_delta=round(stats.median(dy),3),
        first_to_mid_clip=round(clip[0]-clip[len(clip)//2],3),
        streams=[l.strip() for l in cp.stderr.decode('utf8','replace').splitlines() if 'Stream #0:' in l or 'Duration:' in l][:3])

if __name__=='__main__':
    for arg in sys.argv[1:]:
        root=e.ROOT/'qa-local-20261229'/arg
        if not (root/'sample.mp4').exists():continue
        report={'encoded':metrics(root/'sample.mp4')}
        for raw in (root/'raw').glob('*'):
            if (raw/'f000.png').is_file():report['inference']=metrics(raw)
        (root/'metrics.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        for name,r in report.items():
            print(arg,name,r['frames'],'Luma',r['luma'][:3],r['luma'][len(r['luma'])//2],
                  'clipped',r['mean_clip_pct'],r['channel_clip_pct'][:3],
                  'peak luma jump',r['peak_luma_change'],'median movement',r['median_pixel_delta'])
