# Taller de personaje — Pixelbolt

Este taller vive separado del proyecto Godot principal para no alterar su lógica ni sus escenas.

## Objetivo de la primera pasada

- Tomar un fotograma base de la referencia visual oficial existente.
- Importarlo en Pixelbolt sin generar una imagen nueva con IA.
- Separar las dos piernas mediante regiones de corte.
- Construir una caminata lateral hacia la derecha de ocho cuadros.
- Revisar la silueta, los apoyos y las uniones de los pies.
- Exportar PNG, GIF, atlas y archivos editables de receta.

## Herramienta

[Pixelbolt](https://github.com/skulitom/Pixelbolt), MIT, Node.js 20+, renderizado determinista y sin clave de API ni créditos de generación.

## Archivos

- `source/hero-rest.png`: fotograma de referencia extraído de la animación existente, con transparencia.
- `cuts.json`: regiones que se separan para animar las piernas.
- `build/`: se crea en GitHub Actions; no se guarda dentro del juego.

## Ejecutar

En GitHub, abre Actions → Pixelbolt — Character Walk → Run workflow. El resultado se publica como artefacto descargable.

## Honestidad sobre la técnica

Pixelbolt no es un modelo que invente arte desde texto. Su fuerza es convertir recetas y píxeles definidos con precisión en recursos reproducibles, importar PNG y aplicar ciclos de movimiento por cortes. La primera ejecución es una prueba técnica de las regiones de piernas; después de inspeccionar el contacto y el informe de movimiento se ajustan los cortes, no se da por buena una animación defectuosa.
