"""INC.2/INC.3: verificação do edifício em situação de incêndio (`estructo.incendio`), do vão ao processamento global.

Oráculos à mão, passo a passo em cada teste, com os valores das tabelas conferidos em `test_incendio_15200.py`.
"""
from __future__ import annotations

import math

import pytest
from test_fatia_pilar_2 import caso as caso_com_sapatas

from estructo import avisos as av
from estructo import execucao_global as eg
from estructo import processamento as prc
from estructo.incendio import relatorio as ri
from estructo.incendio import verificacao as vi
from estructo.normas import incendio_15200 as inc


def _por(verifs):
    return {v.grandeza: v for v in verifs}


# --- vigas ----------------------------------------------------------------------------------------------------------
def test_c1_medio_pelo_fundo_e_pela_lateral():
    # b = 150 mm; duas φ16 nos cantos (x = 42 e 108, y = 42) e uma φ12,5 no meio (x = 75, y = 40):
    # fundo = (2·256·42 + 156,25·40)/(512 + 156,25) = 41,532; lado = (512·42 + 156,25·75)/668,25 = 49,716
    barras = [(42.0, 42.0, 16.0), (75.0, 40.0, 12.5), (108.0, 42.0, 16.0)]
    assert vi.c1_medio(barras, 150.0) == pytest.approx(41.532, abs=1e-3)
    # segunda camada no meio: o fundo sobe e quem manda passa a ser a lateral
    altas = [(42.0, 42.0, 16.0), (108.0, 42.0, 16.0), (42.0, 82.0, 16.0), (108.0, 82.0, 16.0)]
    assert vi.c1_medio(altas, 150.0) == pytest.approx(42.0)


def test_viga_biapoiada_e_continua():
    # TRRF 60, b = 190 mm: Tabela 4 (biapoiada) entre 160/35 e 190/30 → c1 = 30; Tabela 5 (contínua), 190/12
    barras = [(40.0, 40.0, 10.0), (150.0, 40.0, 10.0)]
    bi = _por(vi.verificar_viga(60, 190.0, False, barras))
    assert bi["c1"].minimo == pytest.approx(30.0) and bi["c1"].valor == pytest.approx(40.0)
    # uma camada e b no limite da coluna: acréscimo de 10 mm na barra de canto (40 ≥ 30 + 10)
    assert bi["c1ℓ"].minimo == pytest.approx(40.0) and bi["c1ℓ"].ok
    co = _por(vi.verificar_viga(60, 190.0, True, barras))
    assert co["c1"].minimo < bi["c1"].minimo
    assert all(v.ok for v in co.values())


def test_revestimento_soma_na_largura_e_no_c1():
    # 15 mm de argamassa que vale concreto: b = 150 + 2·15 = 180; c1 = 35 + 15 = 50
    barras = [(35.0, 35.0, 10.0), (115.0, 35.0, 10.0)]
    v = _por(vi.verificar_viga(90, 150.0, False, barras, 15.0))
    assert v["b"].valor == pytest.approx(180.0) and v["c1"].valor == pytest.approx(50.0)


def test_acrescimo_lateral_e_criterio():
    # TRRF 90, contínua 150: c1 = 37 − 12·10/110 = 35,909; barra de canto a 41,2 mm da lateral ≥ 35,9 e < 45,9
    barras = [(41.2, 41.2, 12.5), (108.8, 41.2, 12.5)]
    com, sem = (_por(vi.verificar_viga(90, 150.0, True, barras, acrescimo_lateral=x)) for x in (True, False))
    assert com["c1ℓ"].minimo == pytest.approx(45.909, abs=1e-3) and not com["c1ℓ"].ok
    assert "c1ℓ" not in sem and sem["c1"].ok


def test_barra_de_canto_com_bitola_a_mais():
    # 2φ12,5 = 2,454 cm²; com φ10 nos cantos, 1,571 cm²: dispensa se As,calc ≤ 1,571
    barras = [(40.0, 40.0, 12.5), (110.0, 40.0, 12.5)]
    assert vi._canto_maior(barras, 1.57)
    assert not vi._canto_maior(barras, 1.58)


# --- pilares --------------------------------------------------------------------------------------------------------
def test_nrd_na_reta_da_origem_na_compressao_centrada():
    # seção 20 × 40, C25, 4φ16 (8,042 cm²), só N: NRd = 0,85·fcd·(Ac − As) + As·σs(2 ‰), σs = 0,002·210000 = 420 MPa
    from estructo.concreto.secao.materiais import Concreto
    from estructo.concreto.secao.geometria import Barra, SecaoConcreto
    secao = SecaoConcreto(Concreto(25), [[(-0.1, -0.2), (0.1, -0.2), (0.1, 0.2), (-0.1, 0.2)]],
                          barras=[Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.16, 0.16)])
    k = vi.fator_na_reta(secao, 100.0, 0.0, 0.0)
    as_ = 4 * math.pi * 0.016 ** 2 / 4
    nrd = 0.85 * 25000 / 1.4 * (0.08 - as_) + as_ * 420000
    assert k * 100.0 == pytest.approx(nrd, rel=0.02)
    assert vi.fator_na_reta(secao, 100.0, 0.0, 0.0, menor_que=2.0) == 2.0


def test_combinacao_com_sufixo_do_lance():
    assert vi._na_situacao("ELU1 (transição enrijecida)", {"ELU1"})
    assert vi._na_situacao("ELU2 (permanentes favoráveis) (transição enrijecida)", {"ELU2 (permanentes favoráveis)"})
    assert not vi._na_situacao("ELU19", {"ELU1"})
    assert vi._na_situacao("qualquer", None)


# --- processamento global -------------------------------------------------------------------------------------------
GRUPOS = ("formas", "grelhas", "portico", "vigas", "pilares", "incendio")


@pytest.fixture(scope="module")
def processado():
    proj, ed = caso_com_sapatas()
    proj.funcionalidades, proj.incendio.trrf = ["incendio"], 90
    return proj, ed, eg.executar(proj, ed, GRUPOS)


def test_o_passo_so_entra_com_trrf():
    proj, ed = caso_com_sapatas()
    assert eg.trrf_do_projeto(proj) == 0
    proj.funcionalidades, proj.incendio.trrf = ["incendio"], 60
    assert eg.trrf_do_projeto(proj) == 60
    assert eg.passos_do_plano(ed, GRUPOS, trrf=60)[-1] == eg.INCENDIO
    assert eg.INCENDIO not in eg.passos_do_plano(ed, GRUPOS)
    assert eg.INCENDIO not in eg.passos_do_plano(ed, ("formas", "grelhas", "portico", "vigas"), trrf=60)
    from estructo.normas.durabilidade_6118 import NAO_VERIFICAR_INCENDIO
    proj.incendio.metodo = NAO_VERIFICAR_INCENDIO
    assert eg.trrf_do_projeto(proj) == 0


def test_viga_do_global(processado):
    """V1 20 × 50 biapoiada, TRRF 90: Tabela 4 entre 190/45 e 300/40. Sem interpolar vale 45 (padrão); interpolado,
    45 − 5·(200 − 190)/110 = 44,545 mm."""
    _proj, _ed, r = processado
    v = next(e for e in r.incendio.do_grupo(vi.VIGAS))
    d = _por(v.verificacoes)
    assert v.tipo == "Biapoiada" and d["b"].valor == pytest.approx(200.0)
    assert d["c1"].minimo == pytest.approx(45.0)
    assert _por(vi.verificar_viga(90, 200.0, False, [(40, 40, 10)]))["c1"].minimo == pytest.approx(44.545, abs=1e-3)
    assert (v.situacao == vi.ATENDE) == all(x.ok for x in v.verificacoes)


@pytest.fixture(scope="module")
def analitico(processado):
    """O mesmo resultado verificado pelo método analítico (8.3)."""
    proj, ed, r = processado
    return vi.verificar_edificio(proj, ed, r, criterios=vi.Criterios(metodo_pilares=vi.ANALITICO))


def test_pilar_pela_tabela_por_mi(processado):
    """Padrão: bmín e c1 da tabela por μfi, TRRF 90: 190/30 em 0,2, 300/45 em 0,5 e 450/40 em 0,7, interpolados."""
    _proj, _ed, r = processado
    e = next(x for x in r.incendio.do_grupo(vi.PILARES) if x.tipo == "Pilar")
    mi, d = float(dict(e.dados)["μfi"].replace(",", ".")), _por(e.verificacoes)
    if mi <= 0.2:
        b, c1 = 190.0, 30.0
    elif mi <= 0.5:
        b, c1 = 190.0 + 110.0 * (mi - 0.2) / 0.3, 30.0 + 15.0 * (mi - 0.2) / 0.3
    else:
        b, c1 = 300.0 + 150.0 * (mi - 0.5) / 0.2, 45.0 - 5.0 * (mi - 0.5) / 0.2
    assert d["b"].minimo == pytest.approx(b, abs=4.0) and d["c1"].minimo == pytest.approx(c1, abs=0.3)      # μfi arredondado


def test_nrd_com_o_momento_parado(processado):
    """NRd com os momentos de primeira ordem parados: em (NRd, M) a seção está no limite; nunca abaixo do proporcional."""
    from estructo.concreto.secao.elu import aproveitamentos_n_constante as apr
    _proj, _ed, r = processado
    secao = next(la for p in r.pilares.ordenados() for la in p.lances if la.resultado).resultado.escolha.secao
    k = vi.fator_no_momento(secao, 100.0, 10.0, 0.0)
    assert apr(secao, 100.0 * k, ((10.0, 0.0),))[0] == pytest.approx(1.0, abs=0.03)
    assert k > vi.fator_na_reta(secao, 100.0, 10.0, 0.0)
    assert vi.fator_no_momento(secao, 100.0, 0.0, 0.0) == pytest.approx(vi.fator_na_reta(secao, 100.0, 0.0, 0.0), rel=2e-3)


def test_laje_entre_as_faces_dos_apoios():
    """2,50 × 5,00 m entre eixos com vigas de 15 cm: 4,85/2,35 = 2,064 > 2 (coluna de uma direção da Tabela 6)."""
    from estructo.lajes.painel import Apoio, Painel
    pa = Painel("L", "L", 0.0, 0.0, 2.5, 5.0, 0.12, {k: Apoio(k, "V", "V", 0.15, 0.03) for k in ("x0", "x1", "y0", "y1")})
    assert vi._lam_em_planta(pa) == pytest.approx(2.0638, abs=1e-4)
    assert inc.laje_apoiada(90, vi._lam_em_planta(pa)).c1 == 30.0 and inc.laje_apoiada(90, pa.lam).c1 == 20.0


def _laje_macica(livre=False, h=0.12, d=0.10):
    from types import SimpleNamespace as N

    from estructo.lajes import dimensionamento as dm
    from estructo.lajes.painel import Apoio, Painel
    ap = {k: Apoio(k, "V", "V", 0.15, 0.03) for k in ("x0", "x1", "y0", "y1")}
    if livre:
        ap["x1"] = Apoio("x1", "", "", 0.0, 0.03)
    camada = N(face=dm.INFERIOR, d=d, as_calc=2.0, as_efetiva=2.5)
    return N(laje_id="L", nome="L1", erro=None, painel=Painel("L", "L1", 0.0, 0.0, 4.0, 4.0, h, ap), faixas_pilar=[],
             nervurada=None, trelicada=None, dimensionamento=N(camadas=[camada], parametros=N(cobrimento=0.015)))


def test_laje_macica_com_borda_livre_e_de_uma_direcao():
    """4 × 4 m, h = 12, c1 = 120 − 100 = 20 mm, TRRF 90 (Tabela 6): 15 mm nas quatro bordas apoiadas, 30 com uma livre."""
    apoiada, livre = (vi._laje(_laje_macica(x), None, "P", 90, vi.Criterios()) for x in (False, True))
    assert _por(apoiada.verificacoes)["c1"].minimo == 15.0 and apoiada.situacao == vi.ATENDE
    assert _por(livre.verificacoes)["c1"].minimo == 30.0 and livre.situacao == vi.NAO_ATENDE


def test_laje_protendida_fica_sem_verificacao():
    from types import SimpleNamespace as N

    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo.elementos import Laje
    from estructo.modelo.protensao_lajes import CaboLaje, RegiaoProtensaoUniforme
    contorno = [(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)]
    longe = [(x + 10.0, y) for x, y in contorno]
    pav = Pavimento("Tipo", lajes=[Laje("L1", "L", contorno=contorno), Laje("L2", "M", contorno=longe)])
    pav.rpus = [RegiaoProtensaoUniforme(pontos=[(0.0, 2.0), (4.0, 2.0)], largura=2.0)]
    assert vi._protendidas(pav) == {"L"}
    pav.rpus[0].pontos = [(3.0, 5.0), (12.0, 5.0)]           # o eixo passa fora e a faixa (±1,5 m) cobre as duas
    pav.rpus[0].largura = 3.0
    assert vi._protendidas(pav) == {"L", "M"}
    ed = Edificio("E", pavimentos=[pav])
    proj = Projeto(edificios=[ed])
    proj.incendio.trrf = 90
    r = N(vigas={}, lajes={pav.id: N(lajes={"L": _laje_macica()})}, pilares=None)
    e = vi.verificar_edificio(proj, ed, r).elementos[0]
    assert e.situacao == vi.NAO_VERIFICADO and "protendida" in e.motivo
    radier = _laje_macica()
    radier.radier = True
    r.lajes[pav.id].lajes = {"L": radier}
    assert not vi.verificar_edificio(proj, ed, r).elementos             # radier é fundação
    pav.rpus, pav.cabos_laje = [], [CaboLaje(pontos=[(0.0, 2.0), (4.0, 2.0)])]
    assert vi._protendidas(pav) == {"L", "M"}


def test_comprimento_equivalente_do_pilar(analitico):
    """Lances de 3 m com nós fixos: 0,5·3 no intermediário e 0,7·3 no último (8.3)."""
    lefs = {e.local.split(" (")[0]: dict(e.dados).get("ℓef,fi (m)") for e in analitico.do_grupo(vi.PILARES)}
    assert lefs == {"Lance 1": "2,10"} or lefs == {"Lance 1": "1,50", "Lance 2": "2,10"}


def test_pilar_do_global_bate_com_a_formula(analitico):
    """O TRF do lance refeito com os dados que o relatório mostra (8.3)."""
    e = next(x for x in analitico.do_grupo(vi.PILARES) if any(v.grandeza == "TRF" for v in x.verificacoes))
    d = {k: float(v.replace(",", ".")) for k, v in e.dados}
    # NRd ≥ NSd e μfi = NSd,fi/NRd
    assert d["μfi"] == pytest.approx(d["NSd,fi (kN)"] / d["NRd (kN)"], abs=0.006)
    t = 120.0 * ((d["Rμ"] + d["Ra"] + d["Rℓ"] + d["Rb"] + d["Rn"]) / 120.0) ** 1.8
    assert _por(e.verificacoes)["TRF"].valor == pytest.approx(t, rel=0.01)


def test_avisos_e_relatorio(processado):
    proj, ed, r = processado
    central = av.montar_central(proj, ed, {av.INCENDIO: r.incendio}, modelo=False)
    n = len({(e.elemento_id, e.situacao, "" if e.grupo == vi.PILARES else e.pavimento_id) for e in r.incendio.elementos
             if e.situacao != vi.ATENDE})
    assert len(central.avisos(origem=av.INCENDIO)) == n
    from estructo import relatorios_resultados as rr
    h = rr.pagina("incendio", rr.Contexto(ed, r, projeto=proj))
    assert "TRRF de 90 min" in h and "V1" in h and "Lance 1" in h
    assert "estructo:incendio" in rr.pagina("inicio", rr.Contexto(ed, r, projeto=proj))
    assert ri.mensagem(r.incendio).startswith("Incêndio (TRRF 90 min)")


def test_sem_resultado_diz_que_nao_foi_verificada():
    assert "não foi verificada" in ri.resumo_html(None, 60) and "60" in ri.resumo_html(None, 60)
    assert ri.avisos_de_incendio(None, None, None) == []


def test_plano_do_processamento(processado):
    proj, ed, _r = processado
    motivo = {i.chave: i.motivo for i in prc.montar_plano(ed, ed.processamento, trrf=0).itens}["incendio"]
    assert motivo.startswith("sem TRRF")
    assert "incendio" not in prc.SEM_EXECUCAO


def test_projeto_antigo_passa_a_verificar():
    from estructo.modelo import Incendio
    assert Incendio(60, "", "Tabular (NBR 15200) — verificação ainda não implementada").metodo == "Verificar (NBR 15200)"


def test_criterios_como_no_catalogo():
    """Cada critério `incendio_*` tem o campo de mesmo nome e o mesmo padrão."""
    from dataclasses import fields

    from estructo import criterios as cr
    c = vi.Criterios()
    chaves = {k for k in cr.POR_CHAVE if k.startswith("incendio_")}
    assert chaves == {f"incendio_{f.name}" for f in fields(vi.Criterios)}
    assert all(cr.POR_CHAVE[k].padrao == getattr(c, k.removeprefix("incendio_")) for k in chaves)
    assert set(inc.EFICIENCIA_REVESTIMENTO) == set(cr.POR_CHAVE["incendio_material_vigas"].opcoes)


def test_pavimento_isolado_mantem_o_resto_do_edificio():
    """G.9: o elemento refeito no pavimento isolado troca o antigo; os das outras plantas ficam."""
    from estructo.modelo import Edificio, Pavimento
    a, b = Pavimento("A"), Pavimento("B")
    ed = Edificio("E", pavimentos=[a, b])

    def item(pav, tipo):
        return vi.ElementoIncendio(vi.LAJES, "L", pav.id, "L1", "", tipo, "h = 12 cm")
    velho = eg.ResultadoGlobal((), incendio=vi.ResultadoIncendio(90, elementos=[item(a, "velho"), item(b, "velho")]))
    novo = eg.ResultadoGlobal((), pavimento=b.id, incendio=vi.ResultadoIncendio(90, elementos=[item(b, "novo")]))
    eg.completar(ed, novo, velho)
    assert [(e.pavimento_id, e.tipo) for e in novo.incendio.elementos] == [(a.id, "velho"), (b.id, "novo")]
    sem = eg.ResultadoGlobal((), pavimento=b.id)
    eg.completar(ed, sem, velho)
    assert sem.incendio is velho.incendio
