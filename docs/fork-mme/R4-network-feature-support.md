# R4 — EPS network feature support (qué funciones anuncia la red)

**Estado: NO implementado. Parcialmente cubierto por el comportamiento original.**

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork es **local**: todavía no está publicado.
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
El IE "EPS network feature support" (TS 24.301 §9.9.3.12A, usado en §5.5.1.2.4) indica al UE qué soporta la red. Un UE en NB-S1 siempre declara soporte de CP-CIoT, y si el IE no se envía el UE asume que solo hay "S1-U data transfer" [Leído, PDF].

## Estado en v2.7.5
`src/mme/emm-build.c:208-213` (Attach Accept) y `:651-657` (TAU Accept) siempre ponen IMS VoPS = 1 y ePCO = 1, y nada más [Leído]. La longitud del IE es 2 salvo que `parameter.use_openair` esté activo, en cuyo caso es 1 (`emm-build.c:207-211`) [Leído].

**Medido** (TC-06, Attach Accept real del MME de la imagen): `CP_CIoT = 0`, `S1U_Data = 0`, `EPCO = 1`, `IMS_VoPS = 1`. Según el PDF, `S1U_Data = 0` significa explícitamente **"S1-U data transfer not supported"** (texto de la especificación, línea 23485 de la extracción).

## Por qué importa
Un módulo NB-IoT que dependa de S1-U data transfer podría rechazar una red que declara no soportarlo. Es el riesgo principal del proyecto (¿acepta un módulo real un core sin CIoT?) y solo se resuelve con hardware. [Sin verificar]

## Qué se actualizó
Nada todavía.

## Cambio previsto
Anunciar solo las funciones realmente soportadas, y decidir si `S1U_Data` debe ir a 1 (la red sí soporta datos por S1-U) o no enviarse. CP-CIoT solo si algún día se implementa (fuera de alcance). La decisión debe tomarse con la captura de un módulo real.

## Pruebas
**TC-01** (bits correctos) y **TC-08** (UE que pide CP-CIoT, la red no lo ofrece → debe aceptarse con PDN por S1-U). TC-06 ya mide el estado actual. Ninguno de los dos casos existe todavía.
