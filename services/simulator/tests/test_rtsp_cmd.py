import main


# Команда ffmpeg пушит на путь борта
def test_build_rtsp_cmd() -> None:
    cmd = main.build_rtsp_cmd("uav-1", "rtsp://mediamtx:8554", "/samples/clip.mp4")
    assert cmd[0] == "ffmpeg"
    assert "rtsp://mediamtx:8554/live/uav-1" in cmd
    assert "-stream_loop" in cmd
