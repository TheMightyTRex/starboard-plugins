"""Makes the two frames for the HDR help picture (help/images/tv-station/hdr-to-normal-colour-1.png) in a folder:
hdr-before.png, a made-up HDR10 picture shown as it is on a normal television, and hdr-after.png, the same picture through the
plug-in's own tone map (stream.tone_map). The picture is FFmpeg's made-up test pattern, so nothing real is shown.
Usage: hdr_frames.py FOLDER. Run by shoot.sh before the pictures are taken."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tv-station"))
import stream  # noqa: E402

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
hdr = os.path.join(out, "hdr10.mkv")
ff = ["ffmpeg", "-v", "error", "-y"]
# A test pattern turned into HDR10: PQ light, BT.2020 colour, 10 bits, with its white at 203 nits, the usual level for HDR10.
subprocess.run(ff + ["-f", "lavfi", "-i", "testsrc2=s=640x360:d=1", "-frames:v", "1", "-vf",
                     "zscale=tin=bt709:min=bt709:pin=bt709:rin=full:t=smpte2084:m=bt2020nc:p=bt2020:r=tv:npl=203,format=yuv420p10le",
                     "-c:v", "ffv1", hdr], check=True)
# As it is: the HDR signal read as normal colour, so it is grey and washed out.
subprocess.run(ff + ["-i", hdr, "-vf", "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709,format=yuv420p,scale=out_color_matrix=bt709,format=rgb24",
                     "-frames:v", "1", os.path.join(out, "hdr-before.png")], check=True)
# Through the plug-in's tone map, as a channel that converts plays it.
subprocess.run(ff + ["-i", hdr, "-vf", stream.tone_map("smpte2084") + ",format=yuv420p,scale=in_color_matrix=bt709:out_color_matrix=bt709,format=rgb24",
                     "-frames:v", "1", os.path.join(out, "hdr-after.png")], check=True)
print("frames in", out)
