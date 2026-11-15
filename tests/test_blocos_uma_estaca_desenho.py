"""Q.9e3: desenho do bloco sobre uma estaca no arranjo da prancha 005 (`aplicacoes.bloco_uma_estaca_desenho`).

Oráculo: o conteúdo do B35 da prancha 005 do escritório (fora do repositório), 70 × 70 cm, h = 55, estaca ø40, pilar
14 × 30, com as peças refeitas à mão no teste do Q.9e2 (Nd = 500 kN: T = 100 kN, As = 2,300 cm² → ø6.3 C/15):
- chamadas "4 N1 ø 6.3 C/15 C=272", "3 N2 ø 10 C=231", "3 N3 ø 10 C=235"; faixa do N1 "4 N1 C/15" no A-A e o mesmo
  texto no B-B; "3 N2" e "3 N3" na planta;
- títulos "B35", "(ESCALA 1:25)", "PLANTA", "CORTE  A - A", "CORTE  B - B"; medidas das dobras 64, 62, 42, 44;
- no corte, os ramos do N1 cortados: 4 por face (fundo a 6 cm, C/15), 2 faces, 2 cortes = 16 pontos; os do outro
  estribo vertical: 3 em cima e 3 embaixo por corte = 12.
"""
import pytest

from estructo.aplicacoes import bloco_desenho as bd
from estructo.aplicacoes import bloco_uma_estaca_desenho as bu
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from estructo.fundacoes.blocos import uma_estaca as ue
from tests.test_blocos_uma_estaca import _bloco


def _doc():
    b = _bloco(pilar=(0.14, 0.30))
    arm, _f = ue.armar(b, 500.0)
    return b, arm, bu.documento(b, arm)


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_chamadas_e_textos_do_modelo():
    _b, _arm, doc = _doc()
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    assert sorted(fdz.texto_chamada(f, formato=fdz.FORMATO_ESCRITORIO) for f in ferros) == [
        "3 N2 ø 10 C=231", "3 N3 ø 10 C=235", "4 N1 ø 6.3 C/15 C=272"]
    assert [fdz.texto_faixa_escritorio(f) for f in ferros if f.faixa is not None] == ["4 N1 C/15"]
    t = _textos(doc)
    assert {"B35", "(ESCALA 1:25)", "PLANTA", "CORTE  A - A", "CORTE  B - B", "3 N2", "3 N3", "4 N1 C/15"} <= set(t)
    assert {"64", "62", "42", "44"} <= set(t)


def test_barras_cortadas():
    _b, _arm, doc = _doc()
    pontos = [o for o in doc.objetos if o.nivel == bd.N_CIRCULO]
    assert len(pontos) == 16 + 12


def test_faixa_do_n1_no_corte():
    """A faixa do N1 vai do primeiro ao último estribo: 6 cm acima do fundo e mais 3·15 = 45 cm (0,45 m)."""
    _b, _arm, doc = _doc()
    (f,) = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.faixa is not None]
    a, b, s, n = f.faixa
    assert a[0] == pytest.approx(b[0]) and b[1] - a[1] == pytest.approx(0.45) and s == pytest.approx(0.15) and n == 4


def test_tabela_geral_niveis_e_dxf():
    b, arm, doc = _doc()
    pos = {p.marca: (p.quantidade, p.comprimento_cm, p.bitola_mm) for p in rf.posicoes(doc, "B35")}
    assert pos == {p.marca: (p.quantidade, p.comprimento_cm, p.bitola_mm) for p in arm.posicoes()}
    assert pos == {1: (4, 272, 6.3), 2: (3, 231, 10.0), 3: (3, 235, 10.0)}
    assert dd.validar(doc) == []
    assert {o.nivel for o in doc.objetos} <= {n for n, _ in bu.NIVEIS}
    assert any(o.nivel == bu.N_LASTRO for o in doc.objetos)
    from estructo.desenho import dxf_documento as dx
    dxf, _rel = dx.exportar(doc)
    textos = [e.dxf.text for e in dxf.modelspace() if e.dxftype() == "TEXT"]
    assert "4 N1 ø 6.3 C/15 C=272" in textos and "3 N2 ø 10 C=231" in textos


def test_aplicacao_grava_os_dados_do_bloco():
    import json
    from estructo.fundacoes.blocos.contrato import bloco_de_dict
    b, arm, doc = _doc()
    app = json.loads(json.dumps(doc.aplicacao))
    assert bloco_de_dict(app["dados"]) == b and len(app["pecas"]) == 3
    assert app["folgas_3d"] is False


def test_camadas_e_cores_da_prancha_005():
    """Q.9e1: na folha (`saida_folha.dxf_da_vista`, padrão do escritório do P.7m3), o detalhe sai nas camadas da
    prancha 005: barras em FERRO; barras cortadas (um círculo só) em LINHACOTA; lastro e eixos/cabeça da estaca em
    INDICACAO; pilar hachurado em HACHURA, por baixo de tudo; o nome do bloco em TITULOS; PLANTA, CORTE, escala,
    contornos, cotas e chamadas em TEXTARM. Todas com a cor da camada (BYLAYER)."""
    from estructo.desenho import saida_folha as sf
    _b, _arm, doc = _doc()
    dxf = sf.dxf_da_vista(doc)
    ms = list(dxf.modelspace())
    camadas = {e.dxf.layer for e in ms}
    assert camadas <= {"TEXTARM", "FERRO", "LINHACOTA", "INDICACAO", "HACHURA", "TITULOS"}
    assert all(e.dxf.get("color", 256) == 256 for e in ms)
    assert [e.dxf.layer for e in ms if e.dxftype() == "HATCH"] == ["HACHURA"] and ms[0].dxftype() == "HATCH"
    textos = {e.dxf.text: e.dxf.layer for e in ms if e.dxftype() == "TEXT"}
    assert textos["B35"] == "TITULOS" and textos["PLANTA"] == textos["CORTE  A - A"] == "TEXTARM"
    assert textos["(ESCALA 1:25)"] == textos["4 N1 ø 6.3 C/15 C=272"] == "TEXTARM"
    assert sum(1 for e in ms if e.dxftype() == "CIRCLE" and e.dxf.layer == "LINHACOTA") == 16 + 12
    assert any(e.dxf.layer == "INDICACAO" for e in ms if e.dxftype() == "LINE")
