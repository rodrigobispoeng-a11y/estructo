"""PRE.8e: laje treliçada no edifício pré-moldado: concreto e cobrimento da peça, lado sem viga, relatório de peças, montagem com
escoramento e prancha. Oráculos: contas passo a passo aqui mesmo e as distâncias entre escoras publicadas por fabricante."""
from __future__ import annotations

import math

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as lpr
from estructo.lajes import trelicada as tl
from estructo.lajes import vigota_montagem as vm
from estructo.lajes.memoria import memoria_trelicada
from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from estructo.modelo import pre_moldado as pm
from estructo.modelo.comandos import Historico
from estructo.modelo.elementos import CargaAplicada

XS, YS = (0.0, 4.0, 8.0), (0.0, 5.0)


def montar(tipo=pm.PRE_MOLDADA, sem_viga=(), fck=40.0, fck_pav=30.0, abertura=None):
    """Duas lajes 4 × 5 m com as vigotas em x, sobre V1 (y = 0), V2 (y = 5) e V3 a V5 (x = 0, 4 e 8)."""
    e = Edificio("Exemplo", pavimentos=[Pavimento("Fundação", 0.0, 4.0, "Fundação"), Pavimento("Piso 1", 4.0, 4.0, "Cobertura")],
                 tipo_estrutura=tipo)
    p = Projeto(obra=Obra("Exemplo", autores=["Exemplo"]))
    adicionar_edificio(p, e)
    e.pre_moldado.laje.fck = fck
    fund, piso = e.pavimentos
    piso.fck = fck_pav
    for k, (x, y) in enumerate(((x, y) for y in YS for x in XS), 1):
        q = el.Pilar(f"P{k}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=piso.id)
        el.converter_pilar_antigo(e, q)
        el.sincronizar_lances(e, q)
        for lance in q.lances:
            lance.b = lance.h = 0.40
        e.pilares.append(q)
    eixos = [("V1", [(0.0, 0.0), (8.0, 0.0)]), ("V2", [(0.0, 5.0), (8.0, 5.0)]), *((f"V{k}", [(x, 0.0), (x, 5.0)]) for k, x in enumerate(XS, 3))]
    piso.vigas += [el.Viga(n, b=0.20, h=0.50, pontos=pts) for n, pts in eixos if n not in sem_viga]
    for k, x in enumerate(XS[:2], 1):
        laje = el.Laje(f"L{k}", contorno=[(x, 0.0), (x + 4, 0.0), (x + 4, 5.0), (x, 5.0)], espessura=0.17)
        laje.cargas = [CargaAplicada("Permanente", 1.0), CargaAplicada("Variável", 3.0)]
        piso.lajes.append(laje)
    if abertura:
        piso.aberturas.append(el.Abertura("A1", contorno=abertura))
    item = en.item_proprio("H12/30/100", "EPS", "Treliçada", 0.12, 1.00, 1.00, 0.30, 0.30, 0.0, 0.42)
    Historico(p).executar(en.distribuir_nas_lajes(e, [x.id for x in piso.lajes], item, 0.05, 0.0,
                                                 en.CriteriosDistribuicao(alinhamento=en.ALINHAMENTOS[1])))
    return p, e


def processar(p, e):
    res = lpr.processar_pavimento(p, e, e.pavimentos[1].id)
    return {lp.nome: lp for lp in res.lajes.values()}


# ------------------------------------------------------------------------------------------ concreto e cobrimento da peça (D-3310)
def test_a_vigota_usa_o_cobrimento_da_peca_e_a_capa_o_da_laje():
    p, e = montar()
    e.pre_moldado.cobrimentos["laje"] = 15.0
    e.cobrimentos_usuario["laje"] = 25.0
    lp = processar(p, e)["L1"]
    t = lp.trelicada.trelica
    par = lp.dimensionamento.parametros
    assert par.cobrimento == pytest.approx(0.025)                     # as barras de cima, na capa
    assert par.cobrimento_da_vigota == pytest.approx(0.015)
    v = max(lp.trelicada.vigotas, key=lambda x: x.md)
    # flexão com a linha neutra na mesa: As = Md/(z·fyd), z = d − 0,4x, com d = h − c − φ/2 (17.2)
    s = lp.trelicada.secao
    d = 0.17 - 0.015 - t.phi_inferior / 2000
    fcd = 0.85 * 30000 / 1.4
    x = (d - math.sqrt(d * d - 2 * v.md / (fcd * s.bf))) / 0.8
    assert v.as_calc == pytest.approx(v.md / ((d - 0.4 * x) * 50 / 1.15), rel=2e-3)


def test_vale_o_menor_fck_entre_a_peca_e_a_capa():
    for fck, fck_pav, vale in ((40.0, 30.0, 30.0), (25.0, 30.0, 25.0)):
        p, e = montar(fck=fck, fck_pav=fck_pav)
        assert processar(p, e)["L1"].dimensionamento.parametros.fck == vale


def test_a_armadura_minima_da_vigota_vem_do_fck_maior():
    """17.3.5.2.1: Md,mín = 0,8·W0·fctk,sup; quem fissura primeiro é o concreto da sapata (C40, sobre ele a capa C30)."""
    lp = processar(*montar(fck=40.0, fck_pav=30.0))["L1"]
    s, par, t = lp.trelicada.secao, lp.dimensionamento.parametros, lp.trelicada.trelica
    assert (s.bw, s.h, s.bf, s.hf) == pytest.approx((0.12, 0.17, 0.42, 0.05))
    # A = 0,12·0,12 + 0,42·0,05 = 0,0354 m²; y = 0,11042 m; I = 8,3375e-5 m⁴; W0 = 7,551e-4 m³; fctk,sup = 0,39·40^(2/3) = 4,561 MPa
    md_min = 0.8 * 7.551e-4 * 4561.0                  # 2,755 kN·m
    d = 0.17 - par.cobrimento_da_vigota - t.phi_inferior / 2000
    x = (d - math.sqrt(d * d - 2 * md_min / (0.85 * 40000 / 1.4 * 0.42))) / 0.8
    esperada = md_min / ((d - 0.4 * x) * 50 / 1.15)
    assert max(v.as_min for v in lp.trelicada.vigotas) == pytest.approx(esperada, rel=5e-3)


def _barras_da_laje(p, e):
    from estructo.vigas import processamento as vp
    snap = vp.resolver_grelha(p, e, e.pavimentos[1].id, 1).snapshot
    fcks = {m.id: m.fck for m in snap.materiais}
    return {fcks[b.material_id] for b in snap.barras if b.tipo == "grelha_laje"}


def test_a_grelha_e_as_flechas_usam_o_fck_da_vigota_mais_fraca():
    assert _barras_da_laje(*montar(fck=25.0, fck_pav=40.0)) == {25.0}
    assert _barras_da_laje(*montar(fck=40.0, fck_pav=30.0)) == {30.0}
    assert _barras_da_laje(*montar(tipo=pm.MOLDADA_NO_LOCAL, fck=25.0, fck_pav=40.0)) == {40.0}


def test_o_aco_da_vigota_na_flecha_fica_no_cobrimento_da_peca():
    from estructo.lajes import armadura_grelha as ag
    p, e = montar()
    e.pre_moldado.cobrimentos["laje"], e.cobrimentos_usuario["laje"] = 30.0, 20.0
    lp = processar(p, e)["L1"]
    baixo = [r.c for r in ag._regioes(lp) if r.face == dm.INFERIOR and r.direcao == lp.trelicada.direcao]
    assert min(baixo) == pytest.approx(0.030 + lp.trelicada.trelica.phi_inferior / 2000, abs=2e-4)


def test_no_moldado_no_local_nada_muda():
    p, e = montar(tipo=pm.MOLDADA_NO_LOCAL)
    antes = processar(p, e)["L1"]
    e.pre_moldado.laje.fck, e.pre_moldado.cobrimentos["laje"] = 25.0, 15.0
    depois = processar(p, e)["L1"]
    assert depois.dimensionamento.parametros == antes.dimensionamento.parametros
    assert depois.dimensionamento.parametros.cobrimento_vigota is None
    assert [v.as_calc for v in depois.trelicada.vigotas] == [v.as_calc for v in antes.trelicada.vigotas]
    assert depois.trelicada.montagem is None


# ------------------------------------------------------------------------------------------ lado sem viga (D-3312)
def test_lado_paralelo_as_vigotas_sem_viga_e_borda_livre():
    lp = processar(*montar(sem_viga=("V2",)))["L1"]
    assert not lp.erro and lp.armacao is not None
    assert lp.painel.apoios["y1"].livre and not lp.painel.apoios["y0"].livre
    assert lp.trelicada.tipos and not any(c.lado == "y1" for c in lp.dimensionamento.camadas)


def test_laje_encostada_no_lado_sem_viga_sai_com_aviso():
    p, e = montar(sem_viga=("V2",))
    fund, piso = e.pavimentos
    for k, x in enumerate((0.0, 4.0), 7):
        q = el.Pilar(f"P{k}", x=x, y=9.0, nasce_pavimento_id=fund.id, morre_pavimento_id=piso.id)
        el.converter_pilar_antigo(e, q)
        el.sincronizar_lances(e, q)
        e.pilares.append(q)
    piso.vigas += [el.Viga(n, b=0.20, h=0.50, pontos=pts) for n, pts in (
        ("V6", [(0.0, 5.0), (0.0, 9.0)]), ("V7", [(4.0, 5.0), (4.0, 9.0)]), ("V8", [(0.0, 9.0), (4.0, 9.0)]))]
    piso.lajes.append(el.Laje("L3", contorno=[(0.0, 5.0), (4.0, 5.0), (4.0, 9.0), (0.0, 9.0)], espessura=0.12))
    lajes = processar(p, e)
    assert any("L3" in a and "sem viga entre elas" in a for a in lajes["L1"].trelicada.avisos)
    assert not any("sem viga entre elas" in a for a in lajes["L2"].trelicada.avisos)


def test_lado_inclinado_sobre_viga_nao_da_aviso_de_laje_encostada():
    p, e = montar()
    piso = e.pavimentos[1]
    next(q for q in e.pilares if q.nome == "P5").x = 3.5
    next(v for v in piso.vigas if v.nome == "V4").pontos = [(4.0, 0.0), (3.5, 5.0)]
    piso.lajes[0].contorno, piso.lajes[1].contorno = [(0.0, 0.0), (4.0, 0.0), (3.5, 5.0), (0.0, 5.0)], [(4.0, 0.0), (8.0, 0.0), (8.0, 5.0), (3.5, 5.0)]
    lajes = processar(p, e)
    assert all(lp.trelicada is not None and not any("sem viga entre elas" in a for a in lp.trelicada.avisos) for lp in lajes.values())


def test_vigotas_que_terminam_num_lado_sem_viga_nao_se_detalham():
    lajes = processar(*montar(sem_viga=("V5",)))
    assert "terminam" in lajes["L2"].erro and "sem viga" in lajes["L2"].erro
    assert not lajes["L1"].erro


# ------------------------------------------------------------------------------------------ montagem e escoramento (D-3311)
def test_resistencia_da_trelica_conta_a_mao():
    """TR16745 (h 16 cm; φ7, φ4,2 e 2 φ5; CA-60): flambagem do banzo de cima entre nós de 20 cm e da diagonal fora da sapata de 3 cm."""
    r = vm.resistencias(tl.trelica_do_nome("TR16745"), altura_sapata=0.03, cobrimento=0.015)
    # banzo: z = 160 − 6 = 154 mm; i = 7/4 = 1,75 mm; λ = 114,29; λ0 = 114,29/π·√(600/210000) = 1,9446; χ = 0,877/λ0² = 0,2319;
    # NRd = 0,2319·38,48·600/1,10 = 4,868 kN; MRd = 4,868·0,154 = 0,7497 kN·m
    assert r.m_rd == pytest.approx(0.7497, rel=1e-3)
    # diagonal: comprimento √(100² + 40² + 154²) = 187,9 mm; fora da sapata 187,9·(1 − 12,5/154) = 172,7 mm (30 − 15 − 5/2 = 12,5 mm);
    # λ = 0,8·172,7/1,05 = 131,6; λ0 = 2,239; χ = 0,1750; N = 0,1750·13,854·600/1,10 = 1,3224 kN; VRd = 2·N·154/187,9 = 2,168 kN
    assert r.v_rd == pytest.approx(2.168, rel=2e-3)
    # I = 38,48·39,27/(38,48 + 39,27)·154² = 460.960 mm⁴; EI = 210 GPa·I = 96,80 kN·m²
    assert r.ei == pytest.approx(96.80, rel=1e-3)


def test_distancia_entre_escoras_conta_a_mao():
    """TR16745 a cada 49 cm, 2,23 kN/m² de laje e 1,50 de construção: q = 3,73·0,49 = 1,8277 kN/m, qd = 1,20·q = 2,1932.
    Momento: √(8·0,7497/2,1932) = 1,654 m; cortante: 2,168/(0,625·2,1932) = 1,582 m, que governa."""
    r = vm.resistencias(tl.trelica_do_nome("TR16745"), 0.03, 0.015)
    d, governa = vm.distancia_maxima(r, 2.23, 0.49, 1.50, gama=1.20, teto=5.0)
    assert d == pytest.approx(1.582, abs=2e-3) and governa == vm.DIAGONAL
    assert vm.distancia_maxima(r, 2.23, 0.49, 1.50, gama=1.20, teto=1.50) == (1.50, vm.TETO)


def test_distancia_pela_flecha():
    """5·q·l⁴/(384·EI) = 1 mm + l/500: com EI = 1 kN·m², q = 1 kN/m e resistência de sobra, l = 0,740 m dá 3,90 mm dos 2,48 mm; em 0,65 m,
    2,324 contra 2,300 mm; em 0,64 m, 2,184 contra 2,280 mm."""
    d, governa = vm.distancia_maxima(vm.Resistencias(1e3, 1e3, 1.0), 1.0, 1.0, 0.0, gama=1.2, teto=5.0)
    assert 0.64 < d < 0.65 and governa == vm.FLECHA


# Manual Técnico de Lajes Treliçadas, Belgo (Aços Longos), quadros de escoramento: treliça, peso da laje (kgf/m²), intereixo e distância entre linhas (m)
@pytest.mark.parametrize("trelica, peso, intereixo, recomendada", [
    ("TR08644", 176, 0.42, 1.10), ("TR12645", 229, 0.42, 1.40), ("TR12645", 157, 0.49, 1.50), ("TR16745", 175, 0.49, 1.70),
    ("TR20745", 217, 0.49, 1.60), ("TR25856", 238, 0.49, 1.70), ("TR30856", 259, 0.49, 1.50)])
def test_nunca_mais_longe_que_o_recomendado_pelo_fabricante(trelica, peso, intereixo, recomendada):
    r = vm.resistencias(tl.trelica_do_nome(trelica), 0.03, 0.015)
    d, _ = vm.distancia_maxima(r, peso * 9.80665e-3, intereixo, 2.0, gama=1.20, teto=1.70)
    assert 0.6 * recomendada <= d <= recomendada


@pytest.mark.parametrize("vao, maxima, linhas", [(1.45, 1.50, 0), (1.50, 1.50, 0), (1.51, 1.50, 1), (3.80, 1.50, 2), (4.51, 1.50, 3)])
def test_linhas_de_escora(vao, maxima, linhas):
    assert vm.linhas_de_escora(vao, maxima) == linhas


def test_pontos_de_icamento():
    """Até 2 m, pelas pontas; até 4 m, dois pontos; acima, três ou mais, com balanço de até 1,30 m e até 2,40 m entre pontos."""
    assert vm.pontos_de_icamento(1.8, 1.30, 2.40) == (2, 0.0, 1.8)
    for comprimento, n in ((3.9, 2), (4.1, 3), (7.0, 3), (7.5, 4), (9.8, 4), (10.0, 5)):
        pontos, balanco, entre = vm.pontos_de_icamento(comprimento, 1.30, 2.40)
        assert pontos == n and balanco <= 1.30 + 1e-9 and entre <= 2.40 + 1e-9
        assert 2 * balanco + (n - 1) * entre == pytest.approx(comprimento)


def test_montagem_no_processamento():
    p, e = montar()
    lp = processar(p, e)["L1"]
    m, t = lp.trelicada.montagem, lp.trelicada.tipos[0]
    # laje: capa 25·0,05 + 0,12·(25·0,12 + γe·0,30)/0,42; sem o enchimento, 2,107 kN/m²
    assert 2.107 < m.peso_laje < 2.15
    assert m.distancia * 20 == pytest.approx(round(m.distancia * 20))                    # de 5 em 5 cm
    x = m.tipos[t.nome]
    assert x.linhas == math.ceil(t.liv / 100 / m.distancia) - 1 >= 2
    assert x.distancia == pytest.approx(t.liv / 100 / (x.linhas + 1)) and x.distancia <= m.distancia
    # sapata 12 × 3 cm (42 − 30) a 25 kN/m³ mais o aço (0,8 a 1,1 kgf/m de treliça e a adicional)
    comprimento = t.ltot / 100
    assert x.volume == pytest.approx(0.12 * 0.03 * comprimento)
    assert 25 * x.volume + 0.007 * comprimento < x.peso < 25 * x.volume + 0.02 * comprimento
    assert m.fck_saque == pytest.approx(pm.fck_da_fase(e, "laje", pm.SAQUE, p.criterios))
    # carga por metro da linha de escoras: 1,25·(laje + construção)·distância
    assert x.carga_da_linha == pytest.approx(1.25 * max(m.peso_laje + 2.0, 4.0) * x.distancia)
    texto = "\n".join(linha for it in memoria_trelicada(lp) for linha in it.linhas)
    assert "linhas de escoras" in texto and "içamento" in texto


def test_carga_total_minima_no_escoramento():
    """Laje de 2,1 kN/m² com 1,0 de construção soma 3,1: valem os 4,0 kN/m² ao todo da NBR 15696."""
    from estructo.modelo import Criterio
    p, e = montar()
    p.criterios = [*(c for c in p.criterios if c.chave != "pre_moldados_vigota_carga_construcao"),
                   Criterio("pre_moldados_vigota_carga_construcao", 1.0, "edifício", e.id)]
    m = processar(p, e)["L1"].trelicada.montagem
    assert m.carga == 1.0 and m.total == 4.0
    x = next(iter(m.tipos.values()))
    assert x.carga_da_linha == pytest.approx(1.25 * 4.0 * x.distancia)


# ------------------------------------------------------------------------------------------ relatório das peças
def test_vigotas_no_relatorio_das_pecas():
    from estructo.execucao_global import ResultadoGlobal
    from estructo.relatorio_pecas import pagina
    from estructo.relatorios_resultados import Contexto
    from estructo.modelo import pecas_pre_moldadas as pc
    p, e = montar()
    piso = e.pavimentos[1]
    lajes = {piso.id: lpr.processar_pavimento(p, e, piso.id)}
    vigotas = vm.pecas(e, lajes)
    tipos = [t for lp in lajes[piso.id].lajes.values() for t in lp.trelicada.tipos]
    assert [(v.nome, v.quantidade) for v in vigotas] == [(t.nome, t.quantidade) for t in tipos]
    r = ResultadoGlobal.__new__(ResultadoGlobal)
    r.lajes = lajes
    ctx = Contexto.__new__(Contexto)
    ctx.edificio, ctx.projeto, ctx.resultado = e, p, r
    html = pagina(ctx)
    assert "Vigotas treliçadas" in html and all(t.nome in html for t in tipos)
    pecas = sum(t.quantidade for t in tipos) + sum(x.quantidade for x in pc.pecas(e, p.criterios))
    assert f"{pecas} peças" in html
    ctx.resultado = None
    assert "rode o processamento global" in pagina(ctx)


# ------------------------------------------------------------------------------------------ prancha
def test_prancha_de_montagem_so_no_pre_moldado():
    from estructo.aplicacoes import laje_desenho as ld
    p, e = montar()
    piso, lajes = e.pavimentos[1], {}
    docs = [d for d in ld.documentos(p, e, calculadas=lajes)[0] if d.aplicacao["tipo"] == "montagem_vigotas"]
    assert len(docs) == 1 and docs[0].pasta == "pre_moldados" and docs[0].pavimento_id == piso.id
    textos = [o.anotacao.texto for o in docs[0].objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    for lp in lajes[piso.id].lajes.values():
        for t in lp.trelicada.tipos:
            assert t.nome in textos
    assert any("construção" in t for t in textos)
    p, e = montar(tipo=pm.MOLDADA_NO_LOCAL)
    assert not [d for d in ld.documentos(p, e)[0] if d.aplicacao["tipo"] == "montagem_vigotas"]


def test_linhas_da_prancha_dividem_o_vao_livre():
    lp = processar(*montar())["L1"]
    m, t = lp.trelicada.montagem, lp.trelicada.tipos[0]
    linhas = vm.linhas_na_planta(lp)
    assert len(linhas) == m.tipos[t.nome].linhas                       # as vigotas iguais e vizinhas, numa linha só
    f0, f1 = lp.painel.faces("x")
    us = sorted(x.u for x in linhas)
    n = len(us) + 1
    assert us == pytest.approx([f0 + (f1 - f0) * k / n for k in range(1, n)])
    y0, y1 = lp.painel.faces("y")
    assert all(y0 <= x.t0 < x.t1 <= y1 for x in linhas)


def test_vigota_cortada_por_abertura_leva_escora_na_ponta():
    """A ponta que apoia na nervura transversal da abertura (concretada no local) só tem apoio com escora embaixo."""
    from types import SimpleNamespace as NS
    vigotas = [NS(coord=1.0, trecho=(0.1, 1.9, 10, 5), adicional=(0, 0.0)), NS(coord=1.42, trecho=None, adicional=(0, 0.0))]
    painel = NS(faces=lambda d: (0.1, 3.9))
    dim = NS(direcao="x", vigotas=vigotas, painel=painel, secao=NS(intereixo=0.42), montagem=NS(distancia=1.40))
    lp = NS(trelicada=dim, painel=painel, vazios_laje=[[(2.0, 0.8), (3.0, 0.8), (3.0, 1.2), (2.0, 1.2)]])
    linhas = vm.linhas_na_planta(lp)
    da_cortada = sorted(x.u for x in linhas if x.t0 <= 1.0 <= x.t1)
    assert da_cortada == pytest.approx([1.0, 1.95])                    # o meio do vão de 1,80 m e a nervura de 10 cm
    da_inteira = sorted(x.u for x in linhas if x.t0 <= 1.42 <= x.t1)
    assert da_inteira == pytest.approx([0.1 + 3.8 / 3, 0.1 + 2 * 3.8 / 3])


def test_a_etapa_das_pecas_nao_apaga_a_prancha_de_montagem():
    from estructo.aplicacoes import detalhar
    from estructo.desenho import etapas_detalhamento as et
    p, e = montar()
    h = Historico(p)
    h.executar(detalhar.detalhar(p, e, ("lajes",)).diferenca)
    assert [d for d in e.documentos if d.aplicacao["tipo"] == "montagem_vigotas"]
    h.executar(et.pecas_pre_moldadas(p, e).diferenca)
    assert [d for d in e.documentos if d.aplicacao["tipo"] == "montagem_vigotas"]


def test_nenhum_tipo_de_vigota_sobre_a_linha_de_escoras():
    from estructo.aplicacoes import trelicada_desenho as td
    from estructo.aplicacoes import vigota_montagem_desenho as vmd
    from estructo.desenho.fonte_romans import largura_do_texto
    p, e = montar(abertura=[(2.2, 1.5), (3.2, 1.5), (3.2, 2.8), (2.2, 2.8)])
    res = lpr.processar_pavimento(p, e, e.pavimentos[1].id)
    lajes = list(res.lajes.values())
    assert any(x.ponta for lp in lajes for x in vm.linhas_na_planta(lp))
    for escala in (50, 75):
        doc = vmd.documento(e, e.pavimentos[1], lajes, escala)
        for o in doc.objetos:
            if o.nivel != td.N_TIPO_VIGOTA:
                continue
            (x, y), w = o.anotacao.pontos[0], largura_do_texto(o.anotacao.texto, td.TIPO_VIGOTA_MM) * escala / 1000
            assert not [1 for lp in lajes if lp.painel.x0 < x < lp.painel.x1 for s in vm.linhas_na_planta(lp)
                        if s.t0 <= y <= s.t1 and x < s.u < x + w]
