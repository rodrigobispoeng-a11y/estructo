"""MET.21e (D-3110 e D-3111): sucção local nas terças de borda e pressão da parede ao longo dos pilares.

Oráculos: as linhas das Tabelas 6 e 7 da NBR 6123:2023 e, no galpão de 10 × 20 × 5 m da MET.21c2, área × pressão e q·L²/8 à mão."""
import math
import os
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import combinacoes as cm, desaprumo as dp
from estructo.analitico import vento_cobertura as vcb
from estructo.analitico import vento_paredes as vpa
from estructo.cargas import vento_cobertura as vc
from estructo.cargas import vento_paredes as vp
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pre_moldado as pm
from estructo.modelo.vento import CasoVento, Vento, validar_vento
from tests.test_vento_cobertura_met21c2 import B, H, L, carregado
from tests.test_vento_cobertura_met21c2 import galpao as _galpao

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
CPIS = ((0.2, "+0,20"), (-0.3, "-0,30"))


def galpao(**k):
    p, e = _galpao(**k)
    e.vento.paredes = True
    return p, e


def tercas_por_vao(e):
    """Cada terça em quatro peças rotuladas de 5 m."""
    for b in [b for b in e.barras_metalicas if b.funcao == "Terça"]:
        e.barras_metalicas.remove(b)
        for k in range(4):
            e.barras_metalicas.append(bm.BarraMetalica(f"{b.nome}{'abcd'[k]}", inicio=(5.0 * k, *b.inicio[1:]), fim=(5.0 * (k + 1), *b.fim[1:]),
                                                       perfil=b.perfil, funcao="Terça", articulada_inicio=True, articulada_fim=True))


# --- tabela 6 -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("a, h, perpendicular, ao_longo", [
    (10, 4, (0.7, -0.4, -0.8, -0.4), (0.7, -0.4, -0.8, -0.5)), (30, 4, (0.7, -0.5, -0.9, -0.5), (0.7, -0.3, -0.8, -0.4)),
    (15, 10, (0.7, -0.5, -0.9, -0.5), (0.7, -0.5, -0.9, -0.5)), (20, 10, (0.7, -0.6, -0.9, -0.5), (0.7, -0.3, -0.9, -0.4)),
    (10, 40, (0.8, -0.6, -1.0, -0.6), (0.8, -0.6, -1.0, -0.6)), (40, 40, (0.8, -0.6, -1.0, -0.6), (0.8, -0.3, -1.0, -0.5))])
def test_tabela_6(a, h, perpendicular, ao_longo):
    """b = 10 m. Barlavento, sotavento e as duas primeiras faixas das paredes laterais."""
    for alonga, esperado in ((False, perpendicular), (True, ao_longo)):
        lados = vp.laterais(alonga, a, 10, h)
        assert (*vp.frontais(alonga, a, 10, h), lados[0][1], lados[1][1]) == pytest.approx(esperado)


def test_faixas_das_paredes_laterais():
    """a = 30, b = 10: ao longo, até max(10/3; 30/4) = 7,5 m, até 15 m e o resto a −0,2; perpendicular, até b/2 = 5 m."""
    f = vp.laterais(True, 30, 10, 4)
    assert [x for x, _ in f] == pytest.approx([7.5, 15.0, math.inf]) and f[2][1] == pytest.approx(-0.2)
    assert [x for x, _ in vp.laterais(False, 30, 10, 4)] == pytest.approx([5.0, math.inf])
    # a/b = 1,75: metade do caminho entre as duas linhas; na terceira faixa, 3/4 do caminho entre a da segunda e −0,2
    assert vp.frontais(False, 17.5, 10, 4)[1] == pytest.approx(-0.45)
    assert vp.laterais(True, 17.5, 10, 4)[2][1] == pytest.approx(-0.45 + 0.75 * 0.25)
    with pytest.raises(vc.ForaDaTabela):
        vp.frontais(True, 10, 10, 61)


# --- paredes no pórtico ---------------------------------------------------------------------------------------------
def _parede(s, e, caso):
    """{(x, y) do pilar: (carga por metro em x, em y)} das cargas de parede."""
    pilar = {p.id: (p.x, p.y) for p in e.pilares}
    return {pilar[c.origem[0].elemento_id]: c.q[:2] for c in s.cargas if c.caso == caso and c.origem[0].motivo == dp.VENTO_NA_PAREDE}


def _q(e):
    """Categoria IV, classe B, a 5 m: S2 = 0,85·0,98·0,5^0,125."""
    return 0.613 * (40.0 * 0.85 * 0.98 * 0.5 ** 0.125) ** 2 / 1000


def test_pressao_da_parede_nos_pilares_com_o_vento_perpendicular():
    p, e = galpao()
    s, _ = carregado(p, e)
    (f,) = vpa.paredes(e)[0]
    q, k = _q(e), (f.a / f.b - 1.5) / 0.5
    assert (f.a, f.b) == pytest.approx((20.0, 10.0), abs=0.4) and 0 < k < 1
    for cpi, nome in CPIS:
        w = _parede(s, e, f"Vento 90° cpi {nome}")
        barlavento, sotavento = ([w[(x, y)][1] for x in (0.0, 5.0, 10.0, 15.0, 20.0)] for y in (0.0, B))
        assert barlavento[1:4] == pytest.approx([(0.7 - cpi) * q * 5.0] * 3, rel=1e-6)                  # empurra para +y
        assert sotavento[2] == pytest.approx(-(-0.4 - 0.1 * k - cpi) * q * 5.0, rel=1e-6)               # puxa para +y com cpi > 0
        assert sum(barlavento) == pytest.approx((0.7 - cpi) * q * f.a, rel=1e-6)
        # os quatro cantos levam a parede lateral: até b/2 com −0,8 a −0,9 e o resto com −0,4 a −0,5, e o vento chega por y = 0
        assert w[(0.0, 0.0)][0] == pytest.approx((-0.8 - 0.1 * k - cpi) * q * f.b / 2, rel=1e-6)
        assert w[(L, B)][0] == pytest.approx(-(-0.4 - 0.1 * k - cpi) * q * f.b / 2, rel=1e-6)


def test_o_total_do_vento_segue_o_do_arrasto():
    """A parede entra com o contrário da resultante dela nos pisos: as reações somadas não mudam."""
    from estructo.analitico.cargas import _Geometria
    p, e = galpao()
    e.vento.excentricidade = 15.0
    s, _ = carregado(p, e)
    geo = _Geometria(s)
    casos = {c.caso for c in s.cargas if c.origem[0].motivo == dp.VENTO_NA_PAREDE}
    assert len(casos) == 16
    for caso in casos:
        f, m, maior = np.zeros(3), np.zeros(3), 0.0
        for c in s.cargas:
            if c.caso == caso and c.origem[0].motivo == dp.VENTO_NA_PAREDE:
                pi, pj, comp = (np.array(x) for x in geo.trecho(c.barra_id))
                x0, x1 = c.trecho or (0.0, float(comp))
                fq = np.array(c.q) * (x1 - x0)
                f, m, maior = f + fq, m + np.cross(pi + (pj - pi) * (x0 + x1) / 2 / comp, fq), max(maior, abs(fq).max())
        for c in s.cargas_concentradas:
            if c.caso == caso and c.origem[0].motivo == dp.VENTO_NA_PAREDE:
                pi, pj, comp = (np.array(x) for x in geo.trecho(c.barra_id))
                f, m = f + c.forca, m + np.cross(pi + (pj - pi) * c.posicao / comp, c.forca) + c.momento
        assert maior > 1.0 and f == pytest.approx(0.0, abs=1e-6) and m == pytest.approx(0.0, abs=1e-5)


@pytest.mark.parametrize("giro", [0.0, 30.0])
def test_reacoes_somadas_sao_as_do_arrasto_com_dois_pisos_e_edificio_girado(giro):
    """Forças e momentos das reações na origem, com e sem a parede, no mesmo pórtico."""
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import elementos as el
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", 4.0, 4.0, "Tipo"), Pavimento("Cobertura", 7.0, 3.0, "Cobertura")]
    e = Edificio("Prédio", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    e.vento.v0, e.vento.cobertura = 40.0, False
    a = math.radians(giro)
    r = lambda x, y: (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))  # noqa: E731
    for k, (x, y) in enumerate([(x, y) for y in (0.0, 8.0) for x in (0.0, 6.0, 12.0)], 1):
        gx, gy = r(x, y)
        q = el.Pilar(nome=f"P{k}", x=gx, y=gy, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[2].id)
        q.lances = [el.LancePilar(z.id, perfil="W 310 × 52,0") for z in pavs[1:]]
        e.pilares.append(q)
    for pav in pavs[1:]:
        for k, (i, j) in enumerate([((0.0, y), (12.0, y)) for y in (0.0, 8.0)] + [((x, 0.0), (x, 8.0)) for x in (0.0, 6.0, 12.0)], 1):
            pav.vigas.append(el.Viga(nome=f"V{k}", pontos=[r(*i), r(*j)], perfil="W 310 × 38,7"))
    p, somas = Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[e]), {}
    for paredes in (True, False):
        e.vento.paredes = paredes
        s, _ = carregado(p, e)
        xyz = {n.id: np.array((n.x, n.y, n.z)) for n in s.nos}
        for caso, res in cm.resolver_casos(s).items():
            if caso.startswith("Vento"):
                f = sum(np.array(v[:3]) for v in res.reacoes.values())
                m = sum(np.cross(xyz[n], v[:3]) + np.array(v[3:6]) for n, v in res.reacoes.items())
                somas.setdefault(caso.split(" cpi")[0], []).append(np.concatenate([f, m]))
    assert len(somas) == 8
    for com1, com2, sem in somas.values():
        assert np.abs(sem).max() > 10 and com1 == pytest.approx(sem, abs=1e-3) and com2 == pytest.approx(sem, abs=1e-3)


def test_fachada_sem_pilares_avisa_na_verificacao():
    from estructo.aco import verificacao_edificio as ve
    p, e = galpao(ys=())
    for x in e.pilares:
        if x.x == 0.0 and x.y == B:
            x.x = 0.8
    s, _ = carregado(p, e)
    v = ve.Verificador(p, e, (s, cm.resolver_casos(s)))
    assert any("fachada sem pilar" in a for a in v.avisos)


def test_momento_local_do_pilar():
    """Entre o pé e o topo o diagrama tem a barriga w·H²/8, com w = (0,7 + 0,3)·q·5 no pilar do meio da parede de barlavento."""
    p, e = galpao()
    s, _ = carregado(p, e)
    meio = next(x for x in e.pilares if (x.x, x.y) == (10.0, 0.0))
    (b,) = [b for b in s.barras if b.origem and b.origem[0].elemento_id == meio.id and b.tipo == "portico"]
    caso = "Vento 90° cpi -0,30"
    r = cm.resolver_casos(s)
    est = cm.estacoes(s, b.id, 8)
    m = cm.esforcos_em_bloco(s, r[caso], [(b.id, est)])
    x = np.array([k.x for k in est])
    for col in (4, 5):                                       # os dois eixos; a barriga está num deles
        reta = np.interp(x, [x[0], x[-1]], [m[0, col], m[-1, col]])
        barriga = float(np.abs(m[:, col] - reta).max())
        if barriga > 1.0:
            assert barriga == pytest.approx(1.0 * _q(e) * 5.0 * x[-1] ** 2 / 8, rel=1e-3)
            break
    else:
        pytest.fail("sem momento local")


def test_cota_inicial_e_vento_ao_longo():
    p, e = galpao()
    e.vento.casos = [CasoVento(0.0, 1.0, cota_inicial=2.0)]
    s, _ = carregado(p, e)
    c = next(c for c in s.cargas if c.origem[0].motivo == dp.VENTO_NA_PAREDE)
    assert c.trecho == pytest.approx((2.0, 5.0))
    (f,) = vpa.paredes(e)[0]
    w = _parede(s, e, "Vento 0° cpi +0,20")                      # chega por x = 0
    q = 0.613 * (40.0 * 0.85 * 0.98 * 0.5 ** 0.125) ** 2 / 1000  # 3 m de altura: S2 de 5 m
    assert w[(0.0, 0.0)][0] == pytest.approx(0.5 * q * f.b / 2, rel=1e-6)
    # parede lateral: de 0 a max(b/3; a/4) com −0,8; a célula do segundo pilar vai de 2,5 + folga a 7,5 + folga
    assert w[(5.0, 0.0)][1] < 0 < w[(5.0, B)][1] and w[(20.0, 0.0)][0] > 0


def test_gama_z_nao_muda_com_a_parede():
    from estructo.analitico import p_delta
    p, e = galpao()
    com, _ = carregado(p, e)
    e.vento.cobertura = e.vento.paredes = False
    sem, _ = carregado(p, e)
    rc, rs = cm.resolver_casos(com), cm.resolver_casos(sem)
    c = cm.CombinacaoAnalise("c", "ELU", (("PP", 1.25), ("Vento 90° cpi +0,20", 1.4)))
    s = cm.CombinacaoAnalise("c", "ELU", (("PP", 1.25), ("Vento 90°", 1.4)))
    a, b = dp.gama_z(com, rc, c), dp.gama_z(sem, rs, s)
    assert (a.valor, a.m1, a.delta_m) == pytest.approx((b.valor, b.m1, b.delta_m))
    assert p_delta.resolver_combinacao(com, rc, c).rm2m1 == pytest.approx(p_delta.resolver_combinacao(sem, rs, s).rm2m1)


def test_parede_sem_telhado_e_desligada():
    p, e = galpao(ys=())
    assert any("cpi" in k.id for k in carregado(p, e)[0].casos)            # só a parede também desdobra os cpi
    e.vento.paredes = False
    assert not any("cpi" in k.id for k in carregado(p, e)[0].casos)


def test_planta_que_nao_e_retangular_avisa():
    p, e = galpao(ys=())
    e.pilares = [x for x in e.pilares if (x.x, x.y) not in ((15.0, B), (20.0, B))]
    e.pavimentos[1].vigas = []
    s, avisos = carregado(p, e)
    assert any("retangular" in a for a in avisos) and not any(c.origem[0].motivo == dp.VENTO_NA_PAREDE for c in s.cargas)


def test_campo_novo_na_validacao_e_na_assinatura():
    from dataclasses import asdict
    _p, e = galpao()
    assert [c for c, _m in validar_vento(Vento(paredes=1))] == ["paredes"]
    assert "paredes" not in pm.sem_dados_inativos(asdict(e) | {"tipo_estrutura": pm.MOLDADA_NO_LOCAL})["vento"]


# --- sucção local nas terças ----------------------------------------------------------------------------------------
def test_cpe_medio_das_bordas_e_da_cumeeira():
    assert vc.cpe_medio(vc.DUAS_AGUAS, 10, 0.5) == pytest.approx(-1.4) and vc.cpe_medio_na_cumeeira(vc.DUAS_AGUAS, 10, 0.5) == pytest.approx(-1.2)
    assert vc.cpe_medio_na_cumeeira(vc.DUAS_AGUAS, 7.5, 1.0) == pytest.approx(-1.1)
    assert vc.cpe_medio_na_cumeeira(vc.UMA_AGUA, 10, 0.5) is None and vc.cpe_medio_na_cumeeira(vc.DUAS_AGUAS, 0, 0.5) is None


def test_acrescimo_da_succao_local():
    """Vento a 270°: a água em que y < 5 fica a sotavento, com Ce = −0,4. Faixa de min(5; 0,15·10) = 1,5 m. A terça do beiral, com 1,25 m, está
    toda nela; a segunda tem 0,25 m na do beiral e 0,25 m na da cumeeira, além das pontas de 1,5 m junto aos oitões."""
    p, e = galpao()
    s, _ = carregado(p, e)
    local, de_qual = vcb.com_succao_local(e, s)
    (c,), _av = vcb.coberturas(e)
    q, caso = vcb.pressao_dinamica(e, c), de_qual["Vento 270° cpi +0,20"]
    assert de_qual["Vento 270° cpi -0,30"] == caso and vcb.faixa_local(c) == pytest.approx(1.5)
    onde = {b.id: b.inicio[1] for b in e.barras_metalicas}
    soma = {}
    from estructo.analitico.cargas import _Geometria
    geo = _Geometria(local)
    for x in local.cargas:
        if x.caso == caso:
            comp = geo.trecho(x.barra_id)[2] if x.trecho is None else x.trecho[1] - x.trecho[0]
            soma[onde[x.origem[0].elemento_id]] = soma.get(onde[x.origem[0].elemento_id], 0.0) + x.q[2] * comp
    cumeeira = 1.0 + (c.theta - 5) / 5 * 0.2
    assert soma[0.0] == pytest.approx(q * 1.25 * 20 * (1.4 - 0.4), rel=1e-6)
    assert soma[2.5] == pytest.approx(q * ((1.4 - 0.4) * (2.5 * 3.0 + 0.25 * 17.0) + (cumeeira - 0.4) * 0.25 * 17.0), rel=1e-6)
    assert not local.cargas_nodais and all(x.motivo == dp.VENTO_NA_COBERTURA for y in local.cargas for x in y.origem)


def test_verificacao_da_terca_de_borda_leva_a_succao_local():
    """Terça do beiral, de 5 m e rotulada: o acréscimo de momento no plano da alma é γ·Δc·q·1,25·5²/8, com Δc = 1,4 − 0,4 e o
    γ = 1,4 do vento já com o γz da combinação."""
    from estructo.aco import verificacao_edificio as ve
    p, e = galpao()
    tercas_por_vao(e)
    s, _ = carregado(p, e)
    v = ve.Verificador(p, e, (s, cm.resolver_casos(s)))
    k = next(i for i, x in enumerate(v.pecas) if x.tipo == "Terça" and x.elemento.inicio[:2] == (5.0, 0.0))
    esf, nomes, n = v._lineares(k), v._nomes_da(k), len(v.ultimas)                                                    # noqa: SLF001
    assert len(nomes) == len(esf) > n
    (c,), _av = vcb.coberturas(e)
    base = next(i for i, x in enumerate(v.ultimas) if dict(x.parcelas).get("Vento 270° cpi +0,20", 0) >= 1.4 - 1e-9
                and dict(x.parcelas).get("PP") == pytest.approx(1.0))
    gama = dict(v.ultimas[base].parcelas)["Vento 270° cpi +0,20"]
    com = n + [i for i, x in enumerate(v.ultimas) if any(a.startswith("Vento") and f > 0 for a, f in x.parcelas)].index(base)
    assert nomes[com] == f"{v.ultimas[base].nome} com sucção local"
    dif = np.abs(esf[com] - esf[base]).max(axis=0)
    assert dif[4] == pytest.approx(gama * (1.4 - 0.4) * vcb.pressao_dinamica(e, c) * 1.25 * 25 / 8, rel=1e-3)
    assert any("sucção local" in x.combinacao for x in v.peca(k).verificacoes)
    pilar = next(i for i, x in enumerate(v.pecas) if x.tipo == "Pilar")
    assert len(v._lineares(pilar)) == n                                                                              # noqa: SLF001
    # a flecha da terça também
    assert any("sucção local" in x.nome for x in v._raras_da(k)) and not any("sucção local" in x.nome for x in v._raras_da(pilar))  # noqa: SLF001


def test_sem_vento_no_telhado_nao_ha_succao_local():
    p, e = galpao()
    e.vento.cobertura = False
    s, _ = carregado(p, e)
    assert vcb.com_succao_local(e, s) == (None, {})


# --- tela e relatório -----------------------------------------------------------------------------------------------
def test_janela_e_relatorio():
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    from estructo.aco import relatorio as ra
    from estructo.aco import verificacao_edificio as ve
    from estructo_ui.janelas.edificio import JanelaEdificio
    p, e = galpao()
    j = JanelaEdificio(e, projeto=p)
    g = j.vento_cobertura
    assert "Paredes" in g.quadro.text() and "faixa de 1,5 m" in g.quadro.text() and j.vento() == e.vento
    g.ligado.setChecked(False)
    assert g.cpi_max.isEnabled() and "Paredes" in g.quadro.text() and "faixa de" not in g.quadro.text()
    g.paredes.setChecked(False)
    assert not g.cpi_max.isEnabled() and j.vento() == replace(e.vento, cobertura=False, paredes=False)
    s, _ = carregado(p, e)
    r = ve.verificar(p, e, (s, cm.resolver_casos(s)))
    html = ra.pagina(SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(metalicas=r)))
    assert "Vento nas paredes" in html and "a barlavento" in html
    assert H == 5.0
