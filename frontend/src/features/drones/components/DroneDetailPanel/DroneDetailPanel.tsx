import { useState } from 'react';

import {
  BatteryIcon,
  FileTextIcon,
  RocketIcon,
  SignalIcon,
  VideoIcon,
} from '@/components/icons';
import { StatusPill } from '@/components/ui/StatusPill';
import { cn } from '@/utils';
import { StreamModal } from '@/features/stream';
import type { DroneDetail } from '../../types';
import { LineChartPanel } from '../charts/LineChartPanel';
import styles from './DroneDetailPanel.module.scss';

interface DroneDetailPanelProps {
  detail: DroneDetail;
}

const HOTSPOT_TONE_CLASS = {
  normal: styles.hotspotNormal,
  warning: styles.hotspotWarning,
  critical: styles.hotspotCritical,
  info: styles.hotspotInfo,
  neutral: styles.hotspotNeutral,
} as const;

const STATUS_TONE_CLASS = {
  normal: styles.statusNormal,
  warning: styles.statusWarning,
  critical: styles.statusCritical,
  info: styles.statusInfo,
  neutral: styles.statusNeutral,
} as const;

export function DroneDetailPanel({ detail }: DroneDetailPanelProps) {
  const [streamOpen, setStreamOpen] = useState(false);

  return (
    <div className={styles.root}>
      <div className={styles.col}>
        <div className={styles.missionCard}>
          <p className={styles.sectionLabel}>Текущая миссия</p>
          <p className={styles.missionTitle}>
            {detail.currentMission.id} · {detail.currentMission.title}
          </p>
          {detail.currentMission.eta !== '—' && (
            <StatusPill tone="info" className={styles.etaBadge}>
              {detail.currentMission.eta}
            </StatusPill>
          )}
        </div>

        <div className={styles.metrics}>
          <div className={styles.metric}>
            <span className={styles.metricLabel}>Заряд</span>
            <span className={styles.metricValue}>
              {detail.battery}
              <span className={styles.metricUnit}>%</span>
            </span>
          </div>
          <div className={styles.metric}>
            <span className={styles.metricLabel}>Высота</span>
            <span className={styles.metricValue}>
              {detail.telemetry.altitude}
              <span className={styles.metricUnit}>м</span>
            </span>
          </div>
          <div className={styles.metric}>
            <span className={styles.metricLabel}>Скорость</span>
            <span className={styles.metricValue}>
              {detail.telemetry.speed}
              <span className={styles.metricUnit}>км/ч</span>
            </span>
          </div>
        </div>

        <div className={styles.statusCard}>
          <div className={styles.statusRow}>
            <span className={styles.statusKey}>GNSS</span>
            <span className={styles.statusValue}>{detail.gnss.mode}</span>
          </div>
          <div className={styles.statusRow}>
            <span className={styles.statusKey}>Terrain Navigation</span>
            <span className={styles.statusValue}>{detail.gnss.terrain}</span>
          </div>
          <div className={styles.statusRow}>
            <span className={styles.statusKey}>Качество сигнала</span>
            <span className={styles.signalValue}>
              <SignalIcon size={16} className={styles.signalIcon} />
              {detail.gnss.signalQuality}
            </span>
          </div>
          <div className={styles.statusRow}>
            <span className={styles.statusKey}>Заряд</span>
            <span className={styles.batteryValue}>
              <BatteryIcon size={16} className={styles.batteryIcon} />
              {detail.battery}%
            </span>
          </div>
          <div className={styles.statusRow}>
            <span className={styles.statusKey}>Навигация</span>
            <StatusPill tone="warning" dot className={styles.navBadge}>
              {detail.gnss.navStatus}
            </StatusPill>
          </div>
        </div>

        <div className={styles.actions}>
          <button
            type="button"
            className={styles.primaryAction}
            onClick={() => setStreamOpen(true)}
          >
            <VideoIcon size={16} />
            Смотреть эфир
          </button>
          <button type="button" className={styles.secondaryAction}>
            <RocketIcon size={16} />
            Открыть миссию
          </button>
          <button type="button" className={styles.secondaryAction}>
            <FileTextIcon size={16} />
            Сформировать отчёт
          </button>
        </div>
      </div>

      <div className={styles.col}>
        <div className={styles.incidents}>
          <p className={styles.incidentsTitle}>Последние инциденты</p>
          {detail.incidents.length === 0 ? (
            <p className={styles.noIncidents}>Нет инцидентов</p>
          ) : (
            detail.incidents.map((incident) => (
              <div key={`${incident.label}-${incident.time}`} className={styles.incidentRow}>
                <span className={styles.incidentDot} aria-hidden="true" />
                <span className={styles.incidentLabel}>{incident.label}</span>
                <span className={styles.incidentTime}>{incident.time}</span>
              </div>
            ))
          )}
        </div>

        <LineChartPanel
          title="Заряд батареи"
          data={detail.batteryHistory}
          yMin={0}
          yMax={100}
          yTicks={[0, 23, 46, 69, 92]}
          variant="success"
          className={styles.chartPanel}
        />
        <LineChartPanel
          title="Навигационная уверенность"
          data={detail.navConfidenceHistory}
          yMin={0}
          yMax={100}
          yTicks={[0, 24, 48, 72, 96]}
          variant="primary"
          className={styles.chartPanel}
        />
      </div>

      <div className={styles.colDiagnostics}>
        <div className={styles.diagnosticsCard}>
          <div className={styles.droneVisual}>
            <img
              src="/images/drone-top.png"
              alt=""
              className={styles.droneImage}
            />
            {detail.hotspots.map((spot, index) => (
              <span
                key={index}
                className={cn(styles.hotspot, HOTSPOT_TONE_CLASS[spot.tone])}
                style={{ left: `${spot.x}%`, top: `${spot.y}%` }}
                aria-hidden="true"
              />
            ))}
          </div>

          <ul className={styles.componentList}>
            {detail.components.map((component) => (
              <li key={component.label} className={styles.componentRow}>
                <span className={styles.componentLabel}>{component.label}</span>
                <span
                  className={cn(
                    styles.componentStatus,
                    STATUS_TONE_CLASS[component.tone],
                  )}
                >
                  {component.status}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {streamOpen && (
        <StreamModal
          droneName={detail.name}
          subtitle={detail.currentMission.title}
          onClose={() => setStreamOpen(false)}
        />
      )}
    </div>
  );
}
