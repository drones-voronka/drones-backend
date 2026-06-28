import { useId } from 'react';

import { cn } from '@/utils';
import { useSegmentedInput } from './useSegmentedInput';
import styles from './KeyCodeInput.module.scss';

interface KeyCodeInputProps {
  value: string[];
  onChange: (next: string[]) => void;
  onComplete?: (key: string) => void;
  /** Number of segment cells. Defaults to 4. */
  segments?: number;
  /** Characters per segment. Defaults to 4. */
  segmentLength?: number;
  /** Marks the field invalid for assistive tech and styling. */
  invalid?: boolean;
  disabled?: boolean;
  /** Accessible label describing the whole group. */
  'aria-label'?: string;
}

/**
 * Segmented access-key field — a row of cells acting as a single logical input
 * (auto-advance, backspace navigation, paste distribution). The placeholder
 * dash mirrors the empty cells in the design.
 */
export function KeyCodeInput({
  value,
  onChange,
  onComplete,
  segments = 4,
  segmentLength = 4,
  invalid = false,
  disabled = false,
  'aria-label': ariaLabel = 'Ключ доступа',
}: KeyCodeInputProps) {
  const groupId = useId();
  const { getSegmentProps } = useSegmentedInput({
    segments,
    segmentLength,
    value,
    onChange,
    onComplete,
  });

  return (
    <div
      className={styles.group}
      role="group"
      aria-label={ariaLabel}
      aria-invalid={invalid || undefined}
    >
      {Array.from({ length: segments }, (_, index) => (
        <input
          key={`${groupId}-${index}`}
          type="text"
          className={cn(styles.cell, invalid && styles.invalid)}
          placeholder="—"
          disabled={disabled}
          aria-label={`Сегмент ${index + 1} из ${segments}`}
          {...getSegmentProps(index)}
        />
      ))}
    </div>
  );
}
