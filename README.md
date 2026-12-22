# Tech Job Reporter

Pipeline ETL (Extract, Transform, Load) automatizado y serverless construido con Python. Extrae datos de un scraper laboral en Supabase, genera métricas de mercado utilizando Pandas, redacta insights inteligentes mediante Inteligencia Artificial y envía reportes HTML dinámicos con PDFs adjuntos a una lista de suscriptores mediante la API de Resend.

---

## Cron / Schedule

El pipeline se ejecuta automáticamente vía GitHub Actions con la siguiente programación:

### ETL (Reporter)
- **Ventana horaria Argentina (UTC-3):** Diario 08:30-12:30
- **Triggers UTC:** `30 11 * * *` (11:30 UTC = 08:30 AR), `0 13 * * *` (13:00 UTC = 10:00 AR), `30 14 * * *` (14:30 UTC = 11:30 AR)
- **Ventana cubierta:** 08:30-12:30 Argentina (UTC-3)

### Scraper
- **Ventana horaria Argentina (UTC-3):** Diario 03:00-06:00
- **Triggers UTC:** `0 6 * * *` (06:00 UTC = 03:00 AR), `30 7 * * *` (07:30 UTC = 04:30 AR), `30 8 * * *` (08:30 UTC = 05:30 AR)
- **Ventana cubierta:** 03:00-06:00 Argentina (UTC-3)

### Común
- **Desencadenador manual:** Disponible vía `workflow_dispatch` en la pestaña Actions de GitHub

> **Nota:** GitHub Actions ejecuta los cron jobs con retraso variable (hasta varias horas). Múltiples triggers (ETL: 11:30, 13:00, 14:30 UTC; Scraper: 06:00, 07:30, 08:30 UTC) aumentan la probabilidad de ejecución dentro de la ventana deseada. No se garantiza la ejecución exacta al minuto configurado.

---

## Descripción general

Este proyecto funciona como el motor analítico de un ecosistema de scraping de ofertas laborales, operando bajo una arquitectura multi-usuario (SaaS). Ejecutándose en piloto automático a través de GitHub Actions, el sistema consulta la base de datos en busca de nuevas ofertas ingresadas en el día anterior. Luego, recupera una lista de suscriptores activos, procesa las tecnologías para identificar tendencias del mercado (Top 10), filtra las ofertas ideales según las preferencias individuales de cada usuario, utiliza Google Gemini para redactar un resumen ejecutivo y, finalmente, despacha un reporte personalizado con un PDF adjunto directo a la bandeja de entrada de cada suscriptor.

---

## Arquitectura Serverless

Al no requerir un servidor encendido 24/7, el proyecto adopta un enfoque de ejecución efímera. La infraestructura nace, procesa los datos en lote (Batch Processing) para múltiples usuarios y se destruye en cada ciclo.

[IMAGEN: arquitectura del sistema]
Descripcion: diagrama de flujo que muestre scraper diario -> Supabase ofertas_laborales -> ETL diario -> estadisticas_diarias + ofertas_reportadas -> email via Resend -> suscriptores.
Caption: Flujo diario del pipeline Tech Job Reporter.

```mermaid
flowchart TD
    Cron["GitHub Actions\n(Cron Job Diario)"]
    
    subgraph ETL["Python Pipeline (app.main)"]
        Config["core.config\n(Pydantic Settings)"]
        DB["db_client.py\n(Extracción)"]
        Pandas["analyzer.py\n(Transformación)"]
        AI["ai_client.py\n(Insights IA)"]
        PDF["pdf_generator.py\n(Generación PDF)"]
        Mail["email_sender.py\n(Carga / Envío)"]
    end
    
    Supabase[("Supabase\n(PostgreSQL)")]
    Gemini["Google Gemini API"]
    Resend["API de Resend"]
    Users["Bandejas de entrada\n(Suscriptores)"]

    Cron -->|Gatilla entorno Ubuntu| Config
    Config --> DB
    DB <-->|Consulta ofertas y suscriptores| Supabase
    DB -->|Inicia Bucle Maestro| Pandas
    Pandas <-->|Filtra por preferencias del usuario| Pandas
    Pandas --> AI
    AI <-->|Genera Market Insight| Gemini
    AI --> PDF
    PDF -->|Genera archivo temporal| Mail
    Mail -->|Renderiza Jinja2 + Adjunto| Resend
    Resend -->|Despacha email personalizado| Users
```

---

## Flujo de ejecución (Ciclo de vida del reporte)

El sistema está diseñado con tolerancia a fallos y flujos alternativos. Procesa a los usuarios de manera aislada; si el envío falla para un suscriptor, el error se captura y el pipeline continúa con el siguiente sin detenerse.

```mermaid
sequenceDiagram
    participant GH as GitHub Actions
    participant DB as Supabase Client
    participant PD as Pandas Analyzer
    participant AI as Gemini AI
    participant RS as Email Sender (Resend)

    GH->>DB: Inicia pipeline
    DB->>Supabase: Extrae ofertas no reportadas y suscriptores
    Supabase-->>DB: Retorna datos (JSON)
    
    loop Por cada suscriptor activo
        alt Existen ofertas para sus preferencias
            DB->>PD: Envía ofertas y patrón de búsqueda
            PD->>PD: Explode() de arrays y cálculo Top 10
            PD-->>AI: Datos estadísticos
            AI->>AI: Prompt Engineering
            AI-->>RS: Diccionario con estadísticas + Insight de IA
            RS->>RS: Genera PDF local y renderiza email_body.html
            RS->>Resend: POST /emails (Payload HTML + Adjunto)
        else Sin coincidencias para el usuario
            DB->>PD: Envía lista vacía
            PD-->>RS: Flag hay_datos = False
            RS->>Resend: POST /emails (Alerta de texto plano)
        end
    end
```

---

## Stack tecnológico

| Componente | Tecnología |
|---|---|
| Lenguaje base | Python 3.11 |
| Gestor de dependencias | uv |
| Extracción (Base de Datos) | Supabase Python Client |
| Transformación (Análisis) | Pandas |
| Inteligencia Artificial | Google Generative AI (Gemini 2.5) |
| Generación de vistas | Jinja2 |
| Integración de Email | Resend SDK |
| Validación de entorno | Pydantic Settings |
| Orquestación y CI/CD | GitHub Actions |

---

## Resiliencia y Seguridad

**Gestión de variables y secretos**
- Integración estricta con Pydantic Settings. Si falta una variable de entorno crítica (como una API Key), el script aplica el principio de *Fail Fast* y detiene la ejecución inmediatamente.
- Las credenciales en producción están aisladas en los *Repository Secrets* de GitHub.

**Aislamiento de Errores (Fault Tolerance)**
- Bucle maestro protegido: En el procesamiento por lotes (Batch Processing), si ocurre un error crítico al generar o enviar el reporte a un usuario específico (ej. rebote de API), la excepción se captura, se registra en los logs y el iterador avanza al siguiente usuario, garantizando que el resto reciba su correo.

**Degradación elegante (Graceful Degradation)**
- Manejo de listas vacías: Si la consulta a la base de datos no arroja resultados, las transformaciones de Pandas y las llamadas a la IA se omiten de forma segura.
- Plan de contingencia en notificaciones: El sistema distingue entre un reporte exitoso (HTML completo + PDF) y una alerta de inactividad (texto plano).

**Logging y Trazabilidad**
- Implementación del módulo nativo `logging` en todas las capas.
- Registro de la cantidad exacta de ofertas procesadas, usuarios activos e IDs de transacciones devueltas por Resend, facilitando el debugging en la consola de GitHub Actions.

---

## Estructura del proyecto

El código sigue los principios de Responsabilidad Única (SRP), separando la infraestructura de la lógica de negocio.

```text
tech-job-reporter/
├── .github/
│   └── workflows/
│       ├── reporter.yml      # Definición del Cron Job diario (ETL) y pasos de ejecución
│       └── scraper.yml       # Definición del Cron Job diario (Scraper)
├── app/
│   ├── core/
│   │   ├── config.py         # Validación Pydantic de variables de entorno
│   │   └── __init__.py
│   ├── services/
│   │   ├── analyzer.py       # Cálculos y transformaciones con Pandas
│   │   ├── ai_client.py      # Conexión con modelo LLM (Gemini)
│   │   ├── pdf_generator.py  # Generación de reportes adjuntos
│   │   ├── db_client.py      # Conexión aislada a Supabase
│   │   ├── email_sender.py   # Renderizado Jinja2 e integración con Resend
│   │   ├── normalizer.py     # Normalización de tecnologías
│   │   ├── repository.py     # Inserción de ofertas en BD
│   │   └── __init__.py
│   ├── scraper/
│   │   ├── extractor.py      # Extracción HTML con Playwright
│   │   ├── remoteok.py       # Parsing específico de RemoteOK
│   │   └── __init__.py
│   ├── models/
│   │   ├── job.py            # Modelo Pydantic OfertaLaboral
│   │   └── __init__.py
│   ├── templates/
│   │   └── email_body.html   # Estructura visual del reporte
│   ├── cli.py                # CLI con subcomandos (scrape, etl, full)
│   └── main.py               # Patrón Fachada: Bucle iterador del pipeline
├── pyproject.toml            # Declaración de dependencias (uv)
├── uv.lock                   # Árbol de dependencias determinista
├── supabase/
│   ├── schema.sql            # Esquema idempotente de las tablas
│   ├── verify.sql            # Consultas de verificación post-bootstrap
│   └── seed_example.sql      # Datos de ejemplo para smoke test
└── README.md
```

---

## Instalación local y desarrollo

### Requisitos previos
- [uv](https://docs.astral.sh/uv/) instalado en el sistema.
- Python 3.11 o superior.

### 1. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/tech-job-reporter.git
cd tech-job-reporter
```

### 2. Sincronizar el entorno

La herramienta `uv` creará el entorno virtual y descargará las dependencias bloqueadas en milisegundos.

```bash
uv sync
```

### 3. Configurar variables de entorno

Crea un archivo `.env` en la raíz del proyecto basándote en la siguiente estructura. No utilices comillas en los valores.

```env
SUPABASE_URL=https://tu-proyecto.supabase.co
SUPABASE_KEY=tu_anon_key
RESEND_API_KEY=re_tu_api_key_aqui
GEMINI_API_KEY=AIzaSy_tu_api_key_aqui
EMAIL_SENDER=onboarding@resend.dev
```

### 4. Ejecutar el pipeline

El proyecto expone tres subcomandos a través de `uv run python -m app.main`:

| Comando | Descripción |
|---------|-------------|
| `uv run python -m app.main` | **ETL solamente** (comportamiento original, compatible con GitHub Actions) |
| `uv run python -m app.main etl` | Explícito: ejecuta el pipeline ETL diario |
| `uv run python -m app.main scrape --tecnologia python` | Scraper: extrae ofertas de RemoteOK para una tecnología |
| `uv run python -m app.main scrape --tecnologia python --tecnologia javascript` | Scraper: múltiples tecnologías (repetible) |
| `uv run python -m app.main scrape --todas` | Scraper: todas las tecnologías predefinidas (python, javascript, java, go, rust, data, devops) |
| `uv run python -m app.main full` | Combo: scrape `--todas` + etl en secuencia |

**Ejemplos:**

```bash
# Solo ETL (reporte diario) — usado por GitHub Actions
uv run python -m app.main

# Scraper para Python
uv run python -m app.main scrape --tecnologia python

# Scraper para múltiples tecnologías
uv run python -m app.main scrape -t python -t javascript -t go

# Scraper completo (7 tecnologías predefinidas)
uv run python -m app.main scrape --todas

# Pipeline completo: scrape + ETL
uv run python -m app.main full
```

**Variables de entorno del scraper** (opcionales, tienen defaults sensatos):

```env
REMOTEOK_BASE_URL=https://remoteok.com
SCRAPER_TIMEOUT_SECONDS=60
PLAYWRIGHT_HEADLESS=true
```

Revisá tu terminal para seguir el rastro de logs y confirma la recepción del reporte en tu bandeja de entrada.

---

## Bootstrap de base de datos

El pipeline necesita cuatro tablas en `public`: `suscriptores`, `ofertas_laborales`, `estadisticas_diarias` y `ofertas_reportadas`. La definición vive en `supabase/schema.sql` y está cubierta por `tests/test_schema_contract.py`.

1. **Crear el proyecto** en Supabase (región Americas). Si el proyecto anterior fue eliminado y pasó la ventana de restauración de 90 días, no hay forma de recuperarlo: se arranca de cero con este bootstrap.
2. **Copiar credenciales** desde `Settings → API`: la *Project URL* y la **API secret key** (`sb_secret_...`, equivalente al JWT legacy `service_role`). Nunca uses la `sb_publishable_...`: el pipeline escribe en las tablas y la publishable key no lo permite.
3. **Aplicar el esquema** en el SQL Editor: ejecutá `supabase/schema.sql` y después `supabase/verify.sql`. El verificador debe devolver 21 columnas, los conteos por tabla y los índices. `schema.sql` es idempotente: se puede reejecutar sin errores.
4. **Cargar datos de prueba (opcional)** con `supabase/seed_example.sql` para el primer smoke test. Usa emails placeholder (`@example.com`) y es idempotente; no lo corras sobre datos reales.
5. **Configurar GitHub**: en `Settings → Secrets and variables → Actions`, actualizá `SUPABASE_URL` y `SUPABASE_KEY` con la URL y la secret key del proyecto nuevo.
6. **Actualizar el `.env` local** con los mismos valores (sin comillas). El archivo sigue gitignorado y no se commitea.
7. **Repuntar el scraper** que escribe `ofertas_laborales` al mismo proyecto. Si el scraper quedó apuntando al proyecto viejo, el ETL corre pero no encuentra ofertas.
8. **Free tier**: Supabase pausa el proyecto tras 7 días sin actividad y la ventana de restauración es de 90 días. El cron diario del ETL genera actividad y evita la pausa; si el cron falla varios días seguidos, revisá el estado del proyecto antes de asumir que la base sigue viva.

**Idempotencia:** Cada oferta se reporta una sola vez. La tabla `ofertas_reportadas` rastrea qué ofertas ya fueron enviadas; el ETL las excluye en corridas posteriores. `estadisticas_diarias` recibe una fila por cada corrida del ETL que procesó ofertas.

RLS queda habilitado en las cuatro tablas y no se crean políticas para `anon`/`authenticated`: el pipeline se autentica con la secret key, que bypassa RLS, y ningún cliente público debe leer estas tablas.

---

## Variables de entorno requeridas en Producción

Para que el GitHub Action se ejecute correctamente, los siguientes secretos deben ser configurados en `Settings > Secrets and variables > Actions`:

| Secreto | Descripción |
|---|---|
| `SUPABASE_URL` | Endpoint REST proporcionado por Supabase. |
| `SUPABASE_KEY` | Clave anónima (`anon_key`) con permisos de lectura y escritura. |
| `RESEND_API_KEY` | Token de acceso de la API de Resend. |
| `GEMINI_API_KEY` | Token de acceso a la API de Google Generative Language. |
| `EMAIL_SENDER` | **Dominio verificado en Resend** (ej. `reportes@tudominio.com`). El remitente debe ser un dominio verificado en Resend o los correos rebotarán. `onboarding@resend.dev` solo funciona para pruebas en la propia cuenta de Resend. |

### Variables de entorno del scraper (opcionales)

```env
REMOTEOK_BASE_URL=https://remoteok.com
SCRAPER_TIMEOUT_SECONDS=60
PLAYWRIGHT_HEADLESS=true
```

---

## GitHub Actions

El repositorio incluye dos workflows que comparten los mismos secretos (`SUPABASE_URL`, `SUPABASE_KEY`, `RESEND_API_KEY`, `EMAIL_SENDER`, `GEMINI_API_KEY`):

| Workflow | Trigger | Qué hace |
|----------|---------|----------|
| `reporter.yml` | Cron diario múltiple (11:30, 13:00, 14:30 UTC = 08:30-12:30 AR) + `workflow_dispatch` | Ejecuta `uv run python -m app.main` (ETL diario, reporte con top_tecnologias y dream jobs) |
| `scraper.yml` | Cron diario múltiple (06:00, 07:30, 08:30 UTC = 03:00-06:00 AR) + `workflow_dispatch` | Ejecuta `uv run python -m app.main scrape --todas` (scraper completo) |

Ambos workflows usan `permissions: contents: read`, `timeout-minutes`, `concurrency` y `astral-sh/setup-uv@v2` con `uv sync --frozen` (Python se aprovisiona desde `.python-version`).

---

## Calidad de código

**Herramientas**
- **ruff**: Linting y formateo
- **mypy**: Type checking estricto (`--strict`)
- **pytest**: Tests unitarios con mocks
- **bandit**: Análisis de seguridad estático
- **pip-audit**: Auditoría de dependencias

**Cobertura de tests**: 83% (supera el 80% requerido)

---

## Seguridad

**Gestión de secretos**
- Variables de entorno validadas con Pydantic Settings (fail-fast)
- `.gitignore` protege `.env`, caches, archivos temporales y artefactos de build
- Sin secretos hardcodeados en código

**Sanitización de salida LLM**
- Salida de Gemini sanitizada con `bleach` (lista blanca vacía = solo texto plano)
- Previene XSS/inyección en emails HTML

**Validación de entrada**
- Validación estricta de payloads antes de insertar en BD
- Sanitización de adjuntos PDF (bytes, no lista de ints)

---

## Cómo contribuir

1. Fork del repositorio
2. Crear rama feature (`git checkout -b feature/nueva-funcionalidad`)
3. Commit changes (`git commit -am 'Agrega nueva funcionalidad'`)
4. Push a la rama (`git push origin feature/nueva-funcionalidad`)
5. Crear Pull Request

---

## Observaciones técnicas

**Funciones largas identificadas (requieren atención en futuras refactorizaciones):**
- `etl()` en `main.py`: 149 líneas
- `generar_reporte()` en `pdf_generator.py`: 142 líneas
- `enviar_reporte()` en `email_sender.py`: 73 líneas, 6 parámetros
- `parsear_remoteok()` en `scraper/remoteok.py`: 83 líneas
- `generar_estadisticas()` en `analyzer.py`: 78 líneas
- `_execute_with_retry()` en `db_client.py`: 62 líneas
- `obtener_ofertas_no_reportadas()` en `db_client.py`: 60 líneas
- `guardar_ofertas_en_db()` en `repository.py`: 62 líneas

Estas funciones superan el umbral recomendado de 50 líneas y podrían beneficiarse de descomposición en futuras refactorizaciones, aunque no se modificaron en esta auditoría para preservar el comportamiento existente.

**Cobertura de tests**: 83% (supera el 80% requerido)

**Dependencias con vulnerabilidades conocidas (advisory)**: 169 findings en 15 paquetes transitivos (pillow, filelock, pyjwt, cryptography, urllib3, etc.). Se requiere sprint de actualización de dependencias.

**Próximas fases:**
- Fase 3: Canal de notificaciones alternativo (Telegram vs WhatsApp)
- Fase 4: Matching basado en CV (reemplazo de `preferencias_busqueda` regex)
