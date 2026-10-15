# Gestión de Nacimientos de Terneros

Sistema para registrar partos de terneros, asignar automáticamente número de
caravana y SENASA, controlar el calostrado, y mantener trazabilidad de
ediciones.

## Stack

- Backend: FastAPI + SQLAlchemy + Alembic + JWT
- Frontend: React + Vite + TypeScript
- Base de datos: PostgreSQL
- Todo orquestado con Docker Compose para desarrollo

## Puesta en marcha local

1. Copiar el archivo de variables de entorno de ejemplo:

   ```bash
   cp .env.example .env
   ```

   Ajustá `JWT_SECRET_KEY` y `DEFAULT_ADMIN_PASSWORD` si vas a usar esto más
   allá de desarrollo local.

2. Levantar todo el entorno:

   ```bash
   docker compose up -d --build
   ```

   Esto levanta:
   - `db`: PostgreSQL en `localhost:5432`
   - `backend`: FastAPI en `http://localhost:8000` (aplica las migraciones de
     Alembic automáticamente al iniciar, incluyendo el seed de usuario admin
     y los contadores de secuencia en 0)
   - `frontend`: Vite dev server en `http://localhost:5173`

3. Ingresar a `http://localhost:5173` con el usuario admin por defecto:

   - Usuario: `admin`
   - Contraseña: `admin123` (definida en `DEFAULT_ADMIN_PASSWORD`)

   **Cambiá esta contraseña en el primer ingreso** desde el panel de usuarios
   (`/admin/usuarios`), o vía `PUT /users/{id}`.

4. La documentación interactiva de la API (Swagger) está en
   `http://localhost:8000/docs`.

## Estructura del repositorio

```
backend/     API FastAPI, modelos SQLAlchemy, migraciones Alembic, tests
frontend/    SPA React + TypeScript
docker-compose.yml
.env.example
```

## Backend en detalle

### Variables de entorno relevantes (ver `.env.example`)

| Variable | Descripción |
|---|---|
| `DATABASE_URL` | Cadena de conexión a Postgres |
| `JWT_SECRET_KEY` | Clave de firma de los JWT — **cambiar en producción** |
| `JWT_EXPIRE_MINUTES` | Minutos de validez del token |
| `DEFAULT_ADMIN_USERNAME` / `DEFAULT_ADMIN_PASSWORD` | Credenciales del usuario admin creado por la migración inicial |
| `CORS_ORIGINS` | Lista JSON de orígenes permitidos para el frontend |

### Migraciones (cómo cambiar el esquema sin perder datos)

La imagen del backend corre `alembic upgrade head` antes de levantar
`uvicorn` (ver `backend/Dockerfile`), y el volumen `db_data` en
`docker-compose.yml` persiste los datos de Postgres entre reinicios. Mientras
no se ejecute `docker volume rm appcami_db_data` ni `docker compose down -v`,
los datos sobreviven a reconstrucciones y reinicios de los contenedores.

Para que un cambio de esquema respete los datos existentes, **no se edita
una migración ya aplicada** (`0001_initial.py` u otra que ya haya corrido
contra la base) — se crea una migración nueva:

1. Editar los modelos en `backend/app/models/...`.
2. Generar la migración comparando contra el estado real de la base:

   ```bash
   docker compose exec backend alembic revision --autogenerate -m "descripcion del cambio"
   ```

3. Revisar el archivo generado en `backend/alembic/versions/`. Autogenerate
   no siempre acierta — en particular, un rename de columna lo detecta como
   "drop + add", lo cual borraría los datos de esa columna. Si es un
   rename, hay que ajustarlo a mano:

   ```python
   op.alter_column("calf_records", "old_name", new_column_name="new_name")
   ```

4. Aplicar la migración reiniciando el backend (el `CMD` del Dockerfile
   corre `alembic upgrade head` en cada arranque):

   ```bash
   docker compose restart backend
   # o, si además cambió código:
   docker compose up -d --build backend
   ```

Reglas prácticas según el tipo de cambio:

| Cambio | Cómo hacerlo sin perder datos |
|---|---|
| Agregar columna o tabla | Aditivo, sin riesgo |
| Renombrar columna | `op.alter_column(..., new_column_name=...)`, nunca drop+create |
| Cambiar tipo de dato | `op.alter_column(..., type_=..., postgresql_using="...")` si Postgres necesita conversión explícita |
| Borrar una columna | Si los datos importan, primero copiarlos a la columna/tabla nueva en la misma migración, recién después borrar la vieja |

Este proyecto llegó a este punto habiendo editado `0001_initial.py`
directamente (renombrar `calostro_cantidad_ml` a `calostro_cantidad_litros`)
porque todavía no había datos reales cargados. De acá en adelante, cualquier
cambio de esquema debe ir en una migración nueva siguiendo lo de arriba.

### Tests

Los tests cubren la lógica crítica de negocio: numeración consecutiva de
caravana (por sexo) y SENASA, edición manual, unicidad (API y base),
cambios de estado vivo/muerto vía endpoints (`test_calf_records_api.py`, con
`TestClient`), y las reglas de validación de calostro/bolsa (obligatoriedad
según tipo, rangos de peso y Brix).

```bash
cd backend
pip install -r requirements.txt
pytest -q
```

Los tests usan SQLite en memoria para velocidad; el `SELECT ... FOR UPDATE`
sobre `sequence_counters` es un no-op en SQLite pero ejercita la misma lógica
de incremento que corre contra Postgres en producción.

### Reglas de negocio implementadas

- **Número de cría (`caravana_asignada`)**: toda cría, viva o muerta, recibe
  uno de la secuencia de su sexo (`caravana_macho` / `caravana_hembra`). Es
  único dentro de cada sexo (un macho y una hembra pueden tener el mismo
  número); viva y muerta del mismo sexo comparten secuencia.
- **SENASA**: toda cría recibe uno de un único contador `senasa` compartido
  entre ambos sexos, único en toda la tabla.
- **Propuesta y edición manual**: el formulario propone el siguiente número
  (`GET /calf-records/next-numbering`) pero es editable. Al guardar un número
  a mano, la marca de agua de la secuencia sube a ese valor, así que la
  próxima propuesta es siempre **el mayor número usado + 1** (cargar uno más
  bajo no la baja). Sirve también para un nuevo rango de SENASA: se edita el
  campo una vez y la propuesta continúa desde ahí.
- **Unicidad**: se valida en la API (409 con mensaje) y además la base la
  impone con índices únicos parciales (migración `0002`).
- **Concurrencia**: la asignación usa `SELECT ... FOR UPDATE` sobre la fila
  del contador dentro de la transacción de la request, evitando que dos
  cargas simultáneas reciban el mismo número.
- **Madre**: el campo `madre_caravana` se ofrece con autocompletado contra
  `animals`, pero acepta texto libre si la caravana no existe en el padrón.
- **Bolsa de calostro**: `calostro_bolsa_numero` es obligatorio solo si
  `calostro_tipo` es `natural` o `mejorado`; se fuerza a `null` si es
  `preparado` (en la interfaz se muestra como "Fórmula"; el valor interno
  sigue siendo `preparado`). Es un campo de texto simple e indexado, pensado para
  vincularse en el futuro con una tabla de cultivos de calostro por rol
  `laboratorio` (fuera de alcance de esta etapa).
- **Edición con impacto en numeración**: pasar de vivo a muerto (o al revés)
  conserva el número de cría y el SENASA. Solo si el cambio de `tipo_cria`
  cambia el **sexo** (se corrigió que era hembra y no macho) la cría pasa a la
  secuencia de caravana del otro sexo (el SENASA se mantiene): la API responde
  `409` con el detalle (`NumberingWarning`) a menos que se envíe
  `confirm_numbering_change: true`. Nunca se renumeran otros registros ya
  cargados — solo se ajusta el registro editado. Un registro viejo sin número
  (cría muerta cargada antes de que también se numeraran) recibe uno al
  editarlo.
- **Análisis de suero** (`serum_analyses`, migración `0003`): una sola por
  cría (UNIQUE). El desplegable (`GET /serum-analyses/eligible-calves`) lista
  solo crías vivas, con calostro `natural` y sin análisis, sin filtrar por
  quién las cargó. El alta valida lo mismo en el backend (404 / 422 / 409) y
  el resultado debe estar entre 0 y 9999 (unidad sin definir). Si la cría
  muere después, el análisis se conserva como histórico (se ve en el listado,
  pero la cría sale del desplegable). Por ahora no hay edición ni borrado.
- **Muertes** (`calf_deaths`, migración `0004`): `POST /calf-deaths` pasa una
  cría viva a muerta del mismo sexo (`macho_vivo` → `macho_muerto`, etc.) y
  guarda el detalle (causa en texto libre, obligatoria; comentario opcional).
  No toca caravana ni SENASA, deja el estado anterior en `calf_records_audit`
  y todo va en una sola transacción. El desplegable muestra solo crías vivas
  sin muerte registrada. Una cría tiene como máximo una muerte registrada.
  Editar `tipo_cria` desde el formulario de ternero sigue existiendo para
  corregir errores, pero no crea el detalle de muerte.
- **Guardería** (`nursery_releases`, migración `0005`): `POST /nursery`
  registra la largada de una cría viva con su peso (mayor a 0, hasta 500 kg;
  una sola vez por cría, UNIQUE). No modifica el registro del ternero. El
  desplegable muestra solo crías vivas que todavía no pasaron a guardería. Si
  la cría muere después, la largada se conserva como histórico.
- **Auditoría**: cada edición de un `calf_record` guarda el estado anterior
  completo en `calf_records_audit`, junto con quién y cuándo editó.

### Roles

- `admin`: acceso total, incluida la gestión de usuarios.
- `operario`: puede cargar y editar terneros, sin gestión de usuarios.
- `laboratorio`: rol reservado para una futura funcionalidad de análisis de
  cultivos de calostro (carga de fotos + clasificación). **No implementada
  en esta etapa** — el rol existe para no tener que migrar permisos después.

## Frontend en detalle

- El JWT se guarda solo en memoria (no en `localStorage`), así que se pierde
  al refrescar la página por diseño — es el costo aceptado por no exponer el
  token a lectura desde el disco/XSS.
- El formulario de carga/edición de terneros muestra el número de cría y
  SENASA asignados apenas se guarda el registro, y abre un modal de
  confirmación si el backend responde `409` por cambio de sexo. Si el número
  ya está en uso, muestra el mensaje del backend.
- El listado admite filtros por fecha, tipo de cría y caravana de la madre.

## Fuera de alcance de esta etapa

La funcionalidad de que el rol `laboratorio` suba fotos de cultivos de
calostro y una IA los clasifique automáticamente (vinculando por
`calostro_bolsa_numero`) queda para una etapa futura. El campo
`calostro_bolsa_numero` ya es un string simple e indexado en `calf_records`
para que agregar esa relación después sea directo.

## Asunciones

- Las crías muertas (`macho_muerto` / `hembra_muerta`) también reciben número
  de cría y SENASA (decisión del cliente); `TIPO_CRIA_TO_CARAVANA_SEQUENCE` en
  `backend/app/models/enums.py` mapea los 4 tipos.
- La migración `0002` falla (sin cambiar datos) si ya hubiera caravanas
  repetidas dentro de un sexo o SENASA repetidos; hay que corregirlos antes.
- El rol `laboratorio` no tiene funcionalidad real todavía, solo existe como
  rol preparado (sin endpoints ni pantallas propias).
- Login con JWT simple es suficiente (no se implementó SSO ni 2FA).
