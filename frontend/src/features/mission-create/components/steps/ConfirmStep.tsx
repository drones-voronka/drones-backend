import { useState } from 'react';

import { CopyIcon, CalendarIcon, PlayIcon } from '@/components/icons';
import { useStand } from '@/features/stand';
import { MissionMap } from '../MissionMap';
import { useMissionDraft } from '../../draft';
import shared from './shared.module.scss';
import styles from './ConfirmStep.module.scss';

const NAV_MODE_LABEL: Record<string, string> = {
  gnss: 'GNSS Preferred',
  hybrid: 'Hybrid',
  terrain: 'Terrain Navigation',
};

interface ConfirmStepProps {
  onLaunch: () => void;
}

export function ConfirmStep({ onLaunch }: ConfirmStepProps) {
  const [modalOpen, setModalOpen] = useState(false);
  const { fleet } = useStand();
  const { goalTitle, sector, metrics, droneId, navMode, altitudeM, speedKmh } =
    useMissionDraft();

  const drone = fleet.find((f) => f.id === droneId);
  const finishCharge = drone
    ? Math.max(0, Math.round(drone.battery - metrics.durationMin * 1.6))
    : 28;
  const navLabel = NAV_MODE_LABEL[navMode] ?? 'Hybrid';

  const prelaunchChecks = [
    { label: 'Расход батареи', value: `${drone ? drone.battery - finishCharge : 64}%` },
    { label: 'Остаток', value: `${finishCharge}%` },
    { label: 'Навигация', value: navLabel },
    { label: 'Вероятность успеха', value: finishCharge < 20 ? '88%' : '96%' },
  ];

  const missionSummary = [
    { label: 'Цель', value: goalTitle },
    { label: 'Сектор', value: sector.label },
    { label: 'Зона', value: `${metrics.areaKm2} км²` },
    { label: 'Длина маршрута', value: `${metrics.lengthKm} км` },
    { label: 'Дрон', value: drone ? `${drone.name} ${drone.model}` : 'Авто-подбор' },
    { label: 'Время запуска', value: 'Сейчас' },
    { label: 'Запланированная высота', value: `${altitudeM} м` },
    { label: 'Скорость', value: `${speedKmh} км/ч` },
    { label: 'Навигация', value: navLabel },
    { label: 'Планируемое время', value: `${metrics.durationMin} мин` },
  ];

  return (
    <div className={shared.layout}>
      <MissionMap className={shared.map} />

      <aside className={shared.side}>
        <div className={shared.card}>
          <h3 className={shared.cardTitle}>Проверка перед запуском</h3>
          <div className={styles.checks}>
            {prelaunchChecks.map((c) => (
              <div key={c.label} className={styles.checkCell}>
                <span className={styles.checkLabel}>{c.label}</span>
                <span className={styles.checkValue}>{c.value}</span>
              </div>
            ))}
          </div>
        </div>

        <div className={shared.card}>
          <h3 className={shared.cardTitle}>Сводка миссии</h3>
          <dl className={shared.metrics}>
            {missionSummary.map((row) => (
              <div key={row.label} className={shared.metric}>
                <dt className={shared.label}>{row.label}</dt>
                <dd className={shared.value}>{row.value}</dd>
              </div>
            ))}
          </dl>

          <p className={styles.note}>
            Я проверил маршрут, риски, состояние дрона и параметры запуска.
          </p>

          <div className={styles.launchActions}>
            <button type="button" className={styles.ghost}>
              <CopyIcon size={16} />
              Сохранить как шаблон
            </button>
            <button type="button" className={styles.ghost}>
              <CalendarIcon size={16} />
              Запланировать
            </button>
            <button
              type="button"
              className={styles.launch}
              onClick={() => setModalOpen(true)}
            >
              <PlayIcon size={16} />
              Запустить сейчас
            </button>
          </div>
        </div>
      </aside>

      {modalOpen && (
        <div className={styles.overlay} onClick={() => setModalOpen(false)}>
          <div
            className={styles.modal}
            role="dialog"
            aria-modal="true"
            onClick={(e) => e.stopPropagation()}
          >
            <h4 className={styles.modalTitle}>Подтвердить запуск миссии?</h4>
            <p className={styles.modalText}>
              Миссия будет передана в операционный контур. Выбран режим Hybrid,
              прогнозируемый риск — средний.
            </p>
            <div className={styles.modalActions}>
              <button
                type="button"
                className={styles.cancel}
                onClick={() => setModalOpen(false)}
              >
                Отмена
              </button>
              <button type="button" className={styles.confirm} onClick={onLaunch}>
                Подтвердить запуск
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
