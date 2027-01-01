"""Videostrom (FLV, RTSP) ueber FFmpeg in Einzelbilder fuer den Browser wandeln."""

import subprocess


def mjpeg_frames(ffmpeg_path, url, input_args=()):
    """multipart/x-mixed-replace-Teile aus dem Strom unter "url"; FFmpeg endet mit dem Zuschauer."""
    command = [ffmpeg_path, "-loglevel", "error", *input_args, "-i", url]
    command += ["-an", "-f", "mjpeg", "-q:v", "6", "-r", "5", "pipe:1"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def frames():
        buffer = b""
        try:
            while True:
                chunk = process.stdout.read1(65536)
                if not chunk:
                    return
                buffer += chunk
                while True:
                    end = buffer.find(b"\xff\xd9")
                    if end < 0:
                        break
                    image, buffer = buffer[: end + 2], buffer[end + 2 :]
                    head = f"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {len(image)}\r\n\r\n"
                    yield head.encode() + image + b"\r\n"
        finally:
            process.kill()
            process.wait()

    return frames()
