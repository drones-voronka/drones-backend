import { useEffect, useRef, useState } from 'react';

import { VideoIcon, XIcon, RotateCcwIcon } from '@/components/icons';
import { randomFeed, nextFeed } from './feeds';
import styles from './StreamModal.module.scss';

interface StreamModalProps {
  /** Имя/идентификатор борта в заголовке HUD. */
  droneName: string;
  /** Подпись сектора/режима. */
  subtitle?: string;
  onClose: () => void;
}

// Текущее время ЧЧ:ММ:СС
function clock(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, '0');
  return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

/**
 * Модальный плеер бортовой камеры: случайный сток-ролик в лупе с FPV-HUD.
 *
 * При открытии берётся случайный фид из пула и крутится без звука в цикле.
 * Кнопка «сменить ракурс» перебирает фиды по кругу. Бой ошибок: если фид не
 * грузится, переключаемся на следующий.
 *
 * @example
 *   {open && <StreamModal droneName="БВС-03" onClose={() => setOpen(false)} />}
 */
export function StreamModal({ droneName, subtitle, onClose }: StreamModalProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [src, setSrc] = useState(() => randomFeed());
  const [time, setTime] = useState(clock);

  // Часы HUD
  useEffect(() => {
    const t = setInterval(() => setTime(clock()), 1000);
    return () => clearInterval(t);
  }, []);

  // Закрытие по Esc + блок прокрутки фона
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = '';
      window.removeEventListener('keydown', onKey);
    };
  }, [onClose]);

  // Автозапуск свежего фида
  useEffect(() => {
    const v = videoRef.current;
    if (v) void v.play().catch(() => undefined);
  }, [src]);

  const switchAngle = () => setSrc((cur) => nextFeed(cur));
  const onError = () => setSrc((cur) => randomFeed(cur));

  return (
    <div className={styles.overlay} onClick={onClose}>
      <div
        className={styles.frame}
        role="dialog"
        aria-modal="true"
        aria-label={`Эфир ${droneName}`}
        onClick={(e) => e.stopPropagation()}
      >
        <video
          ref={videoRef}
          className={styles.video}
          src={src}
          autoPlay
          loop
          muted
          playsInline
          onError={onError}
        />

        {/* ─── HUD-оверлей ─── */}
        <div className={styles.hud}>
          <span className={styles.cornerTL} />
          <span className={styles.cornerTR} />
          <span className={styles.cornerBL} />
          <span className={styles.cornerBR} />
          <span className={styles.reticle} />
          <span className={styles.scan} />
        </div>

        <header className={styles.topbar}>
          <span className={styles.live}>
            <span className={styles.recDot} />
            LIVE
          </span>
          <div className={styles.title}>
            <VideoIcon size={14} />
            <span className={styles.name}>{droneName}</span>
            {subtitle && <span className={styles.sub}>· {subtitle}</span>}
          </div>
          <button type="button" className={styles.close} aria-label="Закрыть эфир" onClick={onClose}>
            <XIcon size={16} />
          </button>
        </header>

        <footer className={styles.bottombar}>
          <span className={styles.meta}>CAM · EO/IR · 1080p</span>
          <span className={styles.time}>{time}</span>
          <button type="button" className={styles.angle} onClick={switchAngle}>
            <RotateCcwIcon size={14} />
            Сменить ракурс
          </button>
        </footer>
      </div>
    </div>
  );
}
