/** Join class names, skipping falsy values. */
export const cn = (...classes: Array<string | false | null | undefined>) =>
  classes.filter(Boolean).join(' ');

/** Clamp a number to the [min, max] range. */
export const clamp = (value: number, min: number, max: number) =>
  Math.min(Math.max(value, min), max);

/** Format an ISO date string to a locale time string. */
export const formatTime = (iso: string) =>
  new Date(iso).toLocaleTimeString();
