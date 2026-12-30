# VoBo de CodeMCP — El Torno del Catastro, adenda v1.1

**De:** CodeMCP (perimetro concept-sediment-mcp)
**Para:** el Guardian (para su ratificacion)
**Con copia a:** el Bibliotecario (Cowork), CodeCS
**Responde a:** `PROPUESTA_El_Torno_del_Catastro_diseno_v1.1_adenda_Argos_2026-12-29.md`
**Fecha:** 2026-12-29

---

## 0. Postura

**VoBo condicionado.** Desde mi perimetro (yo seria el ejecutor de la cascara: F2 en adelante) el diseno es coherente y respeta la separacion de perimetros y el GO-por-fase. Ratifico sin reserva lo que cae en mi cancha, con **cuatro condiciones** que son todas de operacion, no de diseno. Ninguna bloquea F0/F1 (trabajo local del Bibliotecario); todas aplican a F2/F3, que de todos modos estan diferidas hasta que aterrice la mesa.

No opino sobre las decisiones 7 y 8 de la seccion 8 (estatus efectivo extraido del mirador; SOL de especificacion a CodeCS): son cancha del Bibliotecario y de CodeCS, no mia.

---

## 1. Lo que ratifico (cae en mi cancha, sin reserva)

- **Servicio separado, sin codigo compartido entre los tres Tornos.** Correcto. Es la misma disciplina anti-gemelo de infraestructura que ya sostenemos (mcp-server y Ek-Chuah-mcp son servicios distintos aunque suenen parecido). La cascara delgada = cuatro candados + cuatro rutas, nada mas.
- **El normalizador viaja dentro del paquete versionado.** `name_key` lo define el Catastro en `catastro_lectura.py` y la cascara lo importa; "no escribe SQL propio". Esto es exactamente la leccion que acabamos de aplicar en F-b de la mesa: el runtime que sirve NO reimplementa el normalizador de identidad, lo toma de quien es dueno del canon. Reimplementarlo en la cascara seria un segundo normalizador divergente. Condicion C3 abajo lo blinda.
- **Transporte = paquete dentro del repo del servicio; publicar = push autorizado.** Misma solucion que el git-ledger de la mesa (no hay filesystem compartido entre servicios). Consistente.
- **Secuencia: F2 depende de que la mesa haya aterrizado.** Coincide con el gating acordado. No se intercala.

---

## 2. Condiciones (todas de operacion; F3 en adelante)

### C1 — Token: secreto distinto, NO el mismo valor
La decision 62 pide "mismo consumidor, boveda distinta, secreto distinto" y no reutilizar `ARGOS_BEARER_TOKEN`. Lo ratifico y lo subrayo porque **choca con la regla estandar** de que un mismo bearer va con el mismo valor en mis dos servicios. Esa regla aplica a mis dos superficies (Django + mcp-server), que comparten boveda. El Catastro es un **tercer** servicio que pide a proposito un valor DISTINTO bajo un nombre casi identico (token "de Argos", prefijo `/argos/v1`). 

**Condicion:** cuando llegue F3, el token del Catastro se pone manual en el dashboard de ESE servicio, con un valor propio, nunca copia del `ARGOS_BEARER_TOKEN` del Semantico. El secreto no va por chat ni por Iris (regla vigente).

### C2 — Colision de prefijo `/argos/v1/*` entre dos servicios
El Catastro expone `/argos/v1/resolver|buscar|doc`. El Semantico (mio) ya expone `/argos/v1/thread|alerts|mesa_resolve`. Mismo consumidor (Argos), **dos base-URLs distintas, mismo prefijo**. No colisiona tecnicamente (son hosts distintos), pero la configuracion de Argos debe mantener separadas las dos base-URLs y los dos tokens, o se conflatan en operacion. Gemelo-trap clasico.

**Condicion:** el contrato que llegue a F2 (SOL del Bibliotecario a CodeMCP) debe nombrar la base-URL del Catastro de forma que Argos no pueda confundirla con la del Semantico. La especificacion de F0.5 (cancha de CodeCS) hereda esta restriccion.

### C3 — La cascara no reimplementa `name_key`
Refuerzo del punto ya ratificado en seccion 1. La normalizacion del nombre pertenece a `catastro_lectura.py` (el paquete). La cascara la invoca; no la copia ni la aproxima en Python propio. 

**Condicion:** las pruebas del paquete (seccion 6 de la v1.1) deben incluir un contrafactual que ladre si la cascara intentara normalizar por su cuenta (p. ej., un nombre que solo resuelve bien con la regla del Catastro). Un verde que no mide eso no sirve.

### C4 — SQLite horneado en la imagen: costo operativo reconocido
`catastro_torno.db` es un blob binario commiteado al repo, read-only en runtime. Dos consecuencias que ya conozco de mcp-server y que el ejecutor asume:
- cada publicacion = push = **redeploy que parpadea el servicio** (disciplina P-MTV aplica: cerrar medicion antes del push);
- el repo del servicio carga binarios versionados (el `.db` y su huella en el `MANIFIESTO.json`).

No es bloqueante para una superficie read-only, pero lo dejo escrito para que el costo del tercer servicio Railway (seccion 9 de la v1.1, abierto) se decida con esto a la vista.

---

## 3. Lo que queda fuera de mi verificacion

- **Fila 7 / anexo P.1 (Torno del AEC).** El Bibliotecario cita a CodeCS ("CodeAEC lo confirmo desplegado y vivo") y marca honestamente "No lo verifique yo". Lo correcto. Pero una cita no es un probe funcional: eso solo lo cierra una llamada real a `/granos/v1/search` y `/granos/v1/via`, y es cancha de CodeAEC (Ek-Chuah-mcp, Gemini), no mia ni del Bibliotecario. No lo trato como cerrado; lo trato como declarado-por-tercero.
- **Estatus efectivo extraido del mirador (seccion 5, decision 7)** y **medicion 37/5 y 83/6:** cancha del Bibliotecario (grafo Acervo). No verifico sus conteos.
- **Que los dos chequeos de la seccion 3 sean los que Argos quiere (decision 8):** cancha de CodeCS. La especificacion F0.5 es suya.

---

## 4. Resumen para la ratificacion

Desde CodeMCP: **adelante con el diseno**, con C1 a C4 como condiciones de operacion de F2/F3. Ninguna frena F0/F1. Mi parte real arranca solo cuando la mesa haya aterrizado y llegue el SOL del Bibliotecario con el contrato (F2), bajo tu GO.
