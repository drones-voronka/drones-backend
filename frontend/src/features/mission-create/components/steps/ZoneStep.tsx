import {
  CrosshairIcon,
  DownloadIcon,
  CopyIcon,
  RotateCcwIcon,
  ArrowRightIcon,
  SignalIcon,
} from '@/components/icons';
import { MissionMap } from '../MissionMap';
import { useMissionDraft } from '../../draft';
import shared from './shared.module.scss';
import styles from './ZoneStep.module.scss';

const toolbar = (
  <div className={styles.toolbar}>
    <div className={styles.toolGroup}>
      <button type="button" className={styles.tool}>
        <CrosshairIcon size={16} />
        Выбрать объект
      </button>
      <button type="button" className={styles.tool}>
        <DownloadIcon size={16} />
        Импорт координат
      </button>
      <button type="button" className={styles.tool}>
        <CopyIcon size={16} />
        Шаблоны
      </button>
    </div>
    <div className={styles.toolGroup}>
      <button type="button" className={styles.toolGhost}>
        <RotateCcwIcon size={16} />
        Отменить
      </button>
      <button type="button" className={styles.toolGhost}>
        <ArrowRightIcon size={16} />
        Повторить
      </button>
    </div>
  </div>
);

export function ZoneStep() {
  const { metrics, altitudeM } = useMissionDraft();
  const zoneParams = [
    { label: 'Площадь', value: `${metrics.areaKm2} км²` },
    { label: 'Длина маршрута', value: `${metrics.lengthKm} км` },
    { label: 'Перепад высот', value: `${metrics.elevDelta} м` },
    { label: 'Планируемая высота', value: `${altitudeM} м` },
    { label: 'Планируемое время', value: `${metrics.durationMin} мин` },
  ];

  return (
    <div className={shared.layout}>
      <MissionMap toolbar={toolbar} className={shared.map} />

      <aside className={shared.side}>
        <div className={shared.card}>
          <h3 className={shared.cardTitle}>Параметры зоны</h3>
          <p className={shared.cardText}>
            Нарисуйте зону или выберите объект на карте — маршрут и метрики
            сформируются автоматически.
          </p>
        </div>

        <div className={shared.card}>
          <h3 className={shared.cardTitle}>Параметры зоны</h3>
          <dl className={shared.metrics}>
            {zoneParams.map((m) => (
              <div key={m.label} className={shared.metric}>
                <dt className={shared.label}>{m.label}</dt>
                <dd className={shared.value}>{m.value}</dd>
              </div>
            ))}
          </dl>

          <div className={styles.gnss}>
            <div className={styles.gnssHead}>
              <SignalIcon size={15} />
              Прогноз GNSS
            </div>
            <p className={styles.gnssText}>
              35% маршрута проходит через зоны риска потери GNSS. Не критично —
              Terrain Navigation способна компенсировать потерю.
            </p>
            <p className={styles.gnssHint}>→ Рекомендуем режим Hybrid</p>
          </div>

          <div className={shared.metrics}>
            <div className={shared.metric}>
              <span className={shared.label}>Погода</span>
              <span className={shared.value}>Умеренный ветер · 6 м/с</span>
            </div>
            <div className={shared.metric}>
              <span className={shared.label}>Ограничения</span>
              <span className={shared.value}>2 геозоны рядом</span>
            </div>
          </div>

          <div className={styles.actions}>
            <button type="button" className={styles.action}>
              Редактировать точки
            </button>
            <button type="button" className={styles.action}>
              Добавить точку
            </button>
            <button type="button" className={styles.actionGhost}>
              Удалить точку
            </button>
            <button type="button" className={styles.actionGhost}>
              Перестроить
            </button>
          </div>
        </div>
      </aside>
    </div>
  );
}
