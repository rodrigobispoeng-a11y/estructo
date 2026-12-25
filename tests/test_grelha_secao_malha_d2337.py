"""VI.11z13 (D-2337): seção de toda barra de laje maciça com b = espaçamento da malha, como o TQS V26.

Oráculo (medido nos FOR*M.GRE do TQS V26, leitura do bloco SECOES/BARRAS; arquivos só no pacote privado):
- obra-padrão EST-OBRA-PADRAO: Tipo 3858 barras de laje maciça (seções 16 e 17), Transição 3560, Cobertura 3816,
  todas com b = 0,35 (o «Espacamento vertical de malha» de 35 cm do LAJEPLAN.DAT), também junto dos pilares, das
  vigas e do bordo;
- EST-CT-D4-P2 Piso 1 (3401 barras) e Piso 3 (2908) e EST-TESTE-VALIDACAO Tipo (3826): todas b = 0,35.
O Eng. Rodrigo confirmou em 15/12/2026 que o b vem do critério de malha do TQS. Antes, o Estructo dava a meia largura do
lado sem viga pela distância ao bordo ou à paralela (D-1085): 95 barras do Tipo da obra-padrão com 0,25 a 0,50.

Casos à mão (laje 4,0 × 2,5 entre vigas de 0,20, faces a 0,10 dos eixos, malha de 0,35 a partir da origem):
1. P3 de 60 × 60 no canto (4,0; 2,5), saindo 0,20 das faces das vigas (x de 3,70 a 4,30, y de 2,20 a 2,80):
   - linha y = 2,10, barras com o meio entre x = 3,85 e 4,0: acima a face do P3 a 0,10, abaixo a paralela y = 1,75 a
     0,35. D-1085 (critério 0): 0,10 + 0,35/2 = 0,275; D-2337: 0,35;
   - linha x = 3,50, barras de y = 2,40 a 2,50 (dentro da faixa da V2): à direita o P3 a 0,20 (x = 3,70), à esquerda
     a paralela x = 3,15. D-1085: 0,20 + 0,175 = 0,375; D-2337: 0,35.
2. Bordo livre (sem a V2, y = 2,5): a linha y = 2,45 fica a 0,05 do bordo: 0,05 + 0,175 = 0,225 nos dois critérios
   (hipótese da D-2337: nenhum .GRE do TQS V26 conferido tem laje maciça com bordo livre; fica o corte da D-1085).
A carga (D-2324) segue o b da seção com fator único por laje: a soma das cargas das barras não muda.
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio
from test_grelha_pavimento import _caso, _pilar

E_SPACO = 0.35


def _modelo(ligado, vigas=("V1", "V2", "V3", "V4")):
    proj, ed, cob, _laje = _caso(espacamento=E_SPACO, vigas=vigas, pilares=False)
    fund = ed.pavimentos[0]
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund, **({"b": 0.60, "h": 0.60} if i == 3 else {}))
    proj.criterios.append(Criterio("grelha_largura_faixa_malha", 1.0, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_largura_secao_malha", 1.0 if ligado else 0.0, "edifício", ed.id))
    return proj, ed, cob


def _b(s, b):
    return dict(next(x for x in s.secoes if x.id == b.secao_id).dimensoes)["b"]


def _fora_da_malha(s):
    """{(b, meio da barra)} das barras de laje com b diferente do espaçamento."""
    fora = set()
    for b in s.barras:
        if b.tipo == "grelha_laje" and abs(_b(s, b) - E_SPACO) > 1e-9:
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            fora.add((round(_b(s, b), 6), round((ni.x + nj.x) / 2, 3), round((ni.y + nj.y) / 2, 3)))
    return fora


def test_junto_do_pilar_toda_barra_com_o_espacamento():
    proj, ed, cob = _modelo(True)
    s = grelha.gerar(proj, ed, cob.id, 1)
    assert s.erros == []
    assert _fora_da_malha(s) == set()
    for b in s.barras:
        if b.tipo == "grelha_laje":
            sec = next(x for x in s.secoes if x.id == b.secao_id)
            assert sec.iy == pytest.approx(E_SPACO * 0.12 ** 3 / 12, rel=1e-9)


def test_junto_do_pilar_antes_da_d2337():
    proj, ed, cob = _modelo(False)
    s = grelha.gerar(proj, ed, cob.id, 1)
    fora = _fora_da_malha(s)
    assert {round(b, 6) for b, _x, y in fora if abs(y - 2.10) < 1e-6} == {0.275}
    assert {round(b, 6) for b, x, _y in fora if abs(x - 3.50) < 1e-6} == {0.375}
    assert len([1 for b in s.barras if b.tipo == "grelha_laje" and abs(_b(s, b) - E_SPACO) > 1e-9]) == 6


@pytest.mark.parametrize("ligado", [True, False])
@pytest.mark.usefixtures("bordo_livre_antes_d2739")
def test_bordo_livre_corta_como_antes(ligado):
    proj, ed, cob = _modelo(ligado, vigas=("V1", "V3", "V4"))
    s = grelha.gerar(proj, ed, cob.id, 1)
    linha = [b for b in s.barras if b.tipo == "grelha_laje"
             and abs(s.no(b.no_i).y - 2.45) < 1e-6 and abs(s.no(b.no_j).y - 2.45) < 1e-6
             and max(s.no(b.no_i).x, s.no(b.no_j).x) < 3.0]
    assert linha, "a linha y = 2,45 não foi gerada"
    for b in linha:
        assert _b(s, b) == pytest.approx(0.05 + E_SPACO / 2)


def test_bordo_livre_nao_corta_a_secao_como_o_tqs():
    """VI.11e6c: a hipótese da D-2337 foi medida no EST-OP-LAJES-PUN (V26): b = 0,35 também na linha a 5 cm do bordo livre."""
    proj, ed, cob = _modelo(True, vigas=("V1", "V3", "V4"))
    s = grelha.gerar(proj, ed, cob.id, 1)
    linha = [b for b in s.barras if b.tipo == "grelha_laje" and abs(s.no(b.no_i).y - 2.45) < 1e-6
             and abs(s.no(b.no_j).y - 2.45) < 1e-6]
    assert linha and all(_b(s, b) == pytest.approx(E_SPACO) for b in linha)


def test_carga_total_da_laje_nao_muda():
    totais = []
    for ligado in (True, False):
        proj, ed, cob = _modelo(ligado)
        s = grelha.carregada(proj, ed, cob.id, 1, 0)
        barras = {b.id: b for b in s.barras}
        soma = {}
        for c in s.cargas:
            b = barras[c.barra_id]
            if b.tipo != "grelha_laje":
                continue
            comp = math.dist(*[(s.no(n).x, s.no(n).y) for n in (b.no_i, b.no_j)])
            soma[c.caso] = soma.get(c.caso, 0.0) + c.q[2] * comp
        totais.append(soma)
    assert totais[0] and totais[0].keys() == totais[1].keys()
    for caso, v in totais[0].items():
        assert v == pytest.approx(totais[1][caso], rel=1e-9)
