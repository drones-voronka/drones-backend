import asyncio

from app.core.config import settings


# JPEG-кадр потока
async def snapshot_jpeg(aircraft_id: str) -> bytes | None:
    url = f"{settings.mediamtx_rtsp_base}/live/{aircraft_id}"
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-rtsp_transport",
            "tcp",
            "-i",
            url,
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "-",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except (OSError, ValueError):
        return None
    try:
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=7.0)
    except (asyncio.TimeoutError, OSError):
        proc.kill()
        await proc.wait()
        return None
    if proc.returncode != 0 or not stdout:
        return None
    return stdout


# Ссылки живого потока
async def live_urls(aircraft_id: str) -> tuple[str, str]:
    whep = f"{settings.mediamtx_whep_base}/live/{aircraft_id}/whep"
    hls = f"{settings.mediamtx_hls_base}/live/{aircraft_id}/index.m3u8"
    return whep, hls
