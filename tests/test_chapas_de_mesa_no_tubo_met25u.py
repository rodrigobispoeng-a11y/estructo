"""MET.25u: as chapas nas mesas da viga, recortadas na curva do pilar de tubo redondo (pedido do Eng. Rodrigo de 27/12/2026).

A viga W 310 × 38,7 (d 310, bf 165 mm) com o eixo em z = 3,50 m chega ao pilar TC 323,80 × 12,50 (raio 161,9), com chapas de 165 × 12,5 em cima e embaixo das mesas. Contas à mão, em mm:
no meio a chapa encosta a 161,9 do eixo do tubo e nas quinas a √(161,9² − 82,5²) = 139,30: a curva tem 22,60 de fundo. As duas chapas, de meio a meio, ficam a 310 + 12,5 = 322,5
uma da outra, e é esse o braço do momento.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_misula_na_alma_met25n import _chapas, _no, _solda
from test_reforco_da_alma_met25g import _conta
from test_soldas_do_modelo_met25b import _verificador_falso
from test_viga_na_alma_met25o import _momento

from estructo.aplicacoes import choques_da_ligacao as ch
from estructo.aplicacoes import ligar_pecas as lp
from estructo.aplicacoes import mesas_no_tubo as mt
from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

D0, R, T0, REDONDO = 323.8, 161.9, 12.5, "TC 323,80 × 12,50"
B, T, BRACO = 165.0, 12.5, 0.3225
NA_PONTA = math.sqrt(R ** 2 - 82.5 ** 2)
LARGURA = {lgm.PARAFUSADA: B, lgm.SOLDADA: 140.0}      # a soldada, mais estreita que a mesa da viga, para caber o cordão de obra
MEDIDAS = {"t_mesa": T, "perna_mesa": 8.0, "perna": 6.0}
FLEXAO, PUNCAO, METAL, CHAPA = "Parede do pilar, à flexão", "Parede do pilar, à punção da mesa", "Metal da solda", "Chapa da mesa, na largura efetiva"


def _ligar(graus: float = 0.0, pilar: str = REDONDO, y: float = 0.0, outras=(), **v):
    """O pilar em x = 0, y = 50 e a viga saindo dele a `graus` em planta, a `y` m do eixo; `outras`: os ângulos das demais."""
    g, p, (b,) = _no((0.0, 1.0, 0.0), misula=lgm.SEM_MISULA, pilar="HP 250 × 62,0")
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    p.perfil, vigas = pilar, [b]
    b_ = LARGURA[v.get("prender", lgm.PARAFUSADA)]
    valores = {**MEDIDAS, "largura_cima": b_, "largura_baixo": b_, **v}
    for k in range(len(outras)):
        vigas.append(bm.BarraMetalica(f"V{k + 1}", inicio=b.inicio, fim=b.fim, perfil=b.perfil, funcao="Viga"))
        g.e.barras_metalicas.append(vigas[-1])
    h = cm.Historico(g.projeto)
    for x, a in zip(vigas, map(math.radians, (graus, *outras))):
        c, s = math.cos(a), math.sin(a)
        x.inicio, x.fim = (-y * s, 50.0 + y * c, 3.5), (4 * c - y * s, 50.0 + 4 * s + y * c, 3.5)
        novas = lp.candidatas(g.e, lgm.MESAS, [p.id, x.id], valores)
        assert novas, lp.porque_nao(g.e, lgm.MESAS, [p.id, x.id])
        h.executar(lgm.lancar(g.e, novas))
    return g, p, vigas


def _pontos(c) -> np.ndarray:
    """mm, do eixo do pilar, os cantos da chapa no plano do meio da espessura."""
    return 1000 * (np.array([c.ponto(*q) for q in c.contorno]) - (0.0, 50.0, 3.5))


def _de(c) -> np.ndarray:
    return np.hypot(*_pontos(c)[:, :2].T)


def _na_curva(c) -> np.ndarray:
    return _pontos(c)[_de(c) < R + 0.02]


# --- a geometria --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("prender", [lgm.PARAFUSADA, lgm.SOLDADA])
def test_a_borda_das_chapas_segue_o_tubo(prender):
    """Na de 140 mm, a quina fica a √(161,9² − 70²) = 145,99."""
    g, _p, _v = _ligar(prender=prender)
    largura = LARGURA[prender]
    quina = math.sqrt(R ** 2 - (largura / 2) ** 2)
    for nome, z in (("CM1", 155 + T / 2), ("CM2", -155 - T / 2)):
        q = _na_curva(c := _chapas(g)[nome])
        assert len(q) >= 9 and np.hypot(q[:, 0], q[:, 1]) == pytest.approx(R, abs=0.002)
        assert q[:, 0].min() == pytest.approx(quina, abs=0.002) and q[:, 0].max() == pytest.approx(R, abs=0.002)
        assert np.ptp(q[:, 1]) == pytest.approx(largura, abs=0.002) and _pontos(c)[:, 2] == pytest.approx(z, abs=0.01)
        # a área: o retângulo do eixo do tubo à ponta, menos o que está debaixo do arco, ∫ √(R² − u²) du
        ponta, meia = _pontos(c)[:, 0].max(), largura / 2
        arco = meia * quina + R ** 2 * math.asin(meia / R)
        assert 1e6 * abs(ps._area(c.contorno)) == pytest.approx(largura * ponta - arco, rel=1e-3)  # noqa: SLF001
    assert not [n for n in _chapas(g) if n.startswith("EN")]                              # no tubo não há enrijecedor entre as mesas


@pytest.mark.parametrize("graus", [0.0, 30.0, 77.0, 200.0])
@pytest.mark.parametrize("prender", [lgm.PARAFUSADA, lgm.SOLDADA])
def test_de_qualquer_lado_sem_bater_no_tubo(graus, prender):
    g, _p, _v = _ligar(graus, prender=prender)
    a = math.radians(graus)
    for nome in ("CM1", "CM2"):
        q = _na_curva(_chapas(g)[nome])
        assert (q[:, 0] * math.cos(a) + q[:, 1] * math.sin(a)).min() == pytest.approx(math.sqrt(R ** 2 - (LARGURA[prender] / 2) ** 2), abs=0.002)
    # a chapa da alma, de 8 mm ao lado da alma, encosta no tubo com a quina de dentro
    assert _de(_chapas(g)["CA"]).min() == pytest.approx(R, abs=0.01)
    [x] = g.e.ligacoes_metalicas
    assert not x.problema and not ch.da_ligacao(g.e, x, gl.gerar(g.e, x))


def test_a_viga_um_pouco_fora_do_eixo_tambem_encosta():
    """A 10 mm do eixo, as quinas ficam a 92,5 e 72,5 dele: √(161,9² − 92,5²) = 132,87 e √(161,9² − 72,5²) = 144,76."""
    g, _p, _v = _ligar(y=0.010)
    q = _na_curva(_chapas(g)["CM1"])
    q = q[np.argsort(q[:, 1])]
    assert (q[0, :2], q[-1, :2]) == (pytest.approx([144.76, -72.5], abs=0.01), pytest.approx([132.87, 92.5], abs=0.01))
    assert np.hypot(q[:, 0], q[:, 1]) == pytest.approx(R, abs=0.002)


def test_o_comprimento_e_os_furos_contam_da_coroa():
    g, _p, _v = _ligar(prender=lgm.PARAFUSADA, na_mesa=2, borda_mesa=60.0, passos_mesa="70", gabarito=90.0)
    furos = sorted({round(1000 * q[0], 2) for x in g.e.parafusos_metalicos if abs(x.direcao[2]) > 0.9 for q in x.lugares})
    assert furos == pytest.approx([R + 60, R + 130], abs=0.02)
    g, _p, _v = _ligar(prender=lgm.SOLDADA, comprimento=250.0)
    assert _pontos(_chapas(g)["CM1"])[:, 0].max() == pytest.approx(R + 250, abs=0.02)


@pytest.mark.parametrize("pilar, v, motivo", [
    ("TC 141,30 × 6,30", {}, "mais larga que o tubo"),
    ("TR 300 × 200 × 6,30", {}, "tubo redondo"),
])
def test_o_que_a_macro_recusa(pilar, v, motivo):
    with pytest.raises((cm.ComandoRecusado, AssertionError, lgm.LigacaoInvalida), match=motivo):
        _ligar(pilar=pilar, **v)


def test_as_medidas_automaticas_cabem_no_tubo():
    """No TC 168,30 as chapas saem com 165 mm, a largura da mesa da viga; a parede e a perna usam a espessura do tubo."""
    g, p, (b,) = _ligar(pilar="TC 168,30 × 8,00", prender=lgm.PARAFUSADA, largura_cima=None, largura_baixo=None, t_mesa=None, perna_mesa=None, perna=None)
    assert all(np.ptp(_pontos(_chapas(g)[n])[:, 1]) <= 168.3 for n in ("CM1", "CM2"))


# --- as soldas ----------------------------------------------------------------------------------------------------------
def _parede(fy: float, b: float = B) -> float:
    """kN: NBR 16239, Tabela 21, chapa de través em tubo circular, e γn = 1,1 acima de 350 MPa (6.1.2 g)."""
    return fy * T0 ** 2 * (4.4 + 22 * (b / D0) ** 2) / 1.1 / (1.1 if fy > 350 else 1.0) / 1000


def _acos(v, g, p):
    return v.aco(v.prismas[p.id][0]).fy, next(v.aco(q).fy for c in g.e.chapas_metalicas if c.nome.endswith("CM1") for q in v.prismas[c.id])


@pytest.mark.parametrize("graus", [0.0, 30.0, 77.0])
@pytest.mark.parametrize("prender", [lgm.PARAFUSADA, lgm.SOLDADA])
def test_o_momento_vai_pelas_chapas(graus, prender):
    g, p, (b,) = _ligar(graus, prender=prender)
    a = math.radians(graus)
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [-20 * math.sin(a), 20 * math.cos(a), 0.0])})
    fy, fy_chapa = _acos(v, g, p)
    P, b_ = 20 / BRACO, LARGURA[prender]
    efetiva = min(10 * T0 / D0 * fy * T0 / (fy_chapa * T), 1.0)
    for nome in ("CM1", "CM2"):
        x = _solda(v, g, "P", nome)
        assert (_conta(x, FLEXAO).sd, _conta(x, FLEXAO).rd) == (pytest.approx(P, rel=1e-3), pytest.approx(_parede(fy, b_), rel=1e-3))
        assert _conta(x, FLEXAO).item == "NBR 16239, Tabela 21"
        assert _conta(x, PUNCAO).rd == pytest.approx(2.2 * T0 * 0.60 * fy / 1.1 * b_ / 1000, rel=1e-3)
        assert _conta(x, CHAPA).rd == pytest.approx(efetiva * b_ * T * fy_chapa / 1.1 / 1000, rel=1e-3)
        # dois filetes na largura toda, na parte da largura que conta
        assert x.comprimento == pytest.approx(2 * b_, abs=0.5)
        assert _conta(x, METAL).sd == pytest.approx(P / (2 * b_ / 1000) / efetiva, rel=2e-3)
        assert x.situacao == sm.ATENDE and mt.SO_A_CALCULADORA in "; ".join(x.avisos)


def test_a_normal_se_divide_e_a_cortante_fica_na_alma():
    """N = 30 kN puxa as duas chapas, 15 em cada uma; M = 20 kN·m, ± 62,0; V = −40 kN, só na chapa da alma."""
    g, p, (b,) = _ligar()
    v = _verificador_falso(g, {b.id: _momento(20.0, 30.0, 0.0)})
    sds = sorted(_conta(_solda(v, g, "P", n), FLEXAO).sd for n in ("CM1", "CM2"))
    assert sds == pytest.approx([20 / BRACO - 15, 20 / BRACO + 15], rel=1e-3)
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, -40.0], [0.0, 0.0, 0.0])})
    x = _solda(v, g, "P", "CA")
    alto = np.ptp(_pontos(_chapas(g)["CA"])[:, 2])
    assert x.comprimento == pytest.approx(2 * alto, abs=0.5) and _conta(x, METAL).sd == pytest.approx(40 / (2 * alto / 1000), rel=1e-3)
    assert mt.SO_A_CORTANTE in x.avisos


def test_o_momento_se_leva_a_face_do_tubo():
    """V = −40 kN no eixo do pilar, com M = 0 ali: na face, a 161,9 mm, sobram 40 · 0,1619 = 6,476 kN·m."""
    g, _p, (b,) = _ligar()
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, -40.0], [0.0, 0.0, 0.0])})
    no = next(n for n in v.de if n[0] == b.id and n[-1] == 0)
    onde = float(v._da_ponta(no)[3][0])  # noqa: SLF001
    assert _conta(_solda(v, g, "P", "CM1"), FLEXAO).sd == pytest.approx(40 * abs(onde - R / 1000) / BRACO, rel=1e-3)


def test_o_momento_de_lado_e_a_torcao():
    """Mz = 3 kN·m: metade em cada chapa, no plano dela. A Tabela 21 dá Mop = 0,5·b·N: a força equivalente é 2·1,5/0,165 = 18,2 kN na flexão da parede; na punção (σ = N/A + M/W),
    6·1,5/0,165 = 54,5 kN. Mx = 3 kN·m: ± 3/0,3225 = 9,3 kN de lado em cada chapa, ao longo do cordão."""
    g, _p, (b,) = _ligar()
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [0.0, 0.0, 3.0])}), g, "P", "CM1")
    assert (_conta(x, FLEXAO).sd, _conta(x, PUNCAO).sd) == (pytest.approx(2 * 1.5 / 0.165, rel=1e-3), pytest.approx(6 * 1.5 / 0.165, rel=1e-3))
    x = _solda(v := _verificador_falso(g, {b.id: ([0.0, 0.0, 0.0], [3.0, 0.0, 0.0])}), g, "P", "CM1")
    fy, fy_chapa = _acos(v, g, _p)
    efetiva = min(10 * T0 / D0 * fy * T0 / (fy_chapa * T), 1.0)
    assert _conta(x, METAL).sd == pytest.approx(3 / BRACO / (2 * B / 1000) / efetiva, rel=2e-3)


def test_a_solda_da_chapa_na_viga_leva_a_mesma_forca():
    """A chapa de 130 mm, mais estreita que a mesa, com dois cordões ao longo e um na ponta."""
    g, _p, (b,) = _ligar(prender=lgm.SOLDADA, largura_cima=130.0, largura_baixo=130.0, comprimento=250.0, folga=12.0, perna_viga=8.0)
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "V0", "CM1")
    assert x.comprimento == pytest.approx(2 * 238 + 130, abs=1.0)
    assert _conta(x, METAL).sd == pytest.approx(20 / BRACO / (x.comprimento / 1000), rel=5e-3)


def test_a_chapa_mais_larga_que_a_mesa_se_solda_nas_bordas_dela():
    """Dois cordões ao longo da mesa, de 250 − 12 = 238 mm."""
    g, _p, (b,) = _ligar(prender=lgm.SOLDADA, largura_baixo=200.0, comprimento=250.0, folga=12.0, perna_viga=8.0)
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "V0", "CM2")
    assert x.comprimento == pytest.approx(2 * 238, abs=1.0) and _conta(x, METAL).sd == pytest.approx(20 / BRACO / 0.476, rel=5e-3)


def test_vigas_dos_dois_lados_e_de_traves():
    """Com uma igual do lado oposto, a conta da chapa dos dois lados; com outra a 90° em planta, mais μ = 0,67 (D-4008)."""
    fy = None
    for outras, fator in (((180.0,), 1.0), ((90.0,), 0.67)):
        g, p, vigas = _ligar(outras=outras)
        v = _verificador_falso(g, {x.id: ([0.0, 0.0, 0.0], [0.0, 0.0, 0.0]) for x in vigas} | {vigas[0].id: _momento(20.0)})
        fy = _acos(v, g, p)[0]
        nome = next(c.nome.rsplit(".", 1)[-1] for c in g.e.chapas_metalicas if c.id == g.e.ligacoes_metalicas[0].criadas["CM1"])
        x = next(s for s in v.todas_as_soldas() if set(s.pecas) == {p.id, g.e.ligacoes_metalicas[0].criadas["CM1"]})
        dos_dois = min(5.5 / (1 - 0.81 * B / D0), 4.4 + 22 * (B / D0) ** 2) * fy * T0 ** 2 / 1.1 / 1000
        assert nome and _conta(x, FLEXAO).rd == pytest.approx(fator * (dos_dois if outras == (180.0,) else _parede(fy)), rel=1e-3)


@pytest.mark.parametrize("y", [0.0002, -0.004, 0.010, -0.016])
def test_ate_5_por_cento_fora_do_eixo_a_conta_e_a_mesma(y):
    """Os cordões se medem na corda da curva, um pouco inclinada: a 16 mm do eixo, entre √(161,9² − 98,5²) e √(161,9² − 66,5²), 166,1 mm em 165."""
    g, p, (b,) = _ligar(y=y)
    fundos = [math.sqrt(R ** 2 - (1000 * y + lado * B / 2) ** 2) for lado in (1, -1)]
    v = _verificador_falso(g, {b.id: _momento(20.0)})
    for nome in ("CM1", "CM2"):
        x = _solda(v, g, "P", nome)
        assert (_conta(x, FLEXAO).sd, _conta(x, FLEXAO).rd) == (pytest.approx(20 / BRACO, rel=1e-3), pytest.approx(_parede(_acos(v, g, p)[0]), rel=1e-3))
        assert x.situacao == sm.ATENDE and x.comprimento == pytest.approx(2 * math.hypot(B, fundos[0] - fundos[1]), abs=0.1)


@pytest.mark.parametrize("graus, y, pilar", [(109.5, 0.0, REDONDO), (109.5, 0.004, "TC 273,00 × 12,50"), (153.3, 0.004, "TC 219,10 × 8,00")])
def test_a_chapa_da_alma_tem_os_dois_cordoes_em_qualquer_direcao(graus, y, pilar):
    g, _p, (b,) = _ligar(graus, y=y, pilar=pilar)
    x = _solda(_verificador_falso(g, {b.id: ([0.0, 0.0, -40.0], [0.0, 0.0, 0.0])}), g, "P", "CA")
    assert x.situacao == sm.ATENDE and x.comprimento == pytest.approx(2 * np.ptp(_pontos(_chapas(g)["CA"])[:, 2]), abs=0.5)


def test_a_viga_fora_do_eixo_nao_sai_atende():
    g, _p, (b,) = _ligar(y=0.030)
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "P", "CM1")
    assert x.situacao == sm.SEM_CONTA and na.FORA_DO_EIXO in x.motivo


def test_sem_uma_das_chapas_nao_ha_conta():
    g, _p, (b,) = _ligar()
    fora = next(c.id for c in g.e.chapas_metalicas if c.nome.endswith("CM2"))
    g.e.chapas_metalicas[:] = [c for c in g.e.chapas_metalicas if c.id != fora]
    for s in g.e.soldas_metalicas:
        s.secundarias = [i for i in s.secundarias if i != fora]
    x = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "P", "CM1")
    assert x.situacao == sm.SEM_CONTA and x.motivo == mt.SO_UMA


def test_a_chapa_simples_sozinha_no_tubo_redondo():
    """Ela se solda no plano que tangencia o tubo, em qualquer direção da viga; a parede do tubo com a chapa em pé ainda não se confere."""
    for graus in (0.0, 3.0, 3.75, 10.6, 30.0, 77.0):                      # as facetas do tubo do desenho estão a 3,75° + 7,5°·k
        g, p, (b,) = _ligar(graus)
        for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
            getattr(g.e, nome).clear()
        cm.Historico(g.projeto).executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.SIMPLES, [p.id, b.id], {})))
        [x] = _verificador_falso(g, {b.id: _momento(0.0, 0.0, -40.0)}).todas_as_soldas()
        assert x.situacao == sm.SEM_CONTA and x.comprimento == pytest.approx(2000 * np.ptp([q[1] for q in g.e.chapas_metalicas[0].contorno]), abs=1) and x.motivo == mt.EM_PE_SOZINHA


# --- o desenho e a fábrica ----------------------------------------------------------------------------------------------
def test_os_cordoes_seguem_a_curva():
    from estructo.aplicacoes import soldas_no_desenho as sd
    g, _p, (b,) = _ligar(30.0)
    s = _solda(_verificador_falso(g, {b.id: _momento(20.0)}), g, "P", "CM1")
    c = _chapas(g)["CM1"]
    for linhas in (s.linhas, [r for x in sd.da_peca(g.e, c.id) for r in x.linhas]):
        q = 1000 * (np.array(linhas).reshape(-1, 3) - (0.0, 50.0, 3.5))
        assert np.hypot(q[:, 0], q[:, 1]) == pytest.approx(R, abs=0.4)
        na_viga = q[:, 0] * math.cos(math.pi / 6) + q[:, 1] * math.sin(math.pi / 6)
        assert na_viga.min() == pytest.approx(NA_PONTA, abs=0.4)


def test_a_vista_do_painel_mostra_a_curva():
    g, _p, _v = _ligar()
    [x] = g.e.ligacoes_metalicas
    vista = gl.gerar(g.e, x).vista
    ys = [y for _x, y in vista.contorno]
    assert min(ys) == pytest.approx(NA_PONTA - R, abs=0.01) and len(vista.contorno) > 10


def test_a_prancha_da_o_raio_da_chapa():
    from estructo.aplicacoes import metalica_desenho as md
    g, _p, _v = _ligar()
    [c] = [c for c in g.e.chapas_metalicas if c.nome.endswith("CM1")]
    nomes = frozenset(i.nome for i in md.inventario(md.montar(g.e)) if c.id in i.elementos)
    docs, _avisos = md.documentos(g.e, (), md.Escolha(desenhos=nomes))
    textos = [getattr(y, "texto", "") or "" for doc in docs for o in doc.objetos for y in (o.primitiva, o.anotacao)]
    assert "R161,9" in textos


def test_as_chapas_do_mesmo_tubo_saem_com_o_mesmo_raio():
    """TC 273,00: raio 136,5. Uma chapa saía R136 e a outra R137."""
    from estructo.aplicacoes import metalica_desenho as md
    for largura in (135.0, 195.0):
        g, _p, _v = _ligar(pilar="TC 273,00 × 12,50", prender=lgm.SOLDADA, largura_cima=largura, largura_baixo=largura)
        [c] = [c for c in g.e.chapas_metalicas if c.nome.endswith("CM1")]
        docs, _avisos = md.documentos(g.e, (), md.Escolha(desenhos=frozenset(i.nome for i in md.inventario(md.montar(g.e)) if c.id in i.elementos)))
        assert "R136,5" in {getattr(y, "texto", "") for doc in docs for o in doc.objetos for y in (o.primitiva, o.anotacao)}


def test_o_arquivo_de_cnc_leva_o_arco_da_chapa():
    from estructo.aplicacoes import exportar_cnc as ec
    g, _p, _v = _ligar(prender=lgm.SOLDADA)
    pecas = [q.peca for q in ec.linhas(g.e) if q.peca is not None]
    raios = {round(abs(p.raio), 0) for x in pecas for c in x.contornos for p in c.pontos if p.raio}
    assert 162.0 in raios
