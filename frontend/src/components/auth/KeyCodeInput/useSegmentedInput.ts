import {
  useCallback,
  useMemo,
  useRef,
  type ChangeEvent,
  type ClipboardEvent,
  type KeyboardEvent,
} from 'react';

export interface SegmentedInputConfig {
  /** Number of segments (input cells). */
  segments: number;
  /** Max characters per segment. */
  segmentLength: number;
  /** Current value, one string per segment. */
  value: string[];
  onChange: (next: string[]) => void;
  /** Fired when every segment is filled to `segmentLength`. */
  onComplete?: (key: string) => void;
}

export interface SegmentBindings {
  ref: (el: HTMLInputElement | null) => void;
  value: string;
  onChange: (event: ChangeEvent<HTMLInputElement>) => void;
  onKeyDown: (event: KeyboardEvent<HTMLInputElement>) => void;
  onPaste: (event: ClipboardEvent<HTMLInputElement>) => void;
  maxLength: number;
  inputMode: 'text';
  autoComplete: 'off';
}

/** Keep only the characters allowed in an access key (A–Z, 0–9), uppercased. */
const sanitize = (raw: string) => raw.toUpperCase().replace(/[^A-Z0-9]/g, '');

/**
 * Headless logic for a multi-segment key/OTP input: focus auto-advance,
 * backspace navigation, arrow-key movement and full-key paste distribution.
 *
 * The component owns no state — `value`/`onChange` make it fully controlled,
 * so the parent can validate, reset or prefill it.
 */
export function useSegmentedInput({
  segments,
  segmentLength,
  value,
  onChange,
  onComplete,
}: SegmentedInputConfig) {
  const refs = useRef<Array<HTMLInputElement | null>>([]);

  const focusSegment = useCallback((index: number) => {
    const el = refs.current[index];
    if (el) {
      el.focus();
      // Place the caret at the end of the (possibly prefilled) segment.
      el.setSelectionRange(el.value.length, el.value.length);
    }
  }, []);

  const emit = useCallback(
    (next: string[]) => {
      onChange(next);
      const full = next.join('');
      if (full.length === segments * segmentLength) {
        onComplete?.(next.join('-'));
      }
    },
    [onChange, onComplete, segments, segmentLength],
  );

  const handleChange = useCallback(
    (index: number, event: ChangeEvent<HTMLInputElement>) => {
      const cleaned = sanitize(event.target.value).slice(0, segmentLength);
      const next = [...value];
      next[index] = cleaned;
      emit(next);

      // Auto-advance once the current segment is full.
      if (cleaned.length === segmentLength && index < segments - 1) {
        focusSegment(index + 1);
      }
    },
    [value, segmentLength, segments, emit, focusSegment],
  );

  const handleKeyDown = useCallback(
    (index: number, event: KeyboardEvent<HTMLInputElement>) => {
      switch (event.key) {
        case 'Backspace':
          if (!value[index] && index > 0) {
            event.preventDefault();
            const next = [...value];
            next[index - 1] = '';
            emit(next);
            focusSegment(index - 1);
          }
          break;
        case 'ArrowLeft':
          if (index > 0) {
            event.preventDefault();
            focusSegment(index - 1);
          }
          break;
        case 'ArrowRight':
          if (index < segments - 1) {
            event.preventDefault();
            focusSegment(index + 1);
          }
          break;
        default:
          break;
      }
    },
    [value, segments, emit, focusSegment],
  );

  const handlePaste = useCallback(
    (index: number, event: ClipboardEvent<HTMLInputElement>) => {
      event.preventDefault();
      const chars = sanitize(event.clipboardData.getData('text'));
      if (!chars) return;

      // Distribute the pasted characters across segments, starting here.
      const next = [...value];
      let cursor = 0;
      for (let i = index; i < segments && cursor < chars.length; i += 1) {
        next[i] = chars.slice(cursor, cursor + segmentLength);
        cursor += segmentLength;
      }
      emit(next);

      // Focus the last segment that received input (or the next empty one).
      const lastFilled = Math.min(
        segments - 1,
        index + Math.ceil(chars.length / segmentLength) - 1,
      );
      focusSegment(lastFilled);
    },
    [value, segments, segmentLength, emit, focusSegment],
  );

  const getSegmentProps = useCallback(
    (index: number): SegmentBindings => ({
      ref: (el) => {
        refs.current[index] = el;
      },
      value: value[index] ?? '',
      onChange: (event) => handleChange(index, event),
      onKeyDown: (event) => handleKeyDown(index, event),
      onPaste: (event) => handlePaste(index, event),
      maxLength: segmentLength,
      inputMode: 'text',
      autoComplete: 'off',
    }),
    [value, segmentLength, handleChange, handleKeyDown, handlePaste],
  );

  const isComplete = useMemo(
    () => value.join('').length === segments * segmentLength,
    [value, segments, segmentLength],
  );

  return { getSegmentProps, isComplete };
}
