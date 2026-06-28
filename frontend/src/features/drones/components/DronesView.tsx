import { useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { ROUTES } from '@/constants';
import { useStand, buildLiveDetail } from '@/features/stand';
import { getDroneDetail } from '../mockData';
import { DroneDetailPanel } from './DroneDetailPanel/DroneDetailPanel';
import { DronesAnalytics } from './DronesAnalytics/DronesAnalytics';
import { DronesKpiCards } from './DronesKpiCards/DronesKpiCards';
import { DronesPageHeader } from './DronesPageHeader/DronesPageHeader';
import { DronesTablePanel } from './DronesTablePanel/DronesTablePanel';
import styles from './DronesView.module.scss';

export function DronesView() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { fleet } = useStand();
  const liveDrone = id ? fleet.find((d) => d.id === id) : undefined;
  const detail = liveDrone
    ? buildLiveDetail(liveDrone)
    : id
      ? getDroneDetail(id)
      : null;

  useEffect(() => {
    if (id && !detail) {
      navigate(ROUTES.DRONES, { replace: true });
    }
  }, [id, detail, navigate]);

  return (
    <section className={styles.root}>
      <DronesPageHeader />
      <DronesKpiCards />
      {detail ? <DroneDetailPanel detail={detail} /> : <DronesAnalytics />}
      <DronesTablePanel selectedId={id} />
    </section>
  );
}
