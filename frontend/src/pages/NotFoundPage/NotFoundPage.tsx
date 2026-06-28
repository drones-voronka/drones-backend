import { Link } from 'react-router-dom';

import { ROUTES } from '@/constants';

export function NotFoundPage() {
  return (
    <section>
      <h1>404</h1>
      <p>Страница не найдена.</p>
      <Link to={ROUTES.HOME}>На главную</Link>
    </section>
  );
}
