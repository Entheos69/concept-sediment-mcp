# Hub de Iris -- instructivo

Este directorio es el **hub de fichas de Iris**: una ficha por **proyecto Railway**, servidas desde este
repo público (`concept-sediment-mcp`) vía `raw.githubusercontent.com`. El protocolo universal de Iris
vive en `../Iris.md` (el router); cada ficha de aquí es solo lo propio de un proyecto.

Existe para matar la **deriva por servicio/proyecto**: una sola fuente de verdad (episteme-minimo,
dir. 7), sin copias por repo que driftan, y sin depender de la memoria volátil de Iris.

## Cómo funciona

- Cada sesión de Iris está fijada a **un** proyecto. El arranque lo mide (`RAILWAY_PROJECT_NAME`) y carga
  `iris/<proyecto>.md`. Si no hay ficha, carga `iris/_default.md` (nunca la de otro proyecto).
- El comando de bootstrap (idéntico en todo servicio) está en `../Iris.md`, sección "Comando de bootstrap".

## Nombres reservados (no son fichas de proyecto)

- `_default.md` -- fallback cuando el proyecto no tiene ficha.
- `_TEMPLATE.md` -- plantilla para una ficha nueva.
- `_routes.tsv` -- manifiesto opcional `PROJECT_ID<TAB>ficha` para la llave inmutable por id.
- `_tools-railway.md` -- referencia on-demand del router: catálogo de tools Railway (la carga Iris bajo demanda, no en el arranque).
- `_ecosistema.md` -- referencia on-demand del router: roster poli-agente, mediación y los tres grafos.
- `README.md` -- este instructivo.

Ningún proyecto Railway puede llamarse como estos. El nombre de archivo de una ficha es el
**`RAILWAY_PROJECT_NAME` exacto** del proyecto (minúsculas-con-guiones, como Railway lo genera).

## Agregar un proyecto nuevo (receta)

1. **Medir el proyecto.** Correr el *Cuestionario de proyecto* (abajo) en una sesión de Iris **fijada a
   ese proyecto** (cada sesión ve solo el suyo). El Guardián media la invocación.
2. **Crear la ficha.** `cp iris/_TEMPLATE.md iris/<nombre-del-proyecto>.md` y llenarla con lo medido.
   La escribe el **agente dueño del proyecto** (quien lo mide), no CodeMCP. Solo NOMBRES de variables,
   jamás valores: el repo es público.
3. **Registrar la ruta por ID (autoritativo).** Añadir `RAILWAY_PROJECT_ID <espacio> <ficha>` a
   `_routes.tsv`. El ID es la llave inmutable (Iris verificó que coincide con el dashboard); el nombre
   de archivo solo es legible. Sin esta fila, el proyecto rutea por nombre (interino) hasta que se
   registre, y por eso un rename lo tiraría a `_default`.
4. **Registrar en la tabla legible.** Añadir una fila a la tabla de ruteo de `../Iris.md`
   (proyecto -> ID -> ficha -> servicios -> dueño), para que un humano vea el mapeo.
5. **Publicar.** Commit + push a `master`. Nota: push a este repo **redeploya `mcp-server`** una vez
   (auto-deploy); es aceptable para esta clase de cambio.
6. **Verificar.** Que `curl` del raw de la ficha nueva devuelva 200, y que el bootstrap la seleccione en
   una sesión de ese proyecto.

Quitar la ficha de un proyecto: borrar `iris/<proyecto>.md`, su fila de ruteo y su línea de `_routes.tsv`.
El proyecto vuelve a caer en `_default` (seguro).

## Cuestionario de proyecto (reutilizable, una vez por proyecto)

Para relevar a Iris, **en una sesión fijada al proyecto objetivo**. Todo es lectura; no mutar nada.

```
Estas fijada a UN proyecto. Mide y reporta (solo lectura):
1. Proyecto: nombre EXACTO (list-projects / describe-environment) y su RAILWAY_PROJECT_ID.
2. Entorno(s): production y cualquier otro.
3. Servicios (describe-environment / describe-service), por cada uno:
   - nombre exacto
   - tipo: web / worker / cron / base de datos / cache / otro
   - repo y rama fuente (si aplica)
   - dominio(s) publico(s) si expone
   - crons y su horario (en UTC y su offset -06:00)
4. Bases de datos y caches: cuales hay, sus volumenes, y que servicios las COMPARTEN.
5. Variables: solo NOMBRES (nunca valores); marca cuales son requeridas.
NO entres a otros proyectos (no los ves). NO leas env del contenedor. NO mutes nada.
```

**Pregunta de infraestructura (una sola vez, en cualquier proyecto):**

```
Confirma por la doc (docs.railway.com/variables/reference) si Railway inyecta
RAILWAY_PROJECT_NAME y RAILWAY_PROJECT_ID en el contenedor, y si coinciden con el
nombre/id del dashboard. De eso depende que el bootstrap seleccione bien la ficha.
```

El dueño de cada proyecto toma la salida del cuestionario y llena su ficha desde `_TEMPLATE.md`.
