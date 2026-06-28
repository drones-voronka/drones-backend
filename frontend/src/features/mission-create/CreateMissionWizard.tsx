import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useGSAP } from '@gsap/react';
import gsap from 'gsap';

import { ChevronRightIcon } from '@/components/icons';
import { ROUTES } from '@/constants';
import { useStand } from '@/features/stand';
import { Stepper } from './components/Stepper';
import { SummaryBar } from './components/SummaryBar';
import { WizardFooter } from './components/WizardFooter';
import { GoalStep } from './components/steps/GoalStep';
import { ZoneStep } from './components/steps/ZoneStep';
import { DroneStep } from './components/steps/DroneStep';
import { ParamsStep } from './components/steps/ParamsStep';
import { RisksStep } from './components/steps/RisksStep';
import { ConfirmStep } from './components/steps/ConfirmStep';
import { MissionDraftProvider, useMissionDraft } from './draft';
import { WIZARD_STEPS } from './data';
import styles from './CreateMissionWizard.module.scss';

const LAST_STEP = WIZARD_STEPS.length;

/** Имя выбранного борта для сводки/регистрации миссии. */
const NAV_MODE_LABEL: Record<string, string> = {
  gnss: 'GNSS Preferred',
  hybrid: 'Hybrid',
  terrain: 'Terrain Navigation',
};

export function CreateMissionWizard() {
  return (
    <MissionDraftProvider>
      <WizardInner />
    </MissionDraftProvider>
  );
}

function WizardInner() {
  const navigate = useNavigate();
  const { createMission, fleet } = useStand();
  const draft = useMissionDraft();
  const [step, setStep] = useState(1);
  const bodyRef = useRef<HTMLDivElement>(null);

  // Регистрация миссии в стенде → появляется на «Главной».
  const launch = () => {
    const drone = fleet.find((f) => f.id === draft.droneId) ?? fleet[0];
    createMission({
      goal: draft.goalTitle,
      sectorLabel: draft.sector.label,
      droneName: drone ? `${drone.name} ${drone.model}` : 'Авто-подбор',
      durationMin: draft.metrics.durationMin || 38,
      navMode: NAV_MODE_LABEL[draft.navMode] ?? 'Hybrid',
    });
    navigate(ROUTES.HOME);
  };

  // Fade/slide the step body in whenever the active step changes.
  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add('(prefers-reduced-motion: no-preference)', () => {
        gsap.fromTo(
          bodyRef.current,
          { opacity: 0, y: 12 },
          { opacity: 1, y: 0, duration: 0.35, ease: 'power2.out' },
        );
      });
      return () => mm.revert();
    },
    { dependencies: [step] },
  );

  const goNext = () => setStep((s) => Math.min(s + 1, LAST_STEP));
  const goBack = () => {
    if (step === 1) navigate(ROUTES.HOME);
    else setStep((s) => s - 1);
  };

  return (
    <div className={styles.page}>
      <div className={styles.scroll}>
        <header className={styles.header}>
          <nav className={styles.breadcrumb}>
            <button
              type="button"
              className={styles.crumbLink}
              onClick={() => navigate(ROUTES.HOME)}
            >
              Миссии
            </button>
            <ChevronRightIcon size={14} className={styles.crumbSep} />
            <span className={styles.crumbCurrent}>Новая миссия</span>
          </nav>
          <h1 className={styles.title}>Создание миссии</h1>
          <p className={styles.subtitle}>
            Спланируйте миссию с учётом маршрута, рельефа, погоды, GNSS-рисков и
            автономности дрона.
          </p>
        </header>

        <Stepper current={step} />
        <SummaryBar current={step} />

        <div className={styles.body} ref={bodyRef} key={step}>
          {step === 1 && <GoalStep />}
          {step === 2 && <ZoneStep />}
          {step === 3 && <DroneStep />}
          {step === 4 && <ParamsStep />}
          {step === 5 && <RisksStep />}
          {step === 6 && <ConfirmStep onLaunch={launch} />}
        </div>
      </div>

      <WizardFooter current={step} onBack={goBack} onNext={goNext} />
    </div>
  );
}
