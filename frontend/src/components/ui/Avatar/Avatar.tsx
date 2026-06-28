import { cn } from '@/utils';
import styles from './Avatar.module.scss';

interface AvatarProps {
  /** Full name; initials are derived from the first two words. */
  name: string;
  className?: string;
}

const initialsOf = (name: string) =>
  name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');

/** Rounded-square avatar showing a person's initials. */
export function Avatar({ name, className }: AvatarProps) {
  return (
    <span className={cn(styles.avatar, className)} aria-hidden="true">
      {initialsOf(name)}
    </span>
  );
}
