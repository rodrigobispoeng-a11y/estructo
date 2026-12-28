"""MET.25r: a viga soldada na parede do pilar de tubo retangular (D-4006): a flexão e a punção da parede, a largura efetiva da mesa e a compressão do pilar, com as contas à mão e com
o ensaio publicado.

O pilar é um TR de 200 × 200 ou 300 × 200 × 9,5 mm e a viga a W 310 × 38,7 da MET.25n (d 310, bf 165, tf 9,7 mm), de braço 0,3003 m.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np
import pytest
from test_misula_na_alma_met25n import _chapas, _no, _solda
from test_soldas_do_modelo_met25b import _verificador_falso
from test_topo_e_misula_met25i import _conta
from test_viga_na_alma_met25o import BRACO, MESA, _momento

from estructo.aco import alma_fora_do_plano as af
from estructo.aco.materiais import ACOS, GAMA_A1
from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

TUBO = "TR 300 × 200 × 9,50"
T = 9.5
FLEXAO, PUNCAO, LADOS = "Parede do pilar, à flexão", "Parede do pilar, à punção da mesa", "Paredes do pilar ao lado da mesa, ao escoamento"
Y, X = (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)


def _reta(giro=Y, pilar=TUBO, **v):
    return _no(giro, misula=lgm.SEM_MISULA, pilar=pilar, **v)


def _largura(g, p) -> float:
    """mm, a da parede em que a viga dá: a do tubo de través, medida no prisma."""
    q = _verificador_falso(g, {}).prismas[p.id][0]
    return 1000 * float(np.ptp(np.vstack(q.faces[:2])[:, 1]))


def _a_mao(b0: float, b: float, c: float, fy: float, n: float = 0.0, d: float = 1000 * BRACO) -> float:
    """kN: a menor entre a tabela 7.13 da EN 1993-1-8 e o mecanismo de Johansen da placa engastada, 2η/(1 − β) + 4/√(1 − β) vezes fy·t² (CIDECT, guia 3), com β e η no vão. A outra
    mesa, a `d`, puxa ao contrário: do lado dela a placa gira em bloco se isso custa menos que a linha própria, 2·d/a + 2·vão/d contra 4·√(2·vão/a), com a = (vão − b)/2."""
    beta, vao = b / b0, b0 - 2 * T
    tabela = (2 + 2.8 * beta) / math.sqrt(1 - 0.9 * beta)
    dentro = b / vao
    linhas = 2 * (c / vao) / (1 - dentro) + 4 / math.sqrt(1 - dentro)
    a = (vao - b) / 2
    com_a_outra = linhas - max(4 * math.sqrt(2 * vao / a) - 2 * d / a - 2 * vao / d, 0.0) / 4
    return min(1.3 - 0.4 * n / beta, 1.0) * min(tabela, linhas) * com_a_outra / linhas * fy * T ** 2 / 1.1 / 1000


@pytest.mark.parametrize("b0, h1, b1, t1, fy, rd", [(200, 203, 102, 6.5, 468.0, 17.56), (200, 303, 101, 5.7, 468.0, 26.34), (250, 303, 101, 5.7, 444.8, 21.26)])
def test_a_tabela_da_norma_com_o_ensaio_publicado(b0, h1, b1, t1, fy, rd):
    """Viga I soldada em pilar tubular de parede 6,4 mm: a resistência calculada pelos autores, sem γ (REM, Int. Eng. J., ligações viga I × coluna RHS, tabelas 2 e 4)."""
    N = af.chapa_no_tubo(b0 / 1000, 0.0064, b1 / 1000, fy) * GAMA_A1
    assert N * (h1 - t1) / 1000 == pytest.approx(rd, rel=0.012)


@pytest.mark.parametrize("b0, h1, b1, t1, fy, medidos", [(200, 203, 102, 6.5, 468.0, (19.41, 22.23)), (200, 303, 101, 5.7, 468.0, (27.10, 28.29)),
                                                         (250, 303, 101, 5.7, 444.8, (22.23, 22.47))])
def test_o_calculo_inteiro_fica_abaixo_do_ensaio(b0, h1, b1, t1, fy, medidos):
    vao, d = b0 / 1000 - 0.0128, (h1 - t1) / 1000
    M = af.flexao_da_parede(vao, 0.0064, b1 / 1000, t1 / 1000, fy, ((af.OPOSTA, d),)) * d
    assert 0.7 * min(medidos) < M < min(medidos)


@pytest.mark.parametrize("giro", [Y, X])
def test_a_parede_na_solda_da_viga(giro):
    g, p, (b,) = _reta(giro)
    b0 = _largura(g, p)
    assert b0 == pytest.approx(200.0 if giro == X else 300.0) or b0 == pytest.approx(300.0 if giro == X else 200.0)
    v = _verificador_falso(g, {b.id: _momento(20.0)})
    x = _solda(v, g, "P", "V0")
    fy, P = v.aco(v.prismas[p.id][0]).fy, 20 / BRACO
    assert (_conta(x, FLEXAO).sd, _conta(x, FLEXAO).rd) == (pytest.approx(P, rel=1e-3), pytest.approx(_a_mao(b0, 165, 9.7, fy), rel=1e-3))
    puncao = 0.60 * fy * T * (2.2 * 9.7 + 2.2 * min(10 * T / b0 * 165, 165)) / 1.1 / 1000                             # NBR 16239, Tabela 22, modo D
    assert (_conta(x, PUNCAO).sd, _conta(x, PUNCAO).rd) == (pytest.approx(P, rel=1e-3), pytest.approx(puncao, rel=1e-3))
    conta = min(10 * T / b0 * fy * T / (345 * 9.7) * 165, 165)
    assert _conta(x, MESA).rd == pytest.approx(conta * 9.7 * 345 / 1.1 / 1000, rel=1e-3)
    avisos = "; ".join(x.avisos)
    assert na.SEM_O_PILAR in avisos and na.SO_NO_I not in avisos and na.SEM_A_NORMAL not in avisos and "enrijecedor" not in avisos and "a parede do tubo cede no meio das mesas da viga, só" in avisos


def test_as_duas_direcoes_dao_paredes_diferentes():
    larguras = set()
    for giro in (Y, X):
        g, p, _b = _reta(giro)
        larguras.add(round(_largura(g, p)))
    assert larguras == {200, 300}


def test_a_compressao_do_pilar_enfraquece_a_parede():
    """O tubo 300 × 200 × 9,5 com 1500 kN e 40 kN·m em volta do eixo da viga: n = (N/A + M/W)/fy, e kn = 1,3 − 0,4·n/β."""
    g, p, _b = _reta()
    b0 = _largura(g, p)
    for N, M in ((-1500.0, 0.0), (-1500.0, 40.0), (1500.0, 0.0)):
        class Falsos:                                                                  # a ação do resto do pilar troca de sinal de um lado para o outro do corte
            @staticmethod
            def posicoes(_lidas):
                return ()

            @staticmethod
            def _na_ponta(q, casos=(), N=N, M=M):
                eixos = np.array([q.X, q.Y, q.Z])
                if q.peca == p.id:
                    k = 1 if q.X[2] > 0 else -1
                    F, m = np.array([0.0, 0.0, k * N]), np.array([0.0, k * M, 0.0])
                else:
                    F, m = map(np.array, _momento(20.0))
                return ["ELU 1"], np.concatenate([eixos @ F, eixos @ m])[None], False
        v = sm.Verificador(g.projeto, g.e, Falsos())
        x = _solda(v, g, "P", "V0")
        q = v.prismas[p.id][0]
        s, fy = v.secao(q, 3.5), v.aco(q).fy
        # em volta de y do edifício: a seção dobra em x, a direção da viga
        w = s.wx if abs(q.R[0, 2]) > 0.9 else s.wy
        n = max((-N / s.area + abs(M) / w) / fy / 1000, 0.0)
        assert _conta(x, FLEXAO).rd == pytest.approx(_a_mao(b0, 165, 9.7, fy, n), rel=1e-3)
        assert na.SEM_O_PILAR not in "; ".join(x.avisos)
    assert af.reducao_da_normal(0.9, 0.5) == pytest.approx(0.58) and af.reducao_da_normal(0.2, 0.5) == 1.0 and af.reducao_da_normal(-0.9, 0.5) == 1.0


def test_mesa_quase_da_largura_do_tubo():
    """165 mm num tubo de 180, acima de b − 2t = 161: em vez da punção, as duas paredes ao lado, 1,1·fy·t·(2·tch + 10·t) (NBR 16239, Tabela 22, modo B). A macro recusa a mesa que passa da parte plana da face; a peça lançada à mão, não."""
    g, p, _b = _reta()
    v = _verificador_falso(g, {})
    aco = v.aco(v.prismas[p.id][0])
    contas = {c.titulo: c for c in af.conferir_a_parede(-50.0, 0.161, T / 1000, 0.165, 0.0097, aco, (), ())}
    beta = 165 / 180
    assert contas[LADOS].rd == pytest.approx(1.1 * aco.fy * T * (2 * 9.7 + 10 * T) / 1.1 / 1000, rel=1e-3)
    assert contas[FLEXAO].rd == pytest.approx((2 + 2.8 * beta) / math.sqrt(1 - 0.9 * beta) * aco.fy * T ** 2 / 1.1 / 1000, rel=1e-3)      # sem vão para as linhas de Johansen
    assert PUNCAO not in contas


def test_a_viga_da_outra_parede_nao_muda_esta():
    """No I as duas dobram a mesma alma; no tubo, cada uma dá numa parede."""
    g, _p, (b, d) = _reta(outra=True)
    so = _solda(_verificador_falso(g, {b.id: _momento(20.0), d.id: _momento(0.0)}), g, "P", "V0")
    for M in (20.0, -20.0):
        x = _solda(_verificador_falso(g, {b.id: _momento(20.0), d.id: _momento(M)}), g, "P", "V0")
        assert (_conta(x, FLEXAO).sd, _conta(x, FLEXAO).rd) == (pytest.approx(_conta(so, FLEXAO).sd), pytest.approx(_conta(so, FLEXAO).rd))


@pytest.mark.parametrize("giro", [Y, X])
def test_parede_fraca_nao_atende(giro):
    g, _p, (b,) = _reta(giro, perna=12.5)
    assert _solda(_verificador_falso(g, {b.id: _momento(90.0)}), g, "P", "V0").situacao == sm.NAO_ATENDE


def test_com_misula():
    """A força da mesa da mísula, pelo braço até a mesa oposta, na parede."""
    g, _p, (b,) = _no(Y, pilar=TUBO)
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "P", next(n for n in _chapas(g) if n.startswith("MM")))
    assert 0 < _conta(x, FLEXAO).sd < 20 / BRACO and _conta(x, PUNCAO).rd > 0


def test_por_chapa_de_topo_soldada():
    """A mesa que empurra se espalha pela chapa, a 45°; a que puxa, não."""
    g, p, (b,) = _reta(Y)
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    dado = {"uniao": "Soldada", "espessura": 16.0, "largura": 170.0, "perna": 8.0, "perna_apoio": 8.0}
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, b.id], dado)))
    v = _verificador_falso(g, {b.id: _momento(20.0)})
    x = _solda(v, g, "P", "CH")
    fy = v.aco(v.prismas[p.id][0]).fy
    assert _conta(x, FLEXAO).sd == pytest.approx(20 / BRACO, rel=1e-3)
    assert _conta(x, FLEXAO).rd == pytest.approx(_a_mao(_largura(g, p), 165, 9.7, fy), rel=1e-3)
    assert na.SO_NO_I not in "; ".join(x.avisos)


def test_a_barra_que_nao_e_viga_avisa_da_parede():
    g, _p, (b,) = _reta()
    b.perfil = "TC 141,30 × 6,30"
    x = _solda(_verificador_falso(g, {b.id: _momento(5.0)}), g, "P", "V0")
    assert "a parede do pilar não foi conferida" in "; ".join((*x.avisos, x.motivo))


@pytest.mark.parametrize("pilar", ["TR 300 × 200 × 8,00", "HP 250 × 62,0"])
@pytest.mark.parametrize("giro", [Y, X])
@pytest.mark.parametrize("topo", [4.2, 6.0])
def test_a_macro_com_o_topo_do_pilar_perto_da_viga(pilar, giro, topo):
    """Com o topo do pilar a 0,70 m do eixo da viga, ele também «chega» a ela: as duas leituras se anulavam, e a macro não criava nada."""
    g, p, (b,) = _reta(giro, pilar=pilar, topo=6.0)
    for nome in ("chapas_metalicas", "soldas_metalicas", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p.fim = (0.0, 50.0, topo)
    for ids in ([p.id, b.id], [b.id, p.id]):
        assert [x.pecas for x in gl.candidatas(g.e, lgm.VIGA_SOLDADA, ids, {})] == [[b.id, p.id]]


def _com_o_pilar(g, p, acima, abaixo, da_viga):
    """{o pilar: N (kN, tração positiva) e M (kN·m) em volta do y do edifício, acima e abaixo dos 3,50 m do nó; a viga: o momento}."""
    class Falsos:
        @staticmethod
        def posicoes(_lidas):
            return ()

        @staticmethod
        def _na_ponta(q, casos=()):
            eixos = np.array([q.X, q.Y, q.Z])
            if q.peca == p.id:
                k = 1 if q.X[2] > 0 else -1
                N, M = acima if q.o[2] + 0.01 * k > 3.5 else abaixo
                F, m = np.array([0.0, 0.0, k * N]), np.array([0.0, k * M, 0.0])
            else:
                F, m = map(np.array, _momento(da_viga))
            return ["ELU 1"], np.concatenate([eixos @ F, eixos @ m])[None], False
    return sm.Verificador(g.projeto, g.e, Falsos())


@pytest.mark.parametrize("misula, sobe", [(lgm.MISULA_EMBAIXO, 0.0), (lgm.MISULA_EM_CIMA, 0.0), (lgm.SEM_MISULA, 1.2), (lgm.SEM_MISULA, -1.2)])
@pytest.mark.parametrize("de_cima", [True, False])
def test_o_momento_do_pilar_salta_no_no(misula, sobe, de_cima):
    """O meio das mesas de fora não é o nó do pórtico com mísula nem com a viga inclinada: o lado mais comprimido do pilar conta, esteja acima ou abaixo."""
    g, p, (b,) = _no(Y, pilar=TUBO, misula=misula, sobe=sobe)
    lados = (-900.0, 60.0), (-900.0, 5.0)
    v = _com_o_pilar(g, p, *(lados if de_cima else lados[::-1]), 20.0)
    x = _solda(v, g, "P", "V0" if misula == lgm.SEM_MISULA else next(n for n in _chapas(g) if n.startswith("MM")))
    q = v.prismas[p.id][0]
    s = v.secao(q, 3.5)
    n = (900 / s.area + 60 / (s.wx if abs(q.R[0, 2]) > 0.9 else s.wy)) / v.aco(q).fy / 1000
    assert next(c.valor for c in _conta(x, FLEXAO).passos if c.simbolo.startswith("Compressão")) == pytest.approx(n, rel=1e-3)


@pytest.mark.parametrize("graus", [44.0, 45.0, 46.0])
def test_viga_de_vies_avisa_ou_se_confere(graus):
    """A viga lançada de viés em planta, de frente para uma parede ou outra: nunca «Atende» sem a parede nem o aviso dela."""
    g, p, (b,) = _reta(pilar="TQ 250 × 12,50")
    for nome in ("chapas_metalicas", "soldas_metalicas", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    a = math.radians(graus)
    b.fim = (4 * math.cos(a), 50.0 + 4 * math.sin(a), 3.5)
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, b.id], {"misula": lgm.SEM_MISULA})))
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [-3 * math.sin(a), 3 * math.cos(a), 0.0])}), g, "P", "V0")
    assert any(c.titulo == FLEXAO for c in x.conferencias) or "a parede do pilar" in "; ".join((*x.avisos, x.motivo))


def test_a_chapa_sobre_chapa_avisa():
    """A viga numa chapa soldada noutra, e esta na parede do tubo: a conta não segue até a parede."""
    g, p, (b,) = _reta(Y)
    for nome in ("chapas_metalicas", "soldas_metalicas", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    dado = {"uniao": "Soldada", "espessura": 16.0, "largura": 170.0, "perna": 8.0, "perna_apoio": 8.0}
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, b.id], dado)))
    a = _chapas(g)["CH"]
    s = next(s for s in g.e.soldas_metalicas if b.id in s.ids)
    outra = copy.deepcopy(a)
    outra.id, outra.nome = "outra", "CJ"
    outra.origem = (a.origem[0] + 0.016, *a.origem[1:])
    g.e.chapas_metalicas.append(outra)
    s.principal, s.secundarias = b.id, [outra.id]
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=a.id, secundarias=[outra.id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "P", "CH")
    assert "a parede do pilar" in "; ".join((*x.avisos, x.motivo)) or x.situacao == sm.SEM_CONTA


def test_a_chapa_parafusada_no_tubo_se_confere():
    g, p, (b,) = _reta(Y)
    for nome in ("chapas_metalicas", "soldas_metalicas", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, b.id], {})))
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "V0", "CH")
    assert any(c.titulo == "Parede do pilar, à flexão nos parafusos" for c in x.conferencias) and na.NO_TUBO not in "; ".join((*x.avisos, x.motivo))      # MET.25s


def _contas(b0, lado, t, b, fy, **k):
    aco = replace(ACOS[0], fy=fy)
    return {c.titulo: c for c in af.conferir_a_parede(-50.0, (b0 - 2 * t) / 1000, t / 1000, b / 1000, 0.0097, aco, (), (), lado=lado / 1000, **k)}


def test_a_faixa_em_que_a_norma_vale():
    """NBR 16239: chapas e viga I, b/t até 30 e h/t até 35, com o tubo compacto (6.5.1.2), e mesa de metade da face ou mais (Tabela 22); viga de tubo, 36 ou 1,45·√(E/fy), e um quarto da
    face (Tabela 7)."""
    fina = "Espessura mínima da parede do tubo"
    assert _contas(300, 200, 9.5, 165, 290.0, forma="I")[fina].rd == pytest.approx(300 / 30)                       # 31,6: não vale na face de 300
    assert _contas(200, 300, 9.5, 165, 290.0, forma="I")[fina].rd == pytest.approx(300 / 35)
    assert _contas(300, 200, 9.5, 165, 350.0, forma="I")[fina].rd == pytest.approx(300 / (1.12 * math.sqrt(200000 / 350) + 3), rel=1e-6)
    assert _contas(300, 200, 9.5, 165, 290.0, forma="TR")[fina].rd == pytest.approx(300 / 36)
    assert [_contas(300, 200, 12.5, b, 290.0, forma=f)[af.MESA_ESTREITA].ok for f, b in (("I", 149), ("I", 151), ("TR", 74), ("TR", 76))] == [False, True, False, True]
    assert af.MESA_ESTREITA not in _contas(300, 200, 12.5, 100, 290.0)                                              # com chapa no meio, a tabela não a pede


def test_o_aco_de_mais_de_350_mpa_divide_por_gama_n():
    """NBR 16239, 6.1.2 g): 1,1 a mais."""
    a, b = (_contas(200, 200, 12.5, 100, fy) for fy in (350.0, 420.0))
    assert b[PUNCAO].rd == pytest.approx(a[PUNCAO].rd * 420 / 350 / 1.1) and b[FLEXAO].rd == pytest.approx(a[FLEXAO].rd * 420 / 350 / 1.1)


@pytest.mark.parametrize("fy, gn", [(350.0, 1.0), (420.0, 1.1)])
def test_a_mesa_da_viga_tambem_se_divide_por_gama_n(fy, gn):
    """NBR 16239, Tabela 22, modo E: fy·tf·bef/γa1, e γn = 1,1 com o aço acima de 350 MPa, que só não vale para a solda."""
    g, p, (b,) = _reta(X)
    v = _verificador_falso(g, {b.id: _momento(20.0)})
    real, pilar = v.aco, v.prismas[p.id][0]
    v.aco = lambda q: replace(real(q), fy=fy) if q.id == pilar.id else real(q)
    b0 = _largura(g, p)
    conta = min(10 * T / b0 * fy * T / (345 * 9.7) * 165, 165)
    assert conta < 165 and _conta(_solda(v, g, "P", "V0"), MESA).rd == pytest.approx(conta * 9.7 * 345 / 1.1 / gn / 1000, rel=1e-3)


@pytest.mark.parametrize("fy, gn", [(345.0, 1.0), (420.0, 1.1)])
def test_a_mesa_da_misula_na_largura_efetiva(fy, gn):
    """NBR 16239, Tabela 22, modo E: mesa de 165 × 9,5 mm de 250 MPa num tubo de 200 × 8: bef = 10·8/200·(fy0·8)/(250·9,5)·165. Com 420 MPa, 93,4 mm e 183,3 kN."""
    g, p, (b,) = _no(Y, pilar="TQ 200 × 8,00")
    v = _verificador_falso(g, {b.id: _momento(20.0)})
    real, pilar = v.aco, v.prismas[p.id][0]
    v.aco = lambda q: replace(real(q), fy=fy) if q.id == pilar.id else real(q)
    c = _conta(_solda(v, g, "P", next(n for n in _chapas(g) if n.startswith("MM"))), "Mesa da mísula, na largura efetiva")
    assert c.rd == pytest.approx(10 * 8 / 200 * fy * 8 / (250 * 9.5) * 165 * 9.5 * 250 / 1.1 / gn / 1000, rel=1e-3)
