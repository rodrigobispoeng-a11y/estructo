"""MET.14b: placa de base com chumbadores. Oráculos: contas à mão com as equações da NBR 8800:2024 (6.6.5 e 6.7), a placa rígida sobre apoio
elástico só à compressão, resolvida aqui à parte, e o equilíbrio."""
from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.optimize import brentq

from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

A572 = lm.Aco("A572", 345.0, 450.0)
PILAR = lt.Barra("Pilar", se.secao_i(0.253, 0.254, 0.0086, 0.0142, 0.012), A572)


def _base(casos, **campos) -> lt.Parametros:
    p = lt.sugerir(lt.BASE, None, PILAR)
    p.casos = {"A": casos} if isinstance(casos, tuple) else casos
    for k, v in campos.items():
        assert hasattr(p, k)
        setattr(p, k, v)
    return p


def test_pressao_resistente_a_mao():
    """fck 25: 0,85·25/1,4 = 15,18 MPa com o bloco do tamanho da placa; √(A2/A1) = 1,5 dá 22,77; o limite é 1,7·25/1,4 = 30,36."""
    assert bp.pressao_resistente(25, 1) == pytest.approx(15.179, abs=0.001)
    assert bp.pressao_resistente(25, 2.25) == pytest.approx(22.768, abs=0.001)
    assert bp.pressao_resistente(25, 9) == pytest.approx(30.357, abs=0.001)
    b = bp.Base("p", 400, 300, 25, 800, 450, 800, 25, 40)                   # o bloco sobra 2 vezes numa direção e 1,5 na outra
    assert b.razao_areas == pytest.approx(2.25)
    b.altura = 50                                                          # raso: 1 + 4·50/400 = 1,5 e depois 1,25
    assert b.razao_areas == pytest.approx(2.25)
    b.altura = 25
    assert b.razao_areas == pytest.approx(1.5625)


def test_chumbador_a_mao():
    """1" em A36: Ab = 506,7 mm². Ft,Rd = 0,75·506,7·400/1,35 = 112,6 kN; Fv,Rd = 0,4·506,7·400/1,35 = 60,05 kN. Placa de 25 e arruela de 8 mm:
    α = 1,45·(25 + 4)/25,4·(400/250)·(1,10/1,35) = 2,158. Sem tração, VRd = 60,05/√(1 + 2,158²) = 25,25 kN. Com 60 kN de tração, t = 31,98:
    VRd = [√(5,658·60,05² − 31,98²) − 2,158·31,98]/5,658 = (139,21 − 69,02)/5,658 = 12,40 kN."""
    assert bp.tracao(0, 25.4).rd == pytest.approx(112.60, abs=0.02)
    assert bp.corte(0, 0, 25.4, 25, 26).rd == pytest.approx(25.25, abs=0.02)
    assert bp.corte(0, 60, 25.4, 25, 26).rd == pytest.approx(12.40, abs=0.03)
    assert bp.corte(0, 112, 25.4, 25, 26).rd < 1.0
    assert bp.corte(0, 0, 25.4, 25, 5).rd == pytest.approx(5 * 25.4 ** 2 * 5 / 1000)                # o concreto na frente do chumbador governa


def _esforco(**k) -> bp.EsforcoBase:
    v = {"compressao": 600.0, "centro": (0.0, 0.0), "ponderada": 0.0, "maior": 0.0, "pressao": np.zeros(1), "chumbadores": {}, "cortante": 50.0}
    return bp.EsforcoBase(**(v | k))


def test_pressao_e_atrito_como_nos_casos_c1_e_c2():
    """Placa de 400 × 300, 600 kN: C1 dá 600/(0,4·0,3) = 5 MPa; com e = 50 mm, ℓc = 400 − 100 = 300 mm e 6,67 MPa. Atrito: 0,45·600/1,35 = 200 kN,
    abaixo de 0,2·25/1,4·120000 = 428,6 kN; com 1500 kN, este governa."""
    b = bp.Base("p", 400, 300, 25, 800, 600, 800, 25, 40)
    assert bp.pressao(b, _esforco()).sd == pytest.approx(5.0)
    assert bp.pressao(b, _esforco(centro=(-0.05, 0.0))).sd == pytest.approx(6.6667, abs=1e-3)
    assert bp.pressao(b, _esforco(ponderada=9.0)).sd == 9.0                                         # placa flexível
    assert bp.atrito(b, _esforco()).rd == pytest.approx(200.0)
    assert bp.atrito(b, _esforco(compressao=1500.0)).rd == pytest.approx(428.57, abs=0.01)


def test_placa_de_cisalhamento_a_mao():
    """bv = 140, en = 60, bh = 200, fck 25: VRd = 30,357·80·200 = 485,7 kN. Com 60 kN e fy = 345: t,min = √(2·60000·200/(200·313,64)) = 19,56 mm."""
    b = bp.Base("p", 400, 300, 25, 800, 600, 800, 25, 60, bp.CHAVE, chave=bp.Chave(140, 200, 25, 345))
    v, tmin, tmax = bp.conferir_chave(b, 60.0)
    assert v.rd == pytest.approx(485.71, abs=0.01) and tmin.rd == pytest.approx(19.56, abs=0.01) and tmin.ok and tmax.ok
    b.chave.t = 31.5
    assert not bp.conferir_chave(b, 60.0)[2].ok


def test_disposicoes_da_tabela_18():
    b = lt.montar(_base((-600, 0, 0, 0, 0, 0))).base
    assert all(c.ok for _, c in bp.disposicoes(b))
    b.chumbadores[0].embutimento, b.fck, b.bx = 300, 20, 600
    falhas = {(n, c.titulo) for n, c in bp.disposicoes(b) if not c.ok}
    assert falhas == {("B1", "Embutimento no concreto"), ("Bloco", "fck mínimo do bloco"), ("Bloco", "Comprimento do bloco"),
                      ("B1", "Distância à face do bloco"), ("B2", "Distância à face do bloco"), ("B3", "Distância à face do bloco"),
                      ("B4", "Distância à face do bloco")}


def test_compressao_centrada_so_no_concreto():
    r = lm.calcular(lt.montar(_base((-600, 0, 0, 0, 0, 0))))
    b = r.casos[0].base
    assert r.ok and b.compressao == pytest.approx(600, rel=1e-3) and b.centro == pytest.approx((0, 0), abs=1e-5)
    assert all(ft == 0 for ft, _ in b.chumbadores.values())
    assert 600 / (0.46 * 0.28) / 1000 < b.ponderada < b.maior                                       # 4,66 MPa se a placa fosse rígida


@pytest.mark.parametrize("cortante", list(bp.CORTANTE))
def test_equilibrio_com_todos_os_esforcos(cortante):
    """Concreto e chumbadores devolvem N e My, com My positivo tracionando o lado +x. A placa de cisalhamento recebe o cortante no meio do concreto,
    a (140 + 60)/2 = 100 mm da face de baixo: soma 40·0,1 = 4 kN·m. Pelos chumbadores ele entra no plano médio da placa, 12,5 mm acima da face,
    e tira 0,5 kN·m."""
    p = _base((-300, 0, -40, 0, 90, 0), cortante=cortante, chave_altura=140.0)
    r = lm.calcular(lt.montar(p))
    c, x = r.casos[0], {b.nome: b.centro[0] for b in r.ligacao.base.chumbadores}
    T = {k: ft for k, (ft, _) in c.base.chumbadores.items()}
    assert c.fator == 1.0 and T["B1"] == T["B2"] == 0 and T["B3"] == pytest.approx(T["B4"], rel=0.01)
    assert c.base.compressao - sum(T.values()) == pytest.approx(300, rel=1e-3)
    momento = sum(T[k] * x[k] for k in T) - c.base.compressao * c.base.centro[0]
    assert momento == pytest.approx(90 + {bp.ATRITO: 0.0, bp.ARRUELAS: -0.5, bp.CHAVE: 4.0}[cortante], rel=2e-3)
    if cortante == bp.ARRUELAS:
        assert sum(fv for _, fv in c.base.chumbadores.values()) == pytest.approx(40, rel=0.02)
    else:
        assert c.base.cortante == pytest.approx(40, rel=1e-3)


def test_torcao_gasta_atrito():
    """Mx = 5 kN·m sob compressão centrada: a torção dividida pelo raio médio da pressão, que na placa de 460 × 280 fica entre 120 e 150 mm."""
    v = [lm.calcular(lt.montar(_base((-600, 0, -30, mx, 0, 0)))).casos[0].base.cortante for mx in (0.0, 5.0)]
    assert v[0] == pytest.approx(30, rel=1e-3) and 5 / 0.150 < v[1] - v[0] < 5 / 0.120


def test_rigidez_do_concreto_a_mao():
    """Placa de 300 × 450 × 20 em S275 sob mesa de 120 × 9,8, fck 25 e bloco com √(A2/A1) = 1,444: σ = 21,92 MPa, c = 20·√(250/65,77) = 39,0 mm; o T tem
    (9,8 + 78) × (120 + 78) = 17,38 cm² × 10; Ecm = 31,48 GPa: 31,48e6/1,275/√0,01738 = 187 GN/m³."""
    b = bp.Base("p", 300, 450, 20, 500, 650, 600, 25, 10, mesa=(120, 9.8))
    assert b.rigidez_do_concreto(275) == pytest.approx(187.2e6, rel=0.003)


def _placa_rigida(N: float, M: float, p: lt.Parametros) -> tuple[float, float]:
    """(compressão, tração por fila) da placa rígida que levanta: p(x) = k·(w − θ·x) onde positivo, e dois chumbadores em x = +a."""
    q, d = bp.TABELA_18[p.furos.d], p.furos.d / 1000
    lx, ly, a = p.placa_x / 1000, p.placa_y / 1000, max(x for x, _ in p.furos.posicoes) / 1000
    ecm = 22e6 * ((p.fck + 8) / 10) ** 0.3                                                          # EN 1992-1-1, Tabela 3.1
    kc = ecm / 1.275 / math.sqrt(lx / 2 * ly)                                                      # sem flexão, o T da mesa comprimida é meia placa
    ks = 2 * 200e6 * 0.75 * math.pi * d * d / 4 / (8.4 * d + (p.argamassa + p.t_chapa + q.t_arruela) / 1000)
    x = np.linspace(-lx / 2, lx / 2, 4001)

    def forcas(w: float, th: float) -> tuple[float, float, float]:
        s = kc * ly * np.maximum(w - th * x, 0.0)
        c, t = np.trapezoid(s, x), ks * max(th * a - w, 0.0)
        return c, t, -np.trapezoid(s * x, x) + t * a

    def afunda(th: float) -> float:
        return brentq(lambda w: forcas(w, th)[0] - forcas(w, th)[1] - N, -0.5 * lx * th, 0.05)
    th = brentq(lambda t: forcas(afunda(t), t)[2] - M, 1e-6, 0.05)
    return forcas(afunda(th), th)[:2]


def test_placa_grossa_divide_como_a_rigida():
    """Placa de 400 mm, que não flete: a compressão e a tração da fila ficam a 1 % e a 3 % das da placa rígida sobre o mesmo apoio elástico."""
    p = _base((-300, 0, 0, 0, 90, 0), t_chapa=400.0)
    b = lm.calcular(lt.montar(p)).casos[0].base
    c, t = _placa_rigida(300, 90, p)
    assert c - t == pytest.approx(300, rel=1e-4)
    assert b.compressao == pytest.approx(c, rel=0.01) and sum(ft for ft, _ in b.chumbadores.values()) == pytest.approx(t, rel=0.03)


def test_tracao_pura_e_divisao_igual():
    """N = +200 kN: 50 kN em cada chumbador, mais a alavanca da placa; por atrito não há cortante que passe."""
    r = lm.calcular(lt.montar(_base((200, 0, -10, 0, 0, 0), t_chapa=50.0)))
    ft = [x for x, _ in r.casos[0].base.chumbadores.values()]
    assert min(ft) > 49 and sum(ft) == pytest.approx(200 + r.casos[0].base.compressao, rel=1e-3) and sum(ft) < 215
    assert any(v.conferencia.titulo == "Cortante por atrito" and not v.conferencia.ok for v in r.verificacoes)


@pytest.mark.parametrize("casos, passa", (((250, 0, -10, 0, 0, 0), False), ((250, 0, -10, 0, 15, 0), False), ((250, 0, 0, 0, 0, 0), True),
                                          ((50, 0, -5, 0, 60, 0), True)))
def test_alavanca_da_placa_nao_vale_como_atrito(casos, passa):
    """Placa de 16 mm, que faz alavanca. Excentricidade de 0 e de 60 mm, menor que os 180 mm do chumbador: casos T1 e T2, em que o atrito não leva
    cortante (6.7.2.3); sem cortante não há o que conferir. Com 1200 mm é o caso T3: a compressão vem do momento e o atrito vale."""
    r = lm.calcular(lt.montar(_base(casos, t_chapa=16.0 if casos[0] == 250 else 25.0)))
    v = [x.conferencia for x in r.verificacoes if x.conferencia.titulo == "Cortante por atrito"]
    assert r.casos[0].base.compressao > 20 and all(c.ok for c in v) == passa and len(v) == (casos[2] != 0)
    assert passa or v[0].rd == 0


@pytest.mark.parametrize("N, M", ((100, 19.0), (100, 20.0), (100, 25.0), (-300, 90.0)))
def test_atrito_com_a_compressao_da_norma(N, M):
    """Casos T3 e C3 à mão: momento em torno dos chumbadores tracionados, C·(L − ℓc/2) = M − N·a, com C = σc,Rd·ℓc·ℓy e L = ℓx/2 + a = 410 mm.
    A placa de 16 mm soma alavanca à compressão da análise, que não vale como atrito."""
    r = lm.calcular(lt.montar(_base((N, 0, -5, 0, M, 0), t_chapa=16.0)))
    b, a, L = r.ligacao.base, 180, 410
    c = b.sigma_rd * 280 * (L - math.sqrt(L * L - 2 * 1000 * (1000 * M - N * a) / (b.sigma_rd * 280))) / 1000
    v = next(x.conferencia for x in r.verificacoes if x.conferencia.titulo == "Cortante por atrito")
    assert v.rd == pytest.approx(0.45 * c / 1.35, rel=0.015) and r.casos[0].base.compressao > 1.1 * c


def test_torcao_na_base_tracionada_nao_passa_por_atrito():
    """N = +200 kN e Mx = 1 kN·m: a placa de 50 mm sai toda do concreto e nada segura a torção. Com 5 kN·m o empenamento do pilar encosta dois cantos dela (D-4375),
    e esse aperto, que os chumbadores equilibram, também não conta para o atrito."""
    def atrito(mx):
        r = lm.calcular(lt.montar(_base((200, 0, 0, mx, 0, 0), t_chapa=50.0)))
        return r, next(x.conferencia for x in r.verificacoes if x.conferencia.titulo == "Cortante por atrito")
    r, v = atrito(1)
    assert r.casos[0].base.compressao == 0 and not r.ok and v.rd == 0 and 1 / 0.150 < v.sd < 1 / 0.120
    r, v = atrito(5)
    assert r.casos[0].base.compressao > 0 and not r.ok and v.rd == 0 and v.sd > 0


@pytest.mark.parametrize("cortante", (bp.ATRITO, bp.ARRUELAS))
def test_contato_num_ponto_so_nao_quebra(cortante):
    """Tração com flexão nos dois eixos e placa de 50 mm: só um canto toca o concreto. O solicitante é o cortante de 5 kN e, com o centro da placa
    como referência, sem torção."""
    r = lm.calcular(lt.montar(_base((200, 0, -5, 0, 12, 6), t_chapa=50.0, cortante=cortante)))
    assert r.casos[0].fator == 1.0 and 0 < r.casos[0].base.compressao < 5
    b = r.casos[0].base                                                                      # o equilíbrio usa o centro da pressão, não o da placa
    momento = sum(b.chumbadores[c.nome][0] * c.centro[0] for c in r.ligacao.base.chumbadores) - b.compressao * b.centro[0]
    assert momento == pytest.approx(12 if cortante == bp.ATRITO else 12 - 5 * 0.025, rel=2e-3) and abs(b.centro[0]) > 0.15
    assert cortante == bp.ARRUELAS or (r.casos[0].base.cortante == pytest.approx(5, rel=0.1) and not r.ok)


def test_chumbador_perto_da_mesa_reprova():
    """165 − 253/2 = 38,5 mm, menor que o a1 de 50 mm da Tabela 18."""
    b = lt.montar(_base((-600, 0, 0, 0, 0, 0), furos=lt.Furacao(25.4, posicoes=[(x, y) for x in (-165, 165) for y in (-90, 90)]))).base
    c = [c for _, c in bp.disposicoes(b) if c.titulo == "Distância à mesa do pilar"]
    assert len(c) == 4 and all(x.sd == pytest.approx(38.5) and x.rd == 50 and not x.ok for x in c)


def _ate_a_mesa(posicoes, **campos) -> list[tuple[float, bool]]:
    b = lt.montar(_base((-600, 0, 0, 0, 0, 0), furos=lt.Furacao(25.4, posicoes=posicoes), **campos)).base
    return [(c.sd, c.ok) for _, c in bp.disposicoes(b) if c.titulo == "Distância à mesa do pilar"]


@pytest.mark.parametrize("x, y, distancia", (
    (165, 127, 38.5),                                                       # na frente da ponta da mesa: 165 − 126,5
    (130, 182, math.sqrt(3.5 ** 2 + 55 ** 2)),                              # ao lado: 3,5 mm além da face e 182 − 127 = 55 mm além da ponta
    (120, 182, 55.0), (120, 167, 40.0),                                     # na faixa da espessura, de 112,3 a 126,5: só a distância lateral
    (156.5, 167, 50.0),                                                     # 30 e 40: o triângulo 3-4-5 dá os 50 do a1
    (156.5, 157, math.sqrt(30 ** 2 + 30 ** 2))))
def test_distancia_a_mesa_na_frente_e_ao_lado_da_ponta(x, y, distancia):
    """Pilar de 253 × 254 × 14,2: a mesa vai de 112,3 a 126,5 mm na direção da alma e até 127 mm na outra. O a1 de 1" é 50 mm."""
    c = _ate_a_mesa([(i * x, j * y) for i in (-1, 1) for j in (-1, 1)], placa_x=460.0, placa_y=480.0, bloco_y=800.0)
    assert c == [(pytest.approx(distancia), distancia >= 50 - 1e-9)] * 4


def test_distancia_a_mesa_com_mesas_diferentes_e_sem_a_largura():
    """Mesas de 300 × 12,5 e 200 × 25 num perfil de 400: a mais larga e a mais grossa valem dos dois lados. Em (180; 160), a 20 mm para dentro da face, sobram os
    160 − 150 = 10 mm ao lado. Na espessura da mesa e debaixo dela, zero. Sem a mesa, só a direção da alma."""
    b = bp.Base("p", 600, 500, 25, 900, 900, 900, 25, 60, pilar=400, mesa=(300, 12.5), tf=25)
    assert [b.ate_a_mesa(*q) for q in ((180, 160), (190, 60), (170, 160), (230, 190))] == [(0, 10), (0, 0), None, (30, 40)]
    b.mesa, b.tf = None, 0.0
    assert [b.ate_a_mesa(*q) for q in ((230, 190), (190, 160))] == [(30, 0), None]


@pytest.mark.parametrize("perfil", ("U 150 × 60 × 3,00", 'L 4" × 1/4"'))
def test_distancia_a_mesa_no_u_e_na_cantoneira(perfil):
    """O retângulo que envolve o perfil: 30 mm na frente e 40 ao lado dão 50."""
    s = se.secao(perfil)
    p = lt.sugerir(lt.BASE, None, lt.Barra("Pilar", s, A572))
    x, y = 500 * s.h + 30, 500 * s.b + 40
    p.placa_x, p.placa_y = 2 * x + 120, 2 * y + 120
    p.bloco_x = p.bloco_y = p.bloco_h = 1200.0
    p.furos, p.casos = lt.Furacao(25.4, posicoes=[(i * x, j * y) for i in (-1, 1) for j in (-1, 1)]), {"A": (-100, 0, 0, 0, 0, 0)}
    c = [c for _, c in bp.disposicoes(lt.montar(p).base) if c.titulo == "Distância à mesa do pilar"]
    assert [round(q.sd, 6) for q in c] == [50.0] * 4 and [round(v.valor, 6) for v in c[0].passos] == [30.0, 40.0]


def test_chumbador_entre_as_mesas_nao_tem_distancia_a_conferir():
    """Internos (tipo 2) e os do meio do detalhe de seis, em x = 0."""
    assert _ate_a_mesa([(i * 60, j * 60) for i in (-1, 1) for j in (-1, 1)]) == []
    assert _ate_a_mesa([(i * 180, j * 90) for i in (-1, 1) for j in (-1, 1)] + [(0, 170), (0, -170)], placa_y=460.0, bloco_y=800.0) == [(53.5, True)] * 4


@pytest.mark.parametrize("quantos", (4, 6))
@pytest.mark.parametrize("chumbador", ('3/4"', '7/8"', '1"', '1 1/4"'))
@pytest.mark.parametrize("perfil", ("W 250 × 73,0", "W 310 × 97,0", "W 410 × 60,0"))
def test_o_detalhe_tipico_cumpre_a_distancia_a_mesa(perfil, chumbador, quantos):
    """Os das pontas do detalhe de seis ficam ao lado das pontas das mesas, com a borda do critério, nunca menor que o a1."""
    from estructo.aco import fabricacao as fb
    r = fb.Regras(chumbador=chumbador, chumbadores=quantos)
    chapa = fb.base_tipica(r, perfil)
    d = min(bp.TABELA_18, key=lambda q: abs(q - fb.PARAFUSOS[chumbador][0]))
    p = lt.sugerir(lt.BASE, None, lt.Barra("Pilar", se.secao(perfil), A572))
    p.placa_x, p.placa_y = (chapa.caixa[k + 1] - chapa.caixa[k] for k in (4, 2))
    p.furos, p.casos = lt.Furacao(d, posicoes=[(f.v, f.u) for f in chapa.furos]), {"A": (-100, 0, 0, 0, 0, 0)}
    p.bloco_x = p.bloco_y = p.bloco_h = 1200.0
    c = [c for _, c in bp.disposicoes(lt.montar(p).base) if c.titulo == "Distância à mesa do pilar"]
    assert len(c) == (4 if quantos == 6 else 0) and all(x.ok for x in c)


def test_tracao_demais_reprova_os_chumbadores():
    """800 kN em quatro de 112,6 kN: 200/112,6 = 178 %."""
    r = lm.calcular(lt.montar(_base((800, 0, 0, 0, 0, 0), t_chapa=50.0)))
    assert not r.ok and r.maximos()["Chumbadores"].conferencia.aproveitamento == pytest.approx(1.776, abs=0.01)


@pytest.mark.parametrize("campos, motivo", (
    ({"placa_x": 240.0}, "menor que o perfil"), ({"bloco_x": 300}, "bloco de concreto é menor"), ({"embutimento": 790}, "atravessa o bloco"),
    ({"furos": lt.Furacao(20.0, posicoes=[(180, 90)])}, "Tabela 18"), ({"furos": lt.Furacao(25.4, posicoes=[(150, 60), (150, -60), (-150, 60), (-150, -60)])}, "arruela do chumbador"),
    ({"furos": lt.Furacao(25.4, posicoes=[(180, 0), (180, 40), (-180, 0), (-180, 100)])}, "sobrepõem"), ({"furos": lt.Furacao(25.4)}, "não tem chumbadores"),
    ({"cortante": bp.CHAVE, "casos": (-100, 5, 0, 0, 0, 0)}, "direção da alma"), ({"cortante": bp.CHAVE, "chave_altura": 50}, "passar da argamassa"),
    ({"furos": lt.Furacao(25.4, posicoes=[(180, 0), (-180, 0)])}, "4 a 8"),
    ({"cortante": bp.CHAVE, "furos": lt.Furacao(25.4, posicoes=[(x, y) for x in (-180, 0, 180) for y in (-90, 90)])}, "lugar da placa de cisalhamento")))
def test_base_que_nao_monta_diz_o_motivo(campos, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lm.malhar(lt.montar(_base(**({"casos": (-300, 0, 0, 0, 0, 0)} | campos))))


@pytest.mark.parametrize("perfil", ("W 150 × 13,0", "W 200 × 46,1", "W 310 × 97,0", "W 410 × 60,0", "W 610 × 101,0"))
def test_medidas_sugeridas_montam_e_cumprem_a_tabela_18(perfil):
    p = lt.sugerir(lt.BASE, None, lt.Barra("Pilar", se.secao(perfil), A572))
    p.casos = {"A": (-100, 0, 0, 0, 0, 0)}
    g = lt.montar(p)
    lm.malhar(g)
    assert all(c.ok for _, c in bp.disposicoes(g.base)), [(n, c) for n, c in bp.disposicoes(g.base) if not c.ok]
