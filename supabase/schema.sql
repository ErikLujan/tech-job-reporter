-- tech-job-reporter — esquema base (idempotente)
--
-- Contrato derivado del código, no de memoria:
--   * ofertas_laborales: db_client.obtener_ofertas_recientes (select * + gte creado_en),
--     analyzer.generar_estadisticas (titulo, empresa, enlace, salario, tecnologias_normalizadas).
--   * suscriptores: db_client.obtener_suscriptores (select * + eq activo),
--     main (email, nombre, preferencias_busqueda).
--   * estadisticas_diarias: db_client.guardar_estadisticas_diarias (insert total_ofertas, top_tecnologias).
--   * ofertas_reportadas: db_client.marcar_ofertas_reportadas (rastreo de ofertas ya enviadas para idempotencia).
--
-- Seguridad: el pipeline se autentica con la secret key del proyecto (sb_secret_...,
-- equivalente al JWT legacy service_role). Esa clave bypassa RLS. No se crean políticas
-- para anon/authenticated: ningún cliente público debe leer estas tablas.
-- RLS se habilita igual para que este archivo sea reproducible en proyectos creados
-- sin la opción "enable RLS on new tables".

create table if not exists public.suscriptores (
    id uuid primary key default gen_random_uuid(),
    email text not null unique,
    nombre text not null,
    preferencias_busqueda text[] not null default '{}',
    activo boolean not null default true,
    creado_en timestamptz not null default now()
);

-- Migración para instalaciones existentes: convierte preferencias_busqueda de text a text[]
-- Ejecutar solo si la columna es de tipo text (no text[])
-- alter table public.suscriptores
-- alter column preferencias_busqueda type text[]
-- using array[preferencias_busqueda]::text[];

create table if not exists public.ofertas_laborales (
    id uuid primary key default gen_random_uuid(),
    titulo text not null,
    empresa text,
    enlace text,
    salario text,
    tecnologias_raw text[] not null default '{}',
    tecnologias_normalizadas text[] not null default '{}',
    creado_en timestamptz not null default now()
);

create table if not exists public.estadisticas_diarias (
    id uuid primary key default gen_random_uuid(),
    total_ofertas integer not null,
    top_tecnologias jsonb not null,
    creado_en timestamptz not null default now()
);

create table if not exists public.ofertas_reportadas (
    id uuid primary key default gen_random_uuid(),
    oferta_id uuid not null unique references public.ofertas_laborales(id),
    reportada_en timestamptz not null default now()
);

create index if not exists idx_ofertas_laborales_creado_en
    on public.ofertas_laborales (creado_en desc);

create index if not exists idx_suscriptores_activo
    on public.suscriptores (activo);

create index if not exists idx_ofertas_laborales_tecnologias
    on public.ofertas_laborales using gin (tecnologias_normalizadas);

create index if not exists idx_ofertas_reportadas_reportada_en
    on public.ofertas_reportadas (reportada_en);

alter table public.suscriptores enable row level security;
alter table public.ofertas_laborales enable row level security;
alter table public.estadisticas_diarias enable row level security;
alter table public.ofertas_reportadas enable row level security;
