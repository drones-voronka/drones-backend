---
name: playwright-check
description: Сам проверяет фронт в реальном браузере после сборки/правки UI. Use after building or editing any UI (страница, компонент, layout, форма, анимация) — открыть в браузере, снять скриншот, поймать console errors, прокликать, убедиться что рендерится и работает. Триггеры: «проверь/чекни фронт», check, verify, QA.
---
# Self-QA фронта (Playwright)
После любой правки UI проверь в браузере, не верь на слово. Используй Playwright MCP (подключён через `.cursor/mcp.json` проекта), иначе пиши/гоняй Playwright-тест через CLI.
Цикл: 1) подними dev-сервер, узнай URL; 2) browser_navigate на маршрут; 3) browser_snapshot + browser_take_screenshot, сверь глазами; 4) browser_console_messages — не должно быть error от нашего кода; 5) прокликай ключевые интеракции (клик, ввод, сабмит, навигация); 6) проверь 2 брейкпоинта (≈375px и десктоп) через browser_resize; 7) если есть API — browser_network_requests без 4xx/5xx.
Чек-лист готово: рендерится без пустого экрана; консоль чистая; интеракции работают; не разъезжается на мобайле/десктопе; скриншот соответствует задумке.
Без Playwright MCP: npm i -D @playwright/test && npx playwright install chromium; тест с page.goto/expect/screenshot, фейлить на console errors (page.on('console'/'pageerror')); npx playwright test.
Правила: проверяй на ЗАПУЩЕННОМ приложении, не по исходникам; нашёл баг → почини → проверь заново до зелёного; скриншот обязателен.
