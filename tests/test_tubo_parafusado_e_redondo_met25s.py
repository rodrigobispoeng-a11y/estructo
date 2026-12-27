"""MET.25s: a chapa de topo parafusada na parede do pilar de tubo retangular (D-4007), a viga no tubo redondo (D-4008), a viga de tubo ou Ue e a mísula dos dois lados na viga muito
inclinada (D-4009), com as contas à mão, com o exemplo resolvido do SCI P358 e com um ensaio publicado.

A viga é a W 310 × 38,7 da MET.25n (d 310, bf 165, tf 9,7 mm), de braço 0,3003 m; os pilares, TR 300 × 200 × 9,5 e TC 323,8 × 12,5 mm.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_chapa_de_topo_na_alma_met25p import DM, D
from test_misula_na_alma_met25n import ALMA, HP, _chapas, _no, _solda
from test_soldas_do_modelo_met25b import _verificador_falso
from test_topo_e_misula_met25i import _conta
from test_viga_na_alma_met25o import BRACO, MESA, _momento

from estructo.aco import alma_fora_do_plano as af
from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import solda_da_misula as dm
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

TUBO, REDONDO, D0, T0 = "TR 300 × 200 × 9,50", "TC 323,80 × 12,50", 323.8, 12.5
NOS_PARAFUSOS, FURA = "Parede do pilar, à flexão nos parafusos", "Parede do pilar, à punção dos parafusos"
FLEXAO, PUNCAO = "Parede do pilar, à flexão", "Parede do pilar, à punção da mesa"
Y, X = (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)


def _com(g, tipo, ids, **dado):
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, tipo, ids, dado)))


def _topo(giro=Y, pilar=TUBO, perfil=None, outra=False, topo=6.0, **v):
    g, p, vigas = _no(giro, misula=lgm.SEM_MISULA, pilar=pilar, outra=outra, topo=topo)
    for b in vigas:
        b.perfil = perfil or b.perfil
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    h = cm.Historico(g.projeto)
    for b in vigas:
        h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, b.id], {"espessura": 16.0, "perna": 8.0, **v})))
    return g, p, vigas


# --- os parafusos na parede do tubo retangular (D-4007) -----------------------------------------------------------------
def _local_a_mao(b0: float, t: float, b: float, c: float, fy: float) -> float:
    """kN: o retângulo b × c que sai da placa engastada, com leques nos cantos e a punção junto (Gomes, Jaspart e Maquoi)."""
    L = b0 - 2 * t
    a = L - b
    k = 1.0 if (b + c) / L > 0.5 else 0.7 + 0.6 * (b + c) / L
    bm_ = max(L * (1 - 0.82 * t ** 2 / c ** 2 * (1 + math.sqrt(1 + 2.8 * c ** 2 / (t * L))) ** 2), 0.0)
    x = 0.0
    if b > bm_:
        x0 = L * ((t / L) ** (2 / 3) + 0.23 * c / L * (t / L) ** (1 / 3)) * (b - bm_) / (L - bm_)
        x = max(-a + math.sqrt(max(a ** 2 - 1.5 * a * c + math.sqrt(3) / 2 * t * (math.pi * math.sqrt(L * (a + x0)) + 4 * c), 0.0)), 0.0)
    return k * t ** 2 * fy * ((math.pi * math.sqrt(L * (a + x)) + 2 * c) / (a + x) + (1.5 * c * x + x ** 2) / (math.sqrt(3) * t * (a + x))) / 1.1 / 1000


@pytest.mark.parametrize("gabarito, linhas, publicado", [(90.0, 4, 437.0), (140.0, 6, 862.0)])
def test_com_o_exemplo_do_sci(gabarito, linhas, publicado):
    """SCI P358, exemplo 3, verificação 15: SHS 250 × 250 × 12,5, fu 470 MPa, M20 roscado na parede, linhas a 70 mm. FRd = 8·Mpl/(1 − β)·(η + 1,5·√(1 − β)·√(1 − γ)), com β = g/(b − 3t),
    γ = d0/(b − 3t) e η = ((n − 1)·p − n·d0/2)/(b − 3t). O 1,5 já desconta a compressão do pilar: sem ela é 2. A nossa conta é a menor entre ela e o mecanismo local."""
    b, t, d0, p, fu = 250.0, 12.5, 20.0, 70.0, 470.0
    L, mpl = b - 3 * t, fu * t ** 2 / 4 / 1.1 / 1000

    def do_sci(fator: float) -> float:
        beta, eta = gabarito / L, ((linhas - 1) * p - linhas * d0 / 2) / L
        return 8 * mpl / (1 - beta) * (eta + fator * math.sqrt(1 - beta) * math.sqrt(1 - d0 / L))
    assert do_sci(1.5) == pytest.approx(publicado, rel=0.01)
    furos = [(k * p / 1000, lado * gabarito / 2000) for k in range(linhas) for lado in (1, -1)]
    nossa = af.flexao_nos_parafusos((b - 2 * t) / 1000, t / 1000, furos, af.diametro_da_cabeca(d0 / 1000), fu, (), 0.0, d0 / 1000)[0]
    assert nossa == pytest.approx(do_sci(2.0), rel=1e-6)
    # o mecanismo da alma do pilar I, que passa por fora das cabeças e não desconta os furos, daria mais
    assert _local_a_mao(b, t, gabarito + 0.9 * 1000 * af.diametro_da_cabeca(d0 / 1000), (linhas - 1) * p + 0.9 * 1000 * af.diametro_da_cabeca(d0 / 1000), fu) > 1.1 * nossa


def test_a_parede_nos_parafusos_a_mao():
    """Três linhas de 3/4": puxa a de cima, a 105 mm do eixo; o retângulo dela sai da parede."""
    g, p, (b,) = _topo()
    v = _verificador_falso(g, {b.id: _momento(20.0)})
    x = _solda(v, g, "CH", "V0")
    q, fy, P = v.prismas[p.id][0], v.aco(v.prismas[p.id][0]).fy, 20 / (0.105 + BRACO / 2)
    b0 = 1000 * float(np.ptp(np.vstack(q.faces[:2])[:, 1]))
    # uma linha: a menor entre as duas contas, e a mesa que empurra, a 255 mm, tira um pouco: do lado dela a placa gira em bloco
    L, furo, largo = b0 - 28.5, D + 1.5, 100 + 0.9 * DM
    beta, vao, a = 100 / L, b0 - 19, (b0 - 19 - largo) / 2
    dos_furos = 2 * fy * 9.5 ** 2 / (1 - beta) * (-furo / 2 / L + 2 * math.sqrt(1 - beta) * math.sqrt(1 - furo / L)) / 1.1 / 1000
    lado = 4 * math.sqrt(2 * vao / a)
    inteira = 4 * 0.9 * DM / a + 2 * lado
    perto = min(1.0, (inteira - lado + 2 * 255.15 / a + 2 * vao / 255.15) / inteira)
    rd = min(dos_furos, _local_a_mao(b0, 9.5, largo, 0.9 * DM, fy)) * perto
    assert (_conta(x, NOS_PARAFUSOS).sd, _conta(x, NOS_PARAFUSOS).rd) == (pytest.approx(P, rel=1e-3), pytest.approx(rd, rel=1e-3))
    assert _conta(x, FURA).rd == pytest.approx(2 * math.pi * DM * 9.5 * 0.6 * fy / 1.1 / 1000, rel=1e-3)
    # a mesa que empurra se espalha pela chapa, na mesma parede
    assert _conta(x, FLEXAO).sd == pytest.approx(P, rel=1e-3) and _conta(x, PUNCAO).sd == pytest.approx(P, rel=1e-3)
    avisos = "; ".join(x.avisos)
    assert na.PORCA_POR_DENTRO in avisos and na.NO_TUBO not in avisos and na.SEM_O_PILAR in avisos


def test_as_duas_paredes_do_tubo_tem_a_sua_largura():
    rd = {}
    for giro in (Y, X):
        g, _p, (b,) = _topo(giro)
        x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "CH", "V0")
        rd[round(next(c.valor for c in _conta(x, NOS_PARAFUSOS).passos if c.simbolo == "Largura do tubo"))] = _conta(x, NOS_PARAFUSOS).rd
    assert set(rd) == {200, 300} and rd[200] > rd[300]


def test_a_compressao_enfraquece_a_parede_nos_parafusos():
    """kn = 1,3 − 0,4·n/β, com β do retângulo que sai."""
    furos, L = [(0.0, -0.05), (0.0, 0.05)], 0.281
    livre = af.flexao_nos_parafusos(L, 0.0095, furos, DM / 1000, 345.0, (), 0.0)[0]
    beta = (100 + 0.9 * DM) / 300
    assert af.flexao_nos_parafusos(L, 0.0095, furos, DM / 1000, 345.0, (), 0.8)[0] == pytest.approx((1.3 - 0.4 * 0.8 / beta) * livre)
    assert af.flexao_nos_parafusos(L, 0.0095, furos, DM / 1000, 345.0, (), -0.8)[0] == pytest.approx(livre)


def test_parafusos_quase_da_largura_do_tubo():
    """150 mm num tubo de 200: (150 + 0,9·dm)/200 = 0,90, e as paredes ao lado escoam, 2·t·(0,9·dm + 5·t) por linha."""
    g, p, _b = _topo()
    aco = _verificador_falso(g, {}).aco(_verificador_falso(g, {}).prismas[p.id][0])
    contas = {c.titulo: c for c in af.conferir_a_parede_nos_parafusos(50.0, 0.181, 0.0095, [(0.0, -0.075), (0.0, 0.075)], D / 1000, aco)}
    assert contas["Paredes do pilar ao lado dos parafusos, ao escoamento"].rd == pytest.approx(aco.fy * 9.5 * 2 * (0.9 * DM + 47.5) / 1.1 / 1000, rel=1e-3)


def test_a_chapa_da_outra_parede_nao_muda_esta():
    g, _p, (b, d) = _topo(outra=True)
    contas = [_conta(_solda(_verificador_falso(g, {b.id: _momento(20.0), d.id: _momento(M)}), g, "CH", "V0"), NOS_PARAFUSOS) for M in (0.0, 20.0, -20.0)]
    assert len({(round(c.sd, 6), round(c.rd, 6)) for c in contas}) == 1


def test_parede_fina_nao_atende():
    g, _p, (b,) = _topo(pilar="TR 300 × 200 × 6,30")
    assert _solda(_verificador_falso(g, {b.id: _momento(40.0)}), g, "CH", "V0").situacao == sm.NAO_ATENDE


# --- o tubo redondo (D-4008) --------------------------------------------------------------------------------------------
def _redondo(b: float, fy: float, t: float = T0, d0: float = D0) -> float:
    """kN: NBR 16239, Tabela 3, sem o ganho 1 + 0,25η; e γn = 1,1 acima de 350 MPa (6.1.2 g)."""
    return fy * t ** 2 * (4.4 + 22 * (b / d0) ** 2) / 1.1 / (1.1 if fy > 350 else 1.0) / 1000


def test_o_redondo_com_o_ensaio_publicado():
    """IPE 240 (h 240, b 120, tf 9,8 mm) soldada em tubo de 219,1 × 6 mm de 348,2 MPa: a EN 1993-1-8 dá 37 kN·m aos autores, e o ensaio, 45 (cíclico) e 52 kN·m (PMC7372386). A EN
    dá à ligação inteira 1 + 0,25·h/d0 vezes a de uma mesa; a NBR 16239 (Tabela 3) tira esse ganho do momento da viga I."""
    de_uma = af.flexao_do_redondo(0.2191, 0.006, 0.120, 348.2) * 0.2302
    assert de_uma * (1 + 0.25 * 240 / 219.1) == pytest.approx(37.0, rel=0.02)
    assert 0.6 * 45 < de_uma < 45


def test_a_viga_no_tubo_redondo():
    g, p, (b,) = _no(Y, misula=lgm.SEM_MISULA, pilar=REDONDO)
    v = _verificador_falso(g, {b.id: _momento(20.0)})
    x = _solda(v, g, "P", "V0")
    fy, P = v.aco(v.prismas[p.id][0]).fy, 20 / BRACO
    assert (_conta(x, FLEXAO).sd, _conta(x, FLEXAO).rd) == (pytest.approx(P, rel=1e-3), pytest.approx(_redondo(165, fy), rel=1e-3))
    assert _conta(x, PUNCAO).rd == pytest.approx(2.2 * T0 * 0.60 * fy / 1.1 * 165 / 1000, rel=1e-3)                   # Tabela 3, modo D, σ·t1 = P/b
    assert _conta(x, MESA).rd == pytest.approx(10 * T0 / D0 * fy * T0 / (345 * 9.7) * 165 * 9.7 * 345 / 1.1 / 1000, rel=1e-3)
    avisos = "; ".join(x.avisos)
    assert na.SEM_O_RECORTE not in avisos and "não foi conferida" not in avisos
    # os cordões dão a volta na viga: antes, só uma faceta de 21 mm da curva contava
    assert np.ptp([q[1] for reta in x.linhas for q in reta]) == pytest.approx(0.165, abs=0.001)


@pytest.mark.parametrize("graus", [0.0, 30.0, 77.0, 180.0])
def test_o_redondo_e_igual_de_qualquer_lado(graus):
    g, p, (b,) = _no(Y, misula=lgm.SEM_MISULA, pilar=REDONDO)
    a = math.radians(graus)
    b.fim = (4 * math.cos(a), 50.0 + 4 * math.sin(a), 3.5)
    _com(g, lgm.VIGA_SOLDADA, [p.id, b.id], misula=lgm.SEM_MISULA)
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [-20 * math.sin(a), 20 * math.cos(a), 0.0])}), g, "P", "V0")
    fy = _verificador_falso(g, {}).aco(_verificador_falso(g, {}).prismas[p.id][0]).fy
    assert (_conta(x, FLEXAO).sd, _conta(x, FLEXAO).rd) == (pytest.approx(20 / BRACO, rel=1e-3), pytest.approx(_redondo(165, fy), rel=1e-3))


def test_o_que_diminui_a_parede_do_redondo():
    g, p, _b = _no(Y, misula=lgm.SEM_MISULA, pilar=REDONDO)
    aco = _verificador_falso(g, {}).aco(_verificador_falso(g, {}).prismas[p.id][0])

    def rd(acima=(), abaixo=(), **k):
        return next(c.rd for c in af.conferir_o_redondo(-50.0, D0 / 1000, T0 / 1000, 0.165, 0.0097, aco, acima, abaixo, **k) if c.titulo == FLEXAO)
    livre = rd()
    assert rd(n=0.6) == pytest.approx((1 - 0.3 * 0.6 * 1.6) * livre) and rd(n=-0.6) == livre                      # a tração do pilar não ajuda nem atrapalha
    assert rd(acima=((af.IGUAL, 0.3003),)) == pytest.approx((1 + 0.25 * 310 / D0) / 2 * livre)                     # as duas mesas juntas: a força normal da viga
    assert rd(acima=((af.OPOSTA, 0.3003),)) == livre
    assert rd(ao_lado=True) == pytest.approx(0.67 * livre)
    assert rd(acima=((af.PONTA, 0.01),)) < rd(acima=((af.PONTA, 0.10),)) < livre == rd(acima=((af.PONTA, 2.0),))


@pytest.mark.parametrize("tubo, passa", [("TC 323,80 × 6,30", False), ("TC 323,80 × 8,00", True)])
def test_a_faixa_da_tabela(tubo, passa):
    """d0/t0 até 50: 323,8/6,3 = 51,4."""
    g, _p, (b,) = _no(Y, misula=lgm.SEM_MISULA, pilar=tubo)
    x = _solda(_verificador_falso(g, {b.id: _momento(3.0)}), g, "P", "V0")
    assert _conta(x, "Espessura mínima da parede do tubo").ok is passa


def test_a_viga_de_lado_no_redondo():
    """Uma viga a 90° em planta pode empurrar enquanto esta puxa: μ = 0,67. A do lado oposto, na mesma linha, não muda."""
    g, p, vigas = _no(Y, misula=lgm.SEM_MISULA, pilar=REDONDO, outra=True)
    b = vigas[0]
    so = _conta(_solda(_verificador_falso(g, {x.id: _momento(20.0) for x in vigas}), g, "P", "V0"), FLEXAO).rd
    outra = bm.BarraMetalica("V2", inicio=(0.0, 50.0, 3.5), fim=(0.0, 54.0, 3.5), perfil=b.perfil, funcao="Viga")
    g.e.barras_metalicas.append(outra)
    cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, outra.id], {"misula": lgm.SEM_MISULA})))
    com = _conta(_solda(_verificador_falso(g, {x.id: _momento(20.0) for x in (*vigas, outra)}), g, "P", "V0"), FLEXAO).rd
    fy = _verificador_falso(g, {}).aco(_verificador_falso(g, {}).prismas[p.id][0]).fy
    assert so == pytest.approx(min(5.5 / (1 - 0.81 * 165 / D0), 4.4 + 22 * (165 / D0) ** 2) * fy * T0 ** 2 / 1.1 / 1000, rel=1e-3) and com == pytest.approx(0.67 * so)


def test_a_misula_no_redondo_nao_sai_atende():
    g, _p, (b,) = _no(Y, pilar=REDONDO)
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "P", next(n for n in _chapas(g) if n.startswith("MM")))
    assert x.situacao == sm.SEM_CONTA


# --- a viga de tubo e a de Ue (D-4009) ----------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil, h, b, t", [("TR 150 × 100 × 6,30", 150.0, 100.0, 6.3), ("Ue 300 × 85 × 25 × 3,00", 300.0, 85.0, 3.0)])
def test_a_viga_de_tubo_e_de_ue_na_alma_do_pilar(perfil, h, b, t):
    g, p, (viga,) = _no(Y, misula=lgm.SEM_MISULA)
    viga.perfil = perfil
    _com(g, lgm.VIGA_SOLDADA, [p.id, viga.id], misula=lgm.SEM_MISULA)
    x = _solda(_verificador_falso(g, {viga.id: _momento(10.0)}), g, "P", "V0")
    vao, tw = 224.6, 10.5
    a = (vao - b) / 2
    u, z = math.sqrt(vao * a), h - t                                                 # as duas mesas ao contrário, a z uma da outra
    dentro = min(2 * u / a + 2 * vao / u, z / a + 2 * vao / z)
    rd = (2 * t / a + 2 * u / a + 2 * vao / u + dentro) * 345 * tw ** 2 / 4 / 1.1 / 1000
    assert (_conta(x, ALMA).sd, _conta(x, ALMA).rd) == (pytest.approx(10 / (z / 1000), rel=1e-3), pytest.approx(rd, rel=1e-3))
    assert na.SO_I_OU_U not in "; ".join(x.avisos)


def test_a_viga_de_tubo_do_outro_lado_soma():
    """Uma igual para cada lado da alma, com o mesmo momento em volta do mesmo eixo: as mesas empurram para o mesmo lado, e a força dobra."""
    g, p, vigas = _no(Y, misula=lgm.SEM_MISULA, outra=True)
    for b in vigas:
        b.perfil = "TR 150 × 100 × 6,30"
    x = _solda(_verificador_falso(g, {b.id: _momento(5.0) for b in vigas}), g, "P", "V0")
    assert _conta(x, ALMA).sd == pytest.approx(2 * 5 / 0.1437, rel=1e-3)


def test_a_viga_de_tubo_no_tubo_fica_abaixo_da_norma():
    """EN 1993-1-8, tabela 7.14, viga RHS a 90°: M = fy·t0²·h1·(1/(2η) + 2/√(1 − β) + η/(1 − β)), que conta também as paredes em pé da viga. A nossa, só as mesas, fica do lado seguro."""
    g, p, (viga,) = _no(X, misula=lgm.SEM_MISULA, pilar=TUBO)
    viga.perfil = "TR 150 × 100 × 6,30"
    _com(g, lgm.VIGA_SOLDADA, [p.id, viga.id], misula=lgm.SEM_MISULA)
    v = _verificador_falso(g, {viga.id: _momento(5.0)})
    x = _solda(v, g, "P", "V0")
    b0, fy = 1000 * na._perfil(na._apoio(v.prismas[p.id][0], np.array([1.0, 0.0, 0.0]))).h / 1000, v.aco(v.prismas[p.id][0]).fy  # noqa: SLF001
    beta, eta = 100 / b0, 150 / b0
    M = fy * 9.5 ** 2 * 150 * (1 / (2 * eta) + 2 / math.sqrt(1 - beta) + eta / (1 - beta)) / 1.1 / 1e6
    assert 0.5 * M < _conta(x, FLEXAO).rd * 0.1437 < M


def test_a_viga_de_tubo_por_chapa_parafusada_no_tubo():
    g, _p, (b,) = _topo(perfil="TR 150 × 100 × 6,30", sobra_cima=80.0, sobra_baixo=80.0)
    x = _solda(_verificador_falso(g, {b.id: _momento(5.0)}), g, "CH", "V0")
    assert _conta(x, NOS_PARAFUSOS).sd > 0 and "não foi conferida" not in "; ".join(x.avisos)


# --- a mísula dos dois lados na viga muito inclinada (D-4009) -----------------------------------------------------------
@pytest.mark.parametrize("pilar, conta", [(HP, ALMA), (TUBO, FLEXAO)])
@pytest.mark.parametrize("sobe", [1.2, -1.2, 1.6])
def test_as_duas_misulas_dividem_o_momento(pilar, conta, sobe):
    """O binário é entre as mesas das duas mísulas. Os fundos delas ficam a mais de 15 cm um do outro ao longo da viga, e a conta ficava com a mesa oposta da própria viga, de braço menor."""
    g, _p, (b,) = _no(Y, pilar=pilar, misula=lgm.MISULA_DOIS, sobe=sobe)
    v = _verificador_falso(g, {b.id: _momento(20.0)})
    q = v.prismas[b.id][0]
    duas = dm.mesas(v, q)
    fundos = [q.local(m.fundo) for m in duas]
    assert abs(fundos[0][0] - fundos[1][0]) > dm.MESMO_APOIO and all(len(dm.do_outro_lado(v, m)) == 1 for m in duas)
    braco = abs(fundos[0][2] - fundos[1][2])
    # a força ao longo da viga, M/braço; na normal do pilar, pela inclinação da mesa. A aba mostra a pior das duas
    pior = max(20 / braco * abs(m.ao_longo[0]) / abs(m.ao_longo @ q.R[:, 0]) for m in duas)
    contas = [c for x in v.todas_as_soldas() for c in x.conferencias if c.titulo == conta]
    assert contas and all(c.sd == pytest.approx(pior, rel=1e-3) for c in contas)


def test_o_momento_vem_do_fundo_mais_perto_do_apoio():
    """Com cortante, o momento muda de um fundo para o outro: nas duas mesas vale o maior, o do fundo mais perto do pilar."""
    g, _p, (b,) = _no(Y, misula=lgm.MISULA_DOIS, sobe=1.2)
    v = _verificador_falso(g, {b.id: _momento(20.0)})
    q = v.prismas[b.id][0]
    duas = dm.mesas(v, q)
    s = [dm.secao_do_apoio(v, m) for m in duas]
    assert s[0] == pytest.approx(s[1]) == pytest.approx(min(float(q.local(m.fundo)[0]) for m in duas))


def _par(pilar, viga, pontas):
    """O verificador com só o pilar e a viga, soldados um no outro."""
    g, *_ = _no(misula=lgm.SEM_MISULA)
    for nome in ("barras_metalicas", "chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    g.e.barras_metalicas += [pilar, viga]
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=pilar.id, secundarias=[viga.id], tipo=ps.FILETE, perna=8.0, lados=ps.CONTORNO))
    return _verificador_falso(g, pontas)


@pytest.mark.parametrize("ponta", [-0.05, -0.10, -0.30])
def test_a_viga_por_cima_do_tubo_redondo_se_solda_no_circulo(ponta):
    """A viga apoiada no topo do pilar: o cordão dá a volta no tubo, π·d (o de facetas, um pouco menos), e não no quadrado que o circunscreve, 4·d."""
    p = bm.BarraMetalica("P", inicio=(0, 50, 0), fim=(0, 50, 3.5), perfil="TC 141,30 × 6,30", funcao=bm.PILAR)
    b = bm.BarraMetalica("V", inicio=(ponta, 50, 3.623), fim=(4, 50, 3.623), perfil=HP, funcao="Viga")
    x = next(iter(_par(p, b, {b.id: ([0.0, 0.0, -100.0], [0.0, 17.0, 0.0]), p.id: ([0.0, 0.0, 100.0], [0.0, 17.0, 0.0])}).todas_as_soldas()))
    assert 0.7 * math.pi * 141.3 < x.comprimento <= math.pi * 141.3 + 1 and (x.comprimento == pytest.approx(math.pi * 141.3, rel=0.01) or ponta > -0.0707)
    assert _conta(x, "Metal da solda").ok is False


def test_a_viga_de_tubo_redondo_no_topo_do_pilar_nao_vira_quadrado():
    p = bm.BarraMetalica("P", inicio=(0, 50, 0), fim=(0, 50, 3.612), perfil=HP, funcao=bm.PILAR)
    p.angulo = bm.giro_para(p.inicio, p.fim, X)
    b = bm.BarraMetalica("V", inicio=(0.0, 50, 3.5), fim=(4, 50, 3.5), perfil="TC 219,10 × 8,00", funcao="Viga")
    v = _par(p, b, {b.id: ([0.0, 0.0, -20.0], [0.0, 20.0, 0.0]), p.id: ([0.0, 0.0, 20.0], [0.0, 20.0, 0.0])})
    assert sm._no_plano(v.prismas[b.id][0], v.prismas[p.id][0]) is v.prismas[b.id][0]  # noqa: SLF001


@pytest.mark.parametrize("fora, confere", [(0.010, True), (0.060, False), (0.120, False)])
def test_a_viga_fora_do_eixo_do_redondo_nao_sai_atende(fora, confere):
    p = bm.BarraMetalica("P", inicio=(0, 50, 0), fim=(0, 50, 6), perfil=REDONDO, funcao=bm.PILAR)
    b = bm.BarraMetalica("V", inicio=(0, 50 + fora, 3.5), fim=(4, 50 + fora, 3.5), perfil="W 310 × 38,7", funcao="Viga")
    x = next(iter(_par(p, b, {b.id: _momento(5.0)}).todas_as_soldas()))
    assert (x.situacao != sm.SEM_CONTA) is confere
    assert confere or na.FORA_DO_EIXO in x.motivo


def test_a_chapa_de_topo_no_redondo_avisa():
    g, _p, (b,) = _topo(pilar=REDONDO)
    avisos = [a for x in _verificador_falso(g, {b.id: _momento(20.0)}).todas_as_soldas() for a in x.avisos]
    assert na.NO_REDONDO in "; ".join(avisos)


def test_a_viga_de_tubo_fura_o_redondo_so_por_fora():
    """NBR 16239, Tabela 3: com a viga de tubo retangular, 1,1·t0 no lugar de 2,2·t0; e com vigas dos dois lados, d0/t0 até 40 (6.2.1)."""
    g, p, (viga,) = _no(Y, misula=lgm.SEM_MISULA, pilar=REDONDO)
    viga.perfil = "TR 150 × 100 × 6,30"
    _com(g, lgm.VIGA_SOLDADA, [p.id, viga.id], misula=lgm.SEM_MISULA)
    v = _verificador_falso(g, {viga.id: _momento(5.0)})
    fy = v.aco(v.prismas[p.id][0]).fy
    assert _conta(_solda(v, g, "P", "V0"), PUNCAO).rd == pytest.approx(1.1 * T0 * 0.60 * fy / 1.1 * 100 / 1000, rel=1e-3)
    aco = v.aco(v.prismas[p.id][0])
    assert [af.conferir_o_redondo(-50.0, 0.3238, 0.007, 0.165, 0.0097, aco, (), (), em_x=x)[0].ok for x in (False, True)] == [True, False]      # 46,3


def test_a_mesa_estreita_no_redondo_sai_da_faixa_da_norma():
    """NBR 16239, Tabela 3: β de 0,4 ou mais e altura da viga até 4·d0."""
    g, p, _b = _no(Y, misula=lgm.SEM_MISULA, pilar=REDONDO)
    aco = _verificador_falso(g, {}).aco(_verificador_falso(g, {}).prismas[p.id][0])

    def ok(b, h):
        contas = {c.titulo: c.ok for c in af.conferir_o_redondo(-1.0, D0 / 1000, T0 / 1000, b / 1000, 0.0097, aco, (), (), h=h / 1000)}
        return contas[af.MESA_ESTREITA], contas[af.VIGA_ALTA]
    assert [ok(129, 310), ok(130, 1290), ok(130, 1300)] == [(False, True), (True, True), (True, False)]


@pytest.mark.parametrize("altura", [3.367, 3.377, 3.397, 3.499, 3.500])
def test_a_viga_que_entalha_o_topo_do_tubo_redondo_tambem_se_solda_no_circulo(altura):
    """O eixo da viga abaixo do topo do pilar, e a ponta dela além do eixo dele: o contato é o topo do tubo, e o cordão não passa de π·d."""
    p = bm.BarraMetalica("P", inicio=(0, 50, 0), fim=(0, 50, 3.5), perfil="TC 141,30 × 6,30", funcao=bm.PILAR)
    b = bm.BarraMetalica("V", inicio=(-0.10, 50, altura), fim=(4, 50, altura), perfil=HP, funcao="Viga")
    x = next(iter(_par(p, b, {b.id: ([0.0, 0.0, -100.0], [0.0, 17.0, 0.0]), p.id: ([0.0, 0.0, 100.0], [0.0, 17.0, 0.0])}).todas_as_soldas()))
    assert x.comprimento == pytest.approx(math.pi * 141.3, rel=0.01) and _conta(x, "Metal da solda").ok is False


@pytest.mark.parametrize("outra", [False, True])
def test_com_vigas_dos_dois_lados_o_redondo_vai_ate_40(outra):
    """d0/t0 = 219,1/4,75 = 46,1: passa com uma viga só (50), e não com as duas (40)."""
    g, _p, vigas = _no(Y, misula=lgm.SEM_MISULA, pilar="TC 219,10 × 4,75", outra=outra)
    x = _solda(_verificador_falso(g, {b.id: _momento(2.0) for b in vigas}), g, "P", "V0")
    c = _conta(x, "Espessura mínima da parede do tubo")
    assert (c.ok, c.rd) == (not outra, pytest.approx(219.1 / (40 if outra else 50)))


@pytest.mark.parametrize("tubo, titulo", [("TC 141,30 × 6,30", "Largura máxima da mesa em relação ao tubo"), ("TC 88,90 × 2,00", "Espessura mínima da parede do tubo")])
def test_a_mesa_mais_larga_que_o_tubo_e_a_parede_fina_nao_atendem(tubo, titulo):
    """NBR 16239: largura até o diâmetro (6.2.1 a) e parede de 2,5 mm ou mais (6.1.2 h)."""
    g, _p, (b,) = _no(Y, misula=lgm.SEM_MISULA, pilar=tubo)
    x = _solda(_verificador_falso(g, {b.id: _momento(0.5)}), g, "P", "V0")
    assert x.situacao == sm.NAO_ATENDE and _conta(x, titulo).ok is False


def test_com_vigas_opostas_vale_a_menor_das_duas_formulas():
    """NBR 16239, Tabela 3: em X, 5,5/(1 − 0,81β); perto de β = 1 a de um lado só, 4,4 + 22β², dá menos."""
    def k(beta):
        return af.flexao_do_redondo(0.2, 0.01, 0.2 * beta, 300.0, True) * 1.1 * 1000 / (300 * 100)
    assert (k(0.8), k(1.0)) == (pytest.approx(5.5 / (1 - 0.81 * 0.8)), pytest.approx(26.4))
