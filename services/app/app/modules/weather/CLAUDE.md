# CLAUDE.md — модуль weather

**Назначение.** Текущая погода по координатам через OpenWeatherMap для оценки условий полёта БПЛА (ветер, видимость, осадки, температура, давление).

**Расположение.** `services/app/app/modules/weather/`

**БД.** Не использует — stateless. В `MODULE_DB` и `init.sql` не добавляется.

**Эндпоинты.**
- `GET /weather?lat=&lon=` — текущая погода. Валидация `lat ∈ [-90,90]`, `lon ∈ [-180,180]` (иначе 422) → `WeatherOut`. `502`, если OWM недоступен.

**Конфиг (`core/config.py`).** `openweather_api_key` (пустой → демо-режим), `openweather_url`, `weather_units` (`metric`), `weather_lang` (`ru`), `weather_cache_ttl` (с, 600).

**Кэш.** `WeatherCache` в `core/cache.py` (Redis, ключ `weather:{lat}:{lon}`, TTL `weather_cache_ttl`). Демо-ответы не кэшируются.

**Метрики.** `weather_requests_total{source=owm|cache|demo}`, `weather_upstream_errors_total`.

**Демо-режим.** При пустом `openweather_api_key` клиент отдаёт детерминированные демо-данные (`source="demo"`), сеть не трогается. При сетевом сбое демо НЕ подставляется — эндпоинт отвечает 502.

**Файлы.** `schemas.py` (`WeatherOut`), `client.py` (`OpenWeatherClient` + `WeatherUnavailableError`), `service.py` (кэш-оркестрация), `router.py` (эндпоинт).
