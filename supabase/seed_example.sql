-- tech-job-reporter — datos de ejemplo para el primer smoke test
--
-- SOLO PARA PRUEBAS. No ejecutar en un proyecto con datos reales.
-- Inserta un suscriptor placeholder y tres ofertas recientes para que
-- `uv run python -m app.main` tenga algo que procesar.
-- Idempotente: ids fijos + `on conflict do nothing`. Se puede saltear sin problema.

insert into public.suscriptores (id, email, nombre, preferencias_busqueda, activo)
values (
    '00000000-0000-4000-8000-000000000001',
    'smoke-test@example.com',
    'Smoke Test',
    array['python'],
    true
)
on conflict (email) do nothing;

-- Oferta completa (todos los campos presentes).
insert into public.ofertas_laborales (
    id, titulo, empresa, enlace, salario, tecnologias_normalizadas, creado_en
)
values (
    '00000000-0000-4000-8000-000000000101',
    'Backend Developer Python (smoke test)',
    'Example Corp',
    'https://example.com/jobs/101',
    'USD 1000 - 1500',
    array['python', 'django'],
    now() - interval '1 day'
)
on conflict (id) do nothing;

-- Oferta con empresa, enlace y salario nulos (el analyzer los rellena con "No especificado").
insert into public.ofertas_laborales (
    id, titulo, empresa, enlace, salario, tecnologias_normalizadas, creado_en
)
values (
    '00000000-0000-4000-8000-000000000102',
    'Python Developer (smoke test)',
    null,
    null,
    null,
    array['python'],
    now() - interval '2 days'
)
on conflict (id) do nothing;

-- Oferta con tecnologias_normalizadas vacío (no debe romper el explode ni el value_counts).
insert into public.ofertas_laborales (
    id, titulo, empresa, enlace, salario, tecnologias_normalizadas, creado_en
)
values (
    '00000000-0000-4000-8000-000000000103',
    'Data Engineer (smoke test)',
    'Example Labs',
    'https://example.com/jobs/103',
    null,
    '{}',
    now() - interval '3 days'
)
on conflict (id) do nothing;
