/**
 * Пул сток-видео бортовых камер. Лёгкие web-клипы лежат в public/streams и
 * крутятся в лупе. Выбор ролика — случайный, с детерминированной привязкой к
 * борту (тот же борт → тот же кадр в рамках сессии) либо полностью случайный.
 */

/** Кол-во доступных фидов (feed-01..feed-10.mp4). */
const FEED_COUNT = 10;

/** Список URL всех бортовых фидов. */
export const FEEDS: string[] = Array.from(
  { length: FEED_COUNT },
  (_, i) => `${import.meta.env.BASE_URL}streams/feed-${String(i + 1).padStart(2, '0')}.mp4`,
);

/** Случайный фид из пула. */
export function randomFeed(exclude?: string): string {
  if (FEEDS.length === 1) return FEEDS[0];
  let pick = FEEDS[Math.floor(Math.random() * FEEDS.length)];
  let guard = 0;
  while (exclude && pick === exclude && guard < 8) {
    pick = FEEDS[Math.floor(Math.random() * FEEDS.length)];
    guard += 1;
  }
  return pick;
}

/** Следующий фид по кругу (для кнопки «сменить ракурс»). */
export function nextFeed(current: string): string {
  const idx = FEEDS.indexOf(current);
  return FEEDS[(idx + 1) % FEEDS.length];
}
