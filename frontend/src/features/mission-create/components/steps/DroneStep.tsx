import { useEffect, useMemo } from 'react';

import { SparklesIcon, PlaneIcon, StarIcon } from '@/components/icons';
import { StatusPill, type Tone } from '@/components/ui/StatusPill';
import { cn } from '@/utils';
import { useStand, type FleetDrone } from '@/features/stand';
import { useMissionDraft } from '../../draft';
import styles from './DroneStep.module.scss';

/** Бейдж пригодности борта по статусу/заряду. */
function suitability(d: FleetDrone): { label: string; tone: Tone } {
  if (d.battery < 25) return { label: 'Не рекомендуется', tone: 'warning' };
  if (d.src === 'TRN') return { label: 'В миссии', tone: 'warning' };
  if (d.status === 'in-mission') return { label: 'Занят миссией', tone: 'warning' };
  return { label: 'Подходит', tone: 'normal' };
}

/** Оценка пригодности для авто-подбора (заряд × надёжность). */
function score(d: FleetDrone): number {
  const free = d.status === 'ready' ? 1 : 0.4;
  return d.battery * d.conf * free;
}

export function DroneStep() {
  const { fleet } = useStand();
  const { droneId, setDroneId } = useMissionDraft();

  // Рекомендованный борт: свободный, с лучшим запасом и надёжностью.
  const recommended = useMemo(
    () => fleet.reduce((best, d) => (score(d) > score(best) ? d : best), fleet[0]),
    [fleet],
  );

  const selected = droneId ?? recommended?.id ?? null;

  // По умолчанию выбираем рекомендованный борт.
  useEffect(() => {
    if (!droneId && recommended) setDroneId(recommended.id);
  }, [droneId, recommended, setDroneId]);

  return (
    <div className={styles.root}>
      <div className={styles.head}>
        <h2 className={styles.heading}>Выберите аппарат для миссии</h2>
        <button
          type="button"
          className={styles.autoBtn}
          onClick={() => recommended && setDroneId(recommended.id)}
        >
          <SparklesIcon size={16} />
          Подобрать автоматически
        </button>
      </div>

      <p className={styles.sub}>
        Система подбирает лучший доступный аппарат с учётом заряда, навигационной
        надёжности и текущего статуса в рою.
      </p>

      {recommended && (
        <div className={styles.banner}>
          <SparklesIcon size={16} className={styles.bannerIcon} />
          <p>
            Рекомендуем <strong>{recommended.name} {recommended.model}</strong>:
            заряд {recommended.battery}%, навигационная надёжность{' '}
            {Math.round(recommended.conf * 100)}%, подходит для маршрута.
          </p>
        </div>
      )}

      <div className={styles.grid}>
        {fleet.map((drone) => {
          const active = selected === drone.id;
          const badge = suitability(drone);
          const isPick = recommended?.id === drone.id;
          const stats = [
            { label: 'Заряд', value: `${drone.battery}%` },
            { label: 'Надёжность', value: `${Math.round(drone.conf * 100)}%` },
            { label: 'Полёт', value: `${Math.round(drone.battery * 0.55)} мин` },
            { label: 'Износ', value: `${drone.wear}%` },
            { label: 'Навигация', value: drone.src },
            { label: 'Сектор', value: drone.operator.replace('op-iidea-', 'С') },
          ];
          return (
            <button
              key={drone.id}
              type="button"
              className={cn(styles.card, active && styles.cardActive)}
              onClick={() => setDroneId(drone.id)}
            >
              <header className={styles.cardHead}>
                <span className={styles.cardIcon}>
                  <PlaneIcon size={18} />
                </span>
                <div className={styles.cardTitleWrap}>
                  <span className={styles.cardName}>{drone.name}</span>
                  <span className={styles.cardModel}>{drone.model}</span>
                </div>
                <StatusPill tone={badge.tone} dot={false} className={styles.badge}>
                  {badge.label}
                </StatusPill>
              </header>

              {isPick && (
                <span className={styles.systemPick}>
                  <StarIcon size={13} />
                  Рекомендовано системой
                </span>
              )}

              <div className={styles.stats}>
                {stats.map((s) => (
                  <div key={s.label} className={styles.stat}>
                    <span className={styles.statLabel}>{s.label}</span>
                    <span className={styles.statValue}>{s.value}</span>
                  </div>
                ))}
              </div>

              <footer className={styles.cardFoot}>
                <StatusPill tone={badge.tone}>
                  {drone.battery < 25 ? 'Низкий заряд' : 'Готов к вылету'}
                </StatusPill>
              </footer>
            </button>
          );
        })}
      </div>
    </div>
  );
}
