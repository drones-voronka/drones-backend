# Модуль `weather` — текущая погода по координатам

**Дата:** 2026-06-23
**Статус:** утверждён, готов к плану реализации
**Тип:** новый stateless-модуль монолита (интеграция с OpenWeatherMap)

## 1. Назначение и границы

Модуль отдаёт **текущую погоду** по координатам через OpenWeatherMap (эндпоинт
`/data/2.5/weather`), в объёме, релевантном условиям полёта БПЛА: температура,
ветер (скорость / порывы / направление), видимость, давление, влажность,
облачность, осадки, текстовое описание.

Свойства:
- **Stateless**, без собственной схемы БД и без Postgres-роли (как `navigation`,
  `coordination`). В `MODULE_DB` и `infra/postgres/init.sql` ничего не добавляем.
- Кэш ответов — в **Redis через `core.cache`** (отдельный класс, не `StateCache`).
- При **отсутствии API-ключа** — детерминированный **демо-режим** (в духе
  `terrain.build_demo`): сеть не трогается, данные генерируются от координат.

Вне границ (YAGNI для первой версии): прогноз, история, единицы кроме
метрических, авторизация эндпоинта, дашборды.

## 2. Структура файлов

```
services/app/app/modules/weather/
  __init__.py
  schemas.py    # WeatherOut (Pydantic-выход)
  client.py     # OpenWeatherClient — httpx-вызов OWM ИЛИ демо-фолбэк
  service.py    # оркестрация: кэш → клиент → кэш, проставление source
  router.py     # GET /weather?lat=..&lon=..
  CLAUDE.md     # бриф модуля
```

Разделение `client.py` / `service.py` — по прецеденту `navigation/terrain.py`
(`TerrainIndex`): внешняя интеграция вынесена в отдельный класс, сервис —
тонкая оркестрация. Границы:
- **`client.py` → `OpenWeatherClient`**: только «координаты → `WeatherOut`».
  Внутри — `httpx`-вызов **или** детерминированный демо-ответ при пустом ключе.
  Не знает про кэш и про FastAPI.
- **`service.py`**: `weather_cache.get` → при промахе зовёт клиент → пишет в
  кэш → проставляет `source`. Не знает про `httpx`.

### Правки вне модуля

- **`core/config.py`** — новые поля `Settings`:
  - `openweather_api_key: str = ""`
  - `openweather_url: str = "https://api.openweathermap.org/data/2.5/weather"`
  - `weather_units: str = "metric"`
  - `weather_lang: str = "ru"`
  - `weather_cache_ttl: int = 600`  # секунд
- **`core/cache.py`** — новый класс **`WeatherCache`** (отдельный от
  `StateCache`): префикс ключей `weather:`, TTL из `settings.weather_cache_ttl`,
  методы `get`/`set`/`connect`/`close`; глобальный `weather_cache`.
- **`core/metrics.py`** — счётчики:
  - `weather_requests_total{source}` (`source` = `owm|cache|demo`)
  - `weather_upstream_errors_total`
- **`main.py`** — `include_router(weather_router)`; тег `weather` в
  `tags_metadata`; в lifespan — `weather_cache.connect()` / `weather_cache.close()`
  рядом со `state_cache`.
- **`pyproject.toml`** — `httpx` переносится из dev-группы в runtime-зависимости
  `[project].dependencies` (используется клиентом в проде).

## 3. Контракт API

`GET /weather?lat={float}&lon={float}` → `200 WeatherOut`.

`WeatherOut` (Pydantic):

| Поле | Тип | Смысл |
|---|---|---|
| `lat` | float | широта запроса |
| `lon` | float | долгота запроса |
| `observed_at` | datetime | время наблюдения (UTC, из OWM `dt`) |
| `temp_c` | float | температура, °C |
| `feels_like_c` | float | ощущается как, °C |
| `wind_speed_ms` | float | скорость ветра, м/с |
| `wind_gust_ms` | float \| None | порывы, м/с |
| `wind_deg` | int | направление ветра, ° |
| `visibility_m` | int | видимость, м |
| `pressure_hpa` | int | давление, гПа |
| `humidity_pct` | int | влажность, % |
| `clouds_pct` | int | облачность, % |
| `precipitation_mm` | float | осадки за 1 ч (rain/snow), мм; 0 если нет |
| `condition` | str | текстовое описание (`weather[0].description`) |
| `source` | str | `owm` \| `cache` \| `demo` |

Валидация входа: `lat = Query(..., ge=-90, le=90)`,
`lon = Query(..., ge=-180, le=180)` → нарушение даёт `422`.
Единицы — метрические (`units=metric`), описание `lang=ru`.

## 4. Поток данных и обработка ошибок

1. Округляем координаты до ~2 знаков (≈1 км) → ключ кэша `weather:{lat}:{lon}`.
2. `weather_cache.get(key)` → попадание → `source="cache"`,
   `weather_requests_total{source="cache"}++`.
3. Промах + пустой `openweather_api_key` → клиент отдаёт демо-ответ
   (детерминирован от координат, без сети), `source="demo"`. Демо **не** пишем
   в кэш (чтобы при появлении ключа сразу пошли реальные данные).
4. Промах + есть ключ → `httpx` GET к OWM с таймаутом (напр. 5 c); успех →
   маппинг в `WeatherOut`, запись в кэш, `source="owm"`.
5. Ошибка/таймаут upstream (сеть, не-2xx) → `weather_upstream_errors_total++`,
   эндпоинт отвечает **`502`** «Погода недоступна». Демо при сбое сети **не**
   подставляется — нельзя выдавать выдумку за реальные данные.

Демо-режим — единственная подмена, и только когда ключа нет вовсе (осознанная
конфигурация локального запуска), что честно отражено полем `source="demo"`.

## 5. Тестирование

`services/app/tests/test_weather.py` (pytest + httpx ASGI-клиент, сеть OWM
замокана через подмену `OpenWeatherClient`/transport):

- валидный ответ OWM → корректный маппинг полей `WeatherOut`, `source="owm"`;
- пустой ключ → `source="demo"`, сеть не вызывается;
- кэш-хит → второй запрос не ходит в сеть, `source="cache"`;
- ошибка upstream (таймаут / 5xx OWM) → ответ `502`,
  `weather_upstream_errors_total` растёт;
- невалидные координаты (`lat=200`) → `422`.

## 6. Соответствие инвариантам проекта

- **Изоляция по ролям БД** — не нарушается: модуль без БД, в `MODULE_DB` не
  попадает.
- **Стиль кода** — строгий (корневой `CLAUDE.md`): комментарии 1–3 слова над
  функцией, один UPPERCASE-докстринг 3–5 слов в классе, пример в конце класса;
  type hints обязательны.
- **CLAUDE.md модуля** — добавляется, описывает назначение, эндпоинт, конфиг,
  кэш, метрики, демо-режим.
