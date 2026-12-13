# Lineamientos del diseño: qué falta y dónde no coincide con el repositorio

Base: propuesta de diseño y plan del artículo del 2026-12-09 (fuera del repositorio), anteriores al fork y a las pruebas de campo. No se resuelve nada en silencio.

## Contradicciones

| El lineamiento dice | El repositorio muestra |
|---|---|
| No hay ningún test automático | `conformance/` tiene casos para el MME |
| Módulo SIM7080G | En campo se usó un LilyGO T-SIM7000G (el firmware ESP32 sigue escrito para SIM7080G) |
| Requisitos R1–R7, R8 como candidato | Implementados R1–R9 |
| Parches de OAI como `.patch`, no como scripts | Hay tres scripts de parche en Python |
| RF conducida por defecto | Las 11 sesiones fueron con antena (autorizada en el plan RF) |
| Documentos en ≤ ~6 000 palabras | El núcleo cumple; `docs/fork-mme/` y los dos documentos de campo quedan aparte |

## Hecho de la fase de documentación (M5)
README, ARCHITECTURE, CLAIMS, CHANGELOG, reproduce, oai-patches, gap-analysis y rf-safety.

## No hecho (requiere código o tu decisión)
- Congelar la versión de docencia (descartado como rama: se trabaja solo en `main`); borrar `docs/docencia/archivo/` y lo demás no vigente. Mientras tanto todo se movió, nada se borró.
- `versions.lock`, `CITATION.cff`, tests de fuente única y de CLAIMS, CI.
- Reestructurar código (`build/`, `lab/`, `validator/`, partir `app/main.py`).
- Archivar evidencia: las corridas JSON y los registros de campo no están en git.
- Idioma de los documentos núcleo (hoy README en inglés y el resto en español).
