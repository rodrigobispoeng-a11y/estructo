"""VI.11e6c (D-2739): a malha da laje maciça no bordo livre e junto do pilar sem viga, como o FOR0003M.GRE do
EST-OP-LAJES-PUN (TQS V26, `tools/obra_padrao_puncao_tqs.py`, Piso 1): laje de (0; 0) a (18; 10), sem vigas, malha de 35 cm.
As coordenadas dos testes são as do .GRE."""
from __future__ import annotations

import pytest

from estructo.analitico import grelha
from estructo.modelo import elementos as el
from tests import test_grelha_g11_canto_lp9 as lp9
from tools import obra_padrao_puncao_tqs as obra


def _laje(snap):
    nos = {n.id: n for n in snap.nos}
    return [(b, nos[b.no_i], nos[b.no_j]) for b in snap.barras if b.tipo == "grelha_laje"]


@pytest.fixture(scope="module")
def piso_1():
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    return _laje(grelha.gerar(proj, ed, next(p.id for p in ed.pavimentos if p.nome == "Piso 1")))


def test_nenhuma_barra_solta_no_piso_1():
    """Revisão de 24/12: o toco de 2 cm entre o bordo e o P3 circular ficava solto da laje (K6-DESCONEXO)."""
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    s = grelha.gerar(proj, ed, next(p.id for p in ed.pavimentos if p.nome == "Piso 1"))
    pai = {n.id: n.id for n in s.nos}

    def raiz(n):
        while pai[n] != n:
            n = pai[n]
        return n
    for b in s.barras:
        pai[raiz(b.no_i)] = raiz(b.no_j)
    assert len({raiz(n) for b in s.barras for n in (b.no_i, b.no_j)}) == 1


def test_a_laje_sobre_base_elastica_fica_com_a_malha_dela():
    """D-2817: o critério do bordo livre não muda nada na laje sobre o solo."""
    from estructo.modelo import Criterio
    contas = []
    for valor in (1.0, 0.0):
        proj = obra.projeto_puncao()
        ed = proj.edificios[0]
        piso = next(p for p in ed.pavimentos if p.nome == "Piso 1")
        piso.lajes[0].base_elastica_kv = 20000.0
        proj.criterios.append(Criterio("grelha_bordo_livre_tqs", valor, "edifício", ed.id))
        contas.append(sorted((round(i.x, 4), round(i.y, 4), round(j.x, 4), round(j.y, 4))
                             for _b, i, j in _laje(grelha.gerar(proj, ed, piso.id))))
    assert contas[0] == contas[1]


def _linha(barras, eixo, c):
    """Trechos da linha, de ponta a ponta, na outra coordenada."""
    outro = "y" if eixo == "x" else "x"
    t = sorted(sorted((getattr(i, outro), getattr(j, outro))) for _b, i, j in barras
               if abs(getattr(i, eixo) - c) < 1e-6 and abs(getattr(j, eixo) - c) < 1e-6)
    unidos = []
    for a, b in t:
        if unidos and a <= unidos[-1][1] + 1e-6:
            unidos[-1][1] = max(b, unidos[-1][1])
        else:
            unidos.append([a, b])
    return [tuple(round(v, 3) for v in u) for u in unidos]


def test_nao_ha_barra_sobre_o_bordo_livre(piso_1):
    assert _linha(piso_1, "x", 0.0) == [] and _linha(piso_1, "y", 0.0) == []


def test_uma_linha_que_chega_ao_pilar_dispensa_a_extra(piso_1):
    """P8 30 × 60 em (17,85; 5,00): x = 17,85 já é linha da malha (51 × 0,35), e não há a extra y = 5,00."""
    assert _linha(piso_1, "y", 5.0) == []


def test_a_linha_sobre_a_face_do_pilar_no_bordo_para_nele(piso_1):
    """P12 40 × 40 em (17,30; 9,80), faceado no bordo de cima: a linha x = 17,50 corre sobre a face e acaba em y = 9,60."""
    assert max(b for _a, b in _linha(piso_1, "x", 17.5)) == pytest.approx(9.60)


def test_a_divisa_com_outra_laje_nao_e_bordo_livre():
    proj, ed, cob = lp9.caso()
    a = cob.lajes[0]
    a.contorno = [(-0.5, -0.5), (6.3, -0.5), (6.3, 5.1), (-0.5, 5.1)]
    so_uma = _linha(_laje(grelha.gerar(proj, ed, cob.id)), "x", 6.3)
    cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(6.3, -0.5), (12.5, -0.5), (12.5, 5.1), (6.3, 5.1)],
                             espessura=0.20))
    assert so_uma == [] and _linha(_laje(grelha.gerar(proj, ed, cob.id)), "x", 6.3) != []


def test_o_bordo_que_corta_o_pilar_guarda_a_barra():
    """Pilar com parte fora da laje não foi medido: a linha do bordo fica, senão ele poderia perder a laje."""
    proj, ed, cob = lp9.caso()
    cob.lajes[0].contorno = [(0.0, 0.0), (12.0, 0.0), (12.0, 5.0), (0.0, 5.0)]
    s = grelha.gerar(proj, ed, cob.id)
    assert _linha(_laje(s), "x", 0.0) and _linha(_laje(s), "y", 0.0)
    assert not s.erros and not [d for d in s.diagnosticos if d.codigo == "K3-G11-SEM-REGRA"]


def test_o_canto_do_pilar_com_as_duas_linhas_sobre_as_faces_tem_a_mola():
    """P6 do caso da LP.9: as linhas x = 11,90 e y = 4,90 correm sobre duas faces e param no canto (11,90; 4,90). As duas
    molas somam nele (D-2232); o trecho da malha dentro do pilar não conta como barra que chega."""
    proj, ed, cob = lp9.caso()
    s = grelha.gerar(proj, ed, cob.id)
    assert not [d for d in s.diagnosticos if d.codigo == "K3-G11-SEM-REGRA"]
    no = next(n for n in s.nos if (round(n.x, 3), round(n.y, 3)) == (11.9, 4.9))
    v = next(v for v in s.vinculos if v.no == no.id)
    assert v.mola_regra.coeficientes and len(v.mola_regra.medidas_g11) == 2
