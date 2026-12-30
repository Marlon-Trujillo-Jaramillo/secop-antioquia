-- Pregunta 3: proporción de contratos con días adicionados e intervalo de Wilson del 95 %.
-- 2025 va aparte porque sus contratos todavía pueden recibir adiciones.
-- Duración prevista = fin - inicio - días adicionados (la fecha de fin ya trae las adiciones).
WITH base AS (
    SELECT
        CASE WHEN year(fecha_de_firma) = 2025 THEN '2025' ELSE '2022-2024' END AS corte,
        tipo_de_contrato,
        modalidad_de_contratacion,
        CASE WHEN NOT (fechas_invalidas OR sin_inicio OR sin_fin)
            THEN date_diff('day', fecha_de_inicio_del_contrato, fecha_de_fin_del_contrato)
                - dias_adicionados
        END AS duracion,
        dias_adicionados > 0 AS adicionado
    FROM contratos
    WHERE NOT dias_sospechosos
),
grupos AS (
    SELECT corte, 'Total' AS dimension, 'Todos' AS grupo, adicionado FROM base
    UNION ALL
    SELECT corte, 'Tipo', tipo_de_contrato, adicionado FROM base
    UNION ALL
    SELECT corte, 'Modalidad', modalidad_de_contratacion, adicionado FROM base
    UNION ALL
    SELECT
        corte,
        'Duración prevista',
        CASE
            WHEN duracion <= 30 THEN '0-30'
            WHEN duracion <= 90 THEN '31-90'
            WHEN duracion <= 180 THEN '91-180'
            WHEN duracion <= 270 THEN '181-270'
            WHEN duracion <= 365 THEN '271-365'
            ELSE 'más de 365'
        END,
        adicionado
    FROM base
    WHERE duracion >= 0
),
conteos AS (
    SELECT
        corte, dimension, grupo,
        count(*) AS contratos,
        count(*) FILTER (WHERE adicionado) AS con_adicion,
        con_adicion / contratos AS proporcion,
        1.959964 AS z
    FROM grupos
    GROUP BY corte, dimension, grupo
)
SELECT
    corte, dimension, grupo, contratos, con_adicion, proporcion,
    (proporcion + z * z / (2 * contratos)
        - z * sqrt(proporcion * (1 - proporcion) / contratos + z * z / (4 * contratos * contratos))
    ) / (1 + z * z / contratos) AS ic_inferior,
    (proporcion + z * z / (2 * contratos)
        + z * sqrt(proporcion * (1 - proporcion) / contratos + z * z / (4 * contratos * contratos))
    ) / (1 + z * z / contratos) AS ic_superior
FROM conteos
ORDER BY corte, dimension, contratos DESC, grupo;
