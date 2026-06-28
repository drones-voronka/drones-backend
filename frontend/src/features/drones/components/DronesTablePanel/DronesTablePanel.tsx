import { useMemo, useState } from 'react';

import { PlaneIcon, SearchIcon } from '@/components/icons';
import { useStand } from '@/features/stand';
import { DronesTable } from '../DronesTable/DronesTable';
import styles from './DronesTablePanel.module.scss';

interface DronesTablePanelProps {
  selectedId?: string;
}

export function DronesTablePanel({ selectedId }: DronesTablePanelProps) {
  const [query, setQuery] = useState('');
  const { droneRows } = useStand();

  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return droneRows;
    return droneRows.filter(
      (drone) =>
        drone.name.toLowerCase().includes(normalized) ||
        drone.model.toLowerCase().includes(normalized),
    );
  }, [query, droneRows]);

  return (
    <section className={styles.panel}>
      <header className={styles.header}>
        <div className={styles.titleWrap}>
          <PlaneIcon size={16} className={styles.titleIcon} />
          <h2 className={styles.title}>Все дроны</h2>
        </div>
        <span className={styles.total}>всего {droneRows.length}</span>
      </header>

      <label className={styles.search}>
        <SearchIcon size={16} className={styles.searchIcon} />
        <input
          type="search"
          className={styles.searchInput}
          placeholder="Поиск дронов"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </label>

      <DronesTable drones={filtered} selectedId={selectedId} />
    </section>
  );
}
