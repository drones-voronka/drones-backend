import { useState } from 'react';

import { CheckIcon } from '@/components/icons';
import { cn } from '@/utils';
import { useStand } from '@/features/stand';
import { MissionMap } from '../MissionMap';
import { EXTRA_PARAMS, NAV_MODES } from '../../data';
import { useMissionDraft } from '../../draft';
import shared from './shared.module.scss';
import styles from './ParamsStep.module.scss';

export function ParamsStep() {
  const { fleet } = useStand();
  const {
    navMode,
    setNavMode,
    altitudeM,
    setAltitudeM,
    speedKmh,
    setSpeedKmh,
    metrics,
    droneId,
  } = useMissionDraft();
  const [toggles, setToggles] = useState(() => EXTRA_PARAMS.map(() => true));

  const drone = fleet.find((f) => f.id === droneId);
  // Грубая оценка расхода: ~1.6%/мин полёта.
  const finishCharge = drone
    ? Math.max(0, Math.round(drone.battery - metrics.durationMin * 1.6))
    : 28;

  const forecast = [
    { label: 'Длительность', value: `${metrics.durationMin} мин` },
    { label: 'Заряд на финише', value: `${finishCharge}%` },
    { label: 'Точность маршрута', value: navMode === 'gnss' ? '92%' : '98%' },
    { label: 'Уровень риска', value: finishCharge < 20 ? 'Высокий' : 'Средний' },
  ];

  return (
    <div className={shared.layout}>
      <MissionMap className={shared.map} />

      <aside className={shared.side}>
        <div className={shared.card}>
          <h3 className={shared.cardTitle}>Тонкая настройка миссии</h3>

          <div className={styles.inputs}>
            <label className={styles.field}>
              <span className={styles.fieldLabel}>Высота</span>
              <span className={styles.input}>
                <input
                  value={altitudeM}
                  inputMode="numeric"
                  onChange={(e) => setAltitudeM(Number(e.target.value) || 0)}
                />
                <span className={styles.unit}>м</span>
              </span>
            </label>
            <label className={styles.field}>
              <span className={styles.fieldLabel}>Скорость</span>
              <span className={styles.input}>
                <input
                  value={speedKmh}
                  inputMode="numeric"
                  onChange={(e) => setSpeedKmh(Number(e.target.value) || 0)}
                />
                <span className={styles.unit}>км/ч</span>
              </span>
            </label>
            <label className={styles.field}>
              <span className={styles.fieldLabel}>Интервал съёмки</span>
              <span className={styles.input}>
                <input defaultValue="3" inputMode="numeric" />
                <span className={styles.unit}>сек</span>
              </span>
            </label>
          </div>

          <span className={styles.groupLabel}>Режим навигации</span>
          <div className={styles.radios}>
            {NAV_MODES.map((mode) => {
              const active = navMode === mode.id;
              return (
                <button
                  key={mode.id}
                  type="button"
                  className={cn(styles.radio, active && styles.radioActive)}
                  onClick={() => setNavMode(mode.id)}
                >
                  <span className={cn(styles.dot, active && styles.dotActive)}>
                    {active && <CheckIcon size={12} />}
                  </span>
                  <span className={styles.radioBody}>
                    <span className={styles.radioTitle}>{mode.title}</span>
                    <span className={styles.radioDesc}>{mode.description}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <div className={shared.card}>
          <h3 className={shared.cardTitle}>Дополнительные параметры</h3>
          <div className={styles.toggles}>
            {EXTRA_PARAMS.map((param, i) => (
              <label key={param} className={styles.toggleRow}>
                <span className={styles.toggleLabel}>{param}</span>
                <input
                  type="checkbox"
                  className={styles.switch}
                  checked={toggles[i]}
                  onChange={() =>
                    setToggles((prev) =>
                      prev.map((v, idx) => (idx === i ? !v : v)),
                    )
                  }
                />
              </label>
            ))}
          </div>
        </div>

        <div className={shared.card}>
          <h3 className={shared.cardTitle}>Прогноз выполнения</h3>
          <div className={styles.forecast}>
            {forecast.map((f) => (
              <div key={f.label} className={styles.forecastCell}>
                <span className={styles.forecastLabel}>{f.label}</span>
                <span className={styles.forecastValue}>{f.value}</span>
              </div>
            ))}
          </div>
        </div>
      </aside>
    </div>
  );
}
