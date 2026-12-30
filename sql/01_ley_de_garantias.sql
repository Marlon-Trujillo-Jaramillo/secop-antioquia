-- Pregunta 1: contratación directa por año, periodo y semana.
-- Los cortes son los de 2022 (restricción del 29 de enero al 19 de junio, segunda vuelta) y se
-- aplican igual a los demás años. La semana 1 empieza el 1 de enero; la 5, el 29 de enero.
-- Duración prevista = fin - inicio - días adicionados (la fecha de fin ya trae las adiciones).
WITH directos AS (
    SELECT
        year(fecha_de_firma) AS anio,
        fecha_de_firma,
        CASE WHEN NOT (fechas_invalidas OR sin_inicio OR sin_fin OR dias_sospechosos)
            THEN date_diff('day', fecha_de_inicio_del_contrato, fecha_de_fin_del_contrato)
                - dias_adicionados
        END AS duracion
    FROM contratos
    WHERE modalidad_de_contratacion = 'Contratación directa'
)
SELECT
    anio,
    CASE
        WHEN fecha_de_firma < make_date(anio, 1, 29) THEN '1 antes'
        WHEN fecha_de_firma < make_date(anio, 6, 20) THEN '2 restricción'
        ELSE '3 después'
    END AS periodo,
    (dayofyear(fecha_de_firma) - 1) // 7 + 1 AS semana,
    count(*) AS contratos,
    -- Más de 10 años en contratación directa: posible error de registro (hay un fin en 2925).
    coalesce(sum(duracion) FILTER (WHERE duracion BETWEEN 0 AND 3650), 0)::BIGINT AS dias_previstos
FROM directos
GROUP BY ALL
ORDER BY ALL;
