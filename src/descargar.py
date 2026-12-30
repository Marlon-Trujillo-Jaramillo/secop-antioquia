"""Descarga los contratos de SECOP II de Antioquia, un CSV por mes, y anota un manifiesto."""

import csv
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

# (formato "csv" o "json", parámetros SoQL) -> cuerpo de la respuesta
Pedir = Callable[[str, dict[str, str]], bytes]

COLUMNAS = (
    "id_contrato", "nit_entidad", "nombre_entidad", "ciudad", "orden", "sector",
    "tipo_de_contrato", "modalidad_de_contratacion", "estado_contrato", "fecha_de_firma",
    "fecha_de_inicio_del_contrato", "fecha_de_fin_del_contrato", "tipodocproveedor", "es_pyme",
    "valor_del_contrato", "valor_pagado", "dias_adicionados", "codigo_de_categoria_principal",
    "ultima_actualizacion",
)


class DescargaIncompleta(Exception):
    """El CSV no trae las filas que la API dice tener."""


def meses(primer_anio: int, ultimo_anio: int) -> list[str]:
    """Meses "AAAA-MM", en orden, con los dos años incluidos."""
    return [f"{anio}-{mes:02d}" for anio in range(primer_anio, ultimo_anio + 1)
            for mes in range(1, 13)]


def filtro(mes: str) -> str:
    """Condición SoQL: Antioquia y firma dentro del mes (el mes siguiente queda fuera)."""
    anio, numero_mes = map(int, mes.split("-"))
    siguiente_anio = anio + (numero_mes == 12)
    siguiente_mes = numero_mes % 12 + 1
    return (
        "departamento='Antioquia' AND "
        f"fecha_de_firma >= '{mes}-01T00:00:00' AND "
        f"fecha_de_firma < '{siguiente_anio}-{siguiente_mes:02d}-01T00:00:00'"
    )


def contar_filas(contenido: bytes) -> int:
    """Contratos del CSV, sin encabezado. Un campo puede traer saltos de línea."""
    filas = csv.reader(contenido.decode("utf-8-sig").splitlines())
    return max(0, sum(1 for _ in filas) - 1)


def descargar_mes(mes: str, carpeta: Path, previo: dict | None, pedir: Pedir) -> dict:
    """Guarda carpeta/AAAA-MM.csv y devuelve sus filas, SHA-256 y fecha de consulta.

    Si el archivo existe y su SHA-256 es el de `previo`, devuelve `previo` sin pedir nada.
    Si las filas no coinciden con count(*), lanza DescargaIncompleta y no deja archivo nuevo.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{mes}.csv"
    if previo is not None and ruta.exists():
        if hashlib.sha256(ruta.read_bytes()).hexdigest() == previo["sha256"]:
            return previo

    condicion = filtro(mes)
    contenido = pedir("csv", {
        "$select": ",".join(COLUMNAS),
        "$where": condicion,
        "$order": "id_contrato",
        "$limit": "50000",
    })
    esperadas = int(json.loads(pedir("json", {
        "$select": "count(*) as count",
        "$where": condicion,
    }))[0]["count"])
    filas = contar_filas(contenido)
    if filas != esperadas:
        raise DescargaIncompleta(f"{mes}: llegaron {filas} filas de {esperadas}")

    temporal = ruta.with_suffix(".tmp")
    try:
        temporal.write_bytes(contenido)
        temporal.replace(ruta)
    finally:
        temporal.unlink(missing_ok=True)
    return {
        "filas": filas,
        "sha256": hashlib.sha256(contenido).hexdigest(),
        "consultado": date.today().isoformat(),
    }


def main() -> None:
    def pedir(formato: str, parametros: dict[str, str]) -> bytes:
        url = (
            f"https://www.datos.gov.co/resource/jbjy-vk9h.{formato}?"
            f"{urllib.parse.urlencode(parametros)}"
        )
        solicitud = urllib.request.Request(url, headers={"User-Agent": "python-urllib"})
        for intento in range(3):
            try:
                with urllib.request.urlopen(solicitud, timeout=60) as respuesta:
                    return respuesta.read()
            except urllib.error.HTTPError as error:
                reintentar = error.code == 429 or 500 <= error.code < 600
                if intento == 2 or not reintentar:
                    raise
            except OSError:
                if intento == 2:
                    raise
            time.sleep(2 ** intento)
        raise RuntimeError("Se agotaron los intentos")

    carpeta = Path("datos/crudos")
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta_manifiesto = carpeta / "manifiesto.json"
    if ruta_manifiesto.exists():
        manifiesto = json.loads(ruta_manifiesto.read_text(encoding="utf-8"))
    else:
        manifiesto = {"meses": {}}

    fallidos = []
    total = 0
    with ThreadPoolExecutor(max_workers=3) as ejecutor:
        futuros = {
            ejecutor.submit(
                descargar_mes, mes, carpeta, manifiesto["meses"].get(mes), pedir
            ): mes
            for mes in meses(2022, 2025)
        }
        for futuro in as_completed(futuros):
            mes = futuros[futuro]
            try:
                entrada = futuro.result()
            except Exception as error:
                fallidos.append(mes)
                print(f"{mes}: error: {error}")
                continue
            manifiesto["meses"][mes] = entrada
            ruta_manifiesto.write_text(
                json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            total += entrada["filas"]
            print(f"{mes}: {entrada['filas']} filas")

    print(f"Total: {total} filas")
    if fallidos:
        print(f"Meses fallidos: {', '.join(sorted(fallidos))}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
