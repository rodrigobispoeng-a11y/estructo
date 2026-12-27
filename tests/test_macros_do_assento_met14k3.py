"""MET.14k3: as macros da viga em assento e da viga sobre o apoio no 3D, e o assento calculado que se importa.

Oráculos à mão. Pilar W 200 × 46,1 (H) em x = 0, com a alma no plano da viga: d 203, bf 203, tf 11, tw 7,2 mm, face em x = 101,5 mm. Viga W 310 × 38,7 com o eixo em
z = 4 m: d 310, bf 165, tf 9,7, tw 5,8 mm, face de baixo em z = 3,845 m e a de cima em 4,155 m.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import cantos, chapa, fazer
from test_ligacoes_do_projeto_met29 import A572, dimensionada, do_projeto, galpao, importar, leitura, macro, na_mesa
from test_vistas_de_trabalho_met20c import _galpao

from estructo.aco import fabricacao as fb
from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as mef
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.geometria import ligacoes_assento as la
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.solidos import solidos_do_elemento
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

W, Y, Z = "W 310 × 38,7", 50.0, 4.0
H = next(n for n in pf.catalogo() if n.startswith("W 200 × 46,1"))
FACE, D = 0.1015, 0.310


def cena(viga=((0.0, Y, Z), (6.0, Y, Z)), pilar=((0.0, Y, 0.0), (0.0, Y, 6.0)), outra=None, na_alma=False, perfil_outra=W, perfil=H):
    p, e = _galpao()
    b = {"C1": bm.BarraMetalica("C1", inicio=pilar[0], fim=pilar[1], perfil=perfil, funcao="Pilar"), "V1": bm.BarraMetalica("V1", inicio=viga[0], fim=viga[1], perfil=W, funcao="Viga")}
    b["C1"].angulo = bm.giro_para(b["C1"].inicio, b["C1"].fim, (0.0, 1.0, 0.0) if na_alma else (1.0, 0.0, 0.0))
    if outra:
        b["V2"] = bm.BarraMetalica("V2", inicio=outra[0], fim=outra[1], perfil=perfil_outra, funcao="Viga")
    e.barras_metalicas += b.values()
    return SimpleNamespace(projeto=p, e=e, h=cm.Historico(p), **b)


def caixa(c):
    q = cantos(c)
    return [round(float(v), 4) for v in (*q.min(0), *q.max(0))]


def da_barra(g, b):
    cs = np.array([s.caixa for s in solidos_do_elemento(g.e, b.id)])
    return [round(float(v), 4) for v in (*cs[:, :3].min(0), *cs[:, 3:].max(0))]


def lugares(g, x, chave):
    return sorted(tuple(round(c, 4) for c in p) for p in next(q for q in g.e.parafusos_metalicos if q.id == x.criadas[chave]).lugares)


def solda_de(g, x, chave):
    """A solda que prende a peça `chave` da macro."""
    return [s for s in g.e.soldas_metalicas if s.id in x.criadas.values() and (x.criadas[chave] in s.secundarias or x.criadas[chave] == s.principal)]


# --- a viga em assento --------------------------------------------------------------------------------------------------------
def test_cantoneira_de_assento_encosta_na_face_do_pilar_e_embaixo_da_viga():
    g = cena()
    x, = fazer(g, lgm.ASSENTO, g.V1, g.C1, projecao=127.0, espessura=16.0, largura=180.0, folga=12.0, linhas=1, borda=60.0, gabarito=90.0, linhas_no_pilar=1,
               furo_no_pilar=80.0, gabarito_no_pilar=110.0, trava_aba=76.2, trava_t=6.3, trava_largura=165.0, trava_furo=50.0, trava_gabarito=100.0, diametro='3/4"')
    cl, ct = chapa(g, x, "CL"), chapa(g, x, "CT")
    assert (cl.perfil, ct.perfil) == ('L 5" × 5/8"', 'L 3" × 1/4"')
    assert caixa(cl) == pytest.approx([FACE, Y - 0.09, 3.845 - 0.127, FACE + 0.127, Y + 0.09, 3.845], abs=1e-4)
    assert caixa(ct) == pytest.approx([FACE, Y - 0.0825, 4.155, FACE + 0.0762, Y + 0.0825, 4.155 + 0.0762], abs=1e-4)
    assert da_barra(g, g.V1)[0] == pytest.approx(FACE + 0.012, abs=1e-4)                      # a folga
    # cada fila: a da viga a 60 mm da face; a do pilar 80 mm abaixo da viga; as da trava a 50 mm da quina
    filas = {(round(a[0][0], 4), round(a[0][2], 4)): (round(a[0][1], 4), round(a[1][1], 4)) for a in (lugares(g, x, k) for k in x.criadas if k.startswith("PF"))}
    ao_longo = {k: v for k, v in filas.items()}
    assert len(ao_longo) == 4 and all(b - a in (pytest.approx(0.09), pytest.approx(0.11), pytest.approx(0.10)) for a, b in filas.values())
    assert sorted(z for _x, z in filas) == pytest.approx([3.845 - 0.080, 3.845 + 0.0097, 4.155 - 0.0097, 4.155 + 0.050], abs=2e-4)
    assert sorted(a for a, z in filas if abs(z - Z) < 0.15) == pytest.approx([FACE + 0.050, FACE + 0.060], abs=1e-4)
    assert not [s for s in g.e.soldas_metalicas if s.id in x.criadas.values()]


def test_a_aba_do_perfil_tem_material_so_nas_duas_abas():
    """O volume da cantoneira é a área da seção do catálogo pelo comprimento: 37,8 cm² na de 5" × 5/8", com 20 cm, dão 5,9 kg, já sem os furos de 21 mm."""
    g = cena()
    x, = fazer(g, lgm.ASSENTO, g.V1, g.C1, projecao=127.0, espessura=16.0, largura=200.0)
    area = 2 * 127.0 * 15.88 - 15.88 ** 2                                                   # mm², sem as curvas da laminação
    f = fb.fabricacao(g.e)
    m = next(m for m in f.marcas if m.marca.startswith("CL") and "5\"" in m.peca.perfil)
    assert m.peca.peso_do_perfil == pytest.approx(area * 200.0 * 7850e-9, rel=0.03)


def test_cantoneiras_soldadas_e_trava_soldada_na_obra():
    g = cena()
    x, = fazer(g, lgm.ASSENTO, g.V1, g.C1, prender=lgm.SOLDADA, trava=lgm.TRAVA_SOLDADA, perna_mesa=8.0, perna=5.0)
    (assento,), da_trava = solda_de(g, x, "CL"), solda_de(g, x, "CT")
    assert (assento.principal, assento.perna, assento.lados, assento.uniao) == (g.C1.id, 8.0, ps.DOIS_LADOS, ps.FABRICA)
    assert {s.uniao for s in da_trava} == {ps.OBRA} and {s.principal for s in da_trava} == {g.C1.id, g.V1.id} and {s.perna for s in da_trava} == {5.0}
    assert len([k for k in x.criadas if k.startswith("PF")]) == 1                             # só os da viga no assento


def test_console_com_nervura_nas_medidas_pedidas():
    g = cena()
    x, = fazer(g, lgm.ASSENTO, g.V1, g.C1, como=lgm.NO_CONSOLE, espessura=16.0, projecao=150.0, largura=190.0, altura=220.0, t_nervura=9.5, ponta=40.0,
               trava=lgm.SEM_TRAVA, enrijecer=True, t_enrijecedor=12.5, chanfro_enrijecedor=25.0)
    assert caixa(chapa(g, x, "CH")) == pytest.approx([FACE, Y - 0.095, 3.845 - 0.016, FACE + 0.150, Y + 0.095, 3.845], abs=1e-4)
    nervura = cantos(chapa(g, x, "NV1"))
    topo = 3.845 - 0.016
    assert nervura.min(0) == pytest.approx([FACE, Y - 0.00475, topo - 0.220], abs=1e-4) and nervura[:, 2].max() == pytest.approx(topo, abs=1e-4)
    na_ponta = nervura[np.isclose(nervura[:, 0], nervura[:, 0].max(), atol=1e-4)]
    assert np.ptp(na_ponta[:, 2]) == pytest.approx(0.040, abs=1e-4)
    # os enrijecedores do pilar, na altura da chapa do assento, entre as mesas: 203 − 2 × 11 = 181 mm
    um, outro = (caixa(chapa(g, x, k)) for k in ("EN1", "EN2"))
    # no mesmo plano médio dela, 8 mm abaixo da viga
    assert um[3] - um[0] == pytest.approx(0.181, abs=1e-3) and (um[2] + um[5]) / 2 == pytest.approx(3.837, abs=1e-4) and um[5] - um[2] == pytest.approx(0.0125, abs=1e-4)
    assert sorted((um[4], outro[1])) == pytest.approx([Y - 0.0036, Y + 0.0036], abs=2e-4)          # as faces da alma


@pytest.mark.parametrize("graus", [8.0, -8.0])
def test_o_assento_acompanha_a_viga_inclinada(graus):
    """A chapa fica paralela ao eixo da viga: de meia altura dela, 155 mm, à meia altura mais a espessura."""
    t = math.tan(math.radians(graus))
    g = cena(viga=((0.0, Y, Z), (6.0, Y, Z + 6 * t)))
    x, = fazer(g, lgm.ASSENTO, g.V1, g.C1, como=lgm.NO_CONSOLE, espessura=16.0)
    q = cantos(chapa(g, x, "CH"))
    abaixo = ((q[:, 0] * t + Z) - q[:, 2]) * math.cos(math.radians(graus))                         # distância de cada canto ao eixo
    assert sorted({round(float(v), 4) for v in abaixo}) == pytest.approx([0.155, 0.171], abs=1e-4)
    for ponto in next(p for p in g.e.parafusos_metalicos if p.id == x.criadas["PF"]).lugares:
        assert ((ponto[0] * t + Z) - ponto[2]) * math.cos(math.radians(graus)) < 0.155
    assert "CT" not in x.criadas
    assert any("trava" in a for a in gl.gerar(g.e, x).avisos)
    with pytest.raises(cm.ComandoRecusado, match="esquadro"):
        fazer(cena_ := cena(viga=((0.0, Y, Z), (6.0, Y, Z + 6 * t))), lgm.ASSENTO, cena_.V1, cena_.C1)


def test_na_alma_do_pilar_a_chapa_vai_de_mesa_a_mesa():
    """W 360 × 91,0: d 353, tf 16,4, tw 9,5 mm: entre as mesas, 320,2 mm."""
    g = cena(na_alma=True, perfil="W 360 × 91,0")
    x, = fazer(g, lgm.ASSENTO, g.V1, g.C1, como=lgm.NO_CONSOLE, nas_mesas=True, projecao=160.0, trava=lgm.SEM_TRAVA)
    c = caixa(chapa(g, x, "CH"))
    assert c[0] == pytest.approx(0.00475, abs=1e-4) and c[3] == pytest.approx(0.00475 + 0.160, abs=1e-4)     # da face da alma
    assert c[4] - c[1] == pytest.approx(0.3202, abs=1e-3)


def test_o_assento_pede_pilar():
    g = cena(outra=((3.0, Y, Z), (3.0, Y + 4, Z)))
    with pytest.raises(cm.ComandoRecusado, match="Viga sobre o apoio"):
        fazer(g, lgm.ASSENTO, g.V2, g.V1)


# --- a viga por cima do apoio ---------------------------------------------------------------------------------------------------
NO_MEIO = ((0.0, Y, 0.0), (0.0, Y, Z))


def test_a_viga_passa_por_cima_e_o_pilar_acaba_na_tampa():
    g = cena(viga=((-5.0, Y, Z), (6.0, Y, Z)), pilar=NO_MEIO)
    x, = fazer(g, lgm.SOBRE, g.V1, g.C1, espessura=19.0, comprimento=240.0, largura=230.0, linhas=2, passos="140", gabarito=90.0, perna_mesa=7.0, perna=7.0)
    assert caixa(chapa(g, x, "CH")) == pytest.approx([-0.120, Y - 0.115, 3.845 - 0.019, 0.120, Y + 0.115, 3.845], abs=1e-4)
    assert da_barra(g, g.C1)[5] == pytest.approx(3.845 - 0.019, abs=1e-4)
    assert da_barra(g, g.V1)[0] == pytest.approx(-5.0) and da_barra(g, g.V1)[3] == pytest.approx(6.0)
    assert np.array(lugares(g, x, "PF"))[:, :2] == pytest.approx(np.array([(a, Y + b) for a in (-0.07, 0.07) for b in (-0.045, 0.045)]))
    solda, = solda_de(g, x, "CH")
    assert (solda.principal, solda.lados, solda.perna, solda.uniao) == (g.C1.id, ps.CONTORNO, 7.0, ps.FABRICA)


def test_a_viga_que_acaba_no_apoio_leva_a_sobra():
    g = cena(pilar=NO_MEIO)
    fazer(g, lgm.SOBRE, g.V1, g.C1, sobra=130.0)
    assert da_barra(g, g.V1)[0] == pytest.approx(-0.130, abs=1e-4)
    ja = cena(viga=((-0.3, Y, Z), (6.0, Y, Z)), pilar=NO_MEIO)                               # a sobra lançada fica
    fazer(ja, lgm.SOBRE, ja.V1, ja.C1)
    assert da_barra(ja, ja.V1)[0] == pytest.approx(-0.300, abs=1e-4)


def test_duas_vigas_na_mesma_tampa():
    g = cena(pilar=NO_MEIO, outra=((0.0, Y, Z), (-6.0, Y, Z)))
    x, = fazer(g, lgm.SOBRE, g.V1, g.C1, g.V2, entre_vigas=16.0, linhas=2, passos="130")
    assert da_barra(g, g.V1)[0] == pytest.approx(0.008, abs=1e-4) and da_barra(g, g.V2)[3] == pytest.approx(-0.008, abs=1e-4)
    assert sorted(p[0] for k in ("PF", "PF2") for p in lugares(g, x, k)) == pytest.approx([-0.065, -0.065, 0.065, 0.065])
    # o plano da mesa de baixo tem de ser um só: outra viga mais alta, com o eixo na mesma cota, não serve
    alta = cena(pilar=NO_MEIO, outra=((0.0, Y, Z), (-6.0, Y, Z)), perfil_outra="W 360 × 44,6")
    with pytest.raises(cm.ComandoRecusado, match="mesmo plano"):
        fazer(alta, lgm.SOBRE, alta.V1, alta.C1, alta.V2)
    sobe = 0.352 / 2 - D / 2
    alta = cena(pilar=NO_MEIO, outra=((0.0, Y, Z + sobe), (-6.0, Y, Z + sobe)), perfil_outra="W 360 × 44,6")
    fazer(alta, lgm.SOBRE, alta.V1, alta.C1, alta.V2)
    assert da_barra(alta, alta.V2)[2] == pytest.approx(3.845, abs=1e-4)


def test_viga_inclinada_corta_o_pilar_no_plano_da_tampa():
    t = 0.15
    c = 1 / math.hypot(1, t)
    g = cena(viga=((-5.0, Y, Z - 5 * t), (6.0, Y, Z + 6 * t)), pilar=NO_MEIO)
    x, = fazer(g, lgm.SOBRE, g.V1, g.C1, espessura=16.0)
    q = cantos(chapa(g, x, "CH"))
    assert sorted({round(float(v), 4) for v in (q[:, 0] * t + Z - q[:, 2]) * c}) == pytest.approx([0.155, 0.171], abs=1e-4)
    # o ponto mais alto do pilar fica na mesa do lado que sobe, a 101,5 mm do eixo
    assert da_barra(g, g.C1)[5] == pytest.approx(Z - 0.171 / c + FACE * t, abs=2e-4)


@pytest.mark.parametrize("vao", [0.0, 12.0])
def test_viga_sobre_viga_com_calco_no_vao(vao):
    baixo = Z - D - vao / 1000
    p, e = _galpao()
    v1 = bm.BarraMetalica("V1", inicio=(-5.0, Y, Z), fim=(6.0, Y, Z), perfil=W, funcao="Viga")
    v2 = bm.BarraMetalica("V2", inicio=(0.0, Y - 3, baixo), fim=(0.0, Y + 3, baixo), perfil=W, funcao="Viga")
    e.barras_metalicas += [v1, v2]
    g = SimpleNamespace(projeto=p, e=e, h=cm.Historico(p))
    x, = fazer(g, lgm.SOBRE, v1, v2, t_enrijecedor=9.5)
    assert ("CH" in x.criadas) == bool(vao)
    if vao:
        c = caixa(chapa(g, x, "CH"))
        assert (c[2], c[5]) == pytest.approx((3.845 - 0.012, 3.845), abs=1e-4)
    um = caixa(chapa(g, x, "EA1" if "EA1" in x.criadas else "EV1"))
    assert um[5] - um[2] == pytest.approx(0.310 - 2 * 0.0097, abs=1e-3) and um[4] - um[1] == pytest.approx(0.0095, abs=2e-4)
    assert not x.problema and da_barra(g, v2)[2:6:3] == pytest.approx([baixo - D / 2, baixo + D / 2], abs=1e-4)


@pytest.mark.parametrize("viga, pilar, motivo", [
    (((-5.0, Y, Z), (6.0, Y, Z)), ((0.0, Y, 0.0), (0.0, Y, 6.0)), "segue para cima"),
    (((-5.0, Y, Z), (6.0, Y, Z)), ((0.0, Y, 0.0), (0.0, Y, 1.0)), "não chega à face"),
    (((-5.0, Y + 0.1, Z), (6.0, Y + 0.1, Z)), NO_MEIO, "não passa por cima do eixo")])
def test_o_que_a_macro_de_cima_recusa(viga, pilar, motivo):
    g = cena(viga=viga, pilar=pilar)
    x = lgm.LigacaoMetalica("SB1", lgm.SOBRE, [g.V1.id, g.C1.id])
    with pytest.raises(lgm.LigacaoInvalida, match=motivo):
        gl.gerar(g.e, x)


@pytest.mark.parametrize("k, esperado", [(0, (-0.135, 5.877)), (1, (0.123, 11.877)), (2, (6.123, 12.135))])
def test_viga_do_pavimento_em_cima_do_pilar(k, esperado):
    """Cobertura do galpão: a viga chega cortada na face dos pilares em x = 0, 6 e 12, com 246 mm. Com a tampa, passa inteira por cima do pilar."""
    g = galpao()
    v, p = g.e.pavimentos[2].vigas[0], g.e.pilares[k]
    x, = fazer(g, lgm.SOBRE, v, p, espessura=16.0, sobra=135.0)
    trechos = sorted((s.caixa[0], s.caixa[3]) for s in das_vigas(g.e, {v.id})[v.id])
    assert len(trechos) == (1 if k == 1 else 2)
    dele = next(t for t in trechos if t[0] - 0.2 < 6.0 * k < t[1] + 0.2)
    assert dele == pytest.approx(esperado, abs=1e-3)
    assert max(s.z1 for s in solidos_do_elemento(g.e, p.id)) == pytest.approx(7.0 - 0.310 - 0.016, abs=1e-4)
    g.h.desfazer()
    assert len(das_vigas(g.e, {v.id})[v.id]) == 2 and max(s.z1 for s in solidos_do_elemento(g.e, p.id)) == pytest.approx(7.0)


# --- o que o cálculo deu, no 3D ---------------------------------------------------------------------------------------------------
def calculada(como=ass.CANTONEIRA, viga=W, pilar="HP 250 × 62,0", apoio=lt.MESA, **do_assento):
    p = lt.sugerir(lt.ASSENTO, gd.barra("Viga", viga, A572), gd.barra("Pilar", pilar, A572), apoio=apoio, assento=ass.Assento(como, **do_assento))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    return p


@pytest.mark.parametrize("como, extra", [(ass.CANTONEIRA, {}), (ass.CANTONEIRA, {"soldada": True, "trava": ass.SOLDADA}), (ass.CONSOLE, {}), (ass.CONSOLE, {"nervuras": 2, "mesa_baixo": 1.0}),
                                         (ass.CHAPA, {"trava": ass.SEM}), (ass.CONSOLE, {"enrijecedor": 1.0})])
@pytest.mark.parametrize("viga, pilar", [(W, "HP 250 × 62,0"), ("W 410 × 53,0", "W 360 × 91,0")])
def test_as_medidas_sugeridas_vao_ao_3d(como, extra, viga, pilar):
    p = calculada(como, viga, pilar, **extra)
    try:
        v = il.parametros(p)
    except il.NaoVaiAo3D as erro:
        assert como == ass.CANTONEIRA and p.assento.altura != p.assento.projecao and "não está no catálogo" in str(erro)
        return
    lgm.conferir(lgm.ASSENTO, v)


def test_assento_calculado_no_3d_com_as_medidas_dele():
    g = galpao()
    p = calculada(ass.CONSOLE)
    q = p.assento
    p.t_chapa, q.projecao, q.largura, q.altura, q.nervura, p.solda_mesa = 19.0, 170.0, 210.0, 240.0, 12.5, 8.0 / 2 ** 0.5
    x = dimensionada(g, p, na_mesa(g)[:1])
    r = importar(g)
    x = do_projeto(g, x.id)
    assert r.lugares == 1 and not r.fora and il.situacao(g.e, x).nome == il.NO_3D
    m = macro(g, x)
    c, n = (next(c for c in g.e.chapas_metalicas if c.id == m.criadas[k]) for k in ("CH", "NV1"))
    # a face do HP 250 × 62,0 fica a 123 mm do eixo; a viga do mezanino tem o topo em 4 m: a face de baixo está em 3,69 m
    assert caixa(c) == pytest.approx([0.123, -0.105, 3.69 - 0.019, 0.123 + 0.170, 0.105, 3.69], abs=1e-3)
    assert n.espessura == 12.5 and np.ptp(cantos(n)[:, 2]) == pytest.approx(0.240, abs=1e-4)
    assert max(s.perna for s in g.e.soldas_metalicas if s.id in m.criadas.values()) == pytest.approx(8.0)


def test_o_que_o_3d_faria_diferente_fica_de_fora():
    p = calculada(ass.CANTONEIRA)
    p.assento.altura, p.assento.projecao = 152.4, 101.6
    with pytest.raises(il.NaoVaiAo3D, match="catálogo"):
        il.parametros(p)
    p = calculada(ass.CONSOLE)
    v = il.parametros(p)
    e = la.Encontro(W, "HP 250 × 62,0", lt.MESA)
    assert la.difere(p, v, e) == ""
    assert "chapas" in la.difere(p, {**v, "altura": v["altura"] + 10.0}, e)
    assert "parafusos" in la.difere(p, {**v, "gabarito": v["gabarito"] + 4.0}, e)
    assert "soldas" in la.difere(p, {**v, "perna": v["perna"] + 1.0}, e)
    assert "inclinada 3,00°" in la.difere(p, v, la.Encontro(W, "HP 250 × 62,0", lt.MESA, 3.0))


def test_o_assento_do_no_com_vigas_dos_dois_lados_calcula_cada_uma_sozinha():
    g = galpao()
    lida = leitura(g)
    meio = next(q for q in lida.lugares if q.pecas == (g.e.pavimentos[1].vigas[0].id, g.e.pilares[1].id))
    x = lj.nova(lida, [meio], lt.ASSENTO)
    assert x.entrada["tipo"] == lt.ASSENTO and "outra" not in x.entrada
    assert lj.falta_o_outro_lado(lida, x) and not lj.tem_as_duas(lida, x)                  # a tela avisa que a oposta não está na conta
    assert x.entrada["casos"] and "outra" not in lj.reler(lida, x).entrada


def test_segunda_viga_de_secao_propria_no_cruzamento():
    """A seção digitada não tem nome no catálogo: a segunda viga é a própria primeira."""
    p = lt.sugerir(lt.SOBRE, gd.barra("Viga", W, A572), gd.barra("Pilar", "HP 250 × 62,0", A572), apoio=lt.NO_TOPO, assento=ass.Assento(duas=True))
    p.viga = replace(p.viga, secao=replace(p.viga.secao, nome=""))
    p.assento.outra = ""
    p.casos = {"ELU 1": (0.0,) * 6}
    b = ass.outra_viga(p)
    assert b.secao == p.viga.secao and b.nome == p.viga.nome + lt.OUTRO
    assert isinstance(lt.montar(p), mef.Ligacao)


def test_a_previa_desenha_a_cantoneira_inteira():
    from estructo_ui.vista_trabalho.ligacoes import _linhas
    g = cena()
    x, = fazer(g, lgm.ASSENTO, g.V1, g.C1, projecao=127.0, espessura=16.0, largura=180.0)
    c = chapa(g, x, "CL")
    linhas = np.array(_linhas(c))
    assert [*linhas.reshape(-1, 3).min(0), *linhas.reshape(-1, 3).max(0)] == pytest.approx([FACE, Y - 0.09, 3.845 - 0.127, FACE + 0.127, Y + 0.09, 3.845], abs=1e-4)
    ao_longo = [a for a, b in linhas if abs(a[1] - b[1]) > 0.1]
    assert len(ao_longo) == 3                                # a quina e as pontas das duas abas, sem as retinhas das curvas


# --- com outras peças no mesmo pilar --------------------------------------------------------------------------------------------
def test_vigas_opostas_na_alma_dividem_os_parafusos():
    """Cada assento de cantoneira parafusada tem 2 parafusos no pilar, 2 na viga e a trava, 2 e 2. Os 4 do pilar são os mesmos das duas vigas: 8 + 4 = 12."""
    g = cena(na_alma=True, perfil="W 360 × 91,0", outra=((0.0, Y, Z), (-6.0, Y, Z)))
    fazer(g, lgm.ASSENTO, g.V1, g.C1)
    fazer(g, lgm.ASSENTO, g.V2, g.C1)
    todos = [p for q in g.e.parafusos_metalicos for p in q.lugares]
    assert len(todos) == 12
    assert len({(round(p[1], 3), round(p[2], 3)) for q in g.e.parafusos_metalicos if abs(q.direcao[0]) > 0.9 for p in q.lugares}) == 4


def test_barra_girada_de_meia_volta_tem_o_assento_embaixo():
    g = cena()
    g.V1.angulo = math.pi
    x, = fazer(g, lgm.ASSENTO, g.V1, g.C1, como=lgm.NO_CONSOLE, espessura=12.5)
    c = caixa(chapa(g, x, "CH"))
    assert (c[2], c[5]) == pytest.approx((3.845 - 0.0125, 3.845), abs=1e-4)
    assert cantos(chapa(g, x, "CT"))[:, 2].min() == pytest.approx(4.155, abs=1e-4)


def so_esta(g, tipo, viga, apoio):
    """Sem as outras que a escolha também daria: a ponta do pilar chega à viga."""
    g.h.executar(lgm.lancar(g.e, lgm.LigacaoMetalica(lgm.proximo_nome(g.e, tipo), tipo, [viga.id, apoio.id])))
    return [g.e.ligacoes_metalicas[-1]]


def test_a_viga_que_passa_por_cima_nao_se_liga_a_face():
    for um, outro in ((lgm.SOBRE, lgm.ASSENTO), (lgm.TOPO, lgm.SOBRE)):
        g = cena(viga=((0.0, Y, Z), (6.0, Y, Z)), pilar=NO_MEIO)
        x, = so_esta(g, um, g.V1, g.C1)
        with pytest.raises(cm.ComandoRecusado, match=f"já tem {x.nome}"):
            so_esta(g, outro, g.V1, g.C1)


def test_a_tampa_nao_deixa_outra_ligacao_no_ar():
    """A transversal V2 chega à alma do pilar no nível da V1, que passa por cima."""
    def nova():
        return cena(viga=((-5.0, Y, Z), (6.0, Y, Z)), pilar=NO_MEIO, outra=((0.0, Y, Z), (0.0, Y + 5, Z)), perfil_outra="W 200 × 15,0")
    g = nova()
    x, = so_esta(g, lgm.SIMPLES, g.V2, g.C1)
    with pytest.raises(cm.ComandoRecusado, match=f"{x.nome} fica acima"):
        so_esta(g, lgm.SOBRE, g.V1, g.C1)
    g = nova()
    x, = so_esta(g, lgm.SOBRE, g.V1, g.C1)
    assert any(a.startswith("V2 chega") for a in gl.gerar(g.e, x).avisos)
    with pytest.raises(cm.ComandoRecusado, match="acaba na tampa de SB1"):
        so_esta(g, lgm.SIMPLES, g.V2, g.C1)
    # mais embaixo no mesmo pilar, as duas convivem
    g = cena(viga=((-5.0, Y, Z), (6.0, Y, Z)), pilar=NO_MEIO, outra=((0.0, Y, 2.5), (0.0, Y + 5, 2.5)), perfil_outra="W 200 × 15,0")
    so_esta(g, lgm.SIMPLES, g.V2, g.C1)
    x, = so_esta(g, lgm.SOBRE, g.V1, g.C1)
    assert not gl.gerar(g.e, x).avisos


def test_ao_lancar_a_tela_diz_por_que_a_viga_nao_passa_por_cima():
    g = cena(viga=((-5.0, Y, Z), (6.0, Y, Z)))                                               # o pilar segue até 6 m
    with pytest.raises(cm.ComandoRecusado, match="segue para cima"):
        fazer(g, lgm.SOBRE, g.V1, g.C1)


def subir(g, barras, dz):
    """O comando de mover essas barras na vertical; o pé que está no chão fica."""
    alterados = []
    for b in barras:
        antes = next(q for q in g.e.barras_metalicas if q.id == b.id)
        depois = copy.deepcopy(antes)
        depois.inicio, depois.fim = ((*p[:2], p[2] + (dz if p[2] > 0.1 else 0.0)) for p in (depois.inicio, depois.fim))
        alterados.append(cm.Entrada(b.id, "BarraMetalica", "", antes=copy.deepcopy(antes), depois=depois))
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.Diferenca("Mover", g.e.id, alterados=tuple(alterados))))


@pytest.mark.parametrize("a_tampa_antes", (False, True))
@pytest.mark.parametrize("dz", (1.0, -1.0))
def test_mover_tudo_junto_conserva_as_ligacoes_do_pilar(dz, a_tampa_antes):
    """A V2 chega 0,60 m abaixo da V1, que passa por cima. Subindo ou descendo as três peças, nada muda entre elas."""
    g = cena(viga=((-5.0, Y, Z), (6.0, Y, Z)), pilar=NO_MEIO, outra=((0.0, Y, Z - 0.6), (0.0, Y + 5, Z - 0.6)), perfil_outra="W 200 × 15,0")
    ordem = [(lgm.SIMPLES, g.V2), (lgm.SOBRE, g.V1)]
    for tipo, viga in ordem[::-1] if a_tampa_antes else ordem:
        so_esta(g, tipo, viga, g.C1)
    antes = {c.nome: caixa(c) for c in g.e.chapas_metalicas}
    subir(g, (g.V1, g.V2, g.C1), dz)
    assert [x.problema for x in g.e.ligacoes_metalicas] == ["", ""]
    assert {c.nome: caixa(c) for c in g.e.chapas_metalicas} == {n: pytest.approx([*c[:2], c[2] + dz, *c[3:5], c[5] + dz], abs=1e-4) for n, c in antes.items()}


def test_descer_so_a_viga_que_passa_aponta_a_que_ficou_no_ar():
    g = cena(viga=((-5.0, Y, Z), (6.0, Y, Z)), pilar=NO_MEIO, outra=((0.0, Y, Z - 0.6), (0.0, Y + 5, Z - 0.6)), perfil_outra="W 200 × 15,0")
    so_esta(g, lgm.SIMPLES, g.V2, g.C1)
    so_esta(g, lgm.SOBRE, g.V1, g.C1)
    subir(g, (g.V1, g.C1), -0.6)
    assert sum(bool(x.problema) for x in g.e.ligacoes_metalicas) == 1
    subir(g, (g.V1, g.C1), 0.6)
    assert not any(x.problema for x in g.e.ligacoes_metalicas)


def test_duas_vigas_em_cruz_nao_ganham_duas_tampas():
    g = cena(viga=((-5.0, Y, Z), (6.0, Y, Z)), pilar=NO_MEIO, outra=((0.0, Y - 4, Z), (0.0, Y + 5, Z)))
    novas, fora = gl.candidatas(g.e, lgm.SOBRE, [g.V1.id, g.V2.id, g.C1.id]), []
    assert len(novas) == 2
    g.h.executar(lgm.lancar(g.e, novas, puladas=fora))
    assert len(g.e.ligacoes_metalicas) == 1 and len(fora) == 1 and "acaba na tampa" in str(fora[0])


def test_o_aviso_da_transversal_some_quando_ela_se_liga_a_viga():
    g = cena(viga=((-5.0, Y, Z), (6.0, Y, Z)), pilar=NO_MEIO, outra=((0.0, Y, Z), (0.0, Y + 5, Z)), perfil_outra="W 200 × 15,0")
    x, = so_esta(g, lgm.SOBRE, g.V1, g.C1)
    assert any(a.startswith("V2 chega") for a in gl.gerar(g.e, x).avisos)
    so_esta(g, lgm.SIMPLES, g.V2, g.V1)
    assert not any(a.startswith("V2 chega") for a in gl.gerar(g.e, x).avisos)


def test_furo_padrao_do_parafuso_de_uma_e_meia_nao_e_alargado():
    """O furo padrão de 1 1/2" é de 42 mm no 3D, com 3,9 mm de folga; o alargado, na calculadora, tem mais."""
    assert not la._alargado(38.1, 1.5) and not la._alargado(38.1, 3.9) and la._alargado(38.1, 8.0)  # noqa: SLF001
    assert not la._alargado(19.05, 1.95) and la._alargado(19.05, 5.0)  # noqa: SLF001


def test_folga_maior_passa_a_cantoneira_a_aba_seguinte():
    """Com 10 mm de folga a aba é a de 5" (127). Com 20, os furos se afastam 10 mm, e a de 137 não existe: a seguinte é a de 6" (152,4)."""
    g = cena()
    x, = fazer(g, lgm.ASSENTO, g.V1, g.C1, folga=20.0)
    c = caixa(chapa(g, x, "CL"))
    assert c[3] - c[0] == pytest.approx(0.1524, abs=2e-4) and c[5] - c[2] == pytest.approx(0.1524, abs=2e-4)
