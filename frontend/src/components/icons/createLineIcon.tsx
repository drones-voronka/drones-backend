import type { ReactNode } from 'react';

import type { IconProps } from './types';

/**
 * Factory for stroke-based (lucide-style) icons. All icons share the same
 * 24×24 viewBox and stroke conventions and inherit colour via `currentColor`.
 */
export function createLineIcon(displayName: string, paths: ReactNode) {
  function Icon({ size = 24, ...props }: IconProps) {
    return (
      <svg
        width={size}
        height={size}
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        {...props}
      >
        {paths}
      </svg>
    );
  }
  Icon.displayName = displayName;
  return Icon;
}
