import { Link } from 'react-router-dom';

import { BatteryIcon } from '@/components/icons';
import { ROUTES } from '@/constants';
import { useStand } from '@/features/stand';
import styles from './FleetHealth.module.scss';

const CX = 100;
const CY = 100;
const R = 78;
const START = -135; // bottom-left
const SWEEP = 270; // open 90° at the bottom

/** Point on the gauge circle; angle measured clockwise from 12 o'clock. */
function point(angle: number) {
  const rad = (angle * Math.PI) / 180;
  return { x: CX + R * Math.sin(rad), y: CY - R * Math.cos(rad) };
}

/** Arc path between two angles. */
function arc(from: number, to: number) {
  const a = point(from);
  const b = point(to);
  const large = to - from > 180 ? 1 : 0;
  return `M ${a.x} ${a.y} A ${R} ${R} 0 ${large} 1 ${b.x} ${b.y}`;
}

export function FleetHealth() {
  const { fleetHealth } = useStand();
  const { total, ready, maintenance, inactive, averageCharge } = fleetHealth;

  // Cumulative angles for each segment along the 270° sweep.
  const a0 = START;
  const a1 = a0 + (ready / total) * SWEEP;
  const a2 = a1 + (maintenance / total) * SWEEP;
  const a3 = a2 + (inactive / total) * SWEEP;

  return (
    <section className={styles.card}>
      <h3 className={styles.heading}>Здоровье парка</h3>

      <div className={styles.gauge}>
        <svg viewBox="0 0 200 180" className={styles.gaugeSvg}>
          <path
            d={arc(START, START + SWEEP)}
            stroke="#27313c"
            strokeWidth="14"
            fill="none"
            strokeLinecap="round"
          />
          <path d={arc(a2, a3)} stroke="#8c9aab" strokeWidth="14" fill="none" strokeLinecap="round" />
          <path d={arc(a1, a2)} stroke="#f2b84b" strokeWidth="14" fill="none" strokeLinecap="round" />
          <path d={arc(a0, a1)} stroke="#2fc98b" strokeWidth="14" fill="none" strokeLinecap="round" />
        </svg>
        <div className={styles.gaugeCenter}>
          <span className={styles.gaugeValue}>{total}</span>
          <span className={styles.gaugeLabel}>всего дронов</span>
        </div>
      </div>

      <ul className={styles.legend}>
        <li>
          <span className={styles.dotGreen} />
          Готовы к вылету
          <span className={styles.legendValue}>{ready}</span>
        </li>
        <li>
          <span className={styles.dotYellow} />
          Требуют обслуживания
          <span className={styles.legendValue}>{maintenance}</span>
        </li>
        <li>
          <span className={styles.dotGray} />
          Неактивны
          <span className={styles.legendValue}>{inactive}</span>
        </li>
      </ul>

      <div className={styles.charge}>
        <BatteryIcon size={16} className={styles.chargeIcon} />
        Средний заряд
        <span className={styles.chargeValue}>{averageCharge}%</span>
      </div>

      <footer className={styles.foot}>
        <Link to={ROUTES.DRONES} className={styles.open}>
          Открыть парк
        </Link>
        <button type="button" className={styles.history}>
          История
        </button>
      </footer>
    </section>
  );
}
