"""MET.25v: a parede do pilar de tubo com a chapa simples em pé soldada nele, sozinha (D-4392), com as contas da NBR 16239, Tabelas 21 e 22, refeitas à mão no próprio teste.

A viga W 310 × 38,7 chega em z = 3,50 m ao pilar de 6 m, por uma chapa de 9,5 mm e 230 mm de altura (h), de A36 (fy 250), com os parafusos fora da face. A ação V = −40 kN, com M = 0 no eixo dos parafusos ou
na ponta da viga, dá na face da parede M = V·e.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_misula_na_alma_met25n import _no
from test_reforco_da_alma_met25g import _conta
from test_soldas_do_modelo_met25b import _verificador_falso

from estructo.aco import parede_do_tubo as pt
from estructo.aplicacoes import chapa_em_pe_no_tubo as ce
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

RETANGULAR, REDONDO = "TR 300 × 200 × 9,50", "TC 323,80 × 12,50"
Y, X = (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)          # o giro do pilar: a viga dá na face de 300 e na de 200
T, FY = 9.5, 250.0                               # a chapa


def _ligar(pilar=RETANGULAR, giro=X, topo=6.0, vigas=((4.0, 0.0),), z=3.5, **v):
    """O pilar em x = 0, y = 50 e as `vigas` (o fim delas, em planta, a contar do pilar), cada uma com a sua chapa simples."""
    g, p, (b,) = _no(giro, misula=lgm.SEM_MISULA, pilar="HP 250 × 62,0")
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p.perfil, p.fim = pilar, (0.0, 50.0, topo)
    g.e.barras_metalicas.remove(b)
    feitas = []
    for k, (dx, dy, *dz) in enumerate(vigas):
        alto = z + (dz[0] if dz else 0.0)
        feitas.append(bm.BarraMetalica(f"V{k}", inicio=(0.0, 50.0, alto), fim=(dx, 50.0 + dy, alto), perfil=b.perfil, funcao="Viga"))
        g.e.barras_metalicas.append(feitas[-1])
        cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.SIMPLES, [p.id, feitas[-1].id], v)))
    return g, p, feitas


def _verificar(g, b, F, M=(0.0, 0.0, 0.0), outras=(), rotulada=True):
    v = _verificador_falso(g, {b.id: (F, M)} | {x.id: ([0.0] * 3, [0.0] * 3) for x in outras}, rotulada)
    x = next(s for s in v.todas_as_soldas() if s.pecas[1] == g.e.chapas_metalicas[0].id or s.pecas[0] == g.e.chapas_metalicas[0].id)
    return v, x


def _h(g) -> float:
    return 1000 * float(np.ptp([q[1] for q in g.e.chapas_metalicas[0].contorno]))


def _braco(g, face: float) -> float:
    """mm, da face do tubo ao meio dos parafusos, ao longo da viga."""
    b = next(x for x in g.e.barras_metalicas if x.nome == "V0")
    u = np.subtract(b.fim, b.inicio)[:2] / math.hypot(*np.subtract(b.fim, b.inicio)[:2])
    return 1000 * float(np.mean([np.subtract(q[:2], (0.0, 50.0)) @ u for q in g.e.parafusos_metalicos[0].lugares])) - face


def _de_lado(N: float, h: float, fy: float, t0: float) -> float:
    """O que os parafusos, na face da chapa que encosta na alma, põem de fora do plano dela: N·t/2, sobre h·fy·t0²/2/γa1."""
    return N * T / 2 / 1000 / (h * fy * t0 ** 2 / 2 / 1.1 / 1e6)


def _tubo(v, p):
    return v.aco(v.prismas[p.id][0])


def _retangular(fy, b0, t0, h, n=0.0):
    """(N, M) de cálculo: 1,1·km·fy·t²/(1 − tch/b)·(2·bch/b + 4·√(1 − tch/b))/γa1 e 0,5·bch·N (Tabela 22, chapa longitudinal)."""
    beta = T / b0
    N = 1.1 * min(1.0, 1.3 * (1 - n)) * fy * t0 ** 2 / (1 - beta) * (2 * h / b0 + 4 * math.sqrt(1 - beta)) / 1.1 / 1000
    return N, 0.5 * h * N / 1000


def _redondo(fy, d0, t0, h, n=0.0):
    """5,5·kp·fy·t²·(1 + 0,25·hch/d0)/γa1 e 0,8·hch·N (Tabela 21)."""
    N = 5.5 * (1 - 0.3 * n - 0.3 * n ** 2) * fy * t0 ** 2 * (1 + 0.25 * h / d0) / 1.1 / 1000
    return N, 0.8 * h * N / 1000


@pytest.mark.parametrize("giro, b0", [(Y, 300.0), (X, 200.0)])
def test_retangular_so_com_a_cortante(giro, b0):
    """M/MRd na flexão, em linha com N/NRd = 0; no corte, 6M/h² de través com V/h e a torção V·t/2 dos parafusos ao lado da chapa, 6·(V·t/2)/h², os três em ângulo reto."""
    g, p, (b,) = _ligar(giro=giro)
    v, x = _verificar(g, b, (0.0, 0.0, -40.0))
    h, fy = _h(g), _tubo(v, p).fy
    M = 40 * _braco(g, {300.0: 100.0, 200.0: 150.0}[b0]) / 1000
    assert M > 1.5
    NRd, MRd = _retangular(fy, b0, 9.5, h)
    c = _conta(x, pt.FLEXAO)
    assert c.rd == pytest.approx(NRd, rel=1e-3) and c.aproveitamento == pytest.approx(M / MRd, rel=2e-3)
    c = _conta(x, pt.PUNCAO)
    assert c.sd == pytest.approx(math.hypot(6 * 1000 * M / h ** 2, 40 / h, 6 * 40 * T / 2 / h ** 2), rel=1e-3)
    assert c.rd == pytest.approx(2 * 9.5 * 0.6 * min(fy / 1.1, _tubo(v, p).fu / 1.35) / 1000, rel=1e-3)


def test_retangular_com_a_normal():
    g, p, (b,) = _ligar(giro=X)
    v, x = _verificar(g, b, (30.0, 0.0, -40.0))
    NRd, MRd = _retangular(_tubo(v, p).fy, 200.0, 9.5, _h(g))
    # o parafuso está no meio da altura da chapa: a normal não dá momento no plano dela
    assert _conta(x, pt.FLEXAO).aproveitamento == pytest.approx(30 / NRd + 40 * _braco(g, 150.0) / 1000 / MRd + _de_lado(30, _h(g), _tubo(v, p).fy, 9.5), rel=2e-3)
    assert x.situacao == sm.ATENDE and ce.SEM_O_TUBO in "; ".join(x.avisos)


@pytest.mark.parametrize("fim", [(4.0, 0.0), (3.0, 2.0), (-1.0, 3.5)])
def test_redondo_em_qualquer_direcao(fim):
    """O momento entra ao quadrado (6.5.2.2): o aproveitamento u resolve N/(u·NRd) + (M/(u·MRd))² = 1."""
    g, p, (b,) = _ligar(REDONDO, vigas=(fim,))
    u = np.array(fim) / math.hypot(*fim)
    v, x = _verificar(g, b, (30.0 * u[0], 30.0 * u[1], -40.0))
    NRd, MRd = _redondo(_tubo(v, p).fy, 323.8, 12.5, _h(g))
    k, m, c = 30 / NRd, 40 * _braco(g, 161.9) / 1000 / MRd, _conta(x, pt.FLEXAO)
    u = c.aproveitamento - _de_lado(30, _h(g), _tubo(v, p).fy, 12.5)
    assert c.rd == pytest.approx(NRd, rel=1e-3) and k / u + (m / u) ** 2 == pytest.approx(1.0, rel=5e-3)
    assert c.item == "NBR 16239, Tab. 21" and x.situacao == sm.ATENDE


@pytest.mark.parametrize("pilar", [RETANGULAR, REDONDO])
def test_a_compressao_do_pilar_enfraquece_a_parede(pilar):
    g, p, (b,) = _ligar(pilar)
    rds = {}
    for N in (0.0, -1500.0, 1500.0):
        class Falsos:
            @staticmethod
            def posicoes(_lidas):
                return ()

            @staticmethod
            def _na_ponta(q, casos=(), N=N):
                eixos = np.array([q.X, q.Y, q.Z])
                F = np.array([0.0, 0.0, (N if q.X[2] > 0 else -N) if q.peca == p.id else -40.0])
                return ["ELU 1"], np.concatenate([eixos @ F, np.zeros(3)])[None], q.peca != p.id
        v = sm.Verificador(g.projeto, g.e, Falsos())
        [x] = v.todas_as_soldas()
        rds[N] = _conta(x, pt.FLEXAO).rd
        assert ce.SEM_O_TUBO not in "; ".join(x.avisos)
    q = v.prismas[p.id][0]
    aco, n = _tubo(v, p), 1500 / v.secao(q, 3.5).area / 1000 / _tubo(v, p).fy
    conta = (lambda n: _redondo(aco.fy, 323.8, 12.5, _h(g), n)[0]) if pilar == REDONDO else (lambda n: _retangular(aco.fy, 200.0, 9.5, _h(g), n)[0])
    assert n > 0.3
    assert (rds[0.0], rds[1500.0], rds[-1500.0]) == (pytest.approx(conta(0.0), rel=1e-3), pytest.approx(conta(0.0), rel=1e-3), pytest.approx(conta(n), rel=1e-3))


def test_as_faixas_da_norma():
    """TR 300 × 200 × 6,30 na face de 200: 300/35 = 8,57 mm pedidos. A chapa de A36 até fu/fy·t."""
    g, p, (b,) = _ligar("TR 300 × 200 × 6,30")
    v, x = _verificar(g, b, (0.0, 0.0, -40.0))
    assert _conta(x, pt.ESBELTEZ).rd >= 300 / 35 - 1e-6 and x.situacao == sm.NAO_ATENDE
    c = _conta(x, ce.CHAPA_GROSSA)
    assert (c.sd, c.rd) == (pytest.approx(T), pytest.approx(_tubo(v, p).fu / FY * 6.3)) and c.ok
    g, _p, (b,) = _ligar("TR 300 × 200 × 6,30", espessura=16.0)
    assert not _conta(_verificar(g, b, (0.0, 0.0, -40.0))[1], ce.CHAPA_GROSSA).ok


def test_a_solda_resiste_a_chapa():
    """6.1.5.6: a chapa resiste 9,5·250/1,1 = 2159 N/mm; dois filetes de 5 mm, 2·0,707·5·0,6·485/1,35 = 1524, e de 8 mm, 2439. Com a perna em branco a macro põe 8 mm: 2159/1524·5 = 7,08."""
    g, _p, (b,) = _ligar(perna=5.0)
    x = _verificar(g, b, (0.0, 0.0, -40.0))[1]
    c = _conta(x, ce.DUCTIL)
    assert (c.sd, c.rd) == (pytest.approx(1524.2, rel=1e-3), pytest.approx(2159.1, rel=1e-3)) and x.situacao == sm.NAO_ATENDE
    g, _p, (b,) = _ligar()
    assert g.e.soldas_metalicas[0].perna == 8.0
    x = _verificar(g, b, (0.0, 0.0, -40.0))[1]
    assert _conta(x, ce.DUCTIL).sd == pytest.approx(2438.8, rel=1e-3) and x.situacao == sm.ATENDE
    g, _p, (b,) = _ligar(solda=ps.TOTAL)
    x = _verificar(g, b, (0.0, 0.0, -40.0))[1]
    assert ce.DUCTIL not in {c.titulo for c in x.conferencias} and _conta(x, pt.FLEXAO)
    g, _p, _b = _ligar("HP 250 × 62,0")                                    # no pilar I, como era: a mínima da NBR 8800
    assert g.e.soldas_metalicas[0].perna == 0.0


def _linhas(b0: float, t0: float, h: float, livre: float) -> float:
    """A parte que sobra da placa engastada com a chapa a `livre` mm da ponta, dos dois lados: 4·h/a + 8·√(2·vão/a) no meio do tubo, em mp, com a = (vão − t)/2; na ponta, no lugar de
    4·√(2·vão/a), 4·livre/a, se der menos."""
    vao = b0 - 2 * t0
    a = (vao - T) / 2
    inteira = 4 * math.sqrt(2 * vao / a)
    return (4 * h / a + 2 * min(inteira, 4 * livre / a)) / (4 * h / a + 2 * inteira)


def test_junto_da_ponta_do_pilar():
    """O pilar acaba 20 mm acima da chapa."""
    g, p, (b,) = _ligar()
    acima = max(c.ponto(*q)[2] for c in g.e.chapas_metalicas for q in c.contorno)
    g, p, (b,) = _ligar(topo=acima + 0.020)
    v, x = _verificar(g, b, (0.0, 0.0, -40.0))
    h = _h(g)
    fator = _linhas(200.0, 9.5, h, 20.0)
    assert 0.3 < fator < 0.8 and _conta(x, pt.FLEXAO).rd == pytest.approx(fator * _retangular(_tubo(v, p).fy, 200.0, 9.5, h)[0], rel=2e-3)


def test_outra_chapa_na_mesma_parede_e_na_outra():
    """Duas vigas a 340 mm uma da outra na mesma face: cada chapa fica com a parede até o meio do caminho. Na face oposta, nada muda."""
    g, p, (b, c) = _ligar(vigas=((4.0, 0.0), (4.0, 0.0, 0.34)))
    v, x = _verificar(g, b, (0.0, 0.0, -40.0), outras=(c,))
    h = _h(g)
    assert _conta(x, pt.FLEXAO).rd == pytest.approx(_linhas(200.0, 9.5, h, (340 - h) / 2) * _retangular(_tubo(v, p).fy, 200.0, 9.5, h)[0], rel=2e-3)
    g, p, (b, c) = _ligar(vigas=((4.0, 0.0), (-4.0, 0.0)))
    v, x = _verificar(g, b, (0.0, 0.0, -40.0), outras=(c,))
    assert _conta(x, pt.FLEXAO).rd == pytest.approx(_retangular(_tubo(v, p).fy, 200.0, 9.5, h)[0], rel=1e-3)


def test_redondo_com_vigas_em_volta():
    """De lado, μ = 0,67; do lado oposto, d/t até 40 (6.2.1 c), e a força é a mesma na tabela."""
    for outra, fator, limite in (((0.0, 4.0), 0.67, 50.0), ((-4.0, 0.0), 1.0, 40.0)):
        g, p, (b, c) = _ligar(REDONDO, vigas=((4.0, 0.0), outra))
        v, x = _verificar(g, b, (0.0, 0.0, -40.0), outras=(c,))
        assert _conta(x, pt.FLEXAO).rd == pytest.approx(fator * _redondo(_tubo(v, p).fy, 323.8, 12.5, _h(g))[0], rel=1e-3)
        assert _conta(x, pt.ESBELTEZ).rd == pytest.approx(323.8 / limite)


@pytest.mark.parametrize("pilar", [RETANGULAR, REDONDO])
def test_o_que_nao_tem_conta_nao_sai_atende(pilar):
    g, _p, (b,) = _ligar(pilar)
    x = _verificar(g, b, (0.0, 20.0, -40.0))[1]                              # a força de lado, a 50 mm da parede
    assert x.situacao == sm.SEM_CONTA and x.motivo == ce.TORCE
    x = _verificar(g, b, (0.0, 0.2, -40.0))[1]
    assert x.situacao == sm.ATENDE
    x = _verificar(g, b, (0.0, 0.0, 0.0))[1]
    assert x.situacao == sm.SEM_ESFORCO
    g, _p, (b,) = _ligar(pilar, lado=lgm.DOIS_LADOS)                         # a estática não diz quanto vai por cada chapa
    x = _verificar(g, b, (0.0, 0.0, -40.0))[1]
    assert x.situacao == sm.SEM_CONTA and x.motivo == sm.OUTRO_CAMINHO


def _deitado(fim, angulo=0.0):
    """O tubo deitado ao longo de y, em z = 3,50, e a barra que sai do meio dele para `fim`."""
    g, p, (b,) = _ligar()
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p.inicio, p.fim, p.funcao, p.angulo = (0.0, 47.0, 3.5), (0.0, 53.0, 3.5), "Viga", 0.0
    b.perfil, b.fim, b.angulo = "W 200 × 15,0", fim, angulo
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.SIMPLES, [p.id, b.id], {})))
    return g, p, b


def test_a_chapa_de_traves_num_tubo_deitado_fica_sem_conta():
    g, _p, b = _deitado((4.0, 50.0, 3.5))
    x = _verificar(g, b, (0.0, 0.0, -10.0))[1]
    assert x.situacao == sm.SEM_CONTA and x.motivo == ce.INCLINADA


@pytest.mark.parametrize("graus, com_conta", [(5.0, True), (12.0, False), (25.0, False)])
def test_o_pilar_inclinado_de_lado(graus, com_conta):
    """Inclinado no plano da parede em que a viga chega: a chapa continua a prumo."""
    g, p, (b,) = _ligar()
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    tg = math.tan(math.radians(graus))
    p.inicio, p.fim = (0.0, 50.0 - 3.5 * tg, 0.0), (0.0, 50.0 + 2.5 * tg, 6.0)
    p.angulo = bm.giro_para(p.inicio, p.fim, X)
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.SIMPLES, [p.id, b.id], {})))
    x = _verificar(g, b, (30.0, 0.0, -40.0))[1]
    assert (pt.FLEXAO in {c.titulo for c in x.conferencias}) is com_conta
    assert com_conta or x.situacao == sm.SEM_CONTA and x.motivo == ce.INCLINADA


@pytest.mark.parametrize("graus", [1.0, 10.0, 18.0, 20.0, 25.0])
def test_a_chapa_girada_em_planta(graus):
    """A chapa editada à mão, girada em volta da linha em que encosta no tubo. A que só toca por uma quina para antes, na D-3929."""
    g, _p, (b,) = _ligar(perna=16.0)
    c, a = g.e.chapas_metalicas[0], math.radians(graus)
    gira = np.array([[math.cos(a), -math.sin(a), 0.0], [math.sin(a), math.cos(a), 0.0], [0.0, 0.0, 1.0]])
    c.u, c.v = tuple(gira @ c.u), tuple(gira @ c.v)
    x = _verificar(g, b, (30.0, 0.0, -40.0))[1]
    assert x.situacao == sm.SEM_CONTA and x.motivo in (ce.INCLINADA, ce.TORCE, sm.NADA_PRESO) or pt.FLEXAO in {q.titulo for q in x.conferencias}, x.motivo


def test_o_pendural_no_tubo_deitado():
    """A chapa ao longo do tubo, embaixo dele: a conta é da parede, e não do pilar."""
    for angulo in (0.0, 90.0):
        g, p, b = _deitado((0.0, 50.0, 0.5), angulo)
        v, x = _verificar(g, b, (0.0, 0.0, -20.0))
        if x.motivo == ce.INCLINADA:
            continue
        c, b0 = _conta(x, pt.FLEXAO), 1000 * float(np.ptp(np.vstack(v.prismas[p.id][0].faces[:2])[:, 0]))
        N, _M = _retangular(_tubo(v, p).fy, b0, 9.5, _h(g))
        assert c.rd == pytest.approx(N, rel=1e-3) and c.aproveitamento == pytest.approx(20 / N + _de_lado(20, _h(g), _tubo(v, p).fy, 9.5), rel=1e-3)
        return
    pytest.fail("nenhuma das duas posições deu a chapa ao longo do tubo")


def _no_tubo(v, p, situacao=None) -> list:
    return [x for x in v.todas_as_soldas() if p.id in x.pecas and (situacao is None or x.situacao == situacao)]


@pytest.mark.parametrize("pilar", [RETANGULAR, REDONDO])
def test_a_nervura_da_placa_de_base_nao_leva_barra(pilar):
    """A força do pilar desce à placa e ao concreto: a nervura segue «Sem esforço»."""
    g, p, (b,) = _ligar(pilar)
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.BASE, [p.id], {"nervuras": lgm.NAS_DUAS})))
    nervuras = {c.id for c in g.e.chapas_metalicas if ".NV" in c.nome}
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, -40.0], [0.0] * 3)}, True)
    delas = [x for x in _no_tubo(v, p) if nervuras & set(x.pecas)]
    assert len(delas) == 4 and {x.situacao for x in delas} == {sm.SEM_ESFORCO}


@pytest.mark.parametrize("pilar", [RETANGULAR, REDONDO])
def test_a_diagonal_rasgada_na_chapa_de_no(pilar):
    """Desde a MET.38f2 a solda da diagonal no rasgo se lê (D-4354): a chapa leva à parede do tubo os 50 kN de lado e os 30 ao longo dele, pela ponta da diagonal."""
    g, p, (b,) = _ligar(pilar)
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    g.e.barras_metalicas.remove(b)
    d = bm.BarraMetalica("D", inicio=(0.0, 50.0, 3.5), fim=(4.0, 50.0, 6.0), perfil="TC 76,20 × 4,75", funcao="Diagonal")
    g.e.barras_metalicas.append(d)
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.NO, [p.id, d.id], {"prender": "Soldada"})))
    v = _verificador_falso(g, {d.id: ([50.0, 0.0, 30.0], [0.0] * 3)}, True)
    [x] = _no_tubo(v, p)
    [flexao] = [c for c in x.conferencias if c.titulo == "Flexão da parede do tubo"]
    [puncao] = [c for c in x.conferencias if c.titulo == "Punção da parede do tubo"]
    assert next(q.valor for q in flexao.passos if q.simbolo == "N") == pytest.approx(50.0, abs=0.01)
    assert next(q.valor for q in puncao.passos if q.simbolo == "V") == pytest.approx(30.0, abs=0.2)
