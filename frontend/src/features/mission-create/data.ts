import type { Tone } from '@/components/ui/StatusPill';

export interface WizardStep {
  id: number;
  label: string;
}

export const WIZARD_STEPS: WizardStep[] = [
  { id: 1, label: 'Цель миссии' },
  { id: 2, label: 'Зона выполнения' },
  { id: 3, label: 'Выбор дрона' },
  { id: 4, label: 'Параметры миссии' },
  { id: 5, label: 'Анализ рисков' },
  { id: 6, label: 'Финальное подтверждение' },
];

// ─── Step 1: mission goals ──────────────────────────────
export interface MissionGoal {
  id: string;
  icon: string;
  title: string;
  description: string;
  tags: string[];
}

export interface GoalGroup {
  group: string;
  goals: MissionGoal[];
}

export const GOAL_GROUPS: GoalGroup[] = [
  {
    group: 'Инспекция',
    goals: [
      {
        id: 'power-line',
        icon: 'zap',
        title: 'ЛЭП',
        description: 'Маршрут вдоль линии, контроль высоты, фотофиксация опор',
        tags: ['Высота 145 м', 'Линейный маршрут'],
      },
      {
        id: 'pipeline',
        icon: 'pipe',
        title: 'Трубопровод',
        description: 'Линейная инспекция протяжённого объекта',
        tags: ['Высота 90 м', 'Тепловизор'],
      },
      {
        id: 'infrastructure',
        icon: 'building',
        title: 'Объект инфраструктуры',
        description: 'Облёт и осмотр сооружения',
        tags: ['Орбитальный облёт'],
      },
    ],
  },
  {
    group: 'Мониторинг',
    goals: [
      {
        id: 'territory',
        icon: 'grid',
        title: 'Территория',
        description: 'Площадное обследование по сетке',
        tags: ['Сетка', 'Ортофото'],
      },
      {
        id: 'forest',
        icon: 'tree',
        title: 'Лесной массив',
        description: 'Мониторинг состояния леса',
        tags: ['Высота 180 м'],
      },
      {
        id: 'construction',
        icon: 'building',
        title: 'Строительная площадка',
        description: 'Контроль хода работ',
        tags: ['Регулярный облёт'],
      },
    ],
  },
  {
    group: 'Доставка',
    goals: [
      {
        id: 'cargo',
        icon: 'box',
        title: 'Груз',
        description: 'Доставка груза в точку назначения',
        tags: ['Точка-точка', 'Контроль массы'],
      },
      {
        id: 'equipment',
        icon: 'package',
        title: 'Оборудование',
        description: 'Транспортировка оборудования',
        tags: ['Точка-точка'],
      },
      {
        id: 'medical',
        icon: 'heart',
        title: 'Медицинская доставка',
        description: 'Приоритетная доставка медикаментов',
        tags: ['Экстренный приоритет'],
      },
    ],
  },
];

export const AUTO_CONFIG = [
  { label: 'Рекомендуемая высота', value: '145 м' },
  { label: 'Тип маршрута', value: 'Линейный' },
  { label: 'Интервал съёмки', value: '3 сек' },
  { label: 'Режим навигации', value: 'Hybrid' },
];

// ─── Step 2: zone parameters ────────────────────────────
export const ZONE_PARAMS = [
  { label: 'Площадь', value: '12,4 км²' },
  { label: 'Длина маршрута', value: '18,6 км' },
  { label: 'Перепад высот', value: '246 м' },
  { label: 'Планируемая высота', value: '145 м' },
  { label: 'Планируемое время', value: '38 мин' },
];

// ─── Step 3: drones ─────────────────────────────────────
export interface DroneOption {
  id: string;
  name: string;
  model: string;
  badge: { label: string; tone: Tone };
  recommendedBySystem?: boolean;
  selected?: boolean;
  stats: { label: string; value: string }[];
  footnote: { label: string; tone: Tone };
  note?: string;
}

export const DRONE_OPTIONS: DroneOption[] = [
  {
    id: 'DR-024',
    name: 'DR-024 Falcon',
    model: 'Falcon X2',
    badge: { label: 'Подходит', tone: 'normal' },
    stats: [
      { label: 'Заряд', value: '82%' },
      { label: 'Надёжность', value: '91%' },
      { label: 'Полёт', value: '52 мин' },
      { label: 'Нагрузка', value: 'до 4 кг' },
      { label: 'Износ', value: '18%' },
      { label: 'Миссия', value: 'M-284' },
    ],
    footnote: { label: 'Рекомендуется', tone: 'normal' },
  },
  {
    id: 'DR-031',
    name: 'DR-031 Hawk',
    model: 'Hawk Pro',
    badge: { label: 'Не рекомендуется', tone: 'warning' },
    stats: [
      { label: 'Заряд', value: '54%' },
      { label: 'Надёжность', value: '62%' },
      { label: 'Полёт', value: '31 мин' },
      { label: 'Нагрузка', value: 'до 3 кг' },
      { label: 'Износ', value: '27%' },
      { label: 'Миссия', value: 'M-279' },
    ],
    footnote: { label: 'Ограниченно подходит', tone: 'warning' },
    note: 'Недостаточный запас автономности при ветре',
  },
  {
    id: 'DR-008',
    name: 'DR-008 Falcon',
    model: 'Falcon X1',
    badge: { label: 'Рекомендовано', tone: 'info' },
    recommendedBySystem: true,
    selected: true,
    stats: [
      { label: 'Заряд', value: '92%' },
      { label: 'Надёжность', value: '98%' },
      { label: 'Полёт', value: '61 мин' },
      { label: 'Нагрузка', value: 'до 4 кг' },
      { label: 'Износ', value: '14%' },
      { label: 'Миссия', value: 'M-256' },
    ],
    footnote: { label: 'Лучший выбор', tone: 'normal' },
  },
];

// ─── Step 4: mission parameters ─────────────────────────
export const NAV_MODES = [
  {
    id: 'gnss',
    title: 'GNSS Preferred',
    description: 'Использовать GNSS как основной источник навигации',
  },
  {
    id: 'hybrid',
    title: 'Hybrid',
    description: 'Автоматически переключаться между GNSS и Terrain Navigation',
  },
  {
    id: 'terrain',
    title: 'Terrain Navigation Preferred',
    description: 'Использовать цифровую карту и сенсоры как основной резервный режим',
  },
];

export const EXTRA_PARAMS = [
  'Лимит минимального заряда для возврата',
  'Автоматический возврат при потере связи',
  'Контроль макс. скорости ветра',
  'Видеофиксация',
  'Запись телеметрии',
];

export const EXECUTION_FORECAST = [
  { label: 'Длительность', value: '38 мин' },
  { label: 'Заряд на финише', value: '28%' },
  { label: 'Точность маршрута', value: '98%' },
  { label: 'Уровень риска', value: 'Средний' },
];

// ─── Step 5: risk analysis ──────────────────────────────
export interface RiskCard {
  id: string;
  icon: string;
  title: string;
  status: { label: string; tone: Tone };
  value: string;
  description: string;
  hint: string;
}

export const RISK_CARDS: RiskCard[] = [
  {
    id: 'terrain',
    icon: 'mountain',
    title: 'Рельеф',
    status: { label: 'Внимание', tone: 'warning' },
    value: '246 м',
    description: 'Значительный перепад высот на участке 6-9 км',
    hint: 'Поднять рабочую высоту на 20 м',
  },
  {
    id: 'weather',
    icon: 'wind',
    title: 'Погода',
    status: { label: 'Внимание', tone: 'warning' },
    value: '8 м/с',
    description: 'Ветер до 8 м/с на северном участке',
    hint: 'Запас автономности снизится на 15%',
  },
  {
    id: 'gnss',
    icon: 'signal',
    title: 'Потеря GNSS',
    status: { label: 'Внимание', tone: 'warning' },
    value: '35%',
    description: '35% маршрута через зоны риска потери GNSS',
    hint: 'Рекомендуем режим Hybrid',
  },
  {
    id: 'altitude',
    icon: 'shield',
    title: 'Высотные ограничения',
    status: { label: 'OK', tone: 'normal' },
    value: '0',
    description: 'Маршрут не пересекает запрещённые зоны',
    hint: 'Действия не требуются',
  },
  {
    id: 'autonomy',
    icon: 'battery',
    title: 'Время автономной работы',
    status: { label: 'OK', tone: 'normal' },
    value: '28%',
    description: 'Достаточный запас батареи',
    hint: 'Остаток после погоды',
  },
];

export const RISK_RECOMMENDATIONS = [
  'Включить Hybrid Navigation',
  'Увеличить высоту на участке 6-9 км',
  'Перенести запуск на 16:00 при усилении ветра',
  'Использовать DR-008 Falcon вместо DR-031 Hawk',
];

// ─── Step 6: confirmation ───────────────────────────────
export const PRELAUNCH_CHECKS = [
  { label: 'Расход батареи', value: '64%' },
  { label: 'Остаток', value: '28%' },
  { label: 'Навигация', value: 'Hybrid' },
  { label: 'Вероятность успеха', value: '94%' },
];

export const MISSION_SUMMARY = [
  { label: 'Цель', value: 'Груз' },
  { label: 'Зона', value: '12,4 км²' },
  { label: 'Длина маршрута', value: '18,6 км' },
  { label: 'Оператор', value: 'Алексей Орлов' },
  { label: 'Дрон', value: 'DR-008 Falcon' },
  { label: 'Время запуска', value: 'Сейчас' },
  { label: 'Запланированная высота', value: '145 м' },
  { label: 'Скорость', value: '48 км/ч' },
  { label: 'Запись видео', value: 'Включена' },
  { label: 'Возврат при потере связи', value: 'Включён' },
  { label: 'Ключевые ограничения', value: '2 геозоны, ветер 8 м/с' },
];
