"""MET.38b: as chapas nas mesas da viga, o cruzamento em X e a chapa em volta do pilar no 3D.

Oráculos à mão. Pilar W 200 × 46,1 (H): d 203, bf 203, tw 7,2 mm, face da mesa a 101,5 mm do eixo. Viga W 310 × 38,7 com o eixo em z = 4 m: d 310, bf 165, tw 5,8 mm,
mesas em z = 3,845 e 4,155 m, face da alma a 2,9 mm. Cantoneira L 3" × 1/4": abas de 76,2 mm, o centro de gravidade a 21,4 mm da quina e a 38,1 − 21,4 = 16,7 mm do meio
da aba, que é por onde a barra se lança.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import chapa
from test_macros_do_assento_met14k3 import W, H, caixa, cena, da_barra, lugares, solda_de

from estructo.aplicacoes import choques_da_ligacao as ch
from estructo.aplicacoes import ligar_pecas as lp
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

L, DUPLA = 'L 3" × 1/4"', '2L 3" × 3/16" (6,3 mm)'
MAIOR = "W 200 × 59,0"
CG, MM = 0.0167, 2e-4                                       # m


def fazer(g, tipo, *pecas, **valores):
    """Cria pelos cliques, com o que a janela refaz junto."""
    novas = lp.candidatas(g.e, tipo, [x.id for x in pecas], valores)
    assert novas, lp.porque_nao(g.e, tipo, [x.id for x in pecas])
    g.h.executar(lgm.ajustar_ligacoes(g.e, lgm.lancar(g.e, novas)))
    return next(x for x in g.e.ligacoes_metalicas if x.id == novas[-1].id)


def sem_choques(g):
    for x in g.e.ligacoes_metalicas:
        assert not x.problema
        assert not ch.da_ligacao(g.e, x, gl.gerar(g.e, x))


def desvios(g, b):
    return {k: d for x in g.e.ligacoes_metalicas for i, k, d in x.desvios if i == b.id}


# --- as chapas nas mesas ------------------------------------------------------------------------------------------------------
NAS_MESAS = {"t_mesa": 12.5, "folga": 12.0, "linhas": 3, "borda": 50.0, "passos": "75", "altura": 230.0, "largura": 90.0, "espessura": 8.0, "diametro": '3/4"'}


def test_chapas_parafusadas_nas_mesas():
    g = cena()
    x = fazer(g, lgm.MESAS, g.C1, g.V1, **NAS_MESAS, largura_cima=140.0, largura_baixo=140.0, na_mesa=2, borda_mesa=60.0, passos_mesa="70", gabarito=90.0)
    assert x.pecas == [g.V1.id, g.C1.id]
    # em x, da face do pilar a 60 + 70 mm e à borda do furo
    cima, baixo, alma = (caixa(chapa(g, x, k)) for k in ("CM1", "CM2", "CA"))
    assert cima[:3] == pytest.approx([0.1015, 49.930, 4.155], abs=MM) and cima[4:] == pytest.approx([50.070, 4.1675], abs=MM)
    assert baixo[:3] == pytest.approx([0.1015, 49.930, 3.8325], abs=MM) and baixo[4:] == pytest.approx([50.070, 3.845], abs=MM)
    assert cima[3] - 0.2315 >= 1.25 * 0.01905 and cima[3] == baixo[3]
    assert alma == pytest.approx([0.1015, 50.0029, 3.885, 0.1915, 50.0109, 4.115], abs=MM)
    assert da_barra(g, g.V1)[0] == pytest.approx(0.1015 + 0.012, abs=MM)
    assert [p[0::2] for p in lugares(g, x, "PF")] == [(0.1515, z) for z in (3.925, 4.0, 4.075)]
    for k in ("PF2", "PF3"):
        assert [p[:2] for p in lugares(g, x, k)] == [(0.1615, 49.955), (0.1615, 50.045), (0.2315, 49.955), (0.2315, 50.045)]
    # nenhuma solda na viga: as chapas saem da fábrica no pilar
    assert all(s.uniao == ps.FABRICA and s.principal == g.C1.id for s in g.e.soldas_metalicas)
    sem_choques(g)


def test_chapas_soldadas_nas_mesas_em_obra():
    """A de cima, mais estreita que a mesa de 165, leva o cordão nas bordas dela; a de baixo, mais larga, nas bordas da mesa."""
    g = cena()
    x = fazer(g, lgm.MESAS, g.C1, g.V1, **NAS_MESAS, prender=lgm.SOLDADA, largura_cima=130.0, largura_baixo=200.0, comprimento=250.0, perna_viga=8.0)
    assert caixa(chapa(g, x, "CM1")) == pytest.approx([0.1015, 49.935, 4.155, 0.3515, 50.065, 4.1675], abs=MM)
    assert caixa(chapa(g, x, "CM2")) == pytest.approx([0.1015, 49.900, 3.8325, 0.3515, 50.100, 3.845], abs=MM)
    for k in ("CM1", "CM2"):
        no_pilar, na_viga = sorted(solda_de(g, x, k), key=lambda s: s.uniao == ps.OBRA)
        assert (no_pilar.principal, no_pilar.uniao) == (g.C1.id, ps.FABRICA) and (na_viga.principal, na_viga.uniao, na_viga.perna) == (g.V1.id, ps.OBRA, 8.0)
    assert "PF2" not in x.criadas
    sem_choques(g)


def test_a_viga_do_outro_lado_usa_os_mesmos_enrijecedores():
    g = cena(outra=((0.0, 50.0, 4.0), (-6.0, 50.0, 4.0)))
    a, b = fazer(g, lgm.MESAS, g.C1, g.V1), fazer(g, lgm.MESAS, g.C1, g.V2)
    assert sum(k.startswith("EN") for k in a.criadas) == 4 and not any(k.startswith("EN") for k in b.criadas)
    sem_choques(g)


def test_o_pilar_que_acaba_antes_da_chapa_de_cima():
    g = cena(pilar=((0.0, 50.0, 0.0), (0.0, 50.0, 4.155)))
    with pytest.raises(cm.ComandoRecusado, match="C1"):
        fazer(g, lgm.MESAS, g.C1, g.V1)


# --- o cruzamento em X ----------------------------------------------------------------------------------------------------------
def painel(perfil=L, ao_contrario=False):
    """Duas diagonais de 5 × 3 m entre dois pilares, no plano y = 50; ao contrário, as abas vão para o mesmo lado."""
    g = cena()
    g.e.barras_metalicas.remove(g.V1)
    g.C2 = bm.BarraMetalica("C2", inicio=(5.0, 50.0, 0.0), fim=(5.0, 50.0, 6.0), perfil=H, funcao="Pilar")
    g.C2.angulo = g.C1.angulo
    g.D1 = bm.BarraMetalica("D1", inicio=(0.0, 50.0, 0.5), fim=(5.0, 50.0, 3.5), perfil=perfil, funcao="Diagonal")
    g.D2 = bm.BarraMetalica("D2", inicio=(5.0, 50.0, 0.5), fim=(0.0, 50.0, 3.5), perfil=perfil, funcao="Diagonal")
    if ao_contrario:
        g.D2.inicio, g.D2.fim = g.D2.fim, g.D2.inicio
    g.e.barras_metalicas += [g.C2, g.D1, g.D2]
    return g


def nas_pontas(g):
    for d in (g.D1, g.D2):
        for c in (g.C1, g.C2):
            fazer(g, lgm.NO, c, d)


NO_MEIO = {"espessura": 8.0, "folga": 20.0, "passo": 60.0, "borda": 35.0, "gabarito_primeira": 45.0, "gabarito_segunda": 45.0, "diametro": '5/8"'}
RUMO = np.array([5.0, 3.0]) / math.hypot(5.0, 3.0)


def test_cruzamento_com_chapa_no_meio():
    """Os centros de gravidade, 16,7 mm abaixo dos eixos lançados, se cruzam em x = 2,5 e z = 2 − 16,7/cos θ. Os furos correm a 45 − 21,4 = 23,6 mm deles."""
    g = painel()
    x = fazer(g, lgm.CRUZAMENTO, g.D1, g.D2, **NO_MEIO)
    centro = np.array([2.5, 2.0 - CG / RUMO[0]])
    n1, r2, n2 = np.array([-RUMO[1], RUMO[0]]), np.array([RUMO[0], -RUMO[1]]), np.array([RUMO[1], RUMO[0]])
    furos = {k: np.array([p[0::2] for p in lugares(g, x, k)]) - centro for k in ("PF", "PF2", "PF3")}
    assert np.sort(furos["PF"] @ RUMO) == pytest.approx([-0.030, 0.030], abs=MM) and furos["PF"] @ n1 == pytest.approx([0.0236] * 2, abs=MM)
    # a quina da interrompida que mais avança fica a 20 mm da que passa, e o furo, a 35 da ponta. Com n1·n2 = 0,4706 e n1·r2 = −0,8824: do lado de baixo,
    # 0,8824 s = 21,4 + 20 + 0,4706 · 54,8, s = 76,1 mm; do de cima, 0,8824 s = 54,8 + 20 + 0,4706 · 21,4, s = 96,2 mm. O comprimento se arredonda para cima.
    for k, ponta in (("PF2", 0.0761), ("PF3", 0.0962)):
        s = np.sort(np.abs(furos[k] @ r2))
        assert s[1] - s[0] == pytest.approx(0.060, abs=MM) and furos[k] @ n2 == pytest.approx([0.0236] * 2, abs=MM)
        assert ponta + 0.035 - MM < s[0] < ponta + 0.035 + 0.003
    assert caixa(chapa(g, x, "CH1"))[1::3] == pytest.approx([49.996, 50.004], abs=MM)          # a chapa no plano das duas, uma de cada lado
    assert da_barra(g, g.D1)[1] == pytest.approx(50.004, abs=MM) and da_barra(g, g.D2)[4] == pytest.approx(49.996, abs=MM)
    assert not [c for c in x.cortes if c[0] == g.D1.id] and [c for c in x.cortes if c[0] == g.D2.id]
    sem_choques(g)


def test_a_primeira_clicada_e_a_que_passa():
    g = painel()
    x = fazer(g, lgm.CRUZAMENTO, g.D2, g.D1)
    assert x.pecas == [g.D2.id, g.D1.id] and {c[0] for c in x.cortes} == {g.D1.id}


def test_cruzamento_com_um_parafuso():
    """Costas com costas em y = 50. As linhas dos furos, 45 − 38,1 = 6,9 mm acima dos eixos, se cruzam em z = 2 + 6,9/cos θ."""
    g = painel()
    x = fazer(g, lgm.CRUZAMENTO, g.D1, g.D2, como=lgm.UM_PARAFUSO, gabarito_primeira=45.0, gabarito_segunda=45.0)
    [(px, _py, pz)] = lugares(g, x, "PF")
    assert (px, pz) == pytest.approx((2.5, 2.0 + 0.0069 / RUMO[0]), abs=MM)
    assert da_barra(g, g.D1)[1] == pytest.approx(50.0, abs=MM) and da_barra(g, g.D2)[4] == pytest.approx(50.0, abs=MM)
    assert not x.cortes and "CH1" not in x.criadas
    sem_choques(g)
    g = painel(ao_contrario=True)
    with pytest.raises(cm.ComandoRecusado, match="D1 e D2 têm as costas para o mesmo lado"):
        fazer(g, lgm.CRUZAMENTO, g.D1, g.D2, como=lgm.UM_PARAFUSO)


@pytest.mark.parametrize("ao_contrario, t", [(False, 9.5), (True, 8.0)])
@pytest.mark.parametrize("antes", [True, False])
def test_as_chapas_das_pontas_mandam_no_plano(ao_contrario, t, antes):
    """As chapas de nó de 9,5 mm deixam as barras a 4,75 mm do plano. Entre costas opostas cabe a chapa de 9,5; do mesmo lado, a usual de 8, encostada nas duas. Tanto
    faz criar o cruzamento antes ou depois delas."""
    g = painel(ao_contrario=ao_contrario)
    if antes:
        nas_pontas(g)
    x = fazer(g, lgm.CRUZAMENTO, g.D1, g.D2)
    if not antes:
        nas_pontas(g)
        x = next(q for q in g.e.ligacoes_metalicas if q.id == x.id)
    c = caixa(chapa(g, x, "CH1"))
    assert c[4] == pytest.approx(50.00475, abs=MM) and c[4] - c[1] == pytest.approx(t / 1000, abs=MM)
    assert da_barra(g, g.D1)[1] == pytest.approx(50.00475, abs=MM)
    assert not x.desvios
    sem_choques(g)


def test_o_calco_no_vao_das_chapas_das_pontas():
    g = painel()
    nas_pontas(g)
    x = fazer(g, lgm.CRUZAMENTO, g.D1, g.D2, como=lgm.UM_PARAFUSO)
    assert caixa(chapa(g, x, "CH1"))[1::3] == pytest.approx([49.99525, 50.00475], abs=MM)
    assert any("calço de 9,5 mm" in a for a in gl.gerar(g.e, x).avisos)
    sem_choques(g)


def test_barra_dupla_abraca_a_chapa_do_afastamento_dela():
    g = painel(DUPLA)
    x = fazer(g, lgm.CRUZAMENTO, g.D1, g.D2)
    c = caixa(chapa(g, x, "CH1"))
    assert c[4] - c[1] == pytest.approx(0.0063, abs=MM) and not x.desvios
    sem_choques(g)
    g = painel(DUPLA)
    with pytest.raises(cm.ComandoRecusado, match="afastamento da barra dupla é de 6,3 mm"):
        fazer(g, lgm.CRUZAMENTO, g.D1, g.D2, espessura=12.5)


def test_por_que_as_duas_nao_se_cruzam():
    g = painel()
    longe = bm.BarraMetalica("D3", inicio=(0.0, 50.0, 3.5), fim=(5.0, 50.0, 6.0), perfil=L, funcao="Diagonal")
    g.e.barras_metalicas.append(longe)
    assert not lp.candidatas(g.e, lgm.CRUZAMENTO, [g.D1.id, longe.id])
    assert "D1 e D3 não se cruzam" in lp.porque_nao(g.e, lgm.CRUZAMENTO, [g.D1.id, longe.id])
    x = fazer(g, lgm.CRUZAMENTO, g.D1, g.D2)
    assert f"já estão ligadas por {x.nome}" in lp.porque_nao(g.e, lgm.CRUZAMENTO, [g.D1.id, g.D2.id])


def test_desfazer_devolve_as_barras():
    g = painel()
    antes = da_barra(g, g.D2)
    fazer(g, lgm.CRUZAMENTO, g.D1, g.D2)
    assert da_barra(g, g.D2) != antes
    g.h.desfazer()
    assert da_barra(g, g.D2) == antes and not g.e.chapas_metalicas


# --- a chapa em volta do pilar -------------------------------------------------------------------------------------------------------
def vao(perfil=L, x=5.0, y=5.0, altas=W, z=4.0):
    """Quatro pilares, quatro vigas com os topos no mesmo nível e as duas diagonais horizontais. `altas`: o perfil das vigas ao longo de y."""
    from estructo.modelo.perfis_metalicos import perfil as pf
    g, cantos = cena(), [(0.0, 50.0), (x, 50.0), (x, 50.0 + y), (0.0, 50.0 + y)]
    desce = (pf(altas).h - pf(W).h) / 2000
    C = [bm.BarraMetalica(f"C{k + 1}", inicio=(*p, 0.0), fim=(*p, 6.0), perfil=H, funcao="Pilar", angulo=g.C1.angulo) for k, p in enumerate(cantos)]
    V = [bm.BarraMetalica(f"V{k + 1}", inicio=(*cantos[k], 4.0 - desce * (k % 2)), fim=(*cantos[(k + 1) % 4], 4.0 - desce * (k % 2)), perfil=altas if k % 2 else W, funcao="Viga")
         for k in range(4)]
    D = [bm.BarraMetalica(f"H{k + 1}", inicio=(*cantos[k], z), fim=(*cantos[k + 2], z), perfil=perfil, funcao="Contraventamento", angulo=math.pi / 2 if perfil == DUPLA else 0.0)
         for k in range(2)]
    g.e.barras_metalicas = [*C, *V, *D]
    return SimpleNamespace(projeto=g.projeto, e=g.e, h=g.h, C=C, V=V, D=D)


NO_CANTO = {"espessura": 8.0, "altura": -60.0, "solda_primeira": 150.0, "solda_segunda": 130.0, "recorte": 20.0, "folga": 20.0, "passo": 60.0, "borda": 35.0, "gabarito": 45.0,
            "diametro": '5/8"', "perna": 6.0}


@pytest.mark.parametrize("trocadas", [False, True])
def test_chapa_em_volta_do_pilar(trocadas):
    """A chapa encosta nas almas, a 2,9 mm do eixo, começa a 101,5 + 20 mm do eixo do pilar e segue o comprimento soldado de cada viga: 150 na primeira clicada e 130 na
    segunda. O eixo da barra passa pelo do pilar, e os furos correm a 45 − 21,4 mm dele."""
    g = vao()
    vigas = (g.V[3], g.V[0]) if trocadas else (g.V[0], g.V[3])
    x = fazer(g, lgm.EM_VOLTA, g.C[0], *vigas, g.D[0], **NO_CANTO)
    assert x.pecas == [g.C[0].id, *(v.id for v in vigas), g.D[0].id]
    c = chapa(g, x, "CH1")
    pontos = np.array([c.ponto(*p) for p in c.contorno]) - (0.0, 50.0, 4.0)
    na_x, na_y = pontos[np.abs(pontos[:, 1] - 0.0029) < MM], pontos[np.abs(pontos[:, 0] - 0.0029) < MM]
    em_x, em_y = (0.130, 0.150) if trocadas else (0.150, 0.130)
    assert (na_x[:, 0].min(), na_x[:, 0].max()) == pytest.approx((0.1215, 0.1215 + em_x), abs=MM)
    assert (na_y[:, 1].min(), na_y[:, 1].max()) == pytest.approx((0.1215, 0.1215 + em_y), abs=MM)
    assert caixa(c)[2::3] == pytest.approx([3.936, 3.944], abs=MM)
    furos = np.array(lugares(g, x, "PF"))[:, :2] - (0.0, 50.0)
    assert np.abs(furos @ (-1, 1)) / math.sqrt(2) == pytest.approx([0.0236] * 2, abs=MM)
    assert np.ptp(furos @ (1, 1)) / math.sqrt(2) == pytest.approx(0.060, abs=MM)
    assert da_barra(g, g.D[0])[2] == pytest.approx(3.944, abs=MM)                          # a aba em cima da chapa
    # de fábrica só numa viga: nas duas, elas sairiam presas uma na outra
    primeira, segunda = sorted(solda_de(g, x, "CH1"), key=lambda s: s.uniao == ps.OBRA)
    assert (primeira.principal, primeira.uniao) == (vigas[0].id, ps.FABRICA) and (segunda.principal, segunda.uniao) == (vigas[1].id, ps.OBRA)
    sem_choques(g)


@pytest.mark.parametrize("perfil", [L, DUPLA])
def test_o_contraventamento_inteiro_no_plano_das_vigas(perfil):
    """Uma chapa em cada canto e o cruzamento no meio: as cinco chapas ficam na altura em que as barras foram lançadas, e cada barra, reta e de nível."""
    g = vao(perfil, y=4.0)
    for c, a, b, d in ((0, 0, 3, 0), (2, 1, 2, 0), (1, 0, 1, 1), (3, 2, 3, 1)):
        fazer(g, lgm.EM_VOLTA, g.C[c], g.V[a], g.V[b], g.D[d])
    fazer(g, lgm.CRUZAMENTO, *g.D)
    assert len(g.e.chapas_metalicas) == 5
    for c in g.e.chapas_metalicas:
        z0, z1 = caixa(c)[2::3]
        assert (z0 + z1) / 2 == pytest.approx(4.0, abs=MM)
    for d in g.D:
        ds = desvios(g, d)
        assert ds[0] == pytest.approx(ds[1], abs=1e-4)
    sem_choques(g)
    # o pilar trocado refaz a chapa dele e o cruzamento, e as outras ficam
    antes = {c.id: caixa(c) for c in g.e.chapas_metalicas}
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.alterar(g.e, g.C[0].id, perfil=MAIOR)))
    depois = {c.id: caixa(c) for c in g.e.chapas_metalicas}
    assert len(depois) == 5 and len([i for i in antes if antes[i] != depois[i]]) == 1
    sem_choques(g)


def test_vigas_de_alturas_diferentes_com_o_topo_nivelado():
    """W 410 × 38,8 (d 399): o eixo dela 44,5 mm abaixo. A altura da chapa se mede da primeira clicada."""
    g = vao(altas="W 410 × 38,8")
    x = fazer(g, lgm.EM_VOLTA, g.C[0], g.V[3], g.V[0], g.D[0], altura=0.0)
    assert sum(caixa(chapa(g, x, "CH1"))[2::3]) / 2 == pytest.approx(4.0 - 0.0445, abs=MM)
    sem_choques(g)


def test_a_barra_na_altura_da_mesa_vai_para_a_alma():
    g = vao(z=4.155)
    x = fazer(g, lgm.EM_VOLTA, g.C[0], g.V[0], g.V[3], g.D[0])
    assert sum(caixa(chapa(g, x, "CH1"))[2::3]) / 2 == pytest.approx(4.0, abs=MM)
    assert any("para baixo com ela" in a for a in gl.gerar(g.e, x).avisos)
    sem_choques(g)


def test_as_quatro_pecas_que_nao_servem_dizem_por_que():
    g = vao(x=8.0, y=2.0)
    with pytest.raises(cm.ComandoRecusado, match="H1 .*entre 15° e 75°"):
        fazer(g, lgm.EM_VOLTA, g.C[0], g.V[0], g.V[3], g.D[0])
    with pytest.raises(cm.ComandoRecusado, match="H2"):
        fazer(g, lgm.EM_VOLTA, g.C[0], g.V[0], g.V[3], g.D[1])


# --- pela ferramenta «Ligar peças» ------------------------------------------------------------------------------------------------------
def test_ligar_pecas_oferece_as_tres():
    g = vao(y=4.0)
    assert lgm.MESAS in lp.servem(g.e, [g.C[0].id, g.V[0].id])
    assert lp.servem(g.e, [g.C[0].id, g.V[0].id, g.V[3].id, g.D[0].id])[0] == lgm.EM_VOLTA
    p = painel()
    assert lp.servem(p.e, [p.D1.id, p.D2.id])[0] == lgm.CRUZAMENTO
    assert lp.servem(p.e, [p.C1.id, p.D1.id])[0] == lgm.NO
