from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """КОНФИГУРАЦИЯ ИЗ ОКРУЖЕНИЯ"""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str = "postgres"
    postgres_port: int = 5432
    postgres_db: str = "bespilotki"

    redis_url: str = "redis://redis:6379/0"
    rabbitmq_url: str = "amqp://bespilotki:bespilotki@rabbitmq:5672/"
    qdrant_url: str = "http://qdrant:6333"
    dem_path: str | None = None
    dem_tiles_dir: str = "data/dem/tiles"

    openweather_api_key: str = ""
    openweather_url: str = "https://api.openweathermap.org/data/2.5/weather"
    weather_units: str = "metric"
    weather_lang: str = "ru"
    weather_cache_ttl: int = 600

    s3_endpoint: str = "http://seaweedfs:8333"
    s3_public_endpoint: str = "http://localhost:18333"
    s3_access_key: str = "bespilotki"
    s3_secret_key: str = "bespilotki"
    s3_region: str = "us-east-1"
    media_bucket_recordings: str = "media-recordings"
    media_bucket_snapshots: str = "media-snapshots"
    media_presign_ttl: int = 300
    media_internal_secret: str = "media-internal-secret"
    mediamtx_api_url: str = "http://mediamtx:9997"
    mediamtx_rtsp_base: str = "rtsp://mediamtx:8554"
    mediamtx_whep_base: str = "http://localhost:18889"
    mediamtx_hls_base: str = "http://localhost:18888"

    license_enabled: bool = False
    license_server_url: str = "http://licensing:8100"
    license_key: str = ""
    license_public_key: str = ""
    license_refresh_interval: int = 3600

# Пример использования
settings = Settings()
