from pathlib import Path

import duckdb
import pandas as pd
import pytest

from descargar import COLUMNAS
from limpiar import marcar

SQL = Path(__file__).parents[1] / "sql"

# Datos inventados: un contrato directo de 31 días que cada prueba altera.
NORMAL = dict.fromkeys(COLUMNAS, "x") | {
    "tipo_de_contrato": "Obra", "modalidad_de_contratacion": "Contratación directa",
    "fecha_de_firma": "2022-03-01 08:00", "fecha_de_inicio_del_contrato": "2022-03-02",
    "fecha_de_fin_del_contrato": "2022-04-02", "ultima_actualizacion": "2022-05-01",
    "valor_del_contrato": 1_000_000.0, "valor_pagado": 0.0, "dias_adicionados": 0,
}


def consultar(archivo, *cambios):
    contratos = pd.DataFrame(
        [NORMAL | {"id_contrato": str(i)} | c for i, c in enumerate(cambios)]
    )
    for columna in contratos.filter(like="fecha_").columns:
        contratos[columna] = pd.to_datetime(contratos[columna], format="ISO8601")
    con = duckdb.connect()
    con.register("contratos", marcar(contratos))
    return con.sql((SQL / archivo).read_text(encoding="utf-8")).df()


# --- 01: Ley de Garantías ---

def garantias(*cambios):
    return consultar("01_ley_de_garantias.sql", *cambios)


@pytest.mark.parametrize(
    ("firma", "periodo", "semana"),
    [
        ("2022-01-01 00:00:00", "1 antes", 1),
        ("2022-01-28 23:59:59", "1 antes", 4),
        ("2022-01-29 00:00:00", "2 restricción", 5),
        ("2022-06-19 23:59:59", "2 restricción", 25),
        ("2022-06-20 00:00:00", "3 después", 25),
        ("2024-01-29 00:00:00", "2 restricción", 5),
        ("2025-12-31 23:59:59", "3 después", 53),
    ],
)
def test_el_periodo_cambia_a_medianoche_en_todos_los_anios(firma, periodo, semana):
    fila = garantias({"fecha_de_firma": firma}).iloc[0]
    assert (fila["anio"], fila["periodo"], fila["semana"]) == (int(firma[:4]), periodo, semana)


def test_solo_cuenta_la_modalidad_contratacion_directa():
    resultado = garantias(
        {}, {}, {"modalidad_de_contratacion": "Mínima cuantía"},
        {"modalidad_de_contratacion": "Contratación Directa (con ofertas)"},
    )
    assert resultado["contratos"].tolist() == [2]


def test_los_dias_previstos_descuentan_adiciones_y_omiten_fechas_dudosas():
    resultado = garantias(
        {},  # 31 días
        {"dias_adicionados": 10},  # 21 previstos
        {"dias_adicionados": 5_000},  # adición absurda
        {"dias_adicionados": 40},  # más adición que duración
        {"fecha_de_fin_del_contrato": "2022-03-01"},
        {"fecha_de_fin_del_contrato": "2925-12-31"},
        {"fecha_de_inicio_del_contrato": None},
    )
    assert resultado["contratos"].tolist() == [7]
    assert resultado["dias_previstos"].tolist() == [52]


# --- 02: valor contratado ---

def valor(*cambios):
    return consultar("02_valor_contratado.sql", *cambios).set_index(["anio", "tipo"])


def test_totales_crudo_limpio_y_sin_los_de_mas_de_cien_mil_millones():
    fila = valor(
        {}, {"valor_del_contrato": 200e9}, {"valor_del_contrato": 142e12},
        {"valor_del_contrato": 100e9},
    ).loc[(2022, "Todos")]
    assert fila["total_crudo"] == 1e6 + 200e9 + 142e12 + 100e9
    assert fila["total_limpio"] == 1e6 + 200e9 + 100e9
    assert fila["total_sin_altos"] == 1e6 + 100e9
    assert (fila["contratos"], fila["altos"]) == (4, 2)


def test_la_mediana_no_usa_valores_en_cero_ni_imposibles():
    resultado = valor(
        {"valor_del_contrato": 0.0}, {"valor_del_contrato": 10.0},
        {"valor_del_contrato": 30.0}, {"valor_del_contrato": 142e12},
    )
    assert resultado.loc[(2022, "Obra"), "mediana"] == 20.0


def test_hay_una_fila_por_anio_y_otra_por_anio_y_tipo():
    resultado = valor({}, {"tipo_de_contrato": "Seguros"}, {"fecha_de_firma": "2023-01-01"})
    assert resultado["contratos"].to_dict() == {
        (2022, "Todos"): 2, (2022, "Obra"): 1, (2022, "Seguros"): 1,
        (2023, "Todos"): 1, (2023, "Obra"): 1,
    }


# --- 03: días adicionados ---

def adiciones(*cambios):
    return consultar("03_dias_adicionados.sql", *cambios).set_index(
        ["corte", "dimension", "grupo"]
    )


def test_proporcion_e_intervalo_de_wilson():
    fila = adiciones({"dias_adicionados": 1}, *[{}] * 9).loc[("2022-2024", "Total", "Todos")]
    assert (fila["contratos"], fila["con_adicion"], fila["proporcion"]) == (10, 1, 0.1)
    # Valores publicados para 1 de 10: 1,79 % a 40,42 %
    assert fila["ic_inferior"] == pytest.approx(0.0179, abs=1e-4)
    assert fila["ic_superior"] == pytest.approx(0.4042, abs=1e-4)


def test_2025_va_aparte():
    resultado = adiciones({}, {"fecha_de_firma": "2025-01-01", "dias_adicionados": 3})
    assert resultado.loc[("2022-2024", "Total", "Todos"), "con_adicion"] == 0
    assert resultado.loc[("2025", "Total", "Todos"), "con_adicion"] == 1


def test_una_adicion_absurda_queda_fuera():
    resultado = adiciones({}, {"dias_adicionados": 664_742})
    assert set(resultado["contratos"]) == {1}


@pytest.mark.parametrize(
    ("fin", "adicion", "grupo"),
    [
        ("2022-03-02", 0, "0-30"), ("2022-04-01", 0, "0-30"), ("2022-04-02", 0, "31-90"),
        ("2022-04-02", 1, "0-30"),  # 31 días, uno de ellos adicionado
        ("2023-03-02", 0, "271-365"), ("2023-03-03", 0, "más de 365"),
    ],
)
def test_la_duracion_prevista_descuenta_lo_adicionado(fin, adicion, grupo):
    resultado = adiciones({"fecha_de_fin_del_contrato": fin, "dias_adicionados": adicion})
    assert resultado.loc[("2022-2024", "Duración prevista")].index.tolist() == [grupo]


def test_sin_duracion_valida_cuenta_en_el_total_pero_no_en_la_duracion():
    resultado = adiciones(
        {"fecha_de_inicio_del_contrato": None}, {"fecha_de_fin_del_contrato": None},
        {"fecha_de_fin_del_contrato": "2022-03-01"}, {"dias_adicionados": 40},
    )
    assert resultado.loc[("2022-2024", "Total", "Todos"), "contratos"] == 4
    assert "Duración prevista" not in resultado.index.get_level_values("dimension")
