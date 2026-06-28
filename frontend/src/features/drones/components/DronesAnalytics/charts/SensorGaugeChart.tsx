import type { SensorHealth } from '../../../types';
import { gaugeArc } from './svgHelpers';
import styles from './SensorGaugeChart.module.scss';

interface SensorGaugeChartProps {
  data: SensorHealth;
}

const CX = 100;
const CY = 100;
const R = 78;
const START = -135;
const SWEEP = 270;

export function SensorGaugeChart({ data }: SensorGaugeChartProps) {
  const { total, ok, warning, error } = data;

  const a0 = START;
  const a1 = a0 + (ok / total) * SWEEP;
  const a2 = a1 + (warning / total) * SWEEP;
  const a3 = a2 + (error / total) * SWEEP;

  return (
    <article className={styles.panel}>
      <h3 className={styles.title}>Состояние датчиков</h3>

      <div className={styles.gaugeWrap}>
        <svg viewBox="0 0 200 120" className={styles.gaugeSvg}>
          <path
            d={gaugeArc(CX, CY, R, START, START + SWEEP)}
            stroke="#27313c"
            strokeWidth="14"
            fill="none"
            strokeLinecap="round"
          />
          <path
            d={gaugeArc(CX, CY, R, a2, a3)}
            stroke="#f15c63"
            strokeWidth="14"
            fill="none"
            strokeLinecap="round"
          />
          <path
            d={gaugeArc(CX, CY, R, a1, a2)}
            stroke="#f2b84b"
            strokeWidth="14"
            fill="none"
            strokeLinecap="round"
          />
          <path
            d={gaugeArc(CX, CY, R, a0, a1)}
            stroke="#2fc98b"
            strokeWidth="14"
            fill="none"
            strokeLinecap="round"
          />
        </svg>
        <div className={styles.gaugeCenter}>
          <span className={styles.gaugeValue}>{total}</span>
          <span className={styles.gaugeLabel}>аппаратов</span>
        </div>
      </div>

      <ul className={styles.legend}>
        <li>
          <span className={styles.dotGreen} />
          Исправны
          <span className={styles.legendValue}>{ok}</span>
        </li>
        <li>
          <span className={styles.dotYellow} />
          Предупреждение
          <span className={styles.legendValue}>{warning}</span>
        </li>
        <li>
          <span className={styles.dotRed} />
          Ошибка
          <span className={styles.legendValue}>{error}</span>
        </li>
      </ul>
    </article>
  );
}
