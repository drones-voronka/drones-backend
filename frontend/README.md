# Drones — Frontend

React + TypeScript + Vite. State: Redux Toolkit + RTK Query. Styling: CSS Modules (SCSS).

## Скрипты

```bash
npm install      # установка зависимостей
npm run dev      # дев-сервер (http://localhost:5173)
npm run build    # прод-сборка
npm run preview  # предпросмотр сборки
npm run lint     # eslint
npm run format   # prettier
npm run typecheck
```

Перед запуском скопируй `.env.example` → `.env` и задай `VITE_API_BASE_URL`.

## Подключение к бэкенду (демо-стенд)

Фронт вендорен в монорепо рядом с бэкендом. Бэкенд (FastAPI) поднимается через
`docker-compose up` и слушает `http://localhost:8000` (без префикса `/api`).

```bash
# .env
VITE_API_BASE_URL=http://localhost:8000
```

- **Вход** — `POST /auth/login` по ключу доступа (`X-Access-Key`). Ключи стенда
  «ИИдейные 3.0»: организация `iidea-demo`, капитан `iidea-captain`,
  операторы `iidea-op-1` / `iidea-op-2` / `iidea-op-3`. Токен === сам ключ,
  уходит в заголовке `X-Access-Key` (см. `src/services/api.ts`).
- **Живая карта** — `src/features/telemetry/useSwarmTelemetry.ts` слушает
  `WS /simulation/swarm/ws`: 12 бортов uav-1..12 с эталоном/оценкой TRN. Гео-якоря
  групп заданы в хуке (Кавказ); тайл-координаты конвертируются в lat/lon аффинно.
- Остальные панели (KPI, инциденты, миссии, аналитика) — на моках, это допустимо
  для стенда.

## Структура

```
src/
├─ app/             # стор Redux + типизированные хуки (useAppDispatch/useAppSelector)
├─ services/        # baseApi (единый RTK Query slice через injectEndpoints)
├─ features/        # фичи по доменам: <feature>/<feature>Slice.ts, <feature>Api.ts
│  └─ drones/
├─ pages/           # страницы-роуты (одна папка на страницу)
├─ components/
│  ├─ ui/           # переиспользуемые примитивы (Button, ...)
│  └─ layout/       # каркас (Layout, Header, ...)
├─ hooks/           # общие хуки (useDebounce, ...)
├─ constants/       # константы и роуты
├─ types/           # общие доменные типы
├─ utils/           # чистые функции-хелперы
├─ styles/          # глобальные стили + scss-переменные (токены)
└─ router/          # конфигурация react-router
```

### Соглашения

- Алиас `@/` → `src/` (настроен в `vite.config.ts` и `tsconfig.app.json`).
- Каждый компонент/страница — папка: `Name.tsx` + `Name.module.scss` + `index.ts`.
- SCSS-переменные из `styles/variables.scss` доступны во всех `*.module.scss` автоматически.
- Новые RTK Query эндпоинты добавляй через `baseApi.injectEndpoints` в `features/<x>/<x>Api.ts`.
```
