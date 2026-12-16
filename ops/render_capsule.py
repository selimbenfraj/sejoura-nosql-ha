"""Generate the eight-scene capsule using ffmpeg with offline Flite narration."""
from pathlib import Path
import subprocess, sys
root=Path(__file__).resolve().parents[1]
tmp=root.parent/"tmp/video"
subprocess.run([sys.executable,str(root/"ops/generate_video.py")],check=True)
def run(*args):
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",*args],check=True,cwd=tmp)
for n in range(1,9):
    stem=f"scene{n:02}"
    run("-f","lavfi","-i",f"flite=textfile={stem}.txt:voice=slt","-af","apad=pad_dur=1.5","-ar","48000",f"{stem}.wav")
    run("-loop","1","-framerate","12","-i",f"{stem}.png","-i",f"{stem}.wav","-c:v","libx264","-preset","fast","-crf","23","-tune","stillimage","-pix_fmt","yuv420p","-c:a","aac","-b:a","96k","-shortest",f"{stem}.mp4")
(tmp/"concat.txt").write_text("".join(f"file 'scene{n:02}.mp4'\n" for n in range(1,9)))
run("-f","concat","-safe","0","-i","concat.txt","-c","copy","-movflags","+faststart",str(root/"docs/Sejoura_Capsule_Architecture_Final.mp4"))
(root/"docs/Capsule_English_Transcript_Final.txt").write_text("\n\n".join(f"Scene {n}\n"+(tmp/f"scene{n:02}.txt").read_text() for n in range(1,9)),encoding="utf-8")
