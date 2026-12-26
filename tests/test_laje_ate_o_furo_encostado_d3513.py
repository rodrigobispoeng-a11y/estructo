"""D-3513 (VI.11g4): trecho de laje do eixo da viga ao furo encostado nela.

Oráculo: Tipo/FOR0004M.GRE da EST-OP-NUCLEO no TQS V26.8. O poço do elevador começa na face da V5 (eixo y = 6,00, face 6,10) e as linhas
x = 8,05 a 9,80 têm a barra de 6,00 a 6,01 (seção plastificada) e a de 6,01 a 6,10 (seção inteira), com −0,064, −0,018 e −0,027 tf/m de peso
próprio, permanente e variável. As linhas dentro das paredes do P13 não têm."""
from dataclasses import replace

import pytest

from estructo.modelo import Criterio
from tools.obra_padrao_nucleo_tqs import projeto_nucleo

TF = 9.80665
LINHAS = (8.05, 8.4, 8.75, 9.1, 9.45, 9.8)


def _tocos(valor=None, poco=None, viga_dupla=False):
    from estructo.vigas import processamento as vp
    proj = projeto_nucleo()
    ed = proj.edificios[0]
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    if poco is not None:                         # borda de baixo do poço (y) no lugar de 6,10
        furo = next(f for laje in tipo.lajes for f in laje.furos)
        furo[:] = [(x, poco if abs(y - 6.1) < 1e-9 else y) for x, y in furo]
    if viga_dupla:
        tipo.vigas.append(replace(next(v for v in tipo.vigas if v.nome == "V5"), id="v5-de-novo", nome="V50"))
    if valor is not None:
        proj.criterios.append(Criterio("grelha_laje_ate_o_furo_encostado", valor, "edifício", ed.id))
    s = vp.grelha_carregada(proj, ed, tipo.id)
    nos = {k.id: (k.x, k.y) for k in s.nos}
    saida = {}
    for b in s.barras:
        p, q = sorted((nos[b.no_i], nos[b.no_j]), key=lambda a: a[1])
        if b.tipo == "grelha_laje" and abs(p[0] - q[0]) < 1e-6 and 7.95 < p[0] < 10.05 and p[1] > 6.0 - 1e-6 and q[1] < 6.1 + 1e-6:
            chave = round(p[0], 2), round(p[1], 2), round(q[1], 2)
            assert chave not in saida, "barra repetida"
            saida[chave] = (
                b, {c.caso: c.q[2] / TF for c in s.cargas if getattr(c, "barra_id", None) == b.id})
    return saida


def test_barras_e_cargas_do_tqs():
    tocos = _tocos()
    assert sorted(tocos) == sorted((x, a, b) for x in LINHAS for a, b in ((6.0, 6.01), (6.01, 6.1)))
    for _barra, q in tocos.values():             # o projeto lançado tem 25 kN/m³; o TQS, 2,5 tf/m³
        assert [q["PP"] * 2.5 * TF / 25.0, q["Permanente"], q["Variável"]] == pytest.approx([-0.064, -0.018, -0.027], abs=6e-4)
    curta, longa = tocos[8.4, 6.0, 6.01][0], tocos[8.4, 6.01, 6.1][0]
    fi = [dict(b.modificadores)["grelha"][1] for b in (curta, longa)]
    assert fi[0] / fi[1] == pytest.approx(1 / 40)                                          # I/40 na ponta (G12)


def test_criterio_desligado_volta_ao_de_antes():
    assert _tocos(0.0) == {}


def test_furo_a_3_mm_da_face_nao_repete_a_barra():
    """A linha normal da malha já chega ao furo (`barra repetida` em `_tocos`)."""
    assert _tocos(poco=6.103)


@pytest.mark.parametrize("poco", [6.0, 6.03, 6.07])
def test_furo_que_avanca_sob_a_viga_nao_ganha_barra(poco):
    assert _tocos(poco=poco) == {}


def test_duas_vigas_no_mesmo_eixo_uma_barra_so():
    assert len(_tocos(viga_dupla=True)) == 12
