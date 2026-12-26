"""AS.9u8: a torção da viga com quebra em planta na borda dos vãos (D-4046).

Oráculo do canto a 90°: tubo com trechos L1 e L2 ortogonais, pontas que seguram a descida e o giro e deixam a inclinação livre, torque T0 a `a` da ponta do trecho 1. O apoio
sobe com R; por equilíbrio, a torção da ponta 1 é T0 − R·L2, a do trecho 2 é R·L1 e os momentos no canto são R·L1 e R·L2. A redundante R sai do mínimo da energia."""
import math

import numpy as np
import pytest

from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_com_quebra as tq
from estructo.aco.barras import NaoPrevisto
from estructo.aco.secoes import secao
from tests.test_aberturas_piso_as9s import _cantos
from tests.test_forca_na_borda_dos_vaos_as9u6 import GUARDA, _k, _piso, _razao
from tests.test_ligacao_requadro_as9u import _verificador

TUBO, W = secao("TQ 200 × 8,00"), secao("W 410 × 38,8")
PONTAS = [(0.0, tb.PRESO), (6.0, tb.PRESO)]
QUEBRADA = [(0.0, 0.0), (0.0, 3.8), (-0.7, 4.4), (0.0, 5.0)]


def _canto(l1: float, l2: float, a: float, t0: float) -> float:
    """kN: a reação R, com ∂U/∂R = 0."""
    ei, gj = 1e3 * tb.E * TUBO.ix, 1e3 * tb.G * TUBO.j
    return l2 * t0 * a / gj / ((l1 ** 3 + l2 ** 3) / 3 / ei + (l2 ** 2 * l1 + l1 ** 2 * l2) / gj)


@pytest.mark.parametrize(("l1", "a"), [(4.0, 3.0), (2.0, 1.0), (3.0, 3.0)])
def test_no_canto_a_torcao_de_um_trecho_e_flexao_do_outro(monkeypatch, l1, a):
    l2, t0 = 6.0 - l1, 10.0
    r = _canto(l1, l2, a, t0)
    x = [a / 2, (l1 + 6.0) / 2, l1]
    # só o empenamento fica incerto: no tubo ele entra com 3 cm de alcance, que enrijece os trechos em até 1 %
    monkeypatch.setattr(tq, "_vinculos", lambda n, nos, salto: ({4 * no + g for no in nos for g in (0, 2)}, [3, 4 * n - 1], set()))
    for angulo in (math.pi / 2, -math.pi / 2):
        _b, t, _w, giro, m = tq.esforcos(TUBO, 6.0, [(l1, angulo)], [(a, t0)], PONTAS, x)
        assert (t[0], t[1]) == pytest.approx((t0 - r * l2, r * l1), rel=1e-2)
        assert (m[0], m[1], m[2]) == pytest.approx((r * a / 2, r * l2 / 2, r * max(l1, l2)), rel=1e-2)
        assert giro[0] == pytest.approx((t0 - r * l2) * a / 2 / (1e3 * tb.G * TUBO.j), rel=2e-2)


def test_sem_saber_dos_vinculos_o_canto_nunca_fica_abaixo():
    r = _canto(4.0, 2.0, 3.0, 10.0)
    _b, t, _w, _g, m = tq.esforcos(TUBO, 6.0, [(4.0, math.pi / 2)], [(3.0, 10.0)], PONTAS, [1.5, 5.0, 4.0])
    assert t[0] >= 0.999 * (10.0 - 2.0 * r) and t[1] >= 0.999 * 4.0 * r and m[2] >= 0.999 * 4.0 * r


def test_o_pilar_na_quebra_separa_os_trechos():
    """Com o giro preso na quebra, vale o pior entre cada trecho sozinho e a barra como se fosse reta."""
    x, nos, torques = np.array([1.0, 2.0, 4.0]), [(0.0, tb.PRESO), (3.0, tb.PRESO), (6.0, tb.PRESO)], [(2.0, 5.0)]
    q = tq.esforcos(W, 6.0, [(3.0, 0.8)], torques, nos, x)
    reta = np.array(tb.empenamento(W, 6.0, torques, nos, x, 1e-9))
    trecho = np.array(tb.empenamento(W, 3.0, torques, nos[:2], x[:2], 1e-9))
    assert q[:4, :2] == pytest.approx(np.maximum(reta[:, :2], trecho), rel=1e-3) and q[:4, 2] == pytest.approx(reta[:, 2], rel=1e-3)
    assert q[4] == pytest.approx(np.zeros(3), abs=1e-6)


def test_a_reta_e_a_de_antes():
    x, nos = np.linspace(0.0, 6.0, 7), [*PONTAS, (2.5, tb.TALVEZ)]
    q = tq.esforcos(W, 6.0, [], [(3.5, 2.0)], nos, x)
    assert q[:4] == pytest.approx(np.array(tb.empenamento(W, 6.0, [(3.5, 2.0)], nos, x, 1e-9)), rel=1e-3)


def test_sem_nada_que_segure_sai_com_o_motivo():
    with pytest.raises(NaoPrevisto, match="nada segura"):
        tq.esforcos(W, 6.0, [(3.0, 0.5)], [(2.0, 1.0)], [(1.0, tb.TALVEZ)], [3.0])


@pytest.mark.parametrize("nos", [[(0.0, tb.PRESO)], [(0.0, tb.PRESO), (6.0, tb.TALVEZ)], [(0.0, tb.TALVEZ), (6.0, tb.TALVEZ)]])
def test_balanco_e_viga_apoiada_em_vigas(nos):
    """O torque passa pelo começo, inteiro ou não, e o resultado é finito. No balanço é estática: T0 até ele e nada depois."""
    q = tq.esforcos(TUBO, 6.0, [(4.0, math.pi / 2)], [(3.0, 10.0)], nos, [1.5, 5.0])
    assert np.isfinite(q).all() and q[1, 0] <= 10.0 * 6.0
    if len(nos) == 1:
        assert q[1] == pytest.approx([10.0, 0.0], abs=1e-3) and q[4] == pytest.approx([0.0, 0.0], abs=1e-3)


# --- o eixo -----------------------------------------------------------------------------------------------------------
def _eixo(pontos):
    pontos = [(*p, 6.0) for p in pontos]
    return tq.Eixo([(i, i + 1, a, b, math.dist(a, b)) for i, (a, b) in enumerate(zip(pontos, pontos[1:]))], lambda a, b: a == b)


def test_a_abscissa_corre_pelos_trechos():
    e = _eixo([(0.0, 0.0), (0.0, 3.0), (4.0, 3.0)])
    assert e.comprimento == pytest.approx(7.0) and e.quebras == [(pytest.approx(3.0), pytest.approx(-math.pi / 2))]
    assert (e.posicao((0.0, 1.0, 9.0)), e.posicao((2.5, 3.0, 0.0))) == pytest.approx((1.0, 5.5))
    assert len(e.rumos_em(3.0)) == 2 and len(e.rumos_em(2.0)) == 1


def test_a_viga_que_volta_sobre_si_sai_com_o_motivo():
    with pytest.raises(NaoPrevisto, match="volta sobre si"):
        tq.Eixo([(0, 1, (0, 0, 0), (0, 3, 0), 3.0), (2, 3, (4, 1, 0), (4, 3, 0), 2.0)], lambda a, b: a == b)


def test_andar_e_girar_com_as_pontas_nao_e_flecha():
    e, x = _eixo([(0.0, 0.0), (0.0, 3.0), (4.0, 3.0)]), np.array([0.0, 1.5, 3.0, 5.0, 7.0])
    planta = np.array([(0.0, 0.0), (0.0, 1.5), (0.0, 3.0), (2.0, 3.0), (4.0, 3.0)])
    rigido = np.column_stack([0.01 - 0.002 * planta[:, 1], -0.02 + 0.002 * planta[:, 0], np.full(5, 0.05)])
    assert e.de_lado(rigido, x) == pytest.approx(np.zeros(5), abs=1e-12)
    rigido[1, 0] += 0.004                                    # de través no primeiro trecho
    rigido[3, 0] += 0.007                                    # ao longo do segundo
    assert np.abs(e.de_lado(rigido, x)) == pytest.approx([0, 0.004, 0, 0, 0], abs=1e-12)
    assert np.abs(e.de_lado(np.array([(0.0, 0.0, 0.0), (0.001, 0, 0), (0.002, 0, 0), (0, 0.003, 0), (0, 0.004, 0)]), x, "j")) == pytest.approx([0, 0.001, 0.002, 0.003, 0.004])


# --- no edifício ------------------------------------------------------------------------------------------------------
def _obra(perfil: str, pontos=None):
    p, e, _a = _piso(_cantos(0.0, 2.0, 1.5, 3.5), **GUARDA)
    v1 = next(v for q in e.pavimentos for v in q.vigas if v.nome == "V1")
    v1.perfil = perfil
    if pontos:
        v1.pontos = pontos
    v = _verificador(p, e)
    return v, _k(v, v1.id)


def test_a_viga_com_quebra_e_verificada():
    v, k = _obra("TQ 200 × 8,00", QUEBRADA)
    r = v.peca(k)
    assert not r.motivo and r.ok
    p, x = v.pecas[k], v._estacoes[k][1]
    calha, _notas = v._da_calha(k, p, v._com(k, p.perfil)[1])
    # a das cargas, que o pórtico dá, mais a da força no corrimão com os vínculos incertos
    assert calha.de == (tq.DA_QUEBRA, "da força horizontal na borda do vão")
    assert calha.direta[1] == pytest.approx(np.abs(v._esforcos(k)[..., 3]) + v.na_borda.direta(k, p, x)[1])
    assert {"Flecha de lado", "Movimento no alto da borda"} <= {q.nome for q in r.verificacoes}


def test_o_perfil_aberto_com_quebra_reprova_e_diz_por_que():
    v, k = _obra("W 410 × 38,8", QUEBRADA)
    r = v.peca(k)
    a_mais = v.na_borda.momento_da_quebra(k, v.pecas[k])
    assert not r.motivo and _razao(r, "Torção com flexão") > 1.0 and a_mais > 0.0
    mx = next(q for q in r.verificacoes if q.nome == "Flexão no plano da alma (Mx)")
    assert [(s.valor, s.item) for s in mx.passos if "quebra" in s.simbolo] == [(pytest.approx(a_mais), "D-4046")]


def test_a_quebra_no_infimo_da_a_da_viga_reta():
    """Com 6 cm de desvio a conta muda para a da quebra, e a flecha de lado continua a da reta."""
    (v, k), (r, j) = _obra("TQ 200 × 8,00"), _obra("TQ 200 × 8,00", [(0.0, 0.0), (0.0, 3.8), (-0.06, 4.4), (0.0, 5.0)])
    reta, quebrada = (x.na_borda._flecha_de_lado(i)[0].max() for x, i in ((v, k), (r, j)))
    assert quebrada == pytest.approx(reta, rel=0.05)


def test_sem_borda_a_quebra_tambem_torce_com_as_cargas():
    """Viga em V de 2 trechos, carga de um lado só das pontas: a torção do pórtico, que a viga reta não tem, passa a contar."""
    p, e, _a = _piso(_cantos(0.0, 2.0, 1.5, 3.5))
    v1 = next(v for q in e.pavimentos for v in q.vigas if v.nome == "V1")
    v1.perfil, v1.pontos = "W 410 × 38,8", QUEBRADA
    v = _verificador(p, e)
    k = _k(v, v1.id)
    t, s = np.abs(v._esforcos(k)[..., 3]).max(), W
    r = v.peca(k)
    q = next(q for q in r.verificacoes if q.nome == "Torção com flexão")
    a = math.sqrt(tb.E * s.cw / (tb.G * s.j))
    assert t > 0.05 and not v.na_borda
    bimomento = next(x.valor for x in q.passos if x.simbolo == "bimomento da quebra em planta")
    assert 0.0 < bimomento <= a * t * 1.0001
    assert q.ok or any("quebra em planta torce" in n for n in r.avisos)


def test_a_viga_reta_nao_tem_torcao_das_cargas():
    v, k = _obra("TQ 200 × 8,00")
    assert v._da_calha(k, v.pecas[k], None)[0].de == ("da força horizontal na borda do vão",)
