import { useContext } from 'react';

import { StandContext, type StandValue } from './StandProvider';

/**
 * Доступ к живой модели стенда из контекста.
 *
 * @example
 *   const { kpi, fleet, swarm } = useStand();
 */
export function useStand(): StandValue {
  const value = useContext(StandContext);
  if (!value) {
    throw new Error('useStand должен вызываться внутри StandProvider');
  }
  return value;
}
