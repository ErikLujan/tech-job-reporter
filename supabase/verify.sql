-- tech-job-reporter — verificación post-bootstrap (solo lectura)
--
-- Resultado esperado:
--   1) Columnas: 6 filas para suscriptores (preferencias_busqueda es text[]), 8 para ofertas_laborales, 4 para
--      estadisticas_diarias y 3 para ofertas_reportadas (21 filas en total),
--      ordenadas por tabla y posición.
--   2) Conteos: 4 filas (una por tabla) con el número actual de registros; en un
--      proyecto recién creado los cuatro valores son 0.
--   3) Índices: varias filas, una por índice creado en schema.sql.

select
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
from information_schema.columns
where table_schema = 'public'
  and table_name in (
      'suscriptores',
      'ofertas_laborales',
      'estadisticas_diarias',
      'ofertas_reportadas'
  )
order by table_name, ordinal_position;

select 'suscriptores' as tabla, count(*) as filas from public.suscriptores
union all
select 'ofertas_laborales' as tabla, count(*) as filas from public.ofertas_laborales
union all
select 'estadisticas_diarias' as tabla, count(*) as filas from public.estadisticas_diarias
union all
select 'ofertas_reportadas' as tabla, count(*) as filas from public.ofertas_reportadas;

select tablename, indexname
from pg_indexes
where schemaname = 'public'
  and tablename in (
      'suscriptores',
      'ofertas_laborales',
      'estadisticas_diarias',
      'ofertas_reportadas'
  )
order by tablename, indexname;
