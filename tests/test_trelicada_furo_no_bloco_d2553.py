"""VI.11e3f (D-2553 e D-2554, 22/12/2026): vigota da treliçada cortada por um furo e o total do peso próprio, como o TQS.

Achado no .GRE do Piso 2 do modelo de lajes especiais (só no material privado): quando os blocos vão até a borda do
furo, a vigota termina no MEIO do último bloco, não na borda, e o vão do furo não recebe barra transversal. O peso
próprio das barras fecha 1,01 × (volume da laje entre as faces das vigas, blocos e furos descontados).

Caso à mão: o da `test_grelha_trelicada_macico_vi3d` (treliçada 3,00 × 2,40 m, h = 0,16, faces das vigas em x 0,10 e
2,90, y 0,10 e 2,30; blocos de 0,60 em x: 0,10–0,70, 0,70–1,30, 1,30–1,90, 1,90–2,50; fileiras y 0,26–0,59, 0,68–1,01,
1,10–1,43 e 1,52–1,85; vigotas em y 0,635, 1,055 e 1,475), com um furo de x 0,70 a 1,30 e y 0,68 a 1,43 no lugar dos
dois blocos do meio. A vigota de y 1,055 é cortada: a ponta esquerda vai ao meio do bloco 0,10–0,70 = 0,40 e a direita
ao meio do bloco 1,30–1,90 = 1,60. As vigotas de y 0,635 e 1,475 passam ao lado do furo e ficam inteiras.
"""
import dataclasses
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.lajes import trelicada as tl
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_bordas_s5d5 import FILEIRAS, _caso
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pontos

FURO = [(0.70, 0.68), (1.30, 0.68), (1.30, 1.43), (0.70, 1.43)]


class C:
    def __init__(self, x0, x1, y0, y1, girar=False):
        self.contorno = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
        if girar:
            self.contorno = tuple((y, x) for x, y in self.contorno)


def _blocos(girar=False):
    return [C(x0, x0 + 0.60, a, b, girar) for i, (a, b) in enumerate(FILEIRAS) for x0 in (0.10, 0.70, 1.30, 1.90)
            if not (i in (1, 2) and x0 == 0.70)]


def _laje_com_furo(abertura=False, **criterios):
    proj, ed, cob, laje = _caso()
    forma = dataclasses.replace(laje.nervura.forma, comprimento=0.60)
    vazios = [el.VazioLaje((x, round((a + b) / 2, 6))) for i, (a, b) in enumerate(FILEIRAS)
              for x in (0.40, 1.00, 1.60, 2.20) if not (i in (1, 2) and x == 1.00)]
    laje.nervura = dataclasses.replace(laje.nervura, forma=forma, vazios=vazios)
    if abertura:
        cob.aberturas.append(el.Abertura("A1", laje_id=laje.id, contorno=FURO, tipo="Furo em laje"))
    else:
        laje.furos = [FURO]
    for k, v in criterios.items():
        proj.criterios.append(Criterio(k, v, "edifício", ed.id))
    return proj, ed, cob, laje


def _pontas(s, y):
    """Trechos contínuos (x0, x1) das barras de laje em x na linha y."""
    trechos = sorted(tuple(sorted((a[0], b[0]))) for bb in _de_tipo(s, "grelha_laje") if _direcao(s, bb) == "x"
                     for a, b in [_pontos(s, bb)] if abs(a[1] - y) < 1e-6)
    juntos = []
    for a, b in trechos:
        if juntos and a - juntos[-1][1] < 1e-6:
            juntos[-1][1] = b
        else:
            juntos.append([a, b])
    return juntos


@pytest.mark.parametrize("direcao", ["x", "y"])
def test_regra_pura_pontas_e_recuo(direcao):
    furo = FURO if direcao == "x" else [(y, x) for x, y in FURO]
    pontas = tl.pontas_nos_furos(_blocos(direcao == "y"), direcao, [furo])
    assert sorted((round(p[0], 6), p[1], round(p[2], 6)) for p in pontas) == [(0.70, 1, 0.40), (0.70, 1, 0.40),
                                                                             (1.30, -1, 1.60), (1.30, -1, 1.60)]
    novos = tl.recuar_ate_o_bloco(1.055, [(0.0, 0.70), (1.30, 3.0)], pontas)
    assert [v for t in novos for v in t] == pytest.approx([0.0, 0.40, 1.60, 3.0])


def test_regra_pura_so_com_bloco_dos_dois_lados():
    pontas = tl.pontas_nos_furos(_blocos(), "x", [FURO])
    # vigota de y 0,635: abaixo dela o bloco (fileira 1) não termina no furo → a ponta não anda
    assert tl.recuar_ate_o_bloco(0.635, [(0.0, 0.70)], pontas) == [(0.0, 0.70)]
    # blocos dos dois lados com meios diferentes (0,40 e 0,50): não medido, fica na borda
    desiguais = [C(0.10, 0.70, 0.68, 1.01), C(0.30, 0.70, 1.10, 1.43)]
    assert tl.recuar_ate_o_bloco(1.055, [(0.0, 0.70)], tl.pontas_nos_furos(desiguais, "x", [FURO])) == [(0.0, 0.70)]
    # bloco que para antes do furo (maciço em volta): a barra vai até a borda
    antes = [C(0.0, 0.60, 0.68, 1.01), C(0.0, 0.60, 1.10, 1.43)]
    assert tl.pontas_nos_furos(antes, "x", [FURO]) == []


def test_regra_pura_travamento_do_vao_do_furo():
    pontas = tl.pontas_nos_furos(_blocos(), "x", [FURO])
    no_furo = (1.0, 0.60, (0.635, 1.055))
    de_viga_a_viga, fora, maior = (1.0, 0.10, None), (2.7, 0.40, (0.635, 1.055)), (1.1, 0.80, (0.635, 1.055))
    assert tl.travamentos_fora_dos_furos([no_furo, de_viga_a_viga, fora, maior], pontas) == [de_viga_a_viga, fora, maior]


def test_travamento_que_alcanca_fileira_nao_cortada_fica():
    """Revisão: furo só na fileira 2 (y 0,68–1,01) e bloco faltando na fileira 3, que é maciça: a barra da fileira 3
    (entre as vigotas de y 1,055 e 1,475) fica, e a que atravessa as duas fileiras também."""
    furo = [(0.70, 0.68), (1.30, 0.68), (1.30, 1.01), (0.70, 1.01)]
    pontas = tl.pontas_nos_furos(_blocos(), "x", [furo])
    na_2, na_3, nas_duas = (1.0, 0.60, (0.635, 1.055)), (1.0, 0.60, (1.055, 1.475)), (1.0, 0.60, (0.635, 1.475))
    assert tl.travamentos_fora_dos_furos([na_2, na_3, nas_duas], pontas) == [na_3, nas_duas]
    # na grelha: há barra transversal no maciço da fileira 3
    proj, ed, cob, laje = _laje_com_furo()
    laje.furos = [furo]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert any(_direcao(s, b) == "y" and abs(_pontos(s, b)[0][0] - 1.0) < 1e-6
               and min(p[1] for p in _pontos(s, b)) < 1.26 < max(p[1] for p in _pontos(s, b))
               for b in _de_tipo(s, "grelha_laje"))


@pytest.mark.parametrize("abertura", [False, True])
def test_grelha_a_vigota_para_no_meio_do_bloco(abertura):
    proj, ed, cob, _laje = _laje_com_furo(abertura)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    esq, dir_ = _pontas(s, 1.055)
    assert esq[1] == pytest.approx(0.40, abs=1e-6)
    assert dir_[0] == pytest.approx(1.60, abs=1e-6)
    for y in (0.635, 1.475):
        assert len(_pontas(s, y)) == 1


def test_grelha_criterio_desligado_vai_ate_a_borda_do_furo():
    proj, ed, cob, _laje = _laje_com_furo(grelha_trelicada_furo_no_bloco=0.0)
    s = _gerar(proj, ed, cob)
    esq, dir_ = _pontas(s, 1.055)
    assert esq[1] == pytest.approx(0.70, abs=1e-6)
    assert dir_[0] == pytest.approx(1.30, abs=1e-6)


# ---- D-2554: o total do peso próprio
def _pp_da_grelha(s):
    barras = {b.id: b for b in s.barras}
    total = 0.0
    for c in s.cargas:
        if c.caso == "PP" and barras[c.barra_id].tipo == "grelha_laje":
            total += -c.q[2] * math.dist(*_pontos(s, barras[c.barra_id]))
    return total


def _carregada(**criterios):
    proj, ed, cob, laje = _laje_com_furo(**criterios)
    laje.nervura.peso_enchimento = 1.0
    return cg.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)


def test_pp_total_1_01_do_volume_da_laje():
    """À mão: A entre as faces = 2,80 · 2,20 − furo 0,60 · 0,75 = 5,71 m²; 14 blocos de 0,60 × 0,12 × (0,30 + 0,33) / 2
    = 0,02268 m³ → 0,31752 m³; concreto 5,71 · 0,16 − 0,31752 = 0,59608 m³; PP = 1,01 · (25 · 0,59608 + 1,0 · 0,31752)
    = 1,01 · 15,21952 = 15,371715 kN."""
    assert 1.01 * (25 * (5.71 * 0.16 - 0.31752) + 0.31752) == pytest.approx(15.371715, rel=1e-6)
    assert _pp_da_grelha(_carregada()) == pytest.approx(15.371715, rel=1e-6)
    # o modelo da ponta no furo não muda o total
    assert _pp_da_grelha(_carregada(grelha_trelicada_furo_no_bloco=0.0)) == pytest.approx(15.371715, rel=1e-6)


def test_pp_fator_unico_nas_barras():
    com, sem = ({(c.barra_id, i): c.q[2] for i, c in enumerate(_carga_pp(s))}
                for s in (_carregada(), _carregada(grelha_pp_trelicada_total_tqs=False)))
    razoes = [a / b for a, b in zip(com.values(), sem.values())]
    assert len(razoes) > 10 and max(razoes) == pytest.approx(min(razoes), rel=1e-9)
    assert razoes[0] == pytest.approx(15.371715 / _pp_da_grelha(_carregada(grelha_pp_trelicada_total_tqs=False)), rel=1e-6)


def _carga_pp(s):
    barras = {b.id: b for b in s.barras}
    return [c for c in s.cargas if c.caso == "PP" and barras[c.barra_id].tipo == "grelha_laje"]


@pytest.mark.parametrize("chave,padrao", [("grelha_trelicada_furo_no_bloco", 1.0),
                                          ("grelha_trelicada_sobra_no_furo", 1.0),
                                          ("grelha_pp_trelicada_total_tqs", True)])
def test_criterios_no_catalogo(chave, padrao):
    from estructo import criterios as cr
    assert cr.valor_efetivo(chave, [], "NBR 6118:2023").valor == padrao


# D-2559 (VI.11e3h, 23/12/2026): a borda lateral do furo dentro da vigota. Vigota de y 0,635 (0,59 a 0,68), furo a partir de y 0,605:
# sobra 1,5 cm dela. Só a fileira 2 tem o bloco cortado; a fileira 1 passa inteira ao lado do furo.
FURO_DE_UM_LADO = [(0.70, 0.605), (1.30, 0.605), (1.30, 1.43), (0.70, 1.43)]


@pytest.mark.parametrize("espelho", [False, True])
def test_vigota_cortada_de_um_lado_so_para_no_meio_do_bloco(espelho):
    def v(y):
        return 2.11 - y if espelho else y                            # espelha a planta: o bloco cortado fica do outro lado
    blocos = [C(q.contorno[0][0], q.contorno[1][0], *sorted((v(q.contorno[0][1]), v(q.contorno[2][1])))) for q in _blocos()]
    pontas = tl.pontas_nos_furos(blocos, "x", [[(x, v(y)) for x, y in FURO_DE_UM_LADO]])
    novos = tl.recuar_ate_o_bloco(v(0.635), [(0.0, 0.70), (1.30, 3.0)], pontas)
    assert [q for t in novos for q in t] == pytest.approx([0.0, 0.40, 1.60, 3.0])


def test_vigota_inteira_no_furo_com_um_bloco_so_fica_na_borda():
    """O furo que passa da vigota e entra na fileira 1 sem encostar num bloco dela (maciço ao lado): caso não medido."""
    furo = [(0.70, 0.45), (1.30, 0.45), (1.30, 1.43), (0.70, 1.43)]
    sem_o_bloco_1 = [c for c in _blocos() if c.contorno[0][1] > 0.6]
    pontas = tl.pontas_nos_furos(sem_o_bloco_1, "x", [furo])
    assert tl.recuar_ate_o_bloco(0.635, [(0.0, 0.70)], pontas) == [(0.0, 0.70)]


def test_grelha_com_a_vigota_cortada_de_um_lado_so():
    proj, ed, cob, laje = _laje_com_furo(grelha_trelicada_sobra_no_furo=0.0)      # com 1: test_trelicada_sobra_no_furo_d2631
    laje.furos = [FURO_DE_UM_LADO]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    (_a, fim), (ini, _b) = _pontas(s, 0.635)
    assert (fim, ini) == pytest.approx((0.40, 1.60))
