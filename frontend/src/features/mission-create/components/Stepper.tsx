import { Fragment, useRef } from 'react';
import { useGSAP } from '@gsap/react';
import gsap from 'gsap';

import { CheckIcon } from '@/components/icons';
import { cn } from '@/utils';
import { WIZARD_STEPS } from '../data';
import styles from './Stepper.module.scss';

interface StepperProps {
  /** 1-based id of the current step. */
  current: number;
}

/** Six-step progress indicator with an animated "timelapse" fill on advance. */
export function Stepper({ current }: StepperProps) {
  const root = useRef<HTMLDivElement>(null);

  useGSAP(
    () => {
      if (!root.current) return;
      const fills = gsap.utils.toArray<HTMLElement>('[data-fill]', root.current);
      const active = root.current.querySelector<HTMLElement>('[data-active="1"]');
      const checks = gsap.utils.toArray<HTMLElement>('[data-check]', root.current);

      const mm = gsap.matchMedia();

      mm.add('(prefers-reduced-motion: no-preference)', () => {
        const tl = gsap.timeline();
        if (fills.length) {
          tl.to(fills, {
            scaleX: (_i, el: HTMLElement) => Number(el.dataset.filled),
            duration: 0.45,
            ease: 'power2.inOut',
            stagger: 0.08,
          });
        }
        if (checks.length) {
          tl.fromTo(
            checks,
            { scale: 0 },
            { scale: 1, duration: 0.3, ease: 'back.out(2.4)', stagger: 0.08 },
            '<0.1',
          );
        }
        if (active) {
          tl.fromTo(
            active,
            { scale: 0.6 },
            { scale: 1, duration: 0.4, ease: 'back.out(2.2)' },
            '<',
          );
        }
      });

      mm.add('(prefers-reduced-motion: reduce)', () => {
        fills.forEach((el) => gsap.set(el, { scaleX: Number(el.dataset.filled) }));
      });

      return () => mm.revert();
    },
    { scope: root, dependencies: [current] },
  );

  return (
    <div className={styles.stepper} ref={root}>
      {WIZARD_STEPS.map((step, i) => {
        const completed = step.id < current;
        const isActive = step.id === current;
        const filled = current > i; // connector before this step

        return (
          <Fragment key={step.id}>
            {i > 0 && (
              <span className={styles.connector}>
                <span className={styles.track} />
                <span
                  className={styles.fill}
                  data-fill
                  data-filled={filled ? 1 : 0}
                />
              </span>
            )}

            <span className={styles.step}>
              <span
                className={cn(
                  styles.circle,
                  completed && styles.completed,
                  isActive && styles.active,
                )}
                data-active={isActive ? 1 : 0}
              >
                {completed ? (
                  <span className={styles.check} data-check>
                    <CheckIcon size={14} />
                  </span>
                ) : (
                  step.id
                )}
              </span>
              <span
                className={cn(
                  styles.label,
                  (completed || isActive) && styles.labelOn,
                )}
              >
                {step.label}
              </span>
            </span>
          </Fragment>
        );
      })}
    </div>
  );
}
