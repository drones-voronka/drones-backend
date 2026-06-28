import type { ButtonHTMLAttributes, ReactNode } from 'react';

import { cn } from '@/utils';
import styles from './IconButton.module.scss';

type Variant = 'ghost' | 'outline' | 'solid';
type Size = 'sm' | 'md';

interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** Required for accessibility — there is no visible text label. */
  label: string;
  icon: ReactNode;
  variant?: Variant;
  size?: Size;
  active?: boolean;
}

/** Square, icon-only button. `label` becomes the accessible name. */
export function IconButton({
  label,
  icon,
  variant = 'ghost',
  size = 'md',
  active = false,
  className,
  type = 'button',
  ...props
}: IconButtonProps) {
  return (
    <button
      type={type}
      aria-label={label}
      title={label}
      aria-pressed={active || undefined}
      className={cn(
        styles.button,
        styles[variant],
        styles[size],
        active && styles.active,
        className,
      )}
      {...props}
    >
      {icon}
    </button>
  );
}
