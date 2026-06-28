import type { SVGProps } from 'react';

/**
 * Shared props for all icon components.
 *
 * Icons are sized via the `size` prop (applied to width/height) and coloured
 * via `currentColor`, so they inherit the surrounding text colour by default.
 */
export interface IconProps extends Omit<SVGProps<SVGSVGElement>, 'width' | 'height'> {
  /** Width & height in px. Defaults to 24. */
  size?: number | string;
}
