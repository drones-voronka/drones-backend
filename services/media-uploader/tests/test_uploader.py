import uploader


# Ключ S3 строится из борта, даты и имени файла
def test_build_s3_key() -> None:
    key = uploader.build_s3_key("/recordings/live/uav-1/2026-06-26_10-00-00-000000.mp4", "live/uav-1")
    assert key.startswith("uav-1/")
    assert key.endswith("2026-06-26_10-00-00-000000.mp4")


# Нормализация пути MediaMTX → aircraft_id
def test_aircraft_from_path() -> None:
    assert uploader.aircraft_from_path("live/uav-7") == "uav-7"
    assert uploader.aircraft_from_path("uav-3") == "uav-3"
