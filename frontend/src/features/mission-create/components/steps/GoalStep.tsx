import {
  ZapIcon,
  PipeIcon,
  BuildingIcon,
  GridIcon,
  TreeIcon,
  BoxIcon,
  PackageIcon,
  HeartIcon,
  SlidersIcon,
  CheckIcon,
} from '@/components/icons';
import type { IconProps } from '@/components/icons';
import { cn } from '@/utils';
import { AUTO_CONFIG, GOAL_GROUPS } from '../../data';
import { useMissionDraft } from '../../draft';
import styles from './GoalStep.module.scss';

const ICONS: Record<string, React.ComponentType<IconProps>> = {
  zap: ZapIcon,
  pipe: PipeIcon,
  building: BuildingIcon,
  grid: GridIcon,
  tree: TreeIcon,
  box: BoxIcon,
  package: PackageIcon,
  heart: HeartIcon,
};

export function GoalStep() {
  const { goalId: selected, setGoal } = useMissionDraft();

  return (
    <div className={styles.root}>
      <div className={styles.intro}>
        <h2 className={styles.heading}>Выберите цель миссии</h2>
        <p className={styles.sub}>
          Тип миссии определит рекомендуемый маршрут, оборудование и параметры
          выполнения.
        </p>
      </div>

      {GOAL_GROUPS.map((group) => (
        <section key={group.group} className={styles.group}>
          <span className={styles.groupLabel}>{group.group}</span>
          <div className={styles.grid}>
            {group.goals.map((goal) => {
              const Icon = ICONS[goal.icon] ?? BoxIcon;
              const active = selected === goal.id;
              return (
                <button
                  key={goal.id}
                  type="button"
                  className={cn(styles.card, active && styles.cardActive)}
                  onClick={() => setGoal(goal.id, goal.title)}
                >
                  <span className={styles.cardIcon}>
                    <Icon size={18} />
                  </span>
                  <span className={styles.cardTitle}>{goal.title}</span>
                  <span className={styles.cardDesc}>{goal.description}</span>
                  <span className={styles.tags}>
                    {goal.tags.map((tag) => (
                      <span key={tag} className={styles.tag}>
                        <CheckIcon size={12} />
                        {tag}
                      </span>
                    ))}
                  </span>
                </button>
              );
            })}
          </div>
        </section>
      ))}

      <button
        type="button"
        className={cn(styles.customCard, selected === 'custom' && styles.cardActive)}
        onClick={() => setGoal('custom', 'Пользовательская миссия')}
      >
        <span className={styles.cardIcon}>
          <SlidersIcon size={18} />
        </span>
        <span className={styles.customBody}>
          <span className={styles.cardTitle}>Пользовательская миссия</span>
          <span className={styles.cardDesc}>
            Полностью ручная настройка параметров и маршрута
          </span>
        </span>
      </button>

      <section className={styles.auto}>
        <span className={styles.autoTitle}>Что будет настроено автоматически</span>
        <div className={styles.autoGrid}>
          {AUTO_CONFIG.map((cfg) => (
            <div key={cfg.label} className={styles.autoItem}>
              <span className={styles.autoLabel}>{cfg.label}</span>
              <span className={styles.autoValue}>{cfg.value}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
