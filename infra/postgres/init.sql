-- Инициализация БД: схема на модуль + ролевая изоляция.
-- Выполняется один раз при создании тома Postgres.
--
-- Идея: «никто не лезет в чужую схему» — это гарантия движка, а не договорённость.
-- Каждый модуль получает роль, которая видит ТОЛЬКО свою схему.
-- В рантайме каждый модуль подключается своей login-ролью (per-module коннекты в core/db.py);
-- Alembic-миграции тоже катятся под ролью своего модуля (docker-entrypoint.sh).

-- ─── Схемы ───────────────────────────────────────────────────────────────────
CREATE SCHEMA IF NOT EXISTS fleet;
CREATE SCHEMA IF NOT EXISTS navigation;
CREATE SCHEMA IF NOT EXISTS routes;
CREATE SCHEMA IF NOT EXISTS coordination;
CREATE SCHEMA IF NOT EXISTS commands;
CREATE SCHEMA IF NOT EXISTS catalog;
CREATE SCHEMA IF NOT EXISTS org;
CREATE SCHEMA IF NOT EXISTS audit;
CREATE SCHEMA IF NOT EXISTS media;

-- ─── Роли по модулям (логин-роли) ────────────────────────────────────────────
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'fleet_role') THEN
    CREATE ROLE fleet_role        LOGIN PASSWORD 'fleet';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'navigation_role') THEN
    CREATE ROLE navigation_role   LOGIN PASSWORD 'navigation';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'routes_role') THEN
    CREATE ROLE routes_role       LOGIN PASSWORD 'routes';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'coordination_role') THEN
    CREATE ROLE coordination_role LOGIN PASSWORD 'coordination';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'commands_role') THEN
    CREATE ROLE commands_role     LOGIN PASSWORD 'commands';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'catalog_role') THEN
    CREATE ROLE catalog_role      LOGIN PASSWORD 'catalog';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'org_role') THEN
    CREATE ROLE org_role          LOGIN PASSWORD 'org';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'audit_role') THEN
    CREATE ROLE audit_role        LOGIN PASSWORD 'audit';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'media_role') THEN
    CREATE ROLE media_role        LOGIN PASSWORD 'media';
  END IF;
END$$;

-- ─── Гранты: каждая роль — только в свою схему ───────────────────────────────
-- fleet
GRANT USAGE, CREATE ON SCHEMA fleet TO fleet_role;
ALTER ROLE fleet_role SET search_path = fleet;
ALTER DEFAULT PRIVILEGES IN SCHEMA fleet GRANT ALL ON TABLES TO fleet_role;

-- navigation
GRANT USAGE, CREATE ON SCHEMA navigation TO navigation_role;
ALTER ROLE navigation_role SET search_path = navigation;
ALTER DEFAULT PRIVILEGES IN SCHEMA navigation GRANT ALL ON TABLES TO navigation_role;

-- routes
GRANT USAGE, CREATE ON SCHEMA routes TO routes_role;
ALTER ROLE routes_role SET search_path = routes;
ALTER DEFAULT PRIVILEGES IN SCHEMA routes GRANT ALL ON TABLES TO routes_role;

-- coordination
GRANT USAGE, CREATE ON SCHEMA coordination TO coordination_role;
ALTER ROLE coordination_role SET search_path = coordination;
ALTER DEFAULT PRIVILEGES IN SCHEMA coordination GRANT ALL ON TABLES TO coordination_role;

-- commands
GRANT USAGE, CREATE ON SCHEMA commands TO commands_role;
ALTER ROLE commands_role SET search_path = commands;
ALTER DEFAULT PRIVILEGES IN SCHEMA commands GRANT ALL ON TABLES TO commands_role;

-- catalog
GRANT USAGE, CREATE ON SCHEMA catalog TO catalog_role;
ALTER ROLE catalog_role SET search_path = catalog;
ALTER DEFAULT PRIVILEGES IN SCHEMA catalog GRANT ALL ON TABLES TO catalog_role;

-- org
GRANT USAGE, CREATE ON SCHEMA org TO org_role;
ALTER ROLE org_role SET search_path = org;
ALTER DEFAULT PRIVILEGES IN SCHEMA org GRANT ALL ON TABLES TO org_role;

-- audit
GRANT USAGE, CREATE ON SCHEMA audit TO audit_role;
ALTER ROLE audit_role SET search_path = audit;
ALTER DEFAULT PRIVILEGES IN SCHEMA audit GRANT ALL ON TABLES TO audit_role;

-- media
GRANT USAGE, CREATE ON SCHEMA media TO media_role;
ALTER ROLE media_role SET search_path = media;
ALTER DEFAULT PRIVILEGES IN SCHEMA media GRANT ALL ON TABLES TO media_role;
