import { createBrowserRouter } from 'react-router-dom';

import { Layout } from '@/components/layout/Layout';
import { AuthPage } from '@/pages/AuthPage';
import { HomePage } from '@/pages/HomePage';
import { CreateMissionPage } from '@/pages/CreateMissionPage';
import { DronesPage } from '@/pages/DronesPage';
import { IncidentsPage } from '@/pages/IncidentsPage';
import { MissionsPage } from '@/pages/MissionsPage';
import { NotFoundPage } from '@/pages/NotFoundPage';
import { ROUTES } from '@/constants';

export const router = createBrowserRouter([
  { path: ROUTES.AUTH, element: <AuthPage /> },
  {
    path: ROUTES.HOME,
    element: <Layout />,
    children: [
      { index: true, element: <HomePage /> },
      { path: ROUTES.MISSIONS, element: <MissionsPage /> },
      { path: ROUTES.MISSION_NEW, element: <CreateMissionPage /> },
      { path: ROUTES.DRONES, element: <DronesPage /> },
      { path: ROUTES.DRONE_DETAILS, element: <DronesPage /> },
      { path: ROUTES.INCIDENTS, element: <IncidentsPage /> },
      { path: ROUTES.NOT_FOUND, element: <NotFoundPage /> },
    ],
  },
]);
