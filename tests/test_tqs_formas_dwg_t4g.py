"""T.4g: a fôrma do TQS lida direto do `FOR<nnnn>.DWG` nativo (R10, `estructo.tqs.formas_dwg`).

Arquivos sintéticos montados aqui, no formato registrado em `docs/inventario/TQS-DWG-FERROS.md`: entidade = tipo,
bandeiras, tamanho, nível do TQS, opções e os dados a partir do byte 8 (cm).

Oráculos (escritos à mão, do formato):
- LINE no nível 237 de (0; 0) a (100; 0): borda livre de 1,00 m, em m (0; 0)–(1; 0);
- CIRCLE no nível 3 (PILARES) em (200; 300) raio 15: pilar circular Ø30 no centro (2; 3) e raio 0,15 m;
- TEXT «{30» no nível 12 (DIMPIL): «Ø30» (o TQS grava o diâmetro como «{»; o DXF dele exporta «%%c30»);
- TEXT «V1» no nível 8 com o bit 0 das opções e π/2 rad: NOMEVIGA, rotação 90°;
- POLYLINE no nível 1 (VIGAS), vértices (0; 10), (390; 10): uma face de viga de 3,90 m;
- POLYLINE fechada no nível 4 (PILMOR), quadrado 20 × 20 a partir de (−10; −10): contorno de 4 vértices;
- entidade própria do TQS (IPOCOT, tipo 22 com cabeçalho de 264 bytes) no meio: pulada sem afetar as outras.
E o mesmo conteúdo em DXF (como o TQS exporta) dá a mesma `FormasTQS` que o DWG, exceto as cotas.
"""
import math
import struct

import ezdxf
import pytest
from test_tqs_formas_dxf_t4e import FACES, _caso

from estructo.tqs import formas_dxf as fd
from estructo.tqs.dwg_ferros import ErroDWGTQS
from estructo.tqs.formas_dwg import entidades_dwg


def _ent(tipo, nivel, dados, opcoes=0):
    return struct.pack("<BBHHH", tipo, 0, 8 + len(dados), nivel, opcoes) + dados


def _linha(nivel, x1, y1, x2, y2):
    return _ent(1, nivel, struct.pack("<4d", x1, y1, x2, y2))


def _circulo(nivel, x, y, r):
    return _ent(3, nivel, struct.pack("<3d", x, y, r))


def _texto(nivel, x, y, s, angulo=None):
    sb = s.encode("cp1252") + b"\0"
    dados = struct.pack("<3dH", x, y, 10.0, len(sb)) + sb
    if angulo is None:
        return _ent(7, nivel, dados)
    return _ent(7, nivel, dados + struct.pack("<d", angulo), opcoes=1)


def _polilinha(nivel, pontos, fechada=False):
    b = _ent(19, nivel, bytes([1]) if fechada else b"", opcoes=1 if fechada else 0)
    for x, y in pontos:
        b += _ent(20, nivel, struct.pack("<2d", x, y))
    return b + _ent(17, nivel, b"")


def _propria(nome=b"IPOCOT", n=40):
    cab = bytearray(264)
    cab[0] = 22
    struct.pack_into("<HH", cab, 2, 264, 221)
    cab[8:14] = nome
    return bytes(cab) + struct.pack("<i", n) + b"\x7f" * n


def _dwg(ents: bytes) -> bytes:
    inicio = 0x100
    d = bytearray(b"AC1006" + b"\0" * (inicio - 6))
    struct.pack_into("<ii", d, 0x14, inicio, inicio + len(ents))
    return bytes(d + ents + b"\0" * 16)


QUADRADO = [(-10, -10), (10, -10), (10, 10), (-10, 10)]


def _conteudo():
    return (_linha(237, 0, 0, 100, 0) + _circulo(3, 200, 300, 15) + _propria() + _texto(12, 200, 270, "{30")
            + _texto(8, 50, 20, "V1", math.pi / 2) + _polilinha(1, [(0, 10), (390, 10)])
            + _polilinha(4, QUADRADO, fechada=True))


def test_entidades_do_dwg_com_os_niveis_do_tqs():
    ents = entidades_dwg(_dwg(_conteudo()))
    assert [(e.camada, e.tipo) for e in ents] == [
        ("237", "LINE"), ("PILARES", "CIRCLE"), ("DIMPIL", "TEXT"), ("NOMEVIGA", "TEXT"), ("VIGAS", "POLYLINE"),
        ("PILMOR", "POLYLINE")]
    assert ents[2].texto == "Ø30"
    assert ents[3].rotacao == pytest.approx(90.0)
    assert ents[5].fechada and len(ents[5].pontos) == 4
    assert not ents[4].fechada


def test_formas_do_dwg(tmp_path):
    caminho = tmp_path / "FOR0001.DWG"
    caminho.write_bytes(_dwg(_conteudo()))
    f = fd.ler_formas(caminho)
    assert f.bordas == (((0.0, 0.0), (1.0, 0.0)),)
    ((camada, centro, raio),) = f.circulos
    assert camada == "PILARES" and centro == pytest.approx((2.0, 3.0)) and raio == pytest.approx(0.15)
    assert f.textos["DIMPIL"] == [("Ø30", (2.0, 2.7))]
    assert f.textos["NOMEVIGA"] == [("V1", (0.5, 0.2))]
    assert f.faces_vigas == (((0.0, 0.1), (3.9, 0.1)),)
    ((camada, contorno),) = f.pilares
    assert camada == "PILMOR"
    assert [c for p in contorno for c in p] == pytest.approx([-0.1, -0.1, 0.1, -0.1, 0.1, 0.1, -0.1, 0.1])


def test_dwg_e_dxf_do_mesmo_desenho_dao_a_mesma_forma(tmp_path):
    d = ezdxf.new("R12")
    m = d.modelspace()
    m.add_line((0, 0), (100, 0), dxfattribs={"layer": "237"})
    m.add_circle((200, 300), 15, dxfattribs={"layer": "PILARES"})
    m.add_text("%%c30", dxfattribs={"layer": "DIMPIL", "insert": (200, 270)})
    m.add_text("V1", dxfattribs={"layer": "NOMEVIGA", "insert": (50, 20), "rotation": 90})
    m.add_polyline2d([(0, 10), (390, 10)], dxfattribs={"layer": "VIGAS"})
    m.add_polyline2d(QUADRADO, close=True, dxfattribs={"layer": "PILMOR"})
    d.saveas(tmp_path / "FOR0001.DXF")
    (tmp_path / "FOR0001.DWG").write_bytes(_dwg(_conteudo()))
    a, b = fd.ler_formas(tmp_path / "FOR0001.DXF"), fd.ler_formas(tmp_path / "FOR0001.DWG")
    assert a == b


def test_conferencia_das_faces_pelo_dwg(tmp_path):
    """O caso do T.4e (faces conferidas à mão no cabeçalho de test_tqs_formas_dxf_t4e) lido do DWG: sem diferença; com
    a face de baixo da V1 só até x = 387, 3,0 cm só no Estructo."""
    for troca, esperado in ((None, []), (((10, -10), (387, -10)), ["V1: 3.0 cm de face da viga só no Estructo"])):
        ents = b""
        for nome, faces in FACES.items():
            for k, (a, b) in enumerate(faces):
                if nome == "V1" and k == 0 and troca is not None:
                    a, b = troca
                ents += _polilinha(1, [a, b])
        caminho = tmp_path / "FOR0001.DWG"
        caminho.write_bytes(_dwg(ents))
        _proj, ed, cob, _laje = _caso()
        conf = fd.conferir(ed, cob.id, fd.ler_formas(caminho))
        difs = [x.mensagem for x in conf.diferencas if "face da viga" in x.mensagem]
        assert len(difs) == len(esperado)
        assert all(m.startswith(e) for m, e in zip(difs, esperado, strict=True))


def test_dwg_sem_dxf_na_pasta_da_planta(tmp_path):
    (tmp_path / "FOR0003.DWG").write_bytes(_dwg(_conteudo()))
    arq, avisos = fd.arquivo_de_formas(tmp_path)
    assert arq.name == "FOR0003.DWG" and avisos == []
    (tmp_path / "FOR0003.DXF").write_text("0\nEOF\n")
    assert fd.arquivo_de_formas(tmp_path)[0].name == "FOR0003.DXF"     # o DXF, quando existe, continua valendo


def test_arquivo_que_nao_e_dwg_do_tqs():
    with pytest.raises(ErroDWGTQS):
        entidades_dwg(b"AC1015" + b"\0" * 64)


def test_com_duas_formas_vale_a_da_planta(tmp_path):
    """OBRA-3 R02 (09/12/2026, folha 010): a pasta 01-TERREO tinha a FOR0003.DWG da planta (com FOR0003.GRE, .ESF,
    FOR0003M.GRD...) e uma FOR0004.DWG copiada da Superior; vale a que tem os arquivos da planta, não a de número
    maior (que trazia as cotas da Superior para o Térreo)."""
    for nome in ("FOR0003.DWG", "FOR0004.DWG"):
        (tmp_path / nome).write_bytes(b"")
    for nome in ("FOR0003.GRE", "FOR0003.ESF", "FOR0003M.GRD"):
        (tmp_path / nome).write_bytes(b"")
    arq, avisos = fd.arquivo_de_formas(tmp_path)
    assert arq.name == "FOR0003.DWG" and avisos == ["%s: 2 fôrmas em DWG; conferida a FOR0003.DWG" % tmp_path.name]
    # sem os arquivos da planta, segue o de número maior
    for nome in ("FOR0003.GRE", "FOR0003.ESF", "FOR0003M.GRD"):
        (tmp_path / nome).unlink()
    assert fd.arquivo_de_formas(tmp_path)[0].name == "FOR0004.DWG"


def test_forma_renomeada_pelo_escritorio_d1471(tmp_path):
    """D-1471 (OBRA-1, 10/12/2026): sem FOR<nnnn>, a fôrma que o escritório renomeou com o código da folha; a de
    locação não conta, e a FOR<nnnn> continua na frente quando existe."""
    for nome in ("010-SCO-PLA-FOR-TER-R00.DXF", "010-SCO-PLA-FOR-TER-R00.DWG", "002-SCO-PLA-FOR-LOC-ESTACAS-R00.DXF",
                 "GRE0003.DWG", "Modelo.DWG"):
        (tmp_path / nome).write_text("")
    assert fd.arquivo_de_formas(tmp_path)[0].name == "010-SCO-PLA-FOR-TER-R00.DXF"
    (tmp_path / "FOR0003.DWG").write_text("")
    assert fd.arquivo_de_formas(tmp_path)[0].name == "FOR0003.DWG"
    so_locacao = tmp_path / "loc"
    so_locacao.mkdir()
    (so_locacao / "003-SCO-PLA-FOR-LOC-PILARES-R00.DXF").write_text("")
    assert fd.arquivo_de_formas(so_locacao)[0] is None
