-- Pregunta 2: total crudo, limpio y sin los contratos de más de 100.000 millones, en pesos.
-- Una fila por año ('Todos') y otra por año y tipo de contrato.
SELECT
    year(fecha_de_firma) AS anio,
    CASE WHEN grouping(tipo_de_contrato) = 1 THEN 'Todos' ELSE tipo_de_contrato END AS tipo,
    count(*) AS contratos,
    count(*) FILTER (WHERE valor_alto) AS altos,
    sum(valor_del_contrato) AS total_crudo,
    coalesce(sum(valor_del_contrato) FILTER (WHERE NOT valor_sospechoso), 0) AS total_limpio,
    coalesce(sum(valor_del_contrato) FILTER (WHERE NOT valor_alto), 0) AS total_sin_altos,
    median(valor_del_contrato) FILTER (WHERE NOT valor_cero AND NOT valor_sospechoso) AS mediana
FROM contratos
GROUP BY GROUPING SETS ((year(fecha_de_firma)), (year(fecha_de_firma), tipo_de_contrato))
ORDER BY anio, contratos DESC, tipo;
