"""AS.4j: as macros de chapa de topo, viga soldada, chapa simples e emendas no 3D com o I soldado de altura variável.

Oráculos à mão: as retas das mesas. A viga VX, na horizontal a z = 5 m, tem 800 mm em x = 0 e 400 em x = 8 m: perde 0,05 m por metro. O apoio dela é o pilar P, em
x = 0, de W 610 × 174,0 (d 616, tw 14, bf 325, tf 21,6 mm).
"""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import cantos, chapa, fazer, ponta
from test_vistas_de_trabalho_met20c import _galpao

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aplicacoes import exportar_cnc as ex
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf

VIGA, PILAR = "IV 800/400 × 200 × 8 × 12,5", "W 610 × 174,0"
Y, Z = 50.0, 5.0
# a posição em relação à linha lançada → quanto a mesa de cima e a de baixo sobem por metro e a altura do topo em x = 0
POSICOES = {"Meio": (-0.025, 0.025, 5.4), "Abaixo": (0.0, 0.05, 5.0), "Acima": (-0.05, 0.0, 5.8)}


def obra(*barras, giro: str = "mesa"):
    """`barras`: (nome, início, fim, perfil, posição na altura). O pilar P recebe em x = 0 a viga que chega à mesa dele ou, com `giro` «alma», à alma."""
    p, e = _galpao()
    b = {"P": bm.BarraMetalica("P", inicio=(0.0, Y, 0.0), fim=(0.0, Y, 8.0), perfil=PILAR, funcao="Pilar")}
    b["P"].angulo = bm.giro_para(b["P"].inicio, b["P"].fim, (1.0, 0.0, 0.0) if giro == "mesa" else (0.0, 1.0, 0.0))
    for nome, a, z, perfil, posicao in barras:
        b[nome] = bm.BarraMetalica(nome, inicio=a, fim=z, perfil=perfil, funcao="Viga de cobertura", pos_altura=posicao)
    e.barras_metalicas += b.values()
    return SimpleNamespace(projeto=p, e=e, h=cm.Historico(p), **b)


def com_viga(posicao: str = "Abaixo", perfil: str = VIGA, giro: str = "mesa", ao_contrario: bool = False):
    a, z = (0.0, Y, Z), (8.0, Y, Z)
    return obra(("VX", z, a, pf.invertido(perfil), posicao) if ao_contrario else ("VX", a, z, perfil, posicao), giro=giro)


def faces(posicao: str, x: float) -> tuple[float, float]:
    """(z de baixo, z de cima) da viga a `x` do pilar, pelas retas das mesas."""
    cima, baixo, topo = POSICOES[posicao]
    return topo - 0.8 + baixo * x, topo + cima * x


@pytest.mark.parametrize("posicao", POSICOES)
@pytest.mark.parametrize("ao_contrario", [False, True])
def test_chapa_de_topo_na_mesa_do_pilar(posicao, ao_contrario):
    """A face do pilar está em x = 308 mm e a viga se corta a 16 mm dela: a chapa vai da mesa de baixo menos 20 à de cima mais 90 mm nessa seção."""
    g = com_viga(posicao, ao_contrario=ao_contrario)
    x, = fazer(g, lgm.TOPO, g.VX, g.P, espessura=16.0, sobra_cima=90.0, sobra_baixo=20.0)
    baixo, cima = faces(posicao, 0.308 + 0.016)
    c = cantos(chapa(g, x, "CH"))
    assert (c[:, 0].min(), c[:, 0].max()) == pytest.approx((0.308, 0.324), abs=1e-6)
    assert (c[:, 2].min(), c[:, 2].max()) == pytest.approx((baixo - 0.020, cima + 0.090), abs=1e-6)
    v = ponta(g, g.VX, (0, Y, Z))
    assert np.allclose(v[:, 0], 0.324, atol=1e-6) and (v[:, 2].min(), v[:, 2].max()) == pytest.approx((baixo, cima), abs=1e-6)
    # os enrijecedores do pilar, nas mesas da viga na face dele
    baixo, cima = faces(posicao, 0.308)
    meias = sorted({round(float(cantos(chapa(g, x, k))[:, 2].mean()), 5) for k in x.criadas if k.startswith("EN")})
    assert meias == pytest.approx([baixo + 0.00625, cima - 0.00625], abs=1e-5)


@pytest.mark.parametrize("posicao", POSICOES)
def test_viga_soldada(posicao):
    g = com_viga(posicao)
    fazer(g, lgm.VIGA_SOLDADA, g.VX, g.P)
    v = ponta(g, g.VX, (0, Y, Z))
    assert np.allclose(v[:, 0], 0.308, atol=1e-6) and (v[:, 2].min(), v[:, 2].max()) == pytest.approx(faces(posicao, 0.308), abs=1e-6)


def test_viga_inclinada_de_altura_variavel():
    """A linha lançada sobe 1:10 e a mesa de cima corre nela. No esquadro da linha a altura cai de 800 a 400 em L = 8·√1,01 m. Na face do pilar, medida a prumo:
    a de cima está em 5 + 0,1·x; a de baixo passa pelos dois pontos 800 e 400 mm abaixo da linha, na normal dela (0,1; −1)/√1,01."""
    g = obra(("VX", (0.0, Y, Z), (8.0, Y, Z + 0.8), VIGA, "Abaixo"))
    x, = fazer(g, lgm.TOPO, g.VX, g.P, espessura=16.0, sobra_cima=90.0, sobra_baixo=20.0)
    n = np.array([0.1, -1.0]) / math.sqrt(1.01)
    p, q = np.array([0.0, Z]) + 0.8 * n, np.array([8.0, Z + 0.8]) + 0.4 * n
    baixo = lambda x: p[1] + (x - p[0]) * (q[1] - p[1]) / (q[0] - p[0])  # noqa: E731
    v = ponta(g, g.VX, (0, Y, Z))
    assert np.allclose(v[:, 0], 0.324, atol=1e-6) and (v[:, 2].min(), v[:, 2].max()) == pytest.approx((baixo(0.324), Z + 0.0324), abs=1e-6)
    c = cantos(chapa(g, x, "CH"))
    assert (c[:, 2].min(), c[:, 2].max()) == pytest.approx((baixo(0.324) - 0.020, Z + 0.0324 + 0.090), abs=1e-6)


@pytest.mark.parametrize("posicao", POSICOES)
def test_chapa_simples_no_meio_da_altura_e_os_furos_na_alma(posicao):
    """Na alma do pilar, em x = 7 mm: a chapa fica no meio da altura que a viga tem ali, e todo parafuso atravessa a alma e a chapa."""
    g = com_viga(posicao, giro="alma")
    x, = fazer(g, lgm.SIMPLES, g.VX, g.P)
    c = cantos(chapa(g, x, "CH"))
    assert c[:, 0].min() == pytest.approx(0.007, abs=1e-6)
    assert c[:, 2].mean() == pytest.approx(sum(faces(posicao, 0.007)) / 2, abs=1e-6)
    grupo = next(p for p in g.e.parafusos_metalicos if p.id == x.criadas["PF"])
    pegas = pa.pegas(g.e, grupo)
    assert len(pegas) > 1 and all(set(p.ids) == {g.VX.id, x.criadas["CH"]} for p in pegas)


@pytest.mark.parametrize("posicao, cima", [("Abaixo", True), ("Acima", False)])
def test_viga_em_viga_com_recorte(posicao, cima):
    """A de apoio, W 610 × 174,0, corre em Y a x = 0 com o topo, ou o fundo, no nível da mesa reta da VX, de 300 mm na ponta: a mesa dela que fica no caminho pede
    recorte de 21,6 + 10 mm, arredondado a 35. A borda dele fica a 35 mm da mesa da viga em toda peça de fabricação."""
    a, z = (0.0, Y, Z), (6.0, Y, Z)
    g = obra(("VX", a, z, "IV 300/600 × 200 × 8 × 12,5", posicao), ("VA", (0.0, Y - 3, Z), (0.0, Y + 3, Z), PILAR, posicao))
    x, = fazer(g, lgm.SIMPLES, g.VX, g.VA)
    (_i, a0, a1, v0, v1, raio), = x.recortes
    assert 0 < raio <= 0.020
    assert v1 - v0 == pytest.approx(0.035) and (v0 > 0) is cima
    assert a1[0] == pytest.approx(0.325 / 2 + 0.010, abs=1e-6)
    m = next(m for m in fb.fabricacao(g.e).marcas if g.VX.id in m.elementos)
    alma = np.vstack(cs.faces_do_perfil(m.pecas[0]))
    no_recorte = alma[(alma[:, 0] < alma[:, 0].min() + 1.0)]
    assert np.ptp(no_recorte[:, 2]) == pytest.approx(300.0 + 50.0 * a0[0] - 35.0, abs=0.1)


@pytest.mark.parametrize("posicao, cima", [("Abaixo", True), ("Acima", False)])
def test_chapa_de_topo_em_viga_com_recorte(posicao, cima):
    """MET.28f: a mesma obra. A face da alma do apoio está em x = 7 mm e a chapa, de 16 mm, encosta na viga em x = 23 mm, com 300 + 50·0,023 = 301,15 mm de altura.
    Do lado recortado a chapa acaba na parte reta da alma do apoio, a 21,6 + 16 (raio) = 37,6 → 40 mm do topo; do outro passa 15 mm da mesa que se abre."""
    a, z = (0.0, Y, Z), (6.0, Y, Z)
    g = obra(("VX", a, z, "IV 300/600 × 200 × 8 × 12,5", posicao), ("VA", (0.0, Y - 3, Z), (0.0, Y + 3, Z), PILAR, posicao))
    x, = fazer(g, lgm.TOPO, g.VX, g.VA, espessura=16.0, linhas=2, diametro='5/8"')
    c, passa = cantos(chapa(g, x, "CH")), 0.30115 + 0.015
    assert (c[:, 0].min(), c[:, 0].max()) == pytest.approx((0.007, 0.023), abs=1e-6)
    assert (c[:, 2].min(), c[:, 2].max()) == pytest.approx((Z - passa, Z - 0.040) if cima else (Z + 0.040, Z + passa), abs=1e-6)
    (_i, a0, _a1, v0, v1, raio), = x.recortes
    assert 0 < raio <= 0.020
    assert a0[0] == pytest.approx(0.023, abs=1e-6) and v1 - v0 == pytest.approx(0.035) and (v0 > 0) is cima


@pytest.mark.parametrize("tipo, mais", [(lgm.CANTONEIRAS, {}), (lgm.SIMPLES, {"inclinada": True})])
@pytest.mark.parametrize("posicao", POSICOES)
def test_as_pecas_da_alma_seguem_a_altura_na_ligacao(tipo, mais, posicao):
    """MET.28d e TK.5g na ponta alta da VX, em x = 7 mm: as peças ficam na parte reta da alma dali, a 12,5 + 5 mm das faces da viga (o filete da alma de 8 mm tem 5),
    e todo parafuso da viga a atravessa."""
    g = com_viga(posicao, giro="alma")
    x, = fazer(g, tipo, g.VX, g.P, **mais)
    c = cantos(chapa(g, x, "CL" if tipo == lgm.CANTONEIRAS else "CH"))
    for q in c:
        baixo, cima = faces(posicao, q[0])
        assert baixo + 0.0175 - 1e-6 <= q[2] <= cima - 0.0175 + 1e-6
    na_face = c[c[:, 0] < 0.0071]
    assert na_face[:, 2].mean() == pytest.approx(sum(faces(posicao, 0.007)) / 2, abs=0.003)
    grupo = next(p for p in g.e.parafusos_metalicos if p.id == x.criadas["PF"])
    assert all(g.VX.id in p.ids and len(p.ids) >= 2 for p in pa.pegas(g.e, grupo))


# --- as emendas -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("posicao", POSICOES)
def test_emenda_de_topo_numa_peca_so(posicao):
    """A 3 m do começo a viga tem 650 mm. As chapas de 16 mm cobrem a mesa que se abre onde a viga é mais alta, 16 mm antes da emenda."""
    g = com_viga(posicao)
    x, = fazer(g, lgm.EMENDA_TOPO, g.VX, posicao=3000.0, espessura=16.0, sobra_cima=90.0, sobra_baixo=90.0)
    antes, depois = faces(posicao, 2.984), faces(posicao, 3.016)
    for k, (x0, x1) in (("CH", (2.984, 3.0)), ("CHB", (3.0, 3.016))):
        c = cantos(chapa(g, x, k))
        assert (c[:, 0].min(), c[:, 0].max()) == pytest.approx((x0, x1), abs=1e-6)
        assert (c[:, 2].min(), c[:, 2].max()) == pytest.approx((min(antes[0], depois[0]) - 0.090, max(antes[1], depois[1]) + 0.090), abs=1e-6)
    zs = np.vstack([s.vertices for s in _solidos(g, g.VX)])
    fim = zs[np.isclose(zs[:, 0], 2.984, atol=1e-5)]
    assert (fim[:, 2].min(), fim[:, 2].max()) == pytest.approx(antes, abs=1e-6)


def _solidos(g, b):
    from estructo.geometria.solidos import solidos_do_elemento
    return solidos_do_elemento(g.e, b.id)


def test_emenda_de_duas_pecas_no_ponto_mais_alto():
    """Duas peças de 400 a 800 mm que se encontram na ponta alta, com a mesa de cima reta: emenda de topo, com a chapa na altura cheia; as talas se recusam."""
    pecas = [("V1", (2.0, Y, Z), (6.0, Y, Z), "IV 400/800 × 200 × 8 × 12,5", "Abaixo"), ("V2", (6.0, Y, Z), (10.0, Y, Z), VIGA, "Abaixo")]
    g = obra(*pecas)
    x, = fazer(g, lgm.EMENDA_TOPO, g.V1, g.V2, espessura=16.0, sobra_cima=20.0, sobra_baixo=20.0)
    c = cantos(chapa(g, x, "CH"))
    assert (c[:, 2].min(), c[:, 2].max()) == pytest.approx((Z - 0.8 + 0.1 * 0.016 - 0.020, Z + 0.020), abs=1e-6)
    g2 = obra(*pecas)
    with pytest.raises(cm.ComandoRecusado, match="tala teria de ser dobrada"):
        fazer(g2, lgm.TALAS, g2.V1, g2.V2)


def test_talas_acompanham_a_mesa_inclinada():
    """Duas peças da mesma linha, de 800 a 600 e de 600 a 400 em 4 m cada: a mesa de baixo sobe 0,05 nas duas. A tala de baixo encosta nela, a 600 mm da de cima na
    emenda, com a normal em (0,05; −1); todo parafuso dela aperta a tala e uma das vigas."""
    g = obra(("V1", (0.0, Y, Z), (4.0, Y, Z), "IV 800/600 × 200 × 8 × 12,5", "Abaixo"), ("V2", (4.0, Y, Z), (8.0, Y, Z), "IV 600/400 × 200 × 8 × 12,5", "Abaixo"))
    x, = fazer(g, lgm.TALAS, g.V1, g.V2, t_mesa=12.5)
    c = chapa(g, x, "TMB")
    n = np.array([0.05, 0.0, -1.0]) / math.hypot(1, 0.05)
    assert abs(float(np.array(c.normal) @ n)) == pytest.approx(1.0, abs=1e-6)
    assert np.array(c.origem) == pytest.approx(np.array([4.0, Y, Z - 0.6]) + 0.00625 * n, abs=1e-6)
    assert np.array(chapa(g, x, "TMC").origem) == pytest.approx([4.0, Y, Z + 0.00625], abs=1e-6)
    grupo = next(p for p in g.e.parafusos_metalicos if p.id == x.criadas["PMB"])
    for p in pa.pegas(g.e, grupo):
        assert len(p.ids) == 2 and x.criadas["TMB"] in p.ids and p.espessura == pytest.approx(0.025, abs=2e-4)
    for k in ("TA", "TB"):
        assert np.array(chapa(g, x, k).origem)[2] == pytest.approx(Z - 0.3, abs=1e-6)


# --- o pilar de altura variável --------------------------------------------------------------------------------------------
def test_viga_na_alma_do_pilar_de_altura_variavel():
    """O pilar de 400 a 800 em 8 m tem 650 mm a z = 5 m. A viga W 310 chega à alma dele; as chapas atrás dela vão de mesa a mesa, na altura que o pilar tem ali."""
    g = obra(("VX", (0.0, Y, Z), (6.0, Y, Z), "W 310 × 38,7", "Meio"), giro="alma")
    g.P.perfil = "IV 400/800 × 200 × 8 × 12,5"
    x, = fazer(g, lgm.TOPO, g.VX, g.P, enrijecer=True, atras=True)
    meias = {k: cantos(chapa(g, x, k)) for k in x.criadas if k.startswith("EN")}
    assert len(meias) == 2
    for c in meias.values():
        z = c[:, 2].mean()
        assert np.ptp(c[:, 1]) == pytest.approx(0.400 + 0.05 * z - 0.025, abs=2e-3) and c[:, 1].mean() == pytest.approx(Y, abs=1e-3)
        assert c[:, 0].max() == pytest.approx(-0.004, abs=1e-6)
    g = obra(("VX", (0.0, Y, Z), (6.0, Y, Z), "W 310 × 38,7", "Meio"))
    g.P.perfil = "IV 400/800 × 200 × 8 × 12,5"
    with pytest.raises(cm.ComandoRecusado, match="joelho"):
        g.h.executar(lgm.lancar(g.e, lgm.LigacaoMetalica("CT1", lgm.TOPO, [g.VX.id, g.P.id])))


# --- o que segue ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("tipo, valores", [(lgm.TOPO, {}), (lgm.SIMPLES, {}), (lgm.VIGA_SOLDADA, {}), (lgm.EMENDA_TOPO, {"posicao": 3000.0}), (lgm.TALAS, {"posicao": 3000.0})])
def test_a_viga_vai_ao_cnc_em_tres_chapas(tipo, valores):
    """Com as duas pontas detalhadas a viga sai em alma e mesas, com os furos da ligação."""
    g = com_viga(giro="alma" if tipo == lgm.SIMPLES else "mesa")
    x, = fazer(g, tipo, *((g.VX,) if tipo in lgm.DE_EMENDA else (g.VX, g.P)), **valores)
    f = fb.fabricacao(g.e)
    m = next(m for m in f.marcas if g.VX.id in m.elementos)
    m.peca = replace(m.peca, eixo_a_eixo=False)
    linhas = [q for q in ex.linhas(g.e, f=f) if q.marca.startswith(m.perfil or m.marca)]
    pecas = {q.marca.rpartition("-")[2]: q for q in linhas}
    assert {"ALMA", "MESA1", "MESA2"} <= set(pecas), [(q.marca, q.avisos) for q in linhas]
    furos = {k: len(pecas[k].peca.furos) for k in ("ALMA", "MESA1", "MESA2")}
    n = {k: sum(len(p.lugares) for p in g.e.parafusos_metalicos if p.id == x.criadas.get(k)) for k in ("PF", "PA", "PMC", "PMB")}
    # a peça de um lado da emenda leva metade dos parafusos das talas; os da chapa de topo ficam só nas chapas
    alma, mesa = {lgm.SIMPLES: (n["PF"], 0), lgm.TALAS: (n["PA"] // 2, n["PMC"] // 2)}.get(tipo, (0, 0))
    assert furos == {"ALMA": alma, "MESA1": mesa, "MESA2": mesa}
    assert alma > 0 or tipo not in (lgm.SIMPLES, lgm.TALAS)


@pytest.mark.parametrize("d, junta", [(0.05, True), (0.3, False), (0.85, False)])
def test_emenda_so_com_as_pontas_juntas(d, junta):
    """As pontas se medem ao longo da viga: até 0,10 m é emenda; com vão maior a macro não estica as peças para fechá-lo."""
    g = obra(("V1", (0.5, Y + 3, Z), (4.0, Y + 3, Z), "IV 800/600 × 200 × 8 × 12,5", "Meio"), ("V2", (4.0 + d, Y + 3, Z), (8.0, Y + 3, Z), "IV 600/400 × 200 × 8 × 12,5", "Meio"))
    if junta:
        x, = fazer(g, lgm.EMENDA_TOPO, g.V1, g.V2)
        assert cantos(chapa(g, x, "CH"))[:, 0].mean() == pytest.approx(4.0 + d / 2, abs=0.02)
    else:
        with pytest.raises(lgm.LigacaoInvalida, match="não se encontram ponta com ponta"):
            gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.EMENDA_TOPO, pecas=[g.V1.id, g.V2.id], parametros=lgm.padroes(lgm.EMENDA_TOPO)))


@pytest.mark.parametrize("h0, h1, sobe", [(620, 1000, 1), (620, 1000, -1), (640, 1000, 1)])
def test_recorte_com_a_linha_inclinada_guarda_a_folga(h0, h1, sobe):
    """Viga de 2 m com uma mesa em nível e a linha do meio inclinada, na alma de um W 610 × 174,0 no mesmo nível. O recorte vai até 10 mm além da mesa do apoio
    (x = 0,1725 m do eixo), onde a mesa que se abre passa mais longe; ali ainda sobram os 10 mm de folga da mesa do apoio, de 21,6 mm."""
    dz, cone = sobe * (h1 - h0) / 2000, (h1 - h0) / 2000
    g = obra(("VX", (0.0, Y, Z), (2.0, Y, Z + dz), f"IV {h0}/{h1} × 200 × 8 × 12,5", "Meio"), ("VA", (0.0, Y - 3, Z), (0.0, Y + 3, Z), PILAR, "Meio"))
    x, = fazer(g, lgm.SIMPLES, g.VX, g.VA)
    f = gl.gerar(g.e, x)
    abre = h0 / 2000 + cone * 0.1725                        # m, da linha do apoio à mesa que se abre, no fim do recorte
    tira = f.auto["recorte_cima" if sobe > 0 else "recorte_baixo"] / 1000
    assert 0.308 - 0.0216 - (abre - tira) >= 0.010 - 1e-3
