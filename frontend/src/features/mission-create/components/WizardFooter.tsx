import { ArrowLeftIcon, ArrowRightIcon, SaveIcon } from '@/components/icons';
import { WIZARD_STEPS } from '../data';
import styles from './WizardFooter.module.scss';

interface WizardFooterProps {
  current: number;
  onBack: () => void;
  onNext: () => void;
}

const LAST_STEP = WIZARD_STEPS.length;

/** Sticky wizard footer: back on the left, draft + advance on the right. */
export function WizardFooter({ current, onBack, onNext }: WizardFooterProps) {
  const nextLabel = current === LAST_STEP - 1 ? 'Перейти к подтверждению' : 'Далее';

  return (
    <footer className={styles.footer}>
      <button type="button" className={styles.back} onClick={onBack}>
        <ArrowLeftIcon size={16} />
        Назад
      </button>

      <div className={styles.right}>
        <button type="button" className={styles.draft}>
          <SaveIcon size={16} />
          Сохранить черновик
        </button>

        {current < LAST_STEP && (
          <button type="button" className={styles.next} onClick={onNext}>
            {nextLabel}
            <ArrowRightIcon size={16} />
          </button>
        )}
      </div>
    </footer>
  );
}
