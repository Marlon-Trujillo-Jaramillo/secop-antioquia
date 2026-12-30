"""Marca los registros dudosos sin borrar ninguno y escribe el parquet y el reporte de calidad."""

import json
from pathlib import Path

import pandas as pd

VALOR_IMPOSIBLE = 10_000_000_000_000  # 10 billones de pesos
VALOR_ALTO = 100_000_000_000
DIAS_IMPOSIBLES = 3_650
FECHAS = (
    "fecha_de_firma",
    "fecha_de_inicio_del_contrato",
    "fecha_de_fin_del_contrato",
    "ultima_actualizacion",
)
NUMERICOS = ("valor_del_contrato", "valor_pagado", "dias_adicionados")
MARCAS = (
    "valor_sospechoso",
    "valor_alto",
    "valor_cero",
    "fechas_invalidas",
    "sin_inicio",
    "sin_fin",
    "dias_sospechosos",
    "pagado_mayor",
)


def leer(carpeta: Path) -> pd.DataFrame:
    """Une los CSV mensuales con tipos: NIT como texto, fechas como datetime y montos numéricos."""
    contratos = pd.concat(
        [pd.read_csv(archivo, dtype=str) for archivo in sorted(carpeta.glob("*.csv"))],
        ignore_index=True,
    )
    if contratos["id_contrato"].duplicated().any():
        raise ValueError("Hay valores repetidos en id_contrato")
    for columna in FECHAS:
        contratos[columna] = pd.to_datetime(contratos[columna], format="ISO8601", errors="raise")
    for columna in NUMERICOS:
        contratos[columna] = pd.to_numeric(contratos[columna], errors="raise")
    return contratos


def marcar(contratos: pd.DataFrame) -> pd.DataFrame:
    """Devuelve una copia con las marcas de la spec 001 y la columna `entidad`."""
    marcados = contratos.copy()
    marcados["valor_sospechoso"] = marcados["valor_del_contrato"] > VALOR_IMPOSIBLE
    marcados["valor_alto"] = marcados["valor_del_contrato"] > VALOR_ALTO
    marcados["valor_cero"] = marcados["valor_del_contrato"] == 0
    marcados["fechas_invalidas"] = (
        marcados["fecha_de_fin_del_contrato"] < marcados["fecha_de_inicio_del_contrato"]
    )
    marcados["sin_inicio"] = marcados["fecha_de_inicio_del_contrato"].isna()
    marcados["sin_fin"] = marcados["fecha_de_fin_del_contrato"].isna()
    marcados["dias_sospechosos"] = marcados["dias_adicionados"] > DIAS_IMPOSIBLES
    marcados["pagado_mayor"] = marcados["valor_pagado"] > marcados["valor_del_contrato"]
    for marca in MARCAS:
        marcados[marca] = marcados[marca].fillna(False).astype(bool)

    frecuencias = (
        contratos.groupby(["nit_entidad", "nombre_entidad"])
        .size()
        .rename("frecuencia")
        .reset_index()
        .sort_values(
            ["nit_entidad", "frecuencia", "nombre_entidad"],
            ascending=[True, False, True],
        )
    )
    entidades = frecuencias.drop_duplicates("nit_entidad").set_index("nit_entidad")[
        "nombre_entidad"
    ]
    marcados["entidad"] = marcados["nit_entidad"].map(entidades)
    return marcados


def reporte(contratos: pd.DataFrame) -> dict[str, int]:
    """Filas totales y filas por cada marca, a partir de lo que devuelve `marcar`."""
    return {"filas": len(contratos)} | {
        marca: int(contratos[marca].sum()) for marca in MARCAS
    }


def main() -> None:
    contratos = marcar(leer(Path("datos/crudos")))
    destino = Path("datos/limpios")
    destino.mkdir(parents=True, exist_ok=True)
    contratos.to_parquet(destino / "contratos.parquet", index=False)
    resumen = reporte(contratos)
    texto = json.dumps(resumen, ensure_ascii=False, indent=2)
    (destino / "calidad.json").write_text(f"{texto}\n", encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
