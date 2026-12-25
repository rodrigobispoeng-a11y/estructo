"""PRE.4c (24/12/2026, D-2789): a peça pré-moldada real, a capa e a mesa no 3D.

Oráculo à mão, no pórtico da PRE.4a (pilares 40 × 40 em x = 0 e 8 m, topo no nível 4,00, folga de 2 cm): peça de x = 0,22 a
7,78 m (7,56 m); seções da PRE.4b (I 40 × 80 = 0,166 m²). Capa de 5 cm com mesa de 100 e 20 × 25 no total (o exemplo da
documentação do TQS): 1,00 × 0,05 + 0,20 × 0,20 = 0,09 m²; o topo dela em 4,00 e o da peça em 3,75.
"""
from collections import Counter

import pytest

from estructo.cena3d import Cena3D, RendererNulo
from estructo.geometria import poligonos as pg
from estructo.geometria import solidos_pecas as sv
from estructo.geometria.malha3d import malha_de_prismas
from estructo.geometria.secao_corte import secoes_da_malha
from estructo.modelo import Criterio
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from tests.test_secoes_pecas_pre4b import CASOS, DENTES, viga

CAPA = {"capa_h": 0.05, "capa_b": 1.00, "capa_alma_h": 0.25, "capa_alma_b": 0.20}


def cena(e):
    c = Cena3D(RendererNulo())
    c.carregar(e)
    return c


def do_tipo(c, tipo):
    return sorted((p for p in c.exibidos.values() if p.tipo == tipo), key=lambda p: (p.z0, p.contorno))


def fechada(p) -> bool:
    """Cada aresta orientada da malha aparece uma vez em cada sentido: a malha é fechada e com as faces para fora."""
    lados = Counter((t[i], t[(i + 1) % 3]) for t in p.triangulos for i in range(3))
    return all(lados[(b, a)] == n for (a, b), n in lados.items())


def volume_com_sinal(p) -> float:
    from estructo.modelo.muros import volume_da_malha
    return volume_da_malha(p.vertices, p.triangulos)


# --- a peça -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("forma,b,h,area", CASOS)
@pytest.mark.parametrize("dentes", ({}, DENTES))
def test_peca_com_a_secao_e_o_comprimento_reais(forma, b, h, area, dentes):
    _p, e, _v = viga(forma, b, h, **dentes)
    x, = do_tipo(cena(e), "Viga")
    assert fechada(x)
    if not dentes:
        assert x.volume == pytest.approx(area * 7.56, abs=1e-6)
    da_peca, = [p for p in pc.pecas(e) if p.elemento == pc.VIGA]
    assert x.volume == pytest.approx(da_peca.volume, abs=1e-6)
    assert volume_com_sinal(x) == pytest.approx(x.volume, abs=1e-6)         # normais para fora
    assert x.caixa == pytest.approx((0.22, -b / 2, 4.0 - h, 7.78, b / 2, 4.0))


def test_i_com_alma_engrossada_e_dente():
    """1,37576 m³, da PRE.4b."""
    _p, e, _v = viga("I", 0.40, 0.80, peca_macico=0.60, **DENTES)
    x, = do_tipo(cena(e), "Viga")
    assert fechada(x) and x.volume == pytest.approx(1.37576, abs=1e-6)


def test_corte_do_3d_pela_secao_e_ao_longo_da_peca():
    """No meio do vão, a área do I (0,166 m²). No plano vertical do eixo, com dente 20 × 40 e alma cheia: 7,56 × 0,80 − 2 ×
    0,20 × 0,40 = 5,888 m²."""
    _p, e, _v = viga("I", 0.40, 0.80, **DENTES)
    m = malha_de_prismas(do_tipo(cena(e), "Viga"))

    def area(ponto, normal):
        return sum(pg.area(s.contorno) - sum(pg.area(f) for f in s.furos)
                   for s in secoes_da_malha(m.pontos, m.triangulos, m.elemento, ponto, normal))
    assert area((4.0, 0.0, 3.6), (1.0, 0.0, 0.0)) == pytest.approx(0.166, abs=1e-6)
    assert area((4.0, 0.001, 3.6), (0.0, 1.0, 0.0)) == pytest.approx(5.888, abs=1e-5)


def test_sem_aresta_onde_a_face_continua():
    """Retangular com dente: fora das 4 arestas de cada topo e das do degrau, só as longitudinais; nenhuma na face de cima no
    ponto do dente (x = 0,42)."""
    _p, e, _v = viga(**DENTES)
    x, = do_tipo(cena(e), "Viga")
    no_dente = [(a, b) for a, b in x.arestas if all(abs(x.vertices[i][0] - 0.42) < 1e-6 for i in (a, b))]
    assert no_dente and all(min(x.vertices[a][2], x.vertices[b][2]) < 3.6 + 1e-6 for a, b in no_dente)


def test_viga_em_l_na_esquadria_e_fechada():
    """Eixo (0; 0), (8; 0), (8; 6), com pilares só nas pontas: uma peça dobrada na esquadria, com o volume pelo eixo (o da
    lista de peças)."""
    _p, e, v = viga("I", 0.40, 0.80)
    v.pontos = [(0.0, 0.0), (4.0, 0.0), (8.0, 0.0), (8.0, 6.0)]
    e.pilares[1].y = 6.0
    x, = do_tipo(cena(e), "Viga")
    assert fechada(x)
    assert x.volume == pytest.approx(sum(p.volume for p in pc.pecas(e) if p.elemento == pc.VIGA), rel=1e-6)


def test_rampa_fechada_e_com_o_topo_inclinado():
    _p, e, v = viga("I", 0.40, 0.80, capa_h=0.05)
    v.dfs_fim = 1.0
    c = cena(e)
    x, = do_tipo(c, "Viga")
    assert fechada(x) and volume_com_sinal(x) == pytest.approx(x.volume, abs=1e-6)
    topo = {round(q[0], 2): max(p[2] for p in x.vertices if abs(p[0] - q[0]) < 1e-6) for q in x.vertices}
    inicio, fim = topo[min(topo)], topo[max(topo)]
    assert inicio - fim == pytest.approx((max(topo) - min(topo)) / 8.0, abs=1e-3)       # 1,00 m em 8,00 m
    capa, = do_tipo(c, "Capa")
    assert fechada(capa) and capa.z1 > x.z1 and volume_com_sinal(capa) == pytest.approx(capa.volume, rel=1e-3)


def test_rampa_dobrada_na_esquadria():
    """Capa de 5 cm e 40 de largura em 8 + 6 m, menos 0,20 em cada ponta: 0,02 × 13,6 = 0,272 m³ em planta, e a rampa quase
    não muda (1 m em 14)."""
    _p, e, v = viga("I", 0.40, 0.80, capa_h=0.05)
    v.pontos, v.dfs_fim, e.pilares[1].y = [(0.0, 0.0), (8.0, 0.0), (8.0, 6.0)], 1.0, 6.0
    c = cena(e)
    capa, = do_tipo(c, "Capa")
    assert fechada(capa) and capa.volume == pytest.approx(0.272, rel=0.005)


def test_duas_repeticoes_e_dois_vaos():
    _p, e, _v = viga("I", 0.40, 0.80, vaos=2)
    e.pavimentos[1].repeticoes = 2
    for q in e.pilares:
        el.sincronizar_lances(e, q)
        for lc in q.lances:
            lc.b = lc.h = 0.40
    pecas = do_tipo(cena(e), "Viga")
    assert len(pecas) == 4 and len({p.id for p in pecas}) == 4
    assert {(round(p.z1, 6), p.ocorrencia) for p in pecas} == {(4.0, 1), (8.0, 2)}


def test_folga_pelo_criterio_do_projeto(monkeypatch):
    _p, e, _v = viga()
    monkeypatch.setattr(sv, "criterios_do_projeto", (Criterio("pre_moldados_folga_viga", 0.03, "edifício", e.id),))
    x, = do_tipo(cena(e), "Viga")
    assert (x.caixa[0], x.caixa[3]) == pytest.approx((0.23, 7.77))


def test_moldado_no_local_nao_muda():
    from estructo.geometria import solidos as so
    _p, e, v = viga("I", 0.40, 0.80, tipo=pm.MOLDADA_NO_LOCAL, **CAPA)
    assert sv.solidos_do_edificio(e) == so.solidos_do_edificio(e)
    e.tipo_estrutura, v.moldada_no_local = pm.PRE_MOLDADA, True
    assert sv.solidos_do_edificio(e) == so.solidos_do_edificio(e)


# --- a capa -------------------------------------------------------------------------------------------
def test_capa_e_mesa():
    """Capa de face a face dos pilares (o topo deles está em 4,00): 7,60 m. Mesa 1,00 × 7,60, mais o que passa ao lado dos
    pilares (2 × 0,20 × 0,60 m²): 0,05 × (7,60 + 0,24) = 0,392 m³; abaixo dela, 0,20 × 0,20 × 7,60 = 0,304 m³."""
    _p, e, _v = viga("I", 0.40, 0.80, **CAPA)
    c = cena(e)
    x, = do_tipo(c, "Viga")
    assert (x.z0, x.z1) == pytest.approx((2.95, 3.75))
    capas = do_tipo(c, "Capa")
    baixo = sum(p.volume for p in capas if p.z1 < 3.95 + 1e-6)
    mesa = sum(p.volume for p in capas if p.z0 > 3.95 - 1e-6)
    assert baixo == pytest.approx(0.304, abs=1e-6) and mesa == pytest.approx(0.392, abs=1e-6)
    assert max(p.z1 for p in capas) == pytest.approx(4.0) and min(p.z0 for p in capas) == pytest.approx(3.75)


def test_capa_em_branco_usa_a_face_de_cima():
    """T invertido 60 × 60 com alma 12: a capa de 10 cm fica com 12 cm de largura."""
    _p, e, _v = viga("T invertido", 0.60, 0.60, capa_h=0.10)
    capa, = do_tipo(cena(e), "Capa")
    assert capa.volume == pytest.approx(0.12 * 0.10 * 7.60, abs=1e-6)


def test_capa_nao_entra_no_peso_da_peca():
    _p, e, _v = viga("I", 0.40, 0.80, **CAPA)
    x, = [p for p in pc.pecas(e) if p.elemento == pc.VIGA]
    assert x.volume == pytest.approx(0.166 * 7.56)
    assert "peças com capa" in dict(pc.avisos(e))["PRE-11"]
    assert pc.detalhe_nao_executivo(e, e.pavimentos[1].vigas[0])


def test_validacao_da_capa():
    _p, _e, v = viga()
    v.capa_h, v.capa_alma_h = 0.10, 0.05
    assert [x.caminho for x in el.validar_viga(v, "v")] == ["v.capa_alma_h"]
    v.capa_h = -0.10
    assert "v.capa_h" in [x.caminho for x in el.validar_viga(v, "v")]


# --- a laje -------------------------------------------------------------------------------------------
def com_laje(forma="Retangular", b=0.30, h=0.60, **campos):
    """Laje maciça de 12 cm, de x = 0 a 8 e y = 0 (o eixo da viga) a 4, com o topo em 4,00."""
    p, e, v = viga(forma, b, h, **campos)
    e.pavimentos[1].lajes.append(el.Laje("L1", espessura=0.12, contorno=[(0.0, 0.0), (8.0, 0.0), (8.0, 4.0), (0.0, 4.0)]))
    return p, e, v


def volume(c, tipo):
    return sum(p.volume for p in do_tipo(c, tipo))


def test_laje_encosta_na_peca_sem_capa():
    """Vigas 30 × 60: a laje perde y até 0,15 entre os pilares e y até 0,20 neles (0,20 × 0,20 cada): 32 − 7,60 × 0,15 −
    2 × 0,04 = 30,78 m² × 0,12."""
    _p, e, _v = com_laje()
    assert volume(cena(e), "Laje") == pytest.approx(30.78 * 0.12, abs=1e-5)


def test_laje_entra_sobre_a_aba_do_t_invertido():
    """T invertido 60 × 60, alma 12: a laje vai até a alma (y = 0,06): 32 − 7,60 × 0,06 − 0,08 = 31,464 m²."""
    _p, e, _v = com_laje("T invertido", 0.60, 0.60)
    assert volume(cena(e), "Laje") == pytest.approx(31.464 * 0.12, abs=1e-5)


def test_laje_com_a_capa():
    """Mesa de 100 × 5: nos 5 cm de cima a laje começa em y = 0,50 (8 × 3,50 = 28 m²); nos 7 de baixo, em y = 0,10, menos os
    pilares (32 − 7,60 × 0,10 − 0,08 = 31,16 m²). A peça está abaixo dela (3,75)."""
    _p, e, _v = com_laje(**CAPA)
    c = cena(e)
    assert volume(c, "Laje") == pytest.approx(28.0 * 0.05 + 31.16 * 0.07, abs=1e-5)
    assert len({p.id for p in c.exibidos.values()}) == len(c.exibidos)


def test_laje_apoiada_sobre_a_peca_nao_e_cortada_por_ela():
    """Capa de 12 cm (a altura da laje) e mesa de 20: a peça de 30 fica sob a laje, que começa em y = 0,10."""
    _p, e, _v = com_laje(capa_h=0.12, capa_b=0.20)
    assert volume(cena(e), "Laje") == pytest.approx(31.16 * 0.12, abs=1e-5)


def test_capa_da_largura_do_pilar_nao_derruba_a_cena():
    """Painel 8 × 4 com a V1 de 40 (a largura do pilar) e capa de 5 cm; as outras vigas, de 30, sem capa. A laje perde, nos 5
    de cima, a capa (y até 0,20 em toda a largura) e as outras três: 7,70 × 3,65 − 2 cantos de pilar 0,05 × 0,05 = 28,10 m²;
    nos 7 de baixo, a mesma coisa, porque a peça chega a 3,95."""
    p, e, v = com_laje("I", 0.40, 0.80, capa_h=0.05)
    import copy
    for q in list(e.pilares):
        n = copy.deepcopy(q)
        n.id, n.nome, n.y = q.id + "b", q.nome + "b", 4.0
        e.pilares.append(n)
    for nome, pontos in (("V2", [(0, 4), (8, 4)]), ("V3", [(0, 0), (0, 4)]), ("V4", [(8, 0), (8, 4)])):
        e.pavimentos[1].vigas.append(el.Viga(nome, b=0.30, h=0.60, pontos=[tuple(map(float, x)) for x in pontos]))
    assert volume(cena(e), "Laje") == pytest.approx(28.10 * 0.12, abs=1e-5)


def test_viga_moldada_no_local_para_na_peca():
    """V1 pré-moldada 30 × 60 em y = 0; V2 20 × 50 de (4; −3) a (4; 5): 0,2 × 0,5 × (2,85 + 4,85) = 0,77 m³, em dois
    trechos."""
    _p, e, _v = viga()
    w = el.Viga("V2", b=0.20, h=0.50, pontos=[(4.0, -3.0), (4.0, 5.0)], moldada_no_local=True)
    e.pavimentos[1].vigas.append(w)
    v2 = [p for p in do_tipo(cena(e), "Viga") if p.elemento_id == w.id]
    assert len(v2) == 2 and sum(p.volume for p in v2) == pytest.approx(0.77, abs=1e-6)


@pytest.mark.parametrize("no_local", (True, False))
def test_excecao_de_moldada_no_local_numa_repeticao(no_local):
    from estructo.modelo import pavimento_tipo as pt
    _p, e, v = viga("I", 0.40, 0.80)
    pav = e.pavimentos[1]
    pav.repeticoes = 3
    v.moldada_no_local = not no_local
    dif = pt.alterar_ocorrencia(e, v.id, pav.id, 2, moldada_no_local=no_local)
    c = cena(e)
    cmd.aplicar(e, dif)
    c.aplicar(dif)
    assert c.exibidos == cena(e).exibidos
    por = {}
    for p in do_tipo(c, "Viga"):
        por.setdefault(p.ocorrencia, []).append(isinstance(p, sv.PecaNaVista))
    assert set(por) == {1, 2, 3} and all(por[2]) != no_local and all(por[1]) == no_local and any(por[3]) == no_local


# --- edição -------------------------------------------------------------------------------------------
def test_editar_da_o_mesmo_que_abrir():
    """Mover o pilar, mudar a seção, a capa e desfazer: a cena editada é a de quem abre o edifício de novo."""
    _p, e, v = com_laje("I", 0.40, 0.80, **CAPA)
    c = cena(e)

    def confere(dif):
        c.aplicar(dif)
        assert c.exibidos == cena(e).exibidos
    movido = cmd.alterar(e, e.pilares[1].id, x=7.50)
    cmd.aplicar(e, movido)
    confere(movido)
    x = min(do_tipo(c, "Viga"), key=lambda p: p.caixa[0])        # a viga continua até 8,00: sobra um toco depois do pilar
    assert x.caixa[3] == pytest.approx(7.50 - 0.20 - 0.02)
    for campos in ({"secao_peca": "T"}, {"capa_h": 0.0, "capa_alma_h": None}, {"moldada_no_local": True}):
        dif = cmd.alterar(e, v.id, **campos)
        cmd.aplicar(e, dif)
        confere(dif)


def test_perder_o_ultimo_apoio_da_o_mesmo_que_abrir():
    _p, e, _v = viga()
    c = cena(e)
    for q in list(e.pilares):
        dif = cmd.apagar(e, [q.id])
        cmd.aplicar(e, dif)
        c.aplicar(dif)
        assert c.exibidos == cena(e).exibidos
    x, = do_tipo(c, "Viga")
    assert x.volume == pytest.approx(0.30 * 0.60 * 8.0)


def test_laje_na_folga_da_ponta_acompanha_a_edicao():
    """A laje só encosta na viga nos 2 cm da folga (x de 0,20 a 0,22), fora da peça: também é refeita."""
    _p, e, v = viga()
    e.pavimentos[1].lajes.append(el.Laje("L1", espessura=0.12, contorno=[(0.0, 0.0), (0.215, 0.0), (0.215, 4.0), (0.0, 4.0)]))
    c = cena(e)
    dif = cmd.alterar(e, v.id, b=0.60)
    cmd.aplicar(e, dif)
    c.aplicar(dif)
    assert c.exibidos == cena(e).exibidos
    assert volume(c, "Laje") == pytest.approx((0.215 * 4.0 - 0.2 * 0.2 - 0.015 * 0.30) * 0.12, abs=1e-5)


def test_contorno_que_volta_sobre_si_nao_derruba_o_recorte():
    """Laje 2 × 2 com uma ponta sem área (ida e volta de (2; 2) a (2; 3)); o cortador de 1 × 2 deixa 1 × 1 na faixa."""
    contorno = ((0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (2.0, 3.0), (2.0, 2.0), (0.0, 2.0))
    um = ((0.0, 0.0), (1.0, 0.0), (1.0, 2.0), (0.0, 2.0))
    meio = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    (parte, furos), = sv._junto(contorno, (), frozenset({um, meio}), frozenset({meio}))
    assert pg.area(parte) == pytest.approx(1.0) and not furos


def test_unir_vigas_com_capas_diferentes_e_recusado():
    _p, e, v = viga(capa_h=0.05)
    w = el.Viga("V2", b=v.b, h=v.h, pontos=[(8.0, 0.0), (12.0, 0.0)], capa_h=0.10)
    e.pavimentos[1].vigas.append(w)
    with pytest.raises(cmd.ComandoRecusado, match="capas diferentes"):
        cmd.unir_vigas(e, v.id, w.id)


# --- cores e exportação -------------------------------------------------------------------------------
def test_peca_e_capa_com_cores_diferentes():
    from estructo.estilo3d import EstiloVisualizacao
    estilo = EstiloVisualizacao()
    assert estilo.cor("Capa") != estilo.cor("Viga") != estilo.cor("Enchimento") and estilo.cor("Capa") != estilo.cor("Laje")


def test_ficha_do_viewer_separa_a_capa():
    from estructo.bim.viewer.informacoes import elementos
    _p, e, v = viga("I", 0.40, 0.80, **CAPA)
    chave = f"{v.id}|{e.pavimentos[1].id}"
    da_viga = [p for p in cena(e).exibidos.values() if p.elemento_id == v.id]
    ficha = elementos(e, {chave: da_viga[::-1]})[chave]
    grupos = {nome: dict(linhas) for nome, linhas in ficha["grupos"]}
    assert ficha["tipo"] == "Viga" and grupos["Material"]["Concreto"].startswith("C40")
    assert grupos["Quantidades"]["Volume de concreto"] == "1,255 m³"            # 0,166 × 7,56
    assert grupos["Quantidades"]["Capa moldada no local"] == "0,696 m³"         # 0,304 + 0,392


def test_ifc_leva_a_peca_a_capa_e_o_fck_de_cada_uma(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.bim.exportar_ifc import exportar_edificio
    p, e, _v = viga("I", 0.40, 0.80, **CAPA)
    exportar_edificio(e, tmp_path / "x.ifc", p)
    f = ifcopenshell.open(str(tmp_path / "x.ifc"))
    viga_, = f.by_type("IfcBeam")
    assert viga_.Representation.Representations[0].RepresentationType == "Tessellation"
    capas = [x for x in f.by_type("IfcSlab") if x.Description == "Capa"]
    assert capas and all(x.Name == "V1 capa" for x in capas)

    def material(x):
        return next(r.RelatingMaterial.Name for r in x.HasAssociations if r.is_a("IfcRelAssociatesMaterial"))
    assert material(viga_) == "Concreto armado C40" and material(capas[0]) != "Concreto armado C40"
