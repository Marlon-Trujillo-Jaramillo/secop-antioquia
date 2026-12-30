# Contratación pública de entidades de Antioquia, 2022–2025

Análisis de 349.200 contratos electrónicos de SECOP II firmados por 507 entidades. Limpia los datos sin
borrar filas y responde tres preguntas con SQL (DuckDB), pandas y matplotlib.

Las cifras son una foto del **29 de diciembre de 2026**. Los valores están en pesos corrientes; un billón
es un millón de millones.

## Hallazgos

### 1. En la Ley de Garantías de 2022 hubo menos contratos directos, pero más largos

La ley restringió la contratación directa del 29 de enero al 19 de junio de 2022. Frente al promedio de los
mismos tramos de 2023–2025:

| Contratos directos | 2022 | Promedio 2023–2025 | Cambio |
|---|---|---|---|
| Antes (1–28 ene) | 26.112 | 12.142 | +115,1 % |
| Restricción (29 ene–19 jun) | 4.271 | 32.633 | −86,9 % |
| Después (20 jun–31 dic) | 27.258 | 30.926 | −11,9 % |
| Año completo | 57.641 | 75.702 | −23,9 % |

![Contratos directos firmados por semana](graficas/1_ley_de_garantias.png)

El adelanto de enero equivale al 49,3 % de la caída, y después no hubo un rebote por encima del promedio.
Los contratos de enero de 2022 fueron más largos (225 días previstos en promedio, frente a entre 151 y 175).
Por eso los días contratados en 2022 bajaron menos que los contratos: 11,7 % frente al promedio 2023–2025,
y 3,8 % frente a 2023 (con 18,2 % menos contratos).

### 2. Un registro de 142 billones convierte 15,1 billones en 157,1

Es el 90 % del total crudo de 2023 y un posible error de registro. Sin él, los cuatro años suman 69,3 billones.
Otros 54 contratos de más de 100.000 millones son el 18,7 % de ese total, y el 23,4 % en 2025. La mediana
anual, en cambio, va de 16,9 a 20,3 millones.

![Valor contratado por año](graficas/2_valor_contratado.png)

### 3. Las adiciones de días son más frecuentes en interventoría, seguros y obra

El 9,7 % de los contratos (33.967) tiene días adicionados. Entre los firmados de 2022 a 2024,
en tipos con 100 contratos o más:

| Tipo de contrato | Con días adicionados | IC 95 % |
|---|---|---|
| Interventoría | 29,6 % | 24,9–34,8 |
| Seguros | 22,8 % | 19,0–27,1 |
| Obra | 17,3 % | 15,8–18,8 |
| Prestación de servicios | 6,7 % | 6,6–6,8 |

También son más frecuentes en los contratos previstos para más de un año (27,2 %) que en los de hasta 30 días
(3,8 %). En los firmados en 2025 el total sube de 7,3 % a 15,2 %, pero puede deberse a cambios en el registro
(ver [Límites](#límites)).

![Contratos con días adicionados según la duración prevista](graficas/3_dias_adicionados.png)

## Cómo reproducirlo

Requiere [uv](https://docs.astral.sh/uv/). No hace falta servidor ni llave de API.

```bash
uv sync
uv run python src/descargar.py   # API → datos/crudos/, un CSV por mes
uv run python src/limpiar.py     # → datos/limpios/contratos.parquet y calidad.json
uv run jupyter nbconvert --to notebook --execute --inplace analisis.ipynb
uv run pytest && uv run ruff check
```

De `datos/` solo se publica el manifiesto. El conjunto original cambia a diario, así que una descarga nueva puede dar cifras algo
distintas. `datos/crudos/manifiesto.json` guarda la fecha, las filas y el SHA-256 de cada mes.

| Archivo | Contenido |
|---|---|
| `src/` | Descarga y limpieza |
| `sql/` | Una consulta por pregunta |
| `analisis.ipynb` | Resultados, gráficas, controles y cautelas |
| `tests/` | Reglas de limpieza y consultas, con datos inventados y sin red |
| `docs/specs/` | Alcance y decisiones |

## Decisiones de limpieza

Los registros dudosos se marcan y cada consulta declara cuáles excluye.

| Marca | Filas | Uso |
|---|---|---|
| Valor de más de 10 billones | 1 | Fuera de sumas y medianas |
| Valor de más de 100.000 millones | 55 | Total con y sin ellos (incluye el anterior) |
| Valor en 0 | 3.414 | Fuera de medianas |
| Fin anterior al inicio | 67 | Fuera de duraciones |
| Sin fecha de inicio / de fin | 1.989 / 1 | Fuera de duraciones |
| Más de 3.650 días adicionados | 3 | Fuera de duraciones y de la pregunta 3 |
| Pagado mayor que el valor | 266 | Solo se reporta |

- **Duración prevista = fin − inicio − días adicionados.** La fecha de fin ya parece incluir las adiciones: la
  adición supera toda la duración registrada en solo 202 de 33.964 casos, que quedan fuera de las duraciones.
- La suma de días de la pregunta 1 omite duraciones de más de 3.650 días (hay una fecha de fin en 2925).
- «Contratación directa» es solo la modalidad con ese nombre. El cuaderno muestra que incluir «con ofertas»
  no cambia la conclusión.
- Las entidades se cuentan por NIT, porque hay 617 nombres para 507.

## Límites

- **Es descriptivo.** Un valor raro es un posible error de registro, no una irregularidad. Tampoco lo es una
  adición de días.
- **Un solo año electoral.** La pregunta 1 lo compara con tres que no lo son, y otros factores pueden influir.
  Cada año publican más entidades: 167 con contratos directos en 2022 y 242 en 2025. Con las 141 presentes los
  cuatro años, la baja de 2022 es de 18,3 % en vez de 23,9 %.
- **Contratos firmados durante la restricción.** 2.859 de los 4.271 son del 1 al 4 de febrero. La plataforma
  estuvo [congestionada y hubo un protocolo transitorio][cali], y la ley tiene [excepciones][abc]. Los datos
  no distinguen esos casos; no deben leerse como incumplimientos.
- **Los días adicionados pueden estar incompletos.** El 87,7 % de los contratos que los tienen está en estado
  «Modificado»; entre los cerrados de 2022–2024 son el 0,3 %. Los de 2025 aún pueden recibir más.
- **Los intervalos son optimistas.** Suponen contratos independientes, pero una entidad reúne el 19,9 % de las
  adiciones.
- **No se responde cuánto se pagó.** El valor pagado está en 0 en muchos contratos ya cerrados.
- **No es toda la contratación ni todo el gasto en Antioquia.** Faltan SECOP I, la Tienda Virtual y los contratos
  sin fecha de firma. El departamento es el de registro de la entidad, no el de ejecución. El total también
  incluye operaciones de crédito público.

## Fuentes y datos personales

- [SECOP II – Contratos Electrónicos](https://www.datos.gov.co/d/jbjy-vk9h), Colombia Compra Eficiente, licencia
  CC BY-SA 4.0. Los datos derivados se comparten con la misma licencia; el código, con [MIT](LICENSE).
- [Ley 996 de 2005](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=18232), artículo 33, y
  [guía de Colombia Compra Eficiente][abc] sobre su duración y excepciones.
- Fechas electorales: [informe final de la misión de observación de la Unión Europea][ue].

El 79,1 % de los contratos es con personas identificadas con cédula de ciudadanía. No se descargan nombres,
documentos, cuentas ni el objeto del contrato.

[cali]: https://www.cali.gov.co/contratacion/publicaciones/166781/contratacion-publica-compartio-soluciones-ante-congestion-de-secop-ii/
[abc]: https://www.colombiacompra.gov.co/wp-content/uploads/2025/10/Circular-006-ABC-de-Ley-de-Garantias-Dig.pdf
[ue]: https://www.eeas.europa.eu/sites/default/files/documents/Informe%20Final%20EUEOM%20Colombia%202022.pdf
