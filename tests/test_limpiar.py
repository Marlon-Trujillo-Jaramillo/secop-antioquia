import pandas as pd
import pytest

from descargar import COLUMNAS
from limpiar import leer, marcar, reporte

# Datos inventados: un contrato normal que cada prueba altera.
NORMAL = {
    "id_contrato": "A", "nit_entidad": "0890900286", "nombre_entidad": "ENTIDAD UNO",
    "ciudad": "Medellín", "orden": "Territorial", "sector": "Salud", "tipo_de_contrato": "Obra",
    "modalidad_de_contratacion": "Licitación pública", "estado_contrato": "Cerrado",
    "fecha_de_firma": "2023-03-01T08:00:00.000",
    "fecha_de_inicio_del_contrato": "2023-03-02T00:00:00.000",
    "fecha_de_fin_del_contrato": "2023-04-02T00:00:00.000",
    "tipodocproveedor": "NIT", "es_pyme": "No", "valor_del_contrato": "1000000",
    "valor_pagado": "0", "dias_adicionados": "0", "codigo_de_categoria_principal": "V1.1",
    "ultima_actualizacion": "2023-05-01T00:00:00.000",
}


@pytest.fixture
def cargar(tmp_path):
    def _cargar(*cambios):
        filas = [NORMAL | {"id_contrato": str(i)} | c for i, c in enumerate(cambios)]
        pd.DataFrame(filas, columns=list(COLUMNAS)).to_csv(tmp_path / "2023-03.csv", index=False)
        return leer(tmp_path)

    return _cargar


def test_leer_une_los_meses_y_conserva_los_tipos(cargar, tmp_path):
    cargar({})
    otro = pd.DataFrame([NORMAL | {"id_contrato": "B"}])
    otro.to_csv(tmp_path / "2023-04.csv", index=False)
    contratos = leer(tmp_path)
    assert sorted(contratos["id_contrato"]) == ["0", "B"]
    assert contratos["nit_entidad"].iloc[0] == "0890900286"
    assert contratos["fecha_de_firma"].iloc[0] == pd.Timestamp("2023-03-01 08:00")
    assert contratos["valor_del_contrato"].sum() == 2_000_000


def test_leer_rechaza_un_contrato_repetido(cargar):
    with pytest.raises(ValueError, match="id_contrato"):
        cargar({"id_contrato": "A"}, {"id_contrato": "A"})


@pytest.mark.parametrize(
    ("marca", "campo", "limpio", "dudoso"),
    [
        ("valor_sospechoso", "valor_del_contrato", "10000000000000", "10000000000001"),
        ("valor_alto", "valor_del_contrato", "100000000000", "100000000001"),
        ("valor_cero", "valor_del_contrato", "1", "0"),
        ("dias_sospechosos", "dias_adicionados", "3650", "3651"),
        ("pagado_mayor", "valor_pagado", "1000000", "1000001"),
        ("fechas_invalidas", "fecha_de_fin_del_contrato",
         "2023-03-02T00:00:00.000", "2023-03-01T00:00:00.000"),
        ("sin_inicio", "fecha_de_inicio_del_contrato", "2023-03-02T00:00:00.000", None),
        ("sin_fin", "fecha_de_fin_del_contrato", "2023-04-02T00:00:00.000", None),
    ],
)
def test_marca_solo_el_registro_dudoso(cargar, marca, campo, limpio, dudoso):
    contratos = marcar(cargar({campo: limpio}, {campo: dudoso}))
    assert contratos[marca].tolist() == [False, True]


def test_sin_fecha_no_cuenta_como_fecha_invalida(cargar):
    contratos = marcar(cargar({"fecha_de_inicio_del_contrato": None}))
    assert contratos["fechas_invalidas"].tolist() == [False]


def test_entidad_es_el_nombre_mas_frecuente_de_su_nit(cargar):
    contratos = marcar(cargar(
        {"nombre_entidad": "Alcaldía"}, {"nombre_entidad": "ALCALDIA*"},
        {"nombre_entidad": "Alcaldía"}, {"nit_entidad": "2", "nombre_entidad": "Otra"},
    ))
    assert contratos["entidad"].tolist() == ["Alcaldía", "Alcaldía", "Alcaldía", "Otra"]


def test_marcar_no_borra_filas_ni_cambia_la_entrada(cargar):
    crudos = cargar({"valor_del_contrato": "0"}, {})
    copia = crudos.copy()
    assert marcar(crudos)["id_contrato"].tolist() == ["0", "1"]
    pd.testing.assert_frame_equal(crudos, copia)


def test_reporte_cuenta_filas_y_marcas(cargar):
    resumen = reporte(marcar(cargar({"valor_del_contrato": "0"}, {}, {})))
    assert resumen == {
        "filas": 3, "valor_sospechoso": 0, "valor_alto": 0, "valor_cero": 1,
        "fechas_invalidas": 0, "sin_inicio": 0, "sin_fin": 0, "dias_sospechosos": 0,
        "pagado_mayor": 0,
    }
