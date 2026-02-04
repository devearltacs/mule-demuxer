import json
import os
import re
import subprocess


class MuleFFmpeg:
    def __init__(self, file_path):
        self.file_path = file_path
        self.info = self._probe()
        try:
            # Duration in seconds for percentage math
            self.duration = float(self.info["format"]["duration"])
        except (KeyError, TypeError, ValueError):
            self.duration = 1

    def _probe(self):
        cmd = [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            self.file_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        try:
            return json.loads(result.stdout)
        except:
            return {"streams": [], "format": {}}

    def get_video_streams(self):
        return [s["index"] for s in self.info["streams"] if s["codec_type"] == "video"]

    def extract_with_progress(self, v_idx, out_path, editor="Default"):
        """Runs ffmpeg and yields percentage completion to the caller."""
        # 1:1 Video Copy + Shared All Audio Tracks
        cmd = [
            "ffmpeg",
            "-y",
            "-nostdin",  # Added -nostdin here
            "-i",
            self.file_path,
            "-map",
            f"0:v:{v_idx}",
            "-map",
            "0:a",
            "-c:v",
            "copy",
            "-c:a",
            "pcm_s24le",
            out_path,
        ]

        if editor in ["DaVinci Resolve", "Adobe Premiere"]:
            cmd += ["-ar", "48000"]  # Match high-end editor sample rates

        cmd += [out_path]

        # Use Popen to capture stderr where FFmpeg outputs progress stats
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
        )

        for line in process.stdout:
            # Pattern match: time=00:00:10.50
            time_match = re.search(r"time=(\d+):(\d+):(\d+.\d+)", line)
            if time_match:
                hours, mins, secs = map(float, time_match.groups())
                current_time = (hours * 3600) + (mins * 60) + secs
                percent = min(99, int((current_time / self.duration) * 100))
                yield percent

        process.wait()
        yield 100
