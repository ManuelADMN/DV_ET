# Evaluación Final Transversal de Visualización de Datos · Streamview Indicator

**Evaluación Final Transversal de Visualización de Datos** · ADY1104 · Sección 001D
Caso G05 · Auditoría del dashboard heredado de Audiovisual 2.0
Claudio Aro · Guillermo Cerda · Manuel Díaz

Este repositorio contiene el dashboard interactivo y el notebook de nuestro proyecto. Revisamos un dashboard heredado con doce afirmaciones sin verificar y un extracto de datos con errores. A partir de esa revisión propusimos cinco KPI que el comité de riesgos puede usar y comprobar por su cuenta.

## Contenido

| Carpeta | Qué hay |
|---|---|
| `dashboard/` | Streamview Indicator: servidor en Python e interfaz en React + Recharts (ya compilada en `web/dist`). |
| `notebooks/` | `Auditoria_KPI_G05.ipynb`, que reproduce paso a paso los hallazgos y los cinco KPI. |
| `src/` | Cálculo de la auditoría: lectura de datos, controles y resultados que usa el dashboard. |
| `data/` | Datos entregados por la asignatura, en ZIP original y descomprimidos. |
| `evidence/` | Resultados calculados (`release.json`), registro de controles (`validation.json`) y diferencias por título (`anomalies.csv`). |

### Datos

- `data/BASE_COMUN/`: catálogo común de Audiovisual 2.0 (32.471 títulos), tablas de país, género e idioma, costos simulados de series, diccionario de campos y guía de la evaluación.
- `data/G05_AUDITORIA_KPI/`: brief del caso G05, las 12 afirmaciones del dashboard heredado y el extracto de 1.000 títulos a auditar.

Las carpetas descomprimidas sirven para revisar los datos directamente. El cálculo lee los ZIP originales y verifica su huella SHA-256, así se garantiza que se trabaja con los archivos tal como los entregó la asignatura.

## Cómo ejecutarlo

Se necesita Python 3.12 o posterior. El dashboard no requiere instalar paquetes adicionales.

```sh
python src/run_audit.py      # recalcula y valida los resultados (134 controles)
python -m dashboard.app      # abre el dashboard
```

Luego se abre [http://127.0.0.1:8501](http://127.0.0.1:8501) en el navegador. Si el puerto está ocupado: `python -m dashboard.app --port 8502`.

### Notebook

```sh
pip install jupyter matplotlib
jupyter notebook notebooks/Auditoria_KPI_G05.ipynb
```

### Recompilar la interfaz (opcional)

La interfaz ya viene compilada. Para modificarla se necesita Node.js 22.12 o posterior:

```sh
npm --prefix dashboard/web ci
npm --prefix dashboard/web run build
```

## Recorrido sugerido del dashboard

1. **Resumen**: los cinco KPI, el presupuesto informado por año, los títulos por país, los datos financieros reportados y las películas mejor valoradas.
2. **Evidencia → Presupuesto promedio (AUD03)**: el presupuesto promedio con vacíos contados como cero (US$ 9,24 M) frente al promedio de las películas que sí informan (US$ 27,66 M).
3. **Evidencia → Presencia por país (AUD06)**: 10.955 títulos asociados a EE. UU. frente a 25.729 filas al cruzar países con géneros.
4. **Escenarios**: cambiar el mínimo de votos de 10 a 50 y ver cómo cambia el top 5.

La tabla con las doce afirmaciones auditadas y su dictamen está al final de la vista **Evidencia**.

Para probar un caso sin datos se puede filtrar por película, 2024 y Chile: aparecen tres títulos, ninguno con presupuesto, y el promedio muestra «Sin datos».

## Los cinco KPI

| KPI | Qué mide | Valor |
|---|---|---|
| K1 · Títulos únicos | Títulos distintos en la selección | 31.991 |
| K2 · Cobertura financiera | Películas que informan presupuesto | 30,29% |
| K3 · Presupuesto promedio | Promedio solo entre las películas que informan | US$ 28,94 M |
| K4 · Presencia por país | Títulos distintos asociados a un país | 10.955 (EE. UU.) |
| K5 · Valoración con respaldo | Top 5 por nota con un mínimo de 50 votos | 9,50/10 |

Los datos de origen son metadatos del material docente y no fueron verificados con fuentes externas. Los cortos ficticios y los costos de series son simulaciones.
