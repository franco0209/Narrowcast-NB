# Hoja de ruta del fork del MME: huecos pendientes y CP-CIoT

Fecha: 2026-12-10. Fork: <https://github.com/franco0209/open5gs-nbiot> (rama `main`, base Open5GS v2.7.5 `7dfd9a3`).
Especificación: ETSI TS 124 301 v13.12.0 (Release 13); las líneas citadas son las del texto extraído del PDF (`ts24301.txt`).
Etiquetas: **[Leído]** visto en el código o en la especificación · **[Medido]** visto en una prueba · **[Inferencia]** · **[Sin verificar]**.

Este documento recoge **qué falta**, **por qué** (con el hallazgo que lo respalda) y **qué tan factible es**. Lo hecho está en los documentos de cada requisito ([índice](README.md)).

---

## 1. Dónde estamos

El fork cambió el comportamiento de fondo: antes Open5GS trataba a todo dispositivo como un móvil LTE; ahora, para los eNB marcados como NB-IoT, el núcleo informa el tipo de acceso NB-IoT, alarga los timers NAS, negocia PSM y eDRX, no pagina a un UE dormido y respeta la restricción de suscripción.

| Req. | Estado | Hueco que queda |
|---|---|---|
| R1 marca de eNB | Completo | La marca viene de una lista en la configuración, no del eNB |
| R2 RAT type | Completo en S6a, S11 y Gx (A4) | Gy sin medir (no hay OCS en el lab) |
| R3 timers NB-S1 | Medido en T3460, T3450, T3470 y T3489 (A3) | T3422 sin medir: requiere MongoDB como replica set |
| R4 funciones anunciadas | Opción apagada por defecto | Si un módulo real la necesita: sin verificar |
| R5 PSM | Completo | — |
| R6 sin paging en PSM | Completo; despertar por TAU y Service Request y decihoras medidos (A5) | Reacción del SGW a la causa 90 sin verificar |
| R7 eDRX | Solo negociación | El ciclo no se aplica al paging (fuera de alcance, A7) |
| R8 «NB-IoT no permitido» | Completo (Attach y TAU, tras A1); causa 13 conforme (A6) | — |
| R9 sin bearers dedicados | Completo (A2) | Formato del rechazo hacia el SMF mejorable |

**Hallazgo principal de la especificación:** «The support of control plane CIoT EPS optimization is **mandatory for the network in NB-S1 mode**» (§5.3.15, línea 4874) y «A UE in NB-S1 mode **always** indicates support for control plane CIoT EPS optimization» (línea 4856). Sin CP-CIoT el fork **mejora** a Open5GS pero **no es todavía una red NB-S1 conforme**. Esto debe decirse así en el paper.

---

## 2. Fase A: cerrar los huecos del fork actual

Orden recomendado: primero lo que corrige un comportamiento incorrecto (A1, A2), después lo que solo falta medir (A3) y al final lo que depende de terceros (A4–A8).

### A1. R8 en el TAU: la restricción no se aplica (corrección) — HECHO
- **Hallazgo [Leído]:** en un TAU con seguridad NAS válida, el MME responde con el TAU Accept directamente (`emm-sm.c:703-745`), sin Update Location al HSS. El ULR solo se envía tras un Security Mode (`emm-sm.c:1381`). Además, `access_restriction_data` no se guarda en el contexto del UE: vive en el mensaje del ULA, que se libera.
- **Consecuencia:** un abonado con «NB-IoT no permitido» que se registra por un eNB LTE y luego hace TAU por un eNB NB-IoT **no es rechazado**. El documento de R8 decía lo contrario y se corrigió.
- **Cambio:** guardar la restricción en `mme_ue` al recibir el ULA y comprobarla en el TAU (TAU Reject con la misma causa) cuando el eNB es NB-IoT.
- **Prueba:** Attach por el eNB `0x1A2B4` (LTE), después TAU por `0x1A2B3` (NB-IoT) del abonado restringido → TAU Reject. El banco ya hace Attach y TAU; falta cambiar de eNB entre ambos (dos asociaciones S1).
- **Factibilidad:** alta. Horas.

### A2. Regla NB-S1: no abrir bearers dedicados — HECHO (R9)
- **Especificación [Leído]:** «In NB-S1 mode the network shall not initiate the activation of dedicated bearers» (§5.5.1.1, línea 6065; repetido en §5.5.1.2.4, línea 6335).
- **Estado [Leído]:** `mme_s11_handle_create_bearer_request()` (`mme-s11-handler.c:891`) acepta la petición sin mirar el tipo de acceso. Existe la causa GTP `OGS_GTP2_CAUSE_DENIED_IN_RAT` (82, `lib/gtp/v2/types.h:133`).
- **Cambio:** si el UE es NB-IoT, contestar el Create Bearer Request con la causa 82, sin enviar nada al UE.
- **Prueba:** hace falta que el PCRF pida un bearer dedicado (regla de PCC en la suscripción o petición Rx). El banco no lo hace aún: es la parte cara.
- **Factibilidad:** cambio de código fácil (horas); la prueba, media (uno o dos días).

### A3. R3: medir los tres timers que faltan — HECHO (T3470 y T3489; T3422 no se puede provocar)
| Timer | Cómo provocarlo [Leído] | Esperado en NB-IoT |
|---|---|---|
| T3470 (Identity Request) | Attach con un GUTI que el MME no conoce: el MME pide la identidad (`emm-sm.c:485`) y el UE no contesta | 3 + 240 = 243 s |
| T3489 (ESM Information Request) | PDN Connectivity Request con el *ESM information transfer flag* activado (`esm-handler.c:68-71`) y sin responder | 4 + 180 = 184 s |
| T3422 (Detach Request de la red) | Borrar al abonado en el HSS con el UE conectado: el HSS envía Cancel Location y el MME manda Detach Request (`mme-s6a-handler.c:295-306`); el UE no contesta | 3 + 240 = 243 s |

- **Factibilidad:** alta para T3470 y T3489 (horas; pruebas de ~4 min). T3422 necesita disparar el Cancel Location desde el HSS: media.

### A4. R2 de extremo a extremo: Gx y Gy — HECHO (Gx medido; Gy sin OCS en el lab)
- **Estado [Leído]:** el SMF normaliza el RAT 8 a EUTRAN al crear la sesión, así que hacia el PCRF (Gx, AVP RAT-Type) y el cobro (Gy, 3GPP-RAT-Type) sigue saliendo EUTRAN. La constante `OGS_DIAM_RAT_TYPE_EUTRAN_NB_IoT` (1005) ya existe.
- **Cambio:** guardar en la sesión del SMF que el acceso es NB-IoT y usarlo solo al construir Gx/Gy, sin tocar las otras ~20 comprobaciones del SMF.
- **Riesgo [Sin verificar]:** no se comprobó cómo reacciona el PCRF de Open5GS a RAT-Type 1005.
- **Factibilidad:** media. Uno o dos días con captura de Gx.

### A5. R6: completar — HECHO
- Probar que el UE vuelve a ser alcanzable tras un TAU o un Service Request después de estar en PSM.
- Probar T3324 en unidades de decihora.
- **Factibilidad:** alta. Horas.

### A6. R8: contrastar la causa EMM — HECHO (la causa 13 es conforme)
- Hoy se usa la causa 13, la que Open5GS asigna a `RAT_NOT_ALLOWED`. Hay que leer TS 29.272 Anexo A y TS 24.301 §5.5.1.2.5 para confirmar si debería ser otra (p. ej. 15). Requiere conseguir el PDF de TS 29.272.
- **Factibilidad:** alta. Horas.

### A7. R7: aplicar eDRX al paging — DECIDIDO: fuera de alcance
- Requiere el IE *Paging eDRX Information* de S1AP Release 13. El eNB de OAI usa S1AP R10.5 y no lo entendería.
- Alternativa en el núcleo: retener el paging hasta la ventana de paging negociada. Sin una radio que respete eDRX, no se podría medir el beneficio.
- **Factibilidad:** baja en este laboratorio. Recomendación: documentarlo como fuera de alcance y no implementarlo.

### A8. Reproducibilidad y calidad — HECHO
- **Publicar el banco de pruebas** (`nbtest/`, `tests/`): sin él, el paper no es reproducible. Ya no tiene rutas fijas de esta máquina (`NARROWCAST_DIR`, `EVID_ROOT`, `UE_FILE`) y las claves de prueba viven en `.secrets/`, que no se publica. **Publicado** en [`conformance/`](../../conformance/README.md) de este repositorio (MIT); las dependencias conservan sus licencias (pycrate LGPL v2.1+, CryptoMobile GPLv2+).
- **Carrera de re-Attach inmediato:** **reproducida en el Open5GS v2.7.5 original, 10 de 10** (`evidencia/t10-upstream/reattach_upstream.json`): no la introduce el fork. Borrador de issue para Open5GS en `evidencia/t10-upstream/borrador-issue-reattach.md` (no publicado).
- **Proponer el cambio del SMF a Open5GS:** borrador de issue en `evidencia/t10-upstream/borrador-issue-smf-rat8.md` (no publicado; abrirlo es decisión del titular).

**Estimación de la fase A completa:** unos 4–7 días de trabajo, sin hardware.

---

## 3. Fase B: CP-CIoT (datos dentro de la señalización)

### Qué es y por qué importa
CP-CIoT permite que el módulo envíe sus datos dentro de un mensaje NAS (`ESM DATA TRANSPORT`) en lugar de abrir un canal de datos por radio. Es la principal optimización de consumo de NB-IoT y la especificación la hace **obligatoria para la red** en NB-S1 (línea 4874). Además, un UE NB-IoT siempre declara soportarla (línea 4856). Hoy la red le contesta que no la ofrece (`CP_CIoT = 0`, medido en TC-06), y su única alternativa es el canal de datos normal (de ahí la importancia de R4).

### Hallazgos de factibilidad

**Núcleo (Open5GS) [Leído]:**
- La biblioteca NAS **no tiene** los mensajes `CONTROL PLANE SERVICE REQUEST` (§8.2.33) ni `ESM DATA TRANSPORT` (§8.3.25). Solo existen el Service Request normal y el extendido.
- El MME no tiene ninguna referencia a esos procedimientos y **no tiene pila GTP-U**: hoy solo hace señalización.
- En la biblioteca GTP está definido el *S11-U tunnel flag* (`lib/gtp/v2/types.h:243`), pero nadie lo usa: el camino de datos MME↔SGW (S11-U) no existe.

**eNB (OAI `develop-nb-iot`):**
- `cp-CIoT`/`up-CIoT` aparecen solo en los ASN.1 de RRC; **ningún archivo C los usa** [Leído]. OAI no negocia CIoT, pero para CP-CIoT no necesita hacerlo: los datos viajan dentro de NAS y el eNB solo los reenvía [Inferencia].
- Tiene el canal de señalización de NB-IoT (SRB1bis, 14 archivos) y transporta NAS en ambos sentidos con `UL/DLInformationTransfer-NB` (`rrc_eNB_S1AP.c`) [Leído].
- **Prueba real [Medido, n = 1]:** una conexión solo NAS por OAI funcionó entera: OAI reenvió el NAS al MME, entregó al UE la respuesta NAS (Attach Reject, `[NAS-DL] 07440b`) y cerró la conexión cuando el MME la liberó **sin InitialContextSetup**, sin caerse. Evidencia: `evidencia/t8-oai-cp/`.
- **No probado:** un UE ya registrado que despierta y envía datos (Control Plane Service Request desde reposo). La radio falsa del lab solo conecta un UE por arranque de OAI.

**Conclusión:** el trabajo de CP-CIoT está **casi todo en el núcleo**. El eNB de OAI probablemente basta.

### Piezas y esfuerzo

| Pieza | Qué hay que hacer | Dificultad |
|---|---|---|
| B1. Negociación | Aceptar CP-CIoT en Attach/TAU: bit en EPS network feature support y en *additional update result*; opción de configuración apagada por defecto | Baja |
| B2. Mensajes NAS | Añadir `CONTROL PLANE SERVICE REQUEST` y `ESM DATA TRANSPORT` (con *release assistance indication*) a la biblioteca NAS. Open5GS genera ese código a partir de tablas de la especificación | Media |
| B3. S11-U en el SGW | Crear la sesión con el túnel de usuario apuntando al MME (S11-U) en vez de al eNB; reglas PFCP en el SGW-U hacia el MME | Media |
| B4. **GTP-U en el MME** | Socket GTP-U, túneles por bearer y su ciclo de vida (creación, borrado, cambio de eNB) | **Alta** |
| B5. **Datos de subida** | Recibir `ESM DATA TRANSPORT`, extraer el paquete y enviarlo por S11-U | Media (sobre B4) |
| B6. **Datos de bajada** | Recibir del SGW-U por S11-U; si el UE duerme, guardar, paginar y entregar en NAS. Interactúa con PSM (R6) y con la *Downlink Data Notification* | **Alta** |
| B7. Cifrado NAS | Los datos viajan en NAS: hay que cifrarlos de verdad (EEA1/EEA2). El banco solo usa EEA0 | Media |
| B8. Control de tasa | *Serving PLMN rate control* (§8.3.6.16) y *APN rate control* (§6.3.9) | Media, opcional al principio |
| B9. Compresión de cabeceras | ROHC sobre NAS (§6.2A) | Alta, opcional |
| B10. Banco de pruebas | UE emulado con el flujo CP (pycrate ya trae los mensajes); medir el paquete saliendo por el PGW | Media |
| B11. Lab OAI | Ampliar el inyector para un UE que despierta (segunda conexión) | Media, incierta |

### Plan por incrementos
1. **B1 + B2 + B10 (negociación y mensajes):** el UE emulado pide CP-CIoT y la red lo acepta. Días.
2. **Prueba de concepto de subida (B3 + B4 + B5):** el UE emulado envía un paquete IP dentro de NAS y sale a Internet por el PGW. **Es el hito que permitiría afirmar «CP-CIoT de subida funciona» en el paper.** Una a dos semanas.
3. **Bajada (B6) + cifrado (B7):** soporte de ida y vuelta. Una a dos semanas más.
4. **Control de tasa y compresión (B8, B9):** solo si el paper lo necesita.
5. **Por OAI (B11):** repetir el hito 2 a través del eNB real con radio falsa.

**Estimación:** prueba de concepto de subida contra el emulador en **1–2 semanas**; soporte completo de ida y vuelta en **3–5 semanas**. Son estimaciones [Inferencia]: R1–R8 fueron cambios de decenas de líneas sobre mecanismos que el MME ya tenía; CP-CIoT exige un mecanismo nuevo (que el MME transporte datos de usuario).

### Riesgos
- **Tamaño del cambio:** B4 y B6 tocan el ciclo de vida de sesiones del MME y del SGW; hay riesgo de regresiones. Mitigación: opción apagada por defecto y la matriz de regresión actual (upstream, opción apagada, opción activa).
- **Mantenibilidad:** es un cambio grande para mantener fuera de Open5GS. Conviene consultar con el proyecto si lo aceptarían.
- **Radio:** el lab solo prueba la primera conexión; el caso «UE que despierta» necesita ampliar el inyector o hardware.
- **Módulo real:** sigue siendo la única forma de saber si un módulo concreto usa CP-CIoT con esta red.

---

## 4. Fase D: paging en el eNB de OAI

### Hallazgo [Leído]
El eNB de OAI (`develop-nb-iot`) **no implementa el paging**, ni siquiera el normal:
- Manejador S1AP de `Paging` vacío: `{ 0, 0, 0 }, /* Paging */` (`openair3/S1AP/s1ap_eNB_handlers.c:97`).
- RRC: `S1AP_PAGING_IND` → `Received not yet implemented message` (`openair2/RRC/LITE/rrc_eNB.c:6121-6123`).
- eDRX: ningún código C. El contador de hipertramas del MIB (`hyperSFN_LSB`) se emite, con un `//XXX to be set??` (`asn1_msg_NB_IoT.c:131-135`).

**Consecuencia:** con OAI, un dispositivo en reposo **no recibe datos de bajada**. R6 se verificó con el eNB emulado, que sí recibe el `Paging`. Esto no invalida R6 (el MME hace lo correcto), pero limita lo que el laboratorio OAI puede demostrar. Pendiente de confirmar en ejecución con el lab OAI.

### Qué haría falta
| Pieza | Dificultad |
|---|---|
| D1. Manejar el mensaje S1AP `Paging` en OAI | Media |
| D2. Generar el mensaje de radio `Paging-NB` en RRC | Media |
| D3. Programar el paging en las *paging occasions* del UE (NPDCCH/NPDSCH, MAC/PHY) | **Alta** |
| D4. eDRX: decodificar *NB-IoT-Paging-eDRXInformation* (S1AP R13/14; OAI usa R10.5), contador de hipertramas, *paging hyperframe* y PTW | **Alta** |
| D5. MME: enviar el IE eDRX en el `Paging` (la biblioteca S1AP de Open5GS ya lo tiene: `S1AP_NB-IoT-Paging-eDRXInformation.h`) | Baja |

### Factibilidad
- D1 y D2 (paging hasta RRC): días. Se puede comprobar en el log de OAI con la radio falsa.
- D3 y D4: semanas; tocan la planificación de radio de OAI, la parte más delicada y menos documentada de esa rama.
- **Nada de esto se puede verificar de verdad sin un módulo real**: con la radio falsa solo se vería que OAI «calcula» el instante, no que el módulo despierte y lo reciba.

**Recomendación:** no implementar eDRX en OAI ahora (A7 sigue fuera de alcance). Considerar D1-D3 junto con la fase C (módulo real), porque sin paging ningún dispositivo dormido recibe datos a través de OAI.

## 5. Fase C: validación con un módulo NB-IoT real (etapa 0 del plan)

Es lo que convierte las inferencias en hechos. Qué medir, en este orden:
1. ¿El módulo se registra con la red tal cual (sin CP-CIoT, `S1U_Data = 0`)?
2. Si no, ¿se registra con `mme.nbiot.s1u_data: true` (R4)?
3. ¿Negocia PSM y eDRX, y respeta los valores concedidos (R5, R7)?
4. ¿Qué pide en el Attach (bits de *UE network capability*)? Esto decide la prioridad de CP-CIoT.
5. Con CP-CIoT implementado: ¿lo usa?

Requiere un USRP y un módulo; con radio real hay que respetar `docs/operacion/seguridad-rf.md`.

---

## 6. Fuera de alcance (opcionales de la especificación)
UP-CIoT (suspender y reanudar; requiere S1AP Release 13, que OAI no tiene), EMM-REGISTERED sin PDN (`ESM DUMMY MESSAGE`, línea 4890), SMS sin attach combinado («SMS only», línea 4897), PDN no IP, SCEF/T6a.

## 7. Orden recomendado
1. **A1** (corrige un fallo real de R8) y **A2** (regla obligatoria de NB-S1).
2. **A3**, **A5** y **A6** (medir y contrastar).
3. **A8**: publicar el banco, porque sin él el paper no es reproducible.
4. **Fase B** hasta el hito 2 (prueba de concepto de subida).
5. **Fase C** cuando haya hardware, junto con el paging básico de OAI (**fase D**, D1-D3). eDRX en OAI (D4) solo si el paper lo necesita.
