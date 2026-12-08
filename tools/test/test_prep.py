"""Exercise the template with synthetic footage in a temporary piece."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


TEMPLATE = Path(__file__).resolve().parents[2] / "template" / "prep.py"


class PrepTest(unittest.TestCase):
    def test_shot_hold_and_master(self):
        spec = importlib.util.spec_from_file_location("prep", TEMPLATE)
        prep = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prep)

        with tempfile.TemporaryDirectory() as folder:
            clip = str(Path(folder) / "source.mkv")
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64:r=30:d=2",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
                "-c:v", "ffv1", "-c:a", "pcm_s16le", clip,
            ], check=True)
            shots = [dict(src="source.mkv", a=0, b=1), dict(hold=1, color="0x00FF00")]
            sound = [dict(src="source.mkv", a=0, b=2, at=0)]
            with patch.multiple(prep, RUN=folder, FOOTAGE=folder, MEDIA=folder, AUDIO=folder,
                                W=64, H=64, SHOTS=shots, SOUND=sound, TOTAL_FRAMES=60, DURATION=2):
                prep.picture()
                prep.mix()
                prep.master()

            cut = str(Path(folder) / "cut.mp4")
            # Decode one RGB pixel per frame to count frames and locate the cut.
            pixels = subprocess.check_output([
                "ffmpeg", "-v", "error", "-i", cut, "-vf", "scale=1:1", "-pix_fmt", "rgb24",
                "-f", "rawvideo", "-",
            ])
            self.assertEqual(len(pixels), 60 * 3)
            for frame in range(60):
                expected = (255, 0, 0) if frame < 30 else (0, 255, 0)
                pixel = pixels[frame * 3:frame * 3 + 3]
                for actual, target in zip(pixel, expected):
                    self.assertAlmostEqual(actual, target, delta=5, msg=f"frame {frame}: {pixel}")

            measurement = subprocess.run([
                "ffmpeg", "-nostats", "-i", str(Path(folder) / "master.wav"),
                "-af", "loudnorm=print_format=json", "-f", "null", "-",
            ], capture_output=True, text=True, check=True)
            start = measurement.stderr.rindex("{")
            report, _ = json.JSONDecoder().raw_decode(measurement.stderr[start:])
            self.assertAlmostEqual(float(report["input_i"]), -14, delta=0.5)
            self.assertLess(float(report["input_tp"]), -1.5)


if __name__ == "__main__":
    unittest.main()
