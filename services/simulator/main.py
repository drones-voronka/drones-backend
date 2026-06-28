import asyncio
import glob
import json
import os
import time

import websockets

from track import Track

INGESTION_WS_URL = os.environ.get("INGESTION_WS_URL", "ws://ingestion:8080/ws")
FLEET_SIZE = int(os.environ.get("FLEET_SIZE", "12"))
TICK_HZ = float(os.environ.get("TICK_HZ", "2"))
GNSS_LOSS_START = float(os.environ.get("GNSS_LOSS_START", "15"))
GNSS_LOSS_END = float(os.environ.get("GNSS_LOSS_END", "35"))
RTSP_BASE = os.environ.get("RTSP_BASE", "")
RTSP_SAMPLE = os.environ.get("RTSP_SAMPLE", "/samples/clip.mp4")
RTSP_SAMPLES_DIR = os.environ.get("RTSP_SAMPLES_DIR", "/samples")


# Выбор сэмпла
def sample_for(index: int, samples: list[str]) -> str:
    if not samples:
        return ""
    return samples[index % len(samples)]


# Список сэмплов
def list_samples(samples_dir: str) -> list[str]:
    found = sorted(glob.glob(os.path.join(samples_dir, "*.mp4")))
    return found or ([RTSP_SAMPLE] if RTSP_SAMPLE else [])


# Полёт борта
async def fly(track: Track) -> None:
    dt = 1.0 / TICK_HZ
    started = time.time()
    while True:
        try:
            async with websockets.connect(INGESTION_WS_URL) as ws:
                while True:
                    now = time.time()
                    elapsed = now - started
                    gnss = not (GNSS_LOSS_START <= elapsed <= GNSS_LOSS_END)
                    track.step(dt)
                    await ws.send(json.dumps(track.message(now, gnss)))
                    await asyncio.sleep(dt)
        except Exception as exc:
            print(f"[simulator] {track.aircraft_id} реконнект: {exc}", flush=True)
            await asyncio.sleep(2)


# Команда RTSP-пуша
def build_rtsp_cmd(aircraft_id: str, rtsp_base: str, sample: str) -> list[str]:
    return [
        "ffmpeg", "-re", "-stream_loop", "-1", "-i", sample,
        "-c", "copy", "-f", "rtsp", f"{rtsp_base}/live/{aircraft_id}",
    ]


# Поток камеры борта
async def push_rtsp(aircraft_id: str, sample: str) -> None:
    if not RTSP_BASE or not sample:
        return
    while True:
        proc = await asyncio.create_subprocess_exec(*build_rtsp_cmd(aircraft_id, RTSP_BASE, sample))
        await proc.wait()
        await asyncio.sleep(2)


# Запуск роя
async def main() -> None:
    samples = list_samples(RTSP_SAMPLES_DIR)
    tracks = [
        Track(f"uav-{i + 1}", 61.0 + i * 0.05, 69.0 + i * 0.05, 90.0, 40.0)
        for i in range(FLEET_SIZE)
    ]
    print(f"[simulator] {FLEET_SIZE} бортов → {INGESTION_WS_URL}; сэмплов: {len(samples)}", flush=True)
    tasks = [fly(track) for track in tracks]
    tasks += [push_rtsp(track.aircraft_id, sample_for(i, samples)) for i, track in enumerate(tracks)]
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
