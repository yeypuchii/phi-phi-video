"""Cut the picture and build the sound for "Hello".

Run from anywhere:  python3 -I channels/demo-reel/00-hello/prep.py [--picture | --sound | --duration]
  (no flag)    rebuild what is out of date (older than this file or its footage)
  --picture    rebuild media/cut.mp4 now;  --sound  rebuild the sound now
  --duration   print the length of the piece in seconds (build.sh passes it to render)

media/cut.mp4     the one video the page plays: 1080x1920, 30 fps, silent, every frame a key frame
audio/mix.wav     SOUND laid on the reel's timeline
audio/master.wav  mix.wav at -14 LUFS, true peak under -1.5 dBTP; build.sh muxes it with --no-loudnorm
                  (mux-audio's own loudness pass clipped a mix with a noise-gated lav mic)

Times are seconds. index.html uses the same reel times.
"""
import os, subprocess, sys

RUN = os.path.dirname(os.path.abspath(__file__))
FOOTAGE, MEDIA, AUDIO = (os.path.join(RUN, d) for d in ("footage", "media", "audio"))
FPS, W, H, RATE = 30, 1080, 1920, 48000
HOLD = "0x0F1114"   # the colour of a hold (a frame with no footage, under a card); match your brand

# Looks for a shot's grade= (iPhone HLG clips come through a little flat without zscale; a daylight clip next to an
# evening one needs to come down)
WARMER_EVENING = "eq=gamma=0.93:brightness=-0.025:saturation=1.04,colorbalance=rs=0.04:gs=0.01:bs=-0.05:rm=0.03:bm=-0.03"

# The picture, in reel order. A shot is a stretch of a file in footage/, or a hold in the HOLD colour
# (under a title card, or under a still that the page draws itself).
#   src, a, b   the file in footage/, and the in- and out-point in that file
#   x           crop position when the frame is wider than 9:16: 0 left, 0.5 centre (default), 1 right
#   speed       0.5 plays at half speed (the shot lasts twice as long on the reel)
#   grade       extra ffmpeg video filters for this shot
#   hold        seconds of plain colour (HOLD, or color="0xRRGGBB") in place of footage
SHOTS = [
    dict(hold=4.5, color="0x262A31", note="a lighter ground under the title and the subtitle"),
    dict(hold=5.5, note="the dark hold under the cards and the sign-off"),
]

# The sound, laid on the reel's timeline.
#   src, a, b   a file (path from this folder: footage/..., audio/...), and the stretch of it to use
#   at          reel time where it starts;  gain  dB;  af  extra ffmpeg audio filters
# dynaudnorm evens out speech and keeps the silence of a noise-gated lav mic silent.
SOUND = []   # the example piece is silent; build.sh then gives a silent out/00-hello.mp4

ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-g", "1", "-pix_fmt", "yuv420p",
       "-an", "-movflags", "+faststart"]


def frames(shot):
    if "hold" in shot:
        return round(shot["hold"] * FPS)
    return round((shot["b"] - shot["a"]) / shot.get("speed", 1.0) * FPS)


TOTAL_FRAMES = sum(frames(s) for s in SHOTS)
DURATION = TOTAL_FRAMES / FPS


def run(*cmd):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd], check=True)


def stale(out, *ins):
    """True when out is missing or older than this script or any of ins."""
    if not os.path.exists(out):
        return True
    return any(os.path.getmtime(p) > os.path.getmtime(out) for p in (__file__, *ins) if os.path.exists(p))


def picture():
    """Every shot cut frame-exact and joined into media/cut.mp4: the page plays one video, because the
    renderer seeks every <video> on the page on each frame."""
    inputs, parts = [], []
    for s in SHOTS:
        n = frames(s)
        if "hold" in s:
            parts.append(f"color=c={s.get('color', HOLD)}:s={W}x{H}:r={FPS}:d={n / FPS + 1:.3f},format=yuv420p,setsar=1,"
                         f"trim=end_frame={n}")
            continue
        k = len(inputs) // 6
        inputs += ["-ss", f"{s['a']:.3f}", "-t", f"{s['b'] - s['a'] + 0.5:.3f}", "-i", os.path.join(FOOTAGE, s["src"])]
        vf = [f"setpts=(PTS-STARTPTS)/{s.get('speed', 1.0)}", f"fps={FPS}",
              f"scale={W}:{H}:force_original_aspect_ratio=increase",
              f"crop={W}:{H}:(iw-{W})*{s.get('x', 0.5)}:(ih-{H})/2", "setsar=1", "format=yuv420p"]
        if s.get("grade"):
            vf.append(s["grade"])
        parts.append(f"[{k}:v]" + ",".join(vf) + f",trim=end_frame={n}")
    graph = ";".join(f"{p}[p{i}]" for i, p in enumerate(parts))
    graph += ";" + "".join(f"[p{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0[v]"
    out = os.path.join(MEDIA, "cut.mp4")
    run(*inputs, "-filter_complex", graph, "-map", "[v]", *ENC, out)
    got = int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                              "stream=nb_read_packets", "-of", "default=nk=1:nw=1", out],
                             capture_output=True, text=True).stdout.split()[0])
    if got != TOTAL_FRAMES:
        raise SystemExit(f"cut.mp4: {got} frames, wanted {TOTAL_FRAMES} (a shot runs past the end of its file)")
    print(f"cut.mp4: {len(SHOTS)} shots, {TOTAL_FRAMES} frames ({DURATION:.2f} s)")


def mix():
    """SOUND on the reel's timeline, padded or cut to the length of the piece."""
    inputs, parts = [], []
    for i, s in enumerate(SOUND):
        inputs += ["-i", os.path.join(RUN, s["src"])]
        length = s["b"] - s["a"]
        chain = [f"atrim={s['a']}:{s['b']}", "asetpts=PTS-STARTPTS", f"aresample={RATE}"]
        if s.get("af"):
            chain.append(s["af"])
        chain += [f"volume={s.get('gain', 0)}dB", "afade=t=in:d=0.02", f"afade=t=out:st={max(0, length - 0.05):.3f}:d=0.05",
                  f"adelay={round(s['at'] * 1000)}:all=1"]
        parts.append(f"[{i}:a]" + ",".join(chain) + f"[s{i}]")
    graph = ";".join(parts) + ";" + "".join(f"[s{i}]" for i in range(len(SOUND)))
    graph += f"amix=inputs={len(SOUND)}:normalize=0:duration=longest,apad=whole_dur={DURATION},atrim=0:{DURATION}[out]"
    run(*inputs, "-filter_complex", graph, "-map", "[out]", "-ac", "1", "-ar", str(RATE), os.path.join(AUDIO, "mix.wav"))
    print("mix.wav written")


def master():
    """mix.wav at -14 LUFS, limited at 4x the rate so true peaks stay under -1.5 dBTP."""
    src = os.path.join(AUDIO, "mix.wav")
    out = subprocess.run(["ffmpeg", "-nostats", "-i", src, "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    lufs = float(out.rsplit("I:", 1)[1].split("LUFS")[0])
    run("-i", src, "-af",
        f"volume={-14 - lufs:.2f}dB,aresample=192000,alimiter=limit=0.84:attack=1:release=80:level=disabled,aresample={RATE}",
        "-ar", str(RATE), os.path.join(AUDIO, "master.wav"))
    print(f"master.wav: {lufs:.1f} LUFS raised {-14 - lufs:+.1f} dB")


if __name__ == "__main__":
    if "--duration" in sys.argv:
        print(f"{DURATION:.3f}")
        raise SystemExit
    os.makedirs(MEDIA, exist_ok=True)
    os.makedirs(AUDIO, exist_ok=True)
    footage = [os.path.join(FOOTAGE, s["src"]) for s in SHOTS if "src" in s]
    sounds = [os.path.join(RUN, s["src"]) for s in SOUND]
    if "--picture" in sys.argv or ("--sound" not in sys.argv and stale(os.path.join(MEDIA, "cut.mp4"), *footage)):
        picture()
    if SOUND and ("--sound" in sys.argv or ("--picture" not in sys.argv and stale(os.path.join(AUDIO, "master.wav"), *sounds))):
        mix()
        master()
