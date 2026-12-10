"""T.10e2: furo em viga com o reforço do «Det. Fk» do desenho do TQS (V122 da OBRA-2, 02-COBERTURA; nada do TQS no
repositório, DWG sintético com os campos e a disposição lidos no desenho real).

No desenho real: na elevação, o furo é um X de 14,2 cm (diagonais de (410,4; 325,4) a (424,6; 339,6)) com «Ver Det. F1»
perto; as faces da viga 14/50 em y = 317,5 e 367,5; à direita, o «Det. F1» com N6 e N7 2 ø8 C=84 (acima e abaixo do
furo, x = 1082, y = 593,6 e 542,4), a cota «15 20 15» e, no «Corte F1», N8 1 ø5 14/25 e N9 2 ø5 14/50, estribos sem
faixa. Tabela do TQS: N6 2 ø8 84, N7 2 ø8 84, N8 1 ø5 77, N9 2 ø5 127.

Oráculo à mão (viga do caso, 20/50, eixo do P1 em x = 0 do desenho):
- furo circular: diâmetro = 14,14 × √2 = 20 cm; centro x = 200 → s = 2,00 m; topo do furo a 50 − (15 + 10) = 25 cm do
  topo da viga (H25); faixa de suspensão 15 (a cota do detalhe);
- N6 acima e N7 abaixo, C = 84 (o reto do TQS); ancoragem (84 − 20)/2 = 32 (a «32» do detalhe real);
- N8 h = 25: banzo de cima (hs = 25; o de baixo, 50 − 25 − 20 = 5); N9 h = 50 = a viga: suspensão;
- C dos estribos pelo Estructo (D-524), com o cobrimento do Estructo (3 cm: o DWG sintético não grava o do desenho):
  N8 ⌈2·(14 + 19) + 2·6,25⌉ = ⌈78,5⌉ = 79; N9 ⌈2·(14 + 44) + 12,5⌉ = ⌈128,5⌉ = 129.
"""
from __future__ import annotations

import math

import pytest
from test_fatia_viga_grelha import caso
from test_tqs_dwg_ferros import _dwg, _ferro, _linha, _texto

from estructo.tqs import armadura_vigas as av
from estructo.tqs.dwg_ferros import ler_dwg_tqs
from estructo.vigas import processamento as pr

pytestmark = pytest.mark.usefixtures("vigas_pela_grelha")

R = 10.0 / math.sqrt(2)


def _desenho(com_caixa=False):
    ferros = [_ferro(1, 0, 2, 1, 10.0, reto=514.0, linhas=((-7.0, 5.0),)),
              _ferro(2, 0, 2, 1, 8.0, reto=514.0, baixo=True, linhas=((-7.0, 60.0),)),  # a de cima (negativa)
              _ferro(3, 2, 34, 1, 5.0, secao=(20.0, 50.0), faixas=((10.0, 490.0, 60.0, 15.0),)),
              _ferro(6, 0, 2, 1, 8.0, reto=84.0, linhas=((1082.0, 593.6),)),
              _ferro(7, 0, 2, 1, 8.0, reto=84.0, linhas=((1082.0, 542.4),)),
              _ferro(8, 2, 1, 1, 5.0, secao=(20.0, 25.0), linhas=((1244.0, 288.0),)),
              _ferro(9, 2, 2, 1, 5.0, secao=(20.0, 50.0), linhas=((1244.0, 88.0),))]
    extras = b"".join([
        _linha(-20.0, 0.0, 520.0, 0.0), _linha(-20.0, 50.0, 520.0, 50.0),            # faces de baixo e de cima
        _linha(510.0, 0.0, 510.0, 50.0),                                              # fim da elevação
        _linha(200 - R, 15 - R, 200 + R, 15 + R), _linha(200 - R, 15 + R, 200 + R, 15 - R),   # o X do furo
        _texto(150.0, 70.0, 5.0, "Ver Det. F1"), _texto(757.5, 659.0, 8.0, "Corte A"),
        _texto(1106.5, 658.0, 8.0, "Det. F1"),
        _texto(1121.0, 510.5, 5.0, "15"), _texto(1156.0, 510.5, 5.0, "20"), _texto(1191.0, 510.5, 5.0, "15"),
        *([_linha(200 - R, 15 - R, 200 + R, 15 - R), _linha(200 - R, 15 + R, 200 + R, 15 + R),
           _linha(200 - R, 15 - R, 200 - R, 15 + R), _linha(200 + R, 15 - R, 200 + R, 15 + R)] if com_caixa else [])])
    return av.dados_da_viga(ler_dwg_tqs(_dwg(ferros, extras)), "00040122.DWG")


def test_furo_da_elevacao_e_pecas_do_detalhe():
    dados = _desenho()
    (f1,) = dados["furos"]
    assert f1["nome"] == "F1" and f1["circular"]
    assert (f1["x"], f1["largura"], f1["topo"], f1["faixa"]) == (pytest.approx(200.0), pytest.approx(20.0),
                                                                pytest.approx(25.0), 15.0)
    assert {f["n"]: f.get("furo") for f in dados["ferros"]} == {1: None, 2: None, 3: None, 6: "F1", 7: "F1", 8: "F1",
                                                               9: "F1"}


def test_x_com_a_caixa_em_volta_e_furo_retangular():
    (f1,) = _desenho(com_caixa=True)["furos"]
    assert not f1["circular"] and f1["largura"] == pytest.approx(2 * R, abs=0.1)


def test_viga_importada_com_o_furo_e_o_reforco_do_tqs():
    proj, ed, ter, v = caso(q=20.0)
    v.armadura_tqs = _desenho()
    avisos = av.criar_furos(ed, ter, v)
    assert len(ter.furos_viga) == 1 and "T.10e2" in avisos[0]
    furo = ter.furos_viga[0]
    assert (furo.formato, furo.posicao, furo.largura, furo.referencia, furo.distancia) == (
        "Circular", pytest.approx(2.0), pytest.approx(0.20), "Topo", pytest.approx(0.25))
    assert av.criar_furos(ed, ter, v) == [] and len(ter.furos_viga) == 1          # não duplica
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    (fa,) = vp.armacao.furos
    assert (fa.s, fa.largura, fa.hs, fa.hi, fa.faixa) == (pytest.approx(2.0), pytest.approx(20.0),
                                                          pytest.approx(25.0), pytest.approx(5.0), 15.0)
    papeis = {vp.armacao.marca(p): (p.papel, p.tipo, p.qtd, p.comprimento) for p in fa.pecas}
    assert papeis == {6: ("sup", "barra", 2, 84), 7: ("inf", "barra", 2, 84), 8: ("sup", "estribo", 1, 79),
                      9: ("suspensao", "estribo", 2, 129)}
    assert next(p for p in fa.pecas if p.papel == "sup" and p.tipo == "barra").ancoragem == pytest.approx(32.0)
    pos = {p.marca for p in vp.armacao.posicoes()}
    assert {1, 3, 6, 7, 8, 9} <= pos


def test_furo_do_tqs_so_com_estribos_de_suspensao_desenha():
    """OBRA-1 02-SUPERIOR (V123 F3 ø10, V126 F4 ø7,5): o «Det. Fk» só com os estribos de suspensão (furo pequeno, sem
    barras nem estribos de banzo); o detalhe caía («'NoneType' object has no attribute 'reto'»)."""
    from estructo.aplicacoes import viga_desenho as vd
    proj, ed, ter, v = caso(q=20.0)
    dados = _desenho()
    dados["ferros"] = [f for f in dados["ferros"] if f["n"] in (1, 3, 9)]
    v.armadura_tqs = dados
    av.criar_furos(ed, ter, v)
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    (fa,) = vp.armacao.furos
    assert [(p.papel, p.tipo) for p in fa.pecas] == [("suspensao", "estribo")]
    doc = vd.documento(vp.dimensionamento, vp.armacao)
    assert any(o.ferro is not None and o.ferro.marca == 9 for o in doc.objetos)


def test_dois_furos_num_texto_so_pela_cota_do_detalhe():
    """OBRA-1 V108 (T.10f): «Ver Det. F1 / F2» para dois X; o F1 é o de ø10 (cota «15 10 15» no Det. F1), À DIREITA do
    F2 de ø5 («15 5 15» no Det. F2): o nome vem da largura da cota, não da ordem. X de 7,07 → ø10; de 3,54 → ø5."""
    r1, r2 = 5.0 / math.sqrt(2), 2.5 / math.sqrt(2)
    ferros = [_ferro(1, 0, 2, 1, 10.0, reto=514.0, linhas=((-7.0, 5.0),)),
              _ferro(13, 0, 2, 1, 8.0, reto=80.0, linhas=((1082.0, 593.6),)),
              _ferro(16, 0, 2, 1, 8.0, reto=77.0, linhas=((1422.0, 593.6),))]
    extras = b"".join([
        _linha(-20.0, 0.0, 520.0, 0.0), _linha(-20.0, 50.0, 520.0, 50.0),
        _linha(157 - r1, 30 - r1, 157 + r1, 30 + r1), _linha(157 - r1, 30 + r1, 157 + r1, 30 - r1),
        _linha(127 - r2, 30 - r2, 127 + r2, 30 + r2), _linha(127 - r2, 30 + r2, 127 + r2, 30 - r2),
        _texto(77.0, 70.0, 5.0, "Ver Det. F1 / F2"), _texto(757.5, 659.0, 8.0, "Corte A"),
        _texto(1106.5, 658.0, 8.0, "Det. F1"),
        _texto(1121.0, 510.5, 5.0, "15"), _texto(1146.0, 510.5, 5.0, "10"), _texto(1171.0, 510.5, 5.0, "15"),
        _texto(1446.5, 658.0, 8.0, "Det. F2"),
        _texto(1461.0, 510.5, 5.0, "15"), _texto(1486.0, 510.5, 5.0, "5"), _texto(1511.0, 510.5, 5.0, "15")])
    dados = av.dados_da_viga(ler_dwg_tqs(_dwg(ferros, extras)), "00040108.DWG")
    assert [(f["nome"], f["x"], f["largura"], f["faixa"]) for f in dados["furos"]] == [
        ("F2", pytest.approx(127.0), pytest.approx(5.0), 15.0), ("F1", pytest.approx(157.0), pytest.approx(10.0), 15.0)]
    assert {f["n"]: f.get("furo") for f in dados["ferros"]} == {1: None, 13: "F1", 16: "F2"}
