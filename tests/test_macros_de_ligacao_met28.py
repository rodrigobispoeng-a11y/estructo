"""MET.28: macros de ligação metálica, como no Advance Steel (pedido do Eng. Rodrigo de 25/12/2026).

As medidas esperadas são contas de geometria feitas à mão com as seções do catálogo Gerdau, em mm: HP 250 × 62,0 (d 246, bf 256, tw 10,5,
tf 10,7), W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7) e W 200 × 15,0 (d 200, bf 100, tw 4,3, tf 5,2).
"""
from __future__ import annotations

import copy
import math
from types import SimpleNamespace

import pytest
from test_vistas_de_trabalho_met20c import _galpao

from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.pecas_de_aco import furos_dos_parafusos
from estructo.geometria.solidos import solidos_do_elemento
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps


def galpao():
    """O galpão da MET.20c com uma viga apoiada em viga (V3), uma diagonal (D1) e uma viga de cobertura inclinada (VC1)."""
    p, e = _galpao()
    mez = e.pavimentos[1]
    mez.vigas.append(el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil="W 200 × 15,0"))
    d1 = bm.BarraMetalica("D1", inicio=(0.0, 0.0, 0.3), fim=(6.0, 0.0, 3.6), perfil='L 2" × 1/4"', funcao="Contraventamento")
    vc = bm.BarraMetalica("VC1", inicio=(12.0, 0.0, 6.3), fim=(12.0, 5.0, 6.8), perfil="W 310 × 38,7", funcao="Viga de cobertura")
    e.barras_metalicas += [d1, vc]
    return SimpleNamespace(projeto=p, e=e, h=cm.Historico(p), mez=mez, v1=mez.vigas[0], v2=mez.vigas[1], v3=mez.vigas[2], d1=d1, vc=vc,
                           p1=e.pilares[0], p2=e.pilares[1], p3=e.pilares[2])


@pytest.fixture
def g():
    return galpao()


def fazer(g, tipo, *pecas, **valores):
    """Cria pelas peças escolhidas, como o painel."""
    novas = gl.candidatas(g.e, tipo, [x.id for x in pecas], valores)
    assert novas
    g.h.executar(lgm.lancar(g.e, novas))
    return [x for x in g.e.ligacoes_metalicas if x.id in {n.id for n in novas}]


def chapa(g, x, chave):
    return next(c for c in g.e.chapas_metalicas if c.id == x.criadas[chave])


def furos(g, x, chave):
    return sorted(next(q for q in g.e.parafusos_metalicos if q.id == x.criadas[chave]).lugares)


def lados(c):
    xs, ys = zip(*c.contorno)
    return round(1000 * (max(xs) - min(xs)), 2), round(1000 * (max(ys) - min(ys)), 2)


def caixa(g, peca):
    solidos = das_vigas(g.e, {peca.id})[peca.id] if isinstance(peca, el.Viga) else solidos_do_elemento(g.e, peca.id)
    cs = [s.caixa for s in solidos]
    return [min(c[k] for c in cs) for k in range(3)] + [max(c[k] for c in cs) for k in range(3, 6)]


# --- os valores -------------------------------------------------------------------------------------------------------
def test_listas_iguais_as_do_catalogo():
    from estructo.aco import fabricacao as fb
    from estructo.aco import materiais as mt
    assert lgm.DIAMETROS == tuple(fb.PARAFUSOS)
    assert set(lgm.ACOS) <= {a.nome for a in mt.ACOS}


@pytest.mark.parametrize("texto, vaos, esperado", [("75", 3, [75.0] * 3), ("80; 200; 80", 3, [80.0, 200.0, 80.0]), ("2*75; 100", 3, [75.0, 75.0, 100.0]),
                                                   ("62,5", 1, [62.5])])
def test_espacamentos_digitados(texto, vaos, esperado):
    assert lgm.passos(texto, vaos) == esperado


@pytest.mark.parametrize("texto", ["80; 90", "abc", "-5", "0", "1e999", "99999999*1"])
def test_espacamentos_recusados(texto):
    with pytest.raises(lgm.LigacaoInvalida):
        lgm.passos(texto, 3)


# --- cada ligação -------------------------------------------------------------------------------------------------------
def test_placa_de_base(g):
    [x] = fazer(g, lgm.BASE, g.p1, largura=360.0, comprimento=480.0, espessura=25.0, graute=50.0, borda=55.0, na_largura=2, no_comprimento=2,
                diametro='1"', embutimento=500.0, furos_graute="2", diametro_graute=50.0)
    c = chapa(g, x, "CH")
    assert lados(c) == (360.0, 480.0) and c.espessura == 25.0
    # placa de 50 a 75 mm acima da fundação; o pilar começa em cima dela
    zs = [c.ponto(0, 0, z)[2] for z in c.faixa]
    assert sorted(zs) == pytest.approx([0.050, 0.075])
    assert caixa(g, g.p1)[2] == pytest.approx(0.075)
    # 360 − 2 × 55 = 250 na largura e 480 − 2 × 55 = 370 no comprimento
    assert [(round(1000 * a), round(1000 * b)) for a, b, _z in furos(g, x, "CB")] == [(-125, -185), (-125, 185), (125, -185), (125, 185)]
    grupo = next(q for q in g.e.parafusos_metalicos if q.id == x.criadas["CB"])
    assert grupo.chumbador and (grupo.embutimento, grupo.graute) == (500.0, 50.0)
    assert [round(d, 1) for *_xy, d in c.furos] == [50.0, 50.0]                  # os de graute são da chapa; os dos chumbadores, do grupo


@pytest.mark.parametrize("tipo, aco", [(ps.GANCHO, "ASTM A36"), (ps.QUIMICO, "ASTM A193 B7"), (ps.PARABOLT, lgm.DO_CATALOGO)])
def test_tipo_de_chumbador(g, tipo, aco):
    [x] = fazer(g, lgm.BASE, g.p1, chumbador=tipo)
    grupo = next(q for q in g.e.parafusos_metalicos if q.id == x.criadas["CB"])
    assert (grupo.tipo, grupo.classe) == (tipo, aco)


def test_chapa_de_topo_com_os_furos_pedidos(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0, sobra_cima=20.0, sobra_baixo=20.0, largura=180.0, linhas=3, borda=70.0, passos="80; 120",
                gabarito=100.0, diametro='3/4"')
    assert lados(chapa(g, x, "CH")) == (180.0, 350.0)                             # 310 + 2 × 20
    lugares = furos(g, x, "PF")
    # topo do perfil em 4,000; topo da chapa em 4,020; furos 70 abaixo dele, mais 80 e mais 120
    assert sorted({round(q[2], 4) for q in lugares}) == [3.75, 3.87, 3.95]
    assert sorted({round(q[1], 4) for q in lugares}) == [-0.05, 0.05] and len(lugares) == 6
    # a viga chega à alma do pilar: 10,5/2 + 16 = 21,25 do eixo
    assert caixa(g, g.v1)[0] == pytest.approx(0.02125)


def test_furo_fora_da_chapa_e_recusado_e_espacamento_curto_avisa(g):
    with pytest.raises(cm.ComandoRecusado):
        lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [g.v1.id, g.p1.id], {"linhas": 3, "passos": "300"}))
    [x] = gl.candidatas(g.e, lgm.TOPO, [g.v1.id, g.p1.id], {"linhas": 3, "borda": 65.0, "passos": "40"})
    # 3/4" pede 2,7 × 19,05 = 51,4 mm entre centros (NBR 8800:2008, 6.3.9)
    assert any("6.3.9" in a or "NBR 8800" in a for a in gl.gerar(g.e, x).avisos)


def test_chapa_simples_na_viga_recorta_o_perfil(g):
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1, folga=10.0, linhas=2, colunas=1, passos="75", espessura=9.5)
    # V3 começa na alma da V1 mais a folga: 5,8/2 + 10 = 12,9; o recorte passa a mesa de 165 com a mesma folga: 82,5 + 10 = 92,5
    assert caixa(g, g.v3)[1] == pytest.approx(0.0129)
    [(ident, a, b, v0, v1, raio)] = x.recortes
    assert ident == g.v3.id and (a[1], b[1]) == pytest.approx((0.0129, 0.0925))
    assert v1 == pytest.approx(0.100) and v0 <= 0.100 - 0.0097                       # passa os 9,7 da mesa
    assert raio == pytest.approx(0.010)                      # 20 − 5,2 da mesa dela = 14,8 de alma: cabe um raio de 10, de 5 em 5
    zs = sorted(q[2] for q in furos(g, x, "PF"))
    assert zs[1] - zs[0] == pytest.approx(0.075)


def test_chapa_de_topo_na_viga_recorta_o_perfil(g):
    """TK.5f. V3 (W 200 × 15,0) chega à alma da V1 (W 310 × 38,7) com os topos no mesmo nível."""
    [x] = fazer(g, lgm.TOPO, g.v3, g.v1, espessura=9.5, linhas=2, borda=35.0, passos="75")
    # começa na alma da V1 mais a chapa, 5,8/2 + 9,5 = 12,4; o recorte passa a mesa de 165 com 10 de folga, 82,5 + 10 = 92,5
    assert caixa(g, g.v3)[1] == pytest.approx(0.0124)
    [(ident, a, b, v0, v1, raio)] = x.recortes
    assert ident == g.v3.id and (a[1], b[1]) == pytest.approx((0.0124, 0.0925))
    assert raio == 0.010                                    # 20 − 5,2 da mesa = 14,8, de 5 em 5 para baixo
    # 9,7 da mesa mais 10 de folga, de 5 em 5: 20 mm a tirar, dos 100 mm do meio ao topo
    assert (v0, v1) == pytest.approx((0.080, 0.100))
    # a chapa fica na parte reta da alma da V1: começa abaixo da mesa e do raio dela
    c = chapa(g, x, "CH")
    topo = max(c.ponto(*q)[2] for q in c.contorno)
    assert 4.0 - 0.040 < topo <= 4.0 - 0.0197
    # os dois furos de cada lado da alma, abaixo do topo da chapa
    assert sorted({round(topo - q[2], 4) for q in furos(g, x, "PF")}) == [0.035, 0.110] and len(furos(g, x, "PF")) == 4


@pytest.mark.parametrize("valores, motivo", [({"recorte_cima": 0.0}, "aumente o recorte"), ({"sobra_cima": 0.0}, "não cabe entre as mesas da viga"),
                                             ({"recorte_cima": 150.0}, "quase toda a alma"), ({"recorte_comprimento": 20.0}, "aumente o comprimento")])
def test_chapa_de_topo_na_viga_recusada(g, valores, motivo):
    with pytest.raises(gl.LigacaoInvalida, match=motivo):
        gl.gerar(g.e, gl.candidatas(g.e, lgm.TOPO, [g.v3.id, g.v1.id], valores)[0])


def test_chapa_de_topo_na_viga_com_as_duas_mesas_recortadas(g):
    g.v3 = g.mez.vigas[2] = el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil="W 310 × 38,7")
    [x] = fazer(g, lgm.TOPO, g.v3, g.v1)
    assert sorted((round(v0, 3), round(v1, 3)) for *_x, v0, v1, _raio in x.recortes) == [(-0.155, -0.135), (0.135, 0.155)]
    assert lados(chapa(g, x, "CH"))[1] <= 270.0 and not x.problema


@pytest.mark.parametrize("tipo", (lgm.TOPO, lgm.SIMPLES))
def test_recorte_da_viga_inclinada_passa_a_mesa_inteira(g, tipo):
    """O topo da viga que sobe 20 % ganha 0,20 × 79,6 = 15,9 mm até a ponta da mesa da V1 (165/2 − 5,8/2 = 79,6 da alma)."""
    zc = 4.0 - 0.155 + 0.030
    g.e.barras_metalicas.append(b := bm.BarraMetalica("B9", inicio=(3.0, 0.0, zc), fim=(3.0, 5.0, zc + 1.0), perfil="W 200 × 15,0", funcao="Viga"))
    feito = gl.gerar(g.e, gl.candidatas(g.e, tipo, [b.id, g.v1.id], {})[0])
    # na alma da V1 o eixo está em −125 + 0,2 × 2,9; a metade da altura, na vertical, é 100 / cos = 102,0; a mesa da V1 acaba em −9,7
    topo_na_ponta = -125.0 + 0.58 + 102.0 + 15.9
    assert topo_na_ponta - feito.auto["recorte_cima"] / math.cos(math.atan(0.2)) <= -9.7 - 9.9


@pytest.mark.parametrize("perfil", ("Ue 200 × 75 × 20 × 2,00", "Ue 250 × 100 × 25 × 2,65"))
def test_ue_recortado(g, perfil):
    """O enrijecedor da mesa sai inteiro com ela. A furação da chapa de topo não cabe no Ue: a recusa diz por quê, sem derrubar a tela."""
    g.v3 = g.mez.vigas[2] = el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil=perfil)
    feito = gl.gerar(g.e, gl.candidatas(g.e, lgm.SIMPLES, [g.v3.id, g.v1.id], {})[0])
    assert feito.auto["recorte_cima"] >= float(perfil.split(" × ")[2])
    with pytest.raises(gl.LigacaoInvalida, match="parafuso em cima do perfil"):
        gl.gerar(g.e, gl.candidatas(g.e, lgm.TOPO, [g.v3.id, g.v1.id], {})[0])


def test_chapa_simples_dos_dois_lados_da_alma(g):
    [um] = fazer(g, lgm.SIMPLES, g.v1, g.p1)
    g.h.desfazer()
    [dois] = fazer(g, lgm.SIMPLES, g.v1, g.p1, lado=lgm.DOIS_LADOS)
    assert len([k for k in um.criadas if k.startswith("CH")]) == 1 and len([k for k in dois.criadas if k.startswith("CH")]) == 2


def test_emenda_com_talas_no_meio(g):
    [x] = fazer(g, lgm.TALAS, g.vc, folga=10.0, na_mesa=2, passo=75.0, borda=40.0, t_mesa=12.5, t_alma=9.5, linhas=2)
    a, b, _n = x.cortes[0][1:]
    assert math.dist(a, b) == pytest.approx(0.010)
    assert math.dist([(p + q) / 2 for p, q in zip(a, b)], [(p + q) / 2 for p, q in zip(g.vc.inicio, g.vc.fim)]) == pytest.approx(0.0, abs=1e-6)
    # de cada lado: folga/2 + borda + passo + borda = 5 + 40 + 75 + 40 = 160
    assert lados(chapa(g, x, "TMC"))[0] == 320.0
    assert len(furos(g, x, "PMC")) == 8 and len(solidos_do_elemento(g.e, g.vc.id)) == 2


def test_emenda_com_chapa_de_topo_num_pilar(g):
    [x] = fazer(g, lgm.EMENDA_TOPO, g.p1, posicao=4500.0, espessura=16.0)
    partes = sorted((s.z0, s.z1) for s in solidos_do_elemento(g.e, g.p1.id))
    assert any(z1 == pytest.approx(4.5 - 0.016) for _z0, z1 in partes) and any(z0 == pytest.approx(4.5 + 0.016) for z0, _z1 in partes)
    assert {"CH", "CHB"} <= set(x.criadas)
    # o lance de baixo segue lá: do chão aos 7 m só falta a espessura das duas chapas
    assert partes[0][0] == 0.0 and sum(b - a for a, b in partes) == pytest.approx(7.0 - 2 * 0.016)


def test_chapa_de_no_com_a_diagonal(g):
    [x] = fazer(g, lgm.NO, g.d1, g.p1, quantidade=3, passo=60.0, borda=35.0, folga=15.0)
    assert x.pecas == [g.p1.id, g.d1.id]                                          # o pilar recebe a chapa, em qualquer ordem de escolha
    eixo = [(b - a) / math.dist(g.d1.inicio, g.d1.fim) for a, b in zip(g.d1.inicio, g.d1.fim)]
    lugares = [furos(g, x, k) for k in x.criadas if k.startswith("P")][0]
    s = sorted(sum((c - o) * d for c, o, d in zip(q, g.d1.inicio, eixo)) for q in lugares)
    assert [b - a for a, b in zip(s, s[1:])] == pytest.approx([0.060, 0.060])
    ponta = [c for c in x.cortes if c[0] == g.d1.id][0]
    do_corte = max(sum((c - o) * d for c, o, d in zip(q, g.d1.inicio, eixo)) for q in ponta[1:3])
    assert s[0] - do_corte == pytest.approx(0.035)


def test_barra_inclinada_sai_esquadrejada(g):
    [x] = fazer(g, lgm.TOPO, g.vc, g.p3, espessura=16.0)
    # chega à mesa do pilar: 246/2 + 16 = 139 do eixo; o corte é vertical, igual do alto ao fundo do perfil
    vs = [v for s in solidos_do_elemento(g.e, g.vc.id) for v in s.vertices]
    perto = [v[1] for v in vs if v[1] < 1.0]
    assert perto and perto == pytest.approx([0.139] * len(perto), abs=1e-6)
    assert {"ENC1", "ENC2", "ENB1", "ENB2"} <= set(x.criadas)                      # os enrijecedores do pilar


def test_enrijecedores_repetidos(g):
    [x] = fazer(g, lgm.ENRIJECEDORES, g.v2, posicao=1000.0, quantidade=3, passo=500.0)
    cs = [c for c in g.e.chapas_metalicas if c.id in x.criadas.values()]
    assert len(cs) == 6 and sorted({round(c.origem[0], 3) for c in cs}) == pytest.approx([1.0, 1.5, 2.0], abs=0.006)
    assert lados(cs[0])[1] == 290.0                                                  # 310 − 2 × 9,7 = 290,6


def test_todas_de_uma_vez_e_a_que_ja_existe_fica(g):
    mez = [*g.mez.vigas[:2], *g.e.pilares]
    assert len(gl.candidatas(g.e, lgm.TOPO, [x.id for x in mez])) == 6              # duas vigas, três pilares cada
    fazer(g, lgm.TOPO, g.v1, g.p1)
    assert len(gl.candidatas(g.e, lgm.TOPO, [x.id for x in mez])) == 5


def test_a_que_nao_cabe_fica_de_fora_e_diz_o_motivo(g):
    boa = gl.candidatas(g.e, lgm.TOPO, [g.v1.id, g.p1.id])
    ruim = gl.candidatas(g.e, lgm.TOPO, [g.v3.id, g.v1.id], {"recorte_cima": 0.0})     # a mesa da viga de apoio impede
    fora: list[str] = []
    dif = lgm.lancar(g.e, [*ruim, *boa], puladas=fora)
    assert [e.objeto.nome for e in dif.criados if e.tipo == "LigacaoMetalica"] == [boa[0].nome] and "recorte" in fora[0]
    with pytest.raises(cm.ComandoRecusado):
        lgm.lancar(g.e, [*ruim, *boa])


def test_copiar_uma_peca_so_nao_leva_meia_ligacao(g):
    fazer(g, lgm.TOPO, g.v1, *g.e.pilares[:3])
    n = len(g.e.chapas_metalicas), len(g.e.soldas_metalicas), len(g.e.parafusos_metalicos), len(g.e.ligacoes_metalicas)
    g.h.executar(cm.copiar(g.e, [g.v1.id], 0.0, -10.0))
    assert (len(g.e.chapas_metalicas), len(g.e.soldas_metalicas), len(g.e.parafusos_metalicos), len(g.e.ligacoes_metalicas)) == n


def test_viga_com_vertice_alinhado_no_meio_continua_reta(g):
    g.v3.pontos = [(3.0, 0.0), (3.0, 2.5), (3.0, 5.0)]
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1)
    assert "CH" in x.criadas


def test_placa_de_base_automatica_em_perfil_pequeno_respeita_o_espacamento(g):
    for lance in g.p1.lances:
        lance.perfil = "TR 80 × 50 × 2,65"
    [x] = gl.candidatas(g.e, lgm.BASE, [g.p1.id])
    feito = gl.gerar(g.e, x)
    x.parametros.update(na_largura=4, no_comprimento=4)
    quatro = gl.gerar(g.e, x)
    assert min(quatro.auto["passo_x"], quatro.auto["passo_y"]) >= 2.7 * 25.4
    assert feito.auto["passo_y"] >= 2.7 * 25.4 and not any("um do outro" in a for a in feito.avisos)      # NBR 8800:2008, 6.3.9


def test_chapa_de_topo_do_perfil_u_centrada_na_alma(g):
    g.v1.perfil = 'U 10" × 29,76'
    for lance in g.p2.lances:
        lance.perfil = "HP 310 × 110,0"
    x = fazer(g, lgm.TOPO, g.v1, g.p2)[0]
    c = chapa(g, x, "CH")
    us = sorted({round(c.no_plano(q)[0], 4) for q in furos(g, x, "PF")})
    from estructo.modelo.perfis_metalicos import contorno, perfil
    p = perfil(g.v1.perfil)
    da_alma = min(u for u, _v in contorno(p)) + p.tw / 2000                         # a alma fica na borda da seção
    assert abs(us[0] + us[1]) / 2 == pytest.approx(abs(da_alma), abs=1e-4)


@pytest.mark.parametrize("pilar", ["W 250 × 44,8", "W 200 × 35,9", "HP 250 × 62,0"])
def test_chapa_de_topo_do_perfil_u_na_mesa_do_pilar_diz_que_os_parafusos_nao_cabem(g, pilar):
    """A alma do U fica a 30 mm do eixo: com ±45 mm em volta dela, os furos vão a −15 e +75 mm. A meia mesa de um W 250 × 44,8 tem 74 mm."""
    g.vc.perfil = 'U 10" × 22,77'
    for lance in g.p3.lances:
        lance.perfil = pilar
    with pytest.raises(cm.ComandoRecusado, match="fora da mesa do pilar"):
        fazer(g, lgm.TOPO, g.vc, g.p3)


def test_toco_alem_do_pilar_nao_ganha_chapa(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.mover(g.e, [g.p1.id], 0.05, 0.0)))
    assert [k for k in g.e.ligacoes_metalicas[0].criadas if k.startswith("CH")] == ["CH"]


# --- a ligação segue as peças ---------------------------------------------------------------------------------------------
def test_refaz_com_o_perfil_novo_no_mesmo_desfazer(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    assert lados(chapa(g, x, "CH"))[1] == 340.0                                       # 310 + 2 × 15
    antes = [(c.id, c.contorno) for c in g.e.chapas_metalicas]
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.alterar(g.e, g.v1.id, perfil="W 200 × 15,0")))
    assert lados(chapa(g, x, "CH"))[1] == 230.0                                       # 200 + 2 × 15
    g.h.desfazer()
    assert [(c.id, c.contorno) for c in g.e.chapas_metalicas] == antes and g.v1.perfil == "W 310 × 38,7"


def test_refazer_para_quem_muda_a_peca_por_fora(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    assert lgm.refazer(g.e, [g.v1.id]) is None
    g.v1.perfil = "W 200 × 15,0"
    g.h.executar(lgm.refazer(g.e, [g.v1.id]))
    assert lados(chapa(g, x, "CH"))[1] == 230.0


def test_peca_que_se_afasta_deixa_a_ligacao_sem_chapas_e_volta(g):
    [x] = fazer(g, lgm.NO, g.d1, g.p1)
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.mover(g.e, [g.d1.id], 0.0, 2.0)))
    [x] = g.e.ligacoes_metalicas
    assert x.problema and not g.e.chapas_metalicas and not x.cortes
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.mover(g.e, [g.d1.id], 0.0, -2.0)))
    assert not g.e.ligacoes_metalicas[0].problema and g.e.chapas_metalicas


def test_apagar_a_peca_ou_a_chapa_leva_a_ligacao_inteira(g):
    fazer(g, lgm.TOPO, g.v1, g.p1)
    for alvo in (g.d1.id, ):
        g.h.executar(cm.apagar(g.e, [alvo]))
        assert g.e.ligacoes_metalicas
        g.h.desfazer()
    for alvo in (g.e.chapas_metalicas[0].id, g.e.parafusos_metalicos[0].id, g.e.ligacoes_metalicas[0].id):
        g.h.executar(cm.apagar(g.e, [alvo]))
        assert not (g.e.ligacoes_metalicas or g.e.chapas_metalicas or g.e.parafusos_metalicos or g.e.soldas_metalicas)
        assert caixa(g, g.v1)[0] < 0.01                                               # o perfil voltou inteiro
        g.h.desfazer()
        assert len(g.e.ligacoes_metalicas) == 1


def test_duas_vigas_na_mesma_alma_dividem_os_parafusos(g):
    novas = fazer(g, lgm.TOPO, g.v1, g.p2)                                            # a V1 passa pelo P2: uma chapa de cada lado da alma
    assert len(novas) == 1 and sum(len(q.lugares) for q in g.e.parafusos_metalicos) == 6
    assert len([k for k in novas[0].criadas if k.startswith("CH")]) == 2


def test_desfazer_devolve_a_ordem_das_listas(g):
    fazer(g, lgm.TOPO, g.v1, *g.e.pilares[:3])
    antes = [[o.id for o in getattr(g.e, c)] for c in ("ligacoes_metalicas", *ps.CAMPOS)]
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.apagar(g.e, [g.p2.id], propagar=True)))
    g.h.desfazer()
    assert [[o.id for o in getattr(g.e, c)] for c in ("ligacoes_metalicas", *ps.CAMPOS)] == antes


def test_mudar_uma_ligacao_refaz_a_do_outro_lado_da_alma(g):
    g.v1.pontos = [(0.0, 0.0), (6.0, 0.0)]
    outra = el.Viga(nome="V9", pontos=[(6.0, 0.0), (12.0, 0.0)], perfil=g.v1.perfil)
    g.mez.vigas.append(outra)
    [um] = fazer(g, lgm.TOPO, g.v1, g.p2)
    [dois] = fazer(g, lgm.TOPO, outra, g.p2)
    assert "PF" in um.criadas and "PF" not in dois.criadas                            # os parafusos são os mesmos
    um = next(x for x in g.e.ligacoes_metalicas if x.id == um.id)
    um = copy.deepcopy(um)
    um.parametros["linhas"] = 4
    dif = lgm.ajustar_ligacoes(g.e, lgm.lancar(g.e, um))
    g.h.executar(dif)
    [grupo] = g.e.parafusos_metalicos                                                 # a outra, no automático, segue as quatro filas (D-4200)
    chapas = [next(c for c in g.e.chapas_metalicas if c.id == x.criadas["CH"]) for x in g.e.ligacoes_metalicas]
    assert len(grupo.lugares) == 8 and [len(furos_dos_parafusos(g.e, c)) for c in chapas] == [8, 8]
    dois = copy.deepcopy(next(x for x in g.e.ligacoes_metalicas if x.id == dois.id))
    dois.parametros["linhas"] = 4                                                     # com as filas escritas à mão, ela não se acerta
    g.h.executar(lgm.ajustar_ligacoes(g.e, lgm.lancar(g.e, dois)))
    um = copy.deepcopy(next(x for x in g.e.ligacoes_metalicas if x.id == um.id))
    um.parametros["linhas"] = 3
    dif = lgm.ajustar_ligacoes(g.e, lgm.lancar(g.e, um))
    assert dois.id in {e.id for e in dif.alterados}
    g.h.executar(dif)
    assert "PF" in next(x for x in g.e.ligacoes_metalicas if x.id == dois.id).criadas


def test_copia_giro_e_espelho_levam_a_ligacao(g):
    [x] = fazer(g, lgm.NO, g.d1, g.p1)
    corte = x.cortes[0][1]
    g.h.executar(cm.copiar(g.e, [g.d1.id, g.p1.id], 30.0, 2.0))
    nova = g.e.ligacoes_metalicas[-1]
    assert len(g.e.ligacoes_metalicas) == 2 and nova.nome != x.nome and set(nova.pecas).isdisjoint(x.pecas)
    assert nova.cortes[0][1] == pytest.approx((corte[0] + 30.0, corte[1] + 2.0, corte[2]))
    assert {c.id for c in g.e.chapas_metalicas} >= set(nova.criadas.values()) - {s.id for s in g.e.soldas_metalicas} - {q.id for q in g.e.parafusos_metalicos}
    g.h.desfazer()
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.girar(g.e, [g.d1.id, g.p1.id], (0.0, 0.0), math.pi / 2)))
    [x] = g.e.ligacoes_metalicas
    assert not x.problema and x.cortes[0][1] == pytest.approx((-corte[1], corte[0], corte[2]), abs=1e-6)


def test_salvar_e_abrir(g, tmp_path):
    from estructo.modelo.arquivo_provisorio import abrir, salvar
    fazer(g, lgm.BASE, g.p1, furos_graute="2")
    fazer(g, lgm.SIMPLES, g.v3, g.v1)
    salvar(g.projeto, tmp_path / "a.estructo")
    lido = abrir(tmp_path / "a.estructo")
    lido = getattr(lido, "projeto", lido)
    assert lido.edificios[0].ligacoes_metalicas == g.e.ligacoes_metalicas
    assert lido.edificios[0].parafusos_metalicos == g.e.parafusos_metalicos
    dif = lgm.lancar(lido.edificios[0], lido.edificios[0].ligacoes_metalicas)
    assert not (dif.criados or dif.alterados or dif.apagados)               # refeita, dá a mesma coisa


def test_nao_muda_a_assinatura_do_calculo(g):
    from estructo import processamento as pr
    antes = pr.assinaturas(g.e), pr.assinaturas_da_analise(g.e)
    fazer(g, lgm.TOPO, g.v1, g.p1)
    assert (pr.assinaturas(g.e), pr.assinaturas_da_analise(g.e)) == antes


# --- o que sai para a fábrica ---------------------------------------------------------------------------------------------
def test_fabricacao_usa_a_ligacao_no_lugar_da_tipica(g):
    from estructo.aco import fabricacao as fb
    fazer(g, lgm.BASE, g.p1, largura=400.0, comprimento=500.0)
    F = fb.fabricacao(g.e)
    # seis pilares com quatro chumbadores cada, a base do P1 contada uma vez só
    assert sum(n for (_d, _c, aco), n in F.parafusos.items() if aco == "ASTM A36") == 24
    fazer(g, lgm.TALAS, g.vc, folga=10.0)
    F = fb.fabricacao(g.e)
    partes = [m for m in F.barras for _ in range(m.quantidade) if m.peca.perfil == g.vc.perfil]
    # √(5² + 0,5²) = 5,0249 m menos os 10 mm da folga, em duas metades iguais
    assert [round((m.peca.s1 - m.peca.s0) / 1000, 4) for m in partes] == [2.5075, 2.5075]


def test_pecas_soldadas_encostam_e_o_modelo_valida(g):
    fazer(g, lgm.BASE, *g.e.pilares)
    fazer(g, lgm.TOPO, g.vc, g.p3)
    fazer(g, lgm.SIMPLES, g.v3, g.v1, g.v2)
    fazer(g, lgm.NO, g.d1, g.p1)
    from estructo.aco.conjuntos_soldados import sem_contato
    assert sem_contato(g.e) == []
    assert ps.validar_todos(g.e, "") == []
    assert lgm.validar_ligacoes(g.e.ligacoes_metalicas) == []


# --- a tela -------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def tela(g, qtbot, tmp_path):
    from PySide6.QtCore import QSettings
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    e = j.projeto.edificios[0]
    return j, e, j.abrir_vista_de_trabalho()


@pytest.mark.parametrize("em_3d", [False, True])
def test_painel_cria_ajusta_e_apaga(tela, em_3d):
    j, e, vista = tela
    if em_3d:
        vista.abrir_3d()
    v1, p1 = e.pavimentos[1].vigas[0], e.pilares[0]
    vista.definir_selecao(())
    vista.usar(lgm.TOPO)
    assert not vista.painel_ligacao.isHidden() and not vista.painel_ligacao.botao_aplicar.isEnabled()
    vista._peca_clicada(p1.id, False)
    vista._peca_clicada(v1.id, False)                                                 # soma sem Ctrl
    painel = vista.painel_ligacao
    assert painel.botao_aplicar.isEnabled() and vista.quadro.previa and "1 chapa" in painel.resumo.text()
    assert painel.campos["largura"].editor.placeholderText() == "auto: 165"
    painel.campos["espessura"].definir_valor(19.0)
    assert vista.aplicar_ligacao()
    [x] = e.ligacoes_metalicas
    assert x.parametros["espessura"] == 19.0 and vista.ligacao is not None and vista.ligacao.id == x.id
    vista._peca_clicada("", False)
    assert vista.painel_ligacao.isHidden() and vista.ligacao is None
    vista._peca_clicada(x.criadas["CH"], False)                                      # clicar na chapa abre a ligação dela
    assert not painel.isHidden() and painel.campos["espessura"].valor() == 19.0 and not painel.botao_aplicar.isEnabled()
    painel.campos["espessura"].definir_valor(25.0)
    painel._ao_mudar()
    assert painel.botao_aplicar.isEnabled() and vista.aplicar_ligacao()
    assert next(c for c in e.chapas_metalicas if c.id == x.criadas["CH"]).espessura == 25.0
    j.pilha_desfazer.undo()
    vista.recarregar()
    assert painel.campos["espessura"].valor() == 19.0
    vista.apagar_ligacao()
    assert not e.ligacoes_metalicas and not e.chapas_metalicas and painel.isHidden()


def test_perfil_trocado_no_painel_refaz_no_mesmo_ctrl_z(tela):
    j, e, vista = tela
    v1, p1 = e.pavimentos[1].vigas[0], e.pilares[0]
    vista.usar(lgm.TOPO)
    vista.definir_selecao({v1.id, p1.id})
    assert vista.aplicar_ligacao()
    c = e.chapas_metalicas[0]
    vista._peca_clicada(v1.id, False)
    j._aplicar_propriedades({"perfil": "W 200 × 15,0"})
    assert v1.perfil == "W 200 × 15,0" and lados(next(k for k in e.chapas_metalicas if k.id == c.id))[1] == 230.0
    j.pilha_desfazer.undo()
    assert v1.perfil == "W 310 × 38,7" and lados(next(k for k in e.chapas_metalicas if k.id == c.id))[1] == 340.0


def test_varias_de_uma_vez_e_troca_de_ferramenta(tela):
    _j, e, vista = tela
    vista.abrir_3d()
    vista.usar(lgm.BASE)
    vista._janela_escolheu([q.id for q in e.pilares], [], False)
    assert "6 ligações" in vista.painel_ligacao.resumo.text()
    assert vista.aplicar_ligacao() and len(e.ligacoes_metalicas) == 6
    for tipo in lgm.TIPOS:
        vista.usar(tipo)
        assert not vista.painel_ligacao.isHidden()
    vista._esc()
    assert vista.painel_ligacao.isHidden() and not vista.tipo_da_ligacao and not vista.quadro.previa


def test_o_comando_so_aparece_no_edificio_metalico():
    from estructo_ui.ferramentas_metalicas import SO_NO_METALICO
    assert "metalica.ligacoes" in SO_NO_METALICO


@pytest.mark.parametrize("valores, giro", [({"recorte_cima": 50.0, "recorte_baixo": 0.0}, 0.0), ({"recorte_cima": 0.0, "recorte_baixo": 50.0}, math.pi),
                                           ({"do_topo": 30.0}, 0.0)])
def test_ligacao_do_u_espelhada_se_refaz_com_as_mesmas_medidas(g, valores, giro):
    """O recorte de cima e o «do topo» contam da altura da seção: o espelho não pode levá-los para a mesa de baixo quando a ligação se refaz."""
    b = bm.BarraMetalica("B9", inicio=(4.0, 0.0, 3.9), fim=(4.0, 5.0, 3.9), perfil="U 200 × 75 × 4,75", angulo=giro)
    g.e.barras_metalicas.append(b)
    [x] = [x for x in fazer(g, lgm.SIMPLES, b, g.v1, **valores)]

    def lido():
        from estructo.geometria.pecas_de_aco import prismas
        x = g.e.ligacoes_metalicas[0]
        q, = prismas(g.e, {x.recortes[0][0]}, inteiras=True)
        furos = sorted(round(p[2], 4) for q in g.e.parafusos_metalicos for p in q.lugares)
        return furos, [round(float((r[1][2] + r[2][2]) / 2 + (r[3] + r[4]) / 2 * q.R[2, 2]), 4) for r in x.recortes]
    antes = lido()
    tudo = [*(b.id for b in g.e.barras_metalicas), *(q.id for q in g.e.pilares), *(v.id for v in g.mez.vigas), x.id]
    g.h.executar(cm.espelhar(g.e, tudo, (0.0, 0.0), (0.0, 1.0), apagar_originais=True))
    assert lido() == antes
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.alterar(g.e, b.id, perfil="U 200 × 75 × 3,00")))
    furos, recortes = lido()
    assert furos == pytest.approx(antes[0], abs=0.003) and recortes == pytest.approx(antes[1], abs=0.003) and not g.e.ligacoes_metalicas[0].problema
    assert [i.id for i in (b,) if i.id in g.e.ligacoes_metalicas[0].viradas] == [b.id]
    g.h.executar(cm.espelhar(g.e, tudo, (0.0, 0.0), (0.0, 1.0), apagar_originais=True))
    assert not g.e.ligacoes_metalicas[0].viradas                                       # de volta ao lado de antes


@pytest.mark.parametrize("tipo", [lgm.SIMPLES, lgm.CANTONEIRAS, lgm.TOPO])
@pytest.mark.parametrize("apoio", ['U 12" × 30,80', "Ue 300 × 100 × 25 × 3,00"])
def test_ligacao_no_apoio_em_u_espelhado_se_refaz(g, tipo, apoio):
    """O apoio que o espelho virou continua com a face para o mesmo lado: a viga ainda chega nela."""
    a = bm.BarraMetalica("AP", inicio=(2.0, -3.0, 3.9), fim=(7.0, -3.0, 3.9), perfil=apoio)
    b = bm.BarraMetalica("B9", inicio=(4.0, -3.0, 3.9), fim=(4.0, 2.0, 3.9), perfil="W 200 × 15,0")
    g.e.barras_metalicas += [a, b]
    [x] = fazer(g, tipo, b, a)
    n = len(x.criadas)
    g.h.executar(cm.espelhar(g.e, [a.id, b.id, x.id], (20.0, 0.0), (20.0, 1.0), apagar_originais=True))
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.alterar(g.e, b.id, perfil="W 200 × 19,3")))
    x, = g.e.ligacoes_metalicas
    assert n and len(x.criadas) == n and not x.problema and x.viradas == [a.id]
