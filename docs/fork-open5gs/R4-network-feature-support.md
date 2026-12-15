# R4 — EPS network feature support (qué funciones anuncia la red)

**Estado: IMPLEMENTADO como opción apagada por defecto y probado en el emulador. La decisión de si activarla es de un módulo real: SIN VERIFICAR con hardware.** Commit del fork: `mme: [R4] optionally announce S1-U data transfer to NB-IoT UEs (mme.nbiot.s1u_data)` (3 archivos).

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork está publicado en <https://github.com/franco0209/open5gs-nbiot> (rama `main`).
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
| Archivo | Cambio |
|---|---|
| `mme-context.h/.c` | Opción `mme.nbiot.s1u_data` (apagada por defecto) |
| `emm-build.c` | En el Attach Accept y en el TAU Accept, si la opción está activa y el UE entró por un eNB marcado NB-IoT (R1), se activa el bit **S1-U data transfer** del IE EPS network feature support |

```yaml
mme:
  nbiot:
    s1u_data: true
    enb_id:
      - 0x1A2B3
```

## Qué se decidió y qué no
- **Se anuncia solo S1-U data transfer.** CP-CIoT, UP-CIoT, header compression y demás **siguen sin anunciarse**: el MME no los implementa.
- **Solo a UE que entran por un eNB NB-IoT**: los UE LTE normales no ven ningún cambio.
- **Apagado por defecto**, porque no se sabe qué hace un módulo real. El bit significa «la red soporta transferir datos de usuario por S1-U» (el camino normal de portadoras de Open5GS); `0` significa «no soportado» según el texto de la especificación (línea 23485 de la extracción). Parece razonable que un módulo que no use CIoT necesite ese bit en 1, pero eso es una **inferencia**, no una medición.

## Pruebas (MME real; 5 ejecuciones por configuración)
| Caso | Resultado |
|---|---|
| **TC-13** (fork con `s1u_data: true`): eNB NB-IoT → IE `01 0a` (bit S1-U = 1) en **Attach y TAU**; eNB no marcado → IE `01 08` (bit = 0) | **PASS** |
| **TC-13n** (control, upstream y fork sin la opción): el bit S1-U sigue en 0 aunque el eNB sea el de NB-IoT | PASS |
| TC-06 (regresión, medido antes): el Accept original tiene `S1U_Data = 0`, `EPCO = 1`, `IMS_VoPS = 1` | PASS |

## Sin verificar (lo más importante del proyecto)
- **No se probó con ningún módulo NB-IoT real.** No sé si un módulo que depende de S1-U data transfer rechaza la red con el bit en 0, ni si con el bit en 1 la acepta. Es el riesgo principal del proyecto y solo se resuelve con hardware (etapa 0).
- Si un módulo exige **CP-CIoT** (datos por NAS) este requisito no lo arregla: esa función está fuera de alcance.
- El emulador solo comprueba que el Accept lleva el bit que se configuró.
