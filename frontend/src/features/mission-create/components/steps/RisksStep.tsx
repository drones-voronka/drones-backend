import {
  MountainIcon,
  WindIcon,
  SignalIcon,
  ShieldIcon,
  BatteryIcon,
} from '@/components/icons';
import type { IconProps } from '@/components/icons';
import type { Tone } from '@/components/ui/StatusPill';
import { StatusPill } from '@/components/ui/StatusPill';
import { useStand } from '@/features/stand';
import { MissionMap } from '../MissionMap';
import { RISK_RECOMMENDATIONS } from '../../data';
import { useMissionDraft } from '../../draft';
import shared from './shared.module.scss';
import styles from './RisksStep.module.scss';

const ICONS: Record<string, React.ComponentType<IconProps>> = {
  mountain: MountainIcon,
  wind: WindIcon,
  signal: SignalIcon,
  shield: ShieldIcon,
  battery: BatteryIcon,
};

export function RisksStep() {
  const { fleet } = useStand();
  const { metrics, droneId, navMode } = useMissionDraft();
  const drone = fleet.find((f) => f.id === droneId);
  const finishCharge = drone
    ? Math.max(0, Math.round(drone.battery - metrics.durationMin * 1.6))
    : 28;
  const gnssRisk = navMode === 'gnss' ? 55 : 35;
  const ok = (v: boolean): { label: string; tone: Tone } =>
    v ? { label: 'OK', tone: 'normal' } : { label: 'Внимание', tone: 'warning' };

  const riskCards = [
    {
      id: 'terrain',
      icon: 'mountain',
      title: 'Рельеф',
      status: ok(metrics.elevDelta < 200),
      value: `${metrics.elevDelta} м`,
      description: 'Перепад высот на маршруте',
      hint: 'Поднять рабочую высоту на 20 м',
    },
    {
      id: 'weather',
      icon: 'wind',
      title: 'Погода',
      status: ok(false),
      value: '8 м/с',
      description: 'Ветер до 8 м/с на северном участке',
      hint: 'Запас автономности снизится на 15%',
    },
    {
      id: 'gnss',
      icon: 'signal',
      title: 'Потеря GNSS',
      status: ok(gnssRisk < 40),
      value: `${gnssRisk}%`,
      description: 'Доля маршрута в зонах риска потери GNSS',
      hint: 'Рекомендуем режим Hybrid',
    },
    {
      id: 'altitude',
      icon: 'shield',
      title: 'Высотные ограничения',
      status: ok(true),
      value: '0',
      description: 'Маршрут не пересекает запрещённые зоны',
      hint: 'Действия не требуются',
    },
    {
      id: 'autonomy',
      icon: 'battery',
      title: 'Время автономной работы',
      status: ok(finishCharge >= 20),
      value: `${finishCharge}%`,
      description: 'Остаток заряда на финише',
      hint: 'Запас после погодных потерь',
    },
  ];

  return (
    <div className={shared.layout}>
      <MissionMap className={shared.map} />

      <aside className={shared.side}>
        <div className={styles.riskGrid}>
          {riskCards.map((risk) => {
            const Icon = ICONS[risk.icon] ?? ShieldIcon;
            return (
              <div key={risk.id} className={styles.riskCard}>
                <header className={styles.riskHead}>
                  <span className={styles.riskTitle}>
                    <Icon size={15} />
                    {risk.title}
                  </span>
                  <StatusPill tone={risk.status.tone}>{risk.status.label}</StatusPill>
                </header>
                <span className={styles.riskValue}>{risk.value}</span>
                <p className={styles.riskDesc}>{risk.description}</p>
                <p className={styles.riskHint}>→ {risk.hint}</p>
              </div>
            );
          })}
        </div>

        <div className={shared.card}>
          <h3 className={shared.cardTitle}>Общий риск</h3>
          <span className={styles.overallValue}>Средний</span>
          <div className={styles.gauge}>
            <span className={styles.gaugeTrack}>
              <span className={styles.gaugeMarker} />
            </span>
            <div className={styles.gaugeLabels}>
              <span>Низкий</span>
              <span>Средний</span>
              <span>Высокий</span>
            </div>
          </div>

          <div className={styles.recs}>
            <span className={styles.recsTitle}>Рекомендации системы</span>
            {RISK_RECOMMENDATIONS.map((rec) => (
              <p key={rec} className={styles.rec}>
                → {rec}
              </p>
            ))}
          </div>
        </div>
      </aside>
    </div>
  );
}
