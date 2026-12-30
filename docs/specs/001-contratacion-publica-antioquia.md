# 001 — Contratación pública en Antioquia, 2022–2025

Estado: implementada el 2026-12-29. Cifras medidas contra la API el 2026-12-29.

## Problema

SECOP II publica cada contrato electrónico del Estado, pero sus totales no se pueden usar tal como
vienen. En Antioquia, los contratos firmados en 2023 suman 157,1 billones de pesos; un solo registro
de 142 billones, con pago 0, es el 90 % de esa cifra. Sin él quedan 15,1 billones.

Este análisis limpia el conjunto, documenta cada decisión y responde tres preguntas.

## Fuente

- [SECOP II – Contratos Electrónicos](https://www.datos.gov.co/d/jbjy-vk9h) (`jbjy-vk9h`), Colombia
  Compra Eficiente. Licencia CC BY-SA 4.0: citar la fuente y compartir los derivados igual.
- [Diccionario oficial](https://www.colombiacompra.gov.co/wp-content/uploads/2026/01/Diccionario_de_Datos_RegistrosAdministrativos-1.pdf).
- Recorte: `departamento = 'Antioquia'`, `fecha_de_firma` de 2022-01-01 a 2025-12-31. Son 349.200
  contratos (de 5,78 millones en el país).
- Según el diccionario, `departamento` es donde se registró la entidad, no donde se ejecuta el
  contrato. Por eso se habla de "entidades de Antioquia", no de "gasto en Antioquia".

## Preguntas

1. **¿Qué pasó con la contratación directa durante la Ley de Garantías de 2022?** El artículo 33 de
   la Ley 996 de 2005 la restringe desde cuatro meses antes de la elección presidencial. En 2022
   empezó el 29 de enero. Lo que ya se ve en los datos:

   | Contratos directos firmados | 2022 | 2023 | 2024 | 2025 |
   |---|---|---|---|---|
   | Enero | 26.753 | 13.764 | 8.500 | 19.218 |
   | Marzo | 81 | 6.008 | 5.465 | 7.277 |

   Medir tres cosas frente a las mismas semanas de 2023–2025: anticipación, caída y rebote. Decir si
   el total del año bajó o si los contratos solo cambiaron de fecha.
2. **¿Cuánto se contrató y cuánto depende esa cifra de unos pocos registros?** Total por año crudo y
   limpio, mediana por tipo de contrato y peso de los 55 contratos de más de 100.000 millones.
3. **¿Qué contratos terminan con días adicionados?** En total son 33.967 (9,7 %). Proporción por tipo,
   modalidad y duración prevista, con intervalo de confianza del 95 %.

## Limpieza

Ninguna fila se borra: se marca con una columna y cada pregunta declara qué marcas excluye.

| Hallazgo | Filas | Regla |
|---|---|---|
| Valor imposible (más de 10 billones) | 1 | `valor_sospechoso`; fuera de las sumas |
| Valor de más de 100.000 millones | 55 | Se conservan salvo el anterior; revisión manual y total con y sin ellos |
| Valor en 0 | 3.414 | `valor_cero`; fuera de medianas |
| Fecha de fin anterior al inicio | 67 | `fechas_invalidas`; fuera de duraciones |
| Sin fecha de inicio / de fin | 1.989 / 1 | Fuera de duraciones |
| Días adicionados absurdos (máximo 664.742) | por medir | `dias_sospechosos` si pasa de 3.650 |
| Pagado mayor que el valor | 266 | Solo se reporta |
| 617 nombres de entidad para 507 NIT | — | Agrupar por NIT; mostrar el nombre más frecuente |

**No se responde "cuánto se pagó".** `valor_pagado` está en 0 en el 29 % de los contratos cerrados de
2022 y en el 10 % de los de 2025: parece falta de registro, no de pago.

## Cómo se construye

Python 3.12 con `uv`, pandas para limpiar, DuckDB para las consultas SQL y matplotlib. Todo local y
gratis, sin servidor ni llave de API.

```
src/descargar.py    API → datos/crudos/AAAA-MM.csv + manifiesto.json
src/limpiar.py      crudos → datos/limpios/contratos.parquet + reporte de calidad
sql/01..03.sql      una consulta por pregunta
analisis.ipynb      resultados, gráficas y límites
tests/              reglas de limpieza, con un CSV pequeño inventado
README.md           hallazgos, 3 gráficas y cómo reproducir
```

- **Descarga por mes, máximo 3 a la vez.** Pedir 50.000 filas del periodo completo no terminó en 58 s;
  enero de 2022, el mes más pesado probado, bajó en 13 s. Un mes ya descargado no se repite.
- **Foto congelada.** El conjunto cambia a diario. El manifiesto guarda fecha, filas y SHA-256 de cada
  archivo, y el README dice de qué fecha son las cifras.

## Datos personales

El 79 % de los contratos es con personas identificadas con cédula. Se descargan solo 19 columnas, sin
nombres, documentos, cuentas bancarias, representantes ni supervisores; tampoco `objeto_del_contrato`
ni `descripcion_del_proceso`, que pueden traer nombres. `datos/` va en `.gitignore`.

## Casos borde

- Un mes llega incompleto: las filas leídas se comparan con `count(*)` de la API; si difieren, falla.
- Texto con saltos de línea: contar con un lector CSV, nunca con líneas del archivo.
- Contratos directos firmados del 1 al 4 de febrero de 2022, ya con la restricción vigente: 2.859.
  Puede ser registro tardío o una excepción legal (hubo un protocolo transitorio de SECOP II).
  Investigarlo y no presentarlo como incumplimiento.
- Contratos de 2025 aún en ejecución: todavía pueden recibir adiciones. Reportar 2025 aparte en la 3.
- Contratos sin fecha de firma: quedan fuera del recorte. Son 5.843 en Antioquia, sin año asignable.

## Límites que el README debe decir

- Es un análisis descriptivo. Un valor raro se llama "posible error de registro", no irregularidad.
- La pregunta 1 compara un solo año electoral con tres que no lo son; otros factores pueden influir.
- SECOP II no es toda la contratación: SECOP I y la Tienda Virtual quedan fuera.

## Cómo se verifica

1. `uv run pytest` en verde: una prueba por regla de limpieza, escrita antes que la regla. Sin red.
2. `uv run ruff check` en 0.
3. Filas descargadas = `count(*)` de la API, mes a mes. Referencia: cerca de 349.200.
4. La limpieza conserva el número de filas y `id_contrato` no se repite.
5. El total limpio de 2023 da cerca de 15,1 billones y el crudo, 157,1.
6. Las cifras de la pregunta 1 calculadas en pandas y en SQL coinciden.
7. El cuaderno corre de principio a fin desde cero y cada cifra del README sale de él.

## Fuera de alcance

Tablero, pronóstico, otros departamentos, cruce con otras fuentes y actualización automática.
