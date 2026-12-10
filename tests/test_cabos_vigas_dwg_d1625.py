"""D-1625 (OBRA-9 R02, 10/12/2026): sem o PRO####E/T.DXF exportado, os cabos das vigas protendidas vêm do DWG R10 do
TQS (`dwg_para_dxf`); os TRANSVERSAIS também são cabos de vigas; a altura também vale pela distância entre linhas
longas do contorno; e um cabo igual a outro já usado («C6 A C7» na tabela) vai para a viga gêmea."""
import struct
from types import SimpleNamespace as NS

import ezdxf

from estructo.modelo.elementos import Viga
from estructo.protensao.vigacalc import protensao_tqs as ptqs
from estructo.tqs import cabos_vigas as cv
from estructo.tqs.dwg_para_dxf import converter, texto_850

_INICIO = 0x40


def _linha(x1, y1, x2, y2, nivel=4):
    return struct.pack("<BBHHH4d", 1, 0, 40, nivel, 0, x1, y1, x2, y2)


def _texto(x, y, h, s: bytes, nivel=8):
    corpo = struct.pack("<3dH", x, y, h, len(s)) + s
    return struct.pack("<BBHHH", 7, 0, 8 + len(corpo), nivel, 0) + corpo


def _dwg(ents: bytes) -> bytes:
    d = bytearray(b"AC1006" + b"\0" * (_INICIO - 6))
    struct.pack_into("<ii", d, 0x14, _INICIO, _INICIO + len(ents))
    return bytes(d) + ents


def test_texto_do_dwg_volta_para_a_pagina_850():
    # «PROTENSÃO: AÇO» gravado em 850 e lido como 1252 sai «PROTENSÇO: A€O»
    cru = "PROTENSÃO: AÇO".encode("cp850").decode("cp1252")
    assert cru == "PROTENSÇO: A€O"
    assert texto_850(cru) == "PROTENSÃO: AÇO"


def test_dwg_vira_dxf_com_linha_texto_e_camada_do_nivel(tmp_path):
    ents = _linha(0.0, 0.0, 300.0, 0.0) + _texto(5.0, 5.0, 2.0, "UNITÁRIO {".encode("cp850"))
    (tmp_path / "A.DWG").write_bytes(_dwg(ents))
    doc = ezdxf.readfile(str(converter(tmp_path / "A.DWG", tmp_path / "A.DXF")))
    linhas = list(doc.modelspace().query("LINE"))
    textos = list(doc.modelspace().query("TEXT"))
    assert len(linhas) == 1 and linhas[0].dxf.layer == "4" and tuple(linhas[0].dxf.end)[:2] == (300.0, 0.0)
    assert [(t.dxf.layer, t.dxf.text) for t in textos] == [("8", "UNITÁRIO %%c")]


def _cabo(nome, altura, comprimento, contorno_ys=None, grupo="TRANSVERSAIS", perfil=None):
    ys = contorno_ys or [0.0, altura]
    contorno = [[(0.0, y), (comprimento, y)] for y in ys]
    perfil = perfil or [(0.0, 20.0), (comprimento / 2, 5.0), (comprimento, 20.0)]
    return ptqs.CaboTQS(nome, 2, perfil, [(0.0, 20.0)], altura, contorno, "P", "A", grupo)


def test_dwg_sem_dxf_transversais_altura_pelas_linhas_e_cabo_gemeo(tmp_path, monkeypatch):
    # só o DWG na pasta: o conversor é chamado e o aviso cita o DWG
    (tmp_path / "PRO0004E.DWG").write_bytes(_dwg(_linha(0.0, 0.0, 1.0, 0.0)))
    cabos = [
        # C1: contorno com dente, linhas em 10/40/125 → serve à viga h 85 (125 − 40)
        _cabo("C1", 125.0, 2780.0, [10.0, 40.0, 125.0], "LONGITUDINAIS"),
        # C7 h 40 e C6 igual a ele mas com o contorno lido 20/80 (sem 40 entre as linhas)
        _cabo("C7", 40.0, 639.0),
        _cabo("C6", 80.0, 639.0, [20.0, 80.0]),
    ]
    monkeypatch.setattr(ptqs, "ler_cabos", lambda _c: cabos)
    v1 = Viga("V901", b=0.19, h=0.85, pontos=[(0.0, 0.0), (27.4, 0.0)], protensao="Viga protendida")
    v6 = Viga("V906", b=0.30, h=0.40, pontos=[(0.0, 0.0), (6.12, 0.0)], protensao="Viga protendida")
    v7 = Viga("V907", b=0.30, h=0.40, pontos=[(10.0, 0.0), (16.12, 0.0)], protensao="Viga protendida")
    pav = NS(id="s", nome="Superior", vigas=[v1, v6, v7])
    avisos = cv.importar_cabos_das_vigas(NS(pavimentos=[pav]), {"s": tmp_path})
    assert v1.protensao_tqs["cabo"]["nome"] == "C1"
    assert v6.protensao_tqs["cabo"]["nome"] == "C7"
    assert v7.protensao_tqs["cabo"]["nome"] == "C6"
    assert all("PRO0004E.DWG" in a for a in avisos) and len(avisos) == 3
    assert not list(tmp_path.glob("*.DXF"))          # nada gravado na pasta do TQS


def test_longitudinal_tem_preferencia_sobre_transversal(tmp_path, monkeypatch):
    (tmp_path / "PRO0004E.DXF").write_text("")
    cabos = [_cabo("C2", 40.0, 600.0), _cabo("C1", 40.0, 600.0, grupo="LONGITUDINAIS")]
    monkeypatch.setattr(ptqs, "ler_cabos", lambda _c: cabos)
    v = Viga("V1", b=0.3, h=0.4, pontos=[(0.0, 0.0), (5.9, 0.0)], protensao="Viga protendida")
    cv.importar_cabos_das_vigas(NS(pavimentos=[NS(id="s", nome="S", vigas=[v])]), {"s": tmp_path})
    assert v.protensao_tqs["cabo"]["nome"] == "C1"
