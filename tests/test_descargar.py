import hashlib
import json
from datetime import date

import pytest

from descargar import COLUMNAS, DescargaIncompleta, contar_filas, descargar_mes, filtro, meses

CSV = b'"id_contrato","nombre_entidad"\n"A","Uno"\n"B","Dos\nlineas"\n'


class ApiFalsa:
    def __init__(self, filas: int):
        self.filas = filas
        self.pedidos = []

    def __call__(self, formato, parametros):
        self.pedidos.append((formato, parametros))
        return CSV if formato == "csv" else json.dumps([{"count": str(self.filas)}]).encode()


def test_meses_incluye_los_dos_extremos():
    resultado = meses(2022, 2025)
    assert (resultado[0], resultado[-1], len(resultado)) == ("2022-01", "2025-12", 48)


def test_filtro_de_diciembre_termina_en_enero_del_anio_siguiente():
    condicion = filtro("2023-12")
    assert "departamento='Antioquia'" in condicion
    assert "fecha_de_firma >= '2023-12-01T00:00:00'" in condicion
    assert "fecha_de_firma < '2024-01-01T00:00:00'" in condicion


def test_un_salto_de_linea_dentro_de_un_campo_no_es_otra_fila():
    assert contar_filas(CSV) == 2


def test_no_se_piden_datos_de_personas():
    prohibidas = (
        "proveedor_adjudicado", "documento_proveedor", "representante", "supervisor",
        "ordenador", "cuenta", "banco", "objeto", "descripcion",
    )
    assert not [c for c in COLUMNAS if any(p in c for p in prohibidas)]


def test_guarda_el_mes_y_devuelve_filas_y_huella(tmp_path):
    api = ApiFalsa(filas=2)
    entrada = descargar_mes("2022-03", tmp_path, None, api)
    assert (tmp_path / "2022-03.csv").read_bytes() == CSV
    assert entrada == {
        "filas": 2, "sha256": hashlib.sha256(CSV).hexdigest(),
        "consultado": date.today().isoformat(),
    }
    pedido_csv = next(p for formato, p in api.pedidos if formato == "csv")
    assert pedido_csv["$select"] == ",".join(COLUMNAS)
    assert pedido_csv["$where"] == filtro("2022-03")


def test_un_mes_incompleto_falla_y_no_deja_archivo(tmp_path):
    with pytest.raises(DescargaIncompleta, match="2022-03"):
        descargar_mes("2022-03", tmp_path, None, ApiFalsa(filas=3))
    assert list(tmp_path.iterdir()) == []


def test_un_mes_ya_descargado_no_se_vuelve_a_pedir(tmp_path):
    previo = descargar_mes("2022-03", tmp_path, None, ApiFalsa(filas=2))
    previo["consultado"] = "2026-01-15"  # la foto conserva su fecha original
    api = ApiFalsa(filas=2)
    assert descargar_mes("2022-03", tmp_path, previo, api) == previo
    assert api.pedidos == []


def test_un_archivo_alterado_se_vuelve_a_descargar(tmp_path):
    previo = descargar_mes("2022-03", tmp_path, None, ApiFalsa(filas=2))
    (tmp_path / "2022-03.csv").write_bytes(b"roto")
    assert descargar_mes("2022-03", tmp_path, previo, ApiFalsa(filas=2)) == previo
    assert (tmp_path / "2022-03.csv").read_bytes() == CSV
