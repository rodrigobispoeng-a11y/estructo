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
    assert "c1ℓ" not in bi or bi["c1ℓ"].minimo == pytest.approx(40.0)
    co = _por(vi.verificar_viga(60, 190.0, True, barras))
    assert co["c1"].minimo < bi["c1"].minimo
    assert all(v.ok for v in co.values())


def test_revestimento_soma_na_largura_e_no_c1():
    # 15 mm de argamassa que vale concreto: b = 150 + 2·15 = 180; c1 = 35 + 15 = 50
    barras = [(35.0, 35.0, 10.0), (115.0, 35.0, 10.0)]
    v = _por(vi.verificar_viga(90, 150.0, False, barras, 15.0))
    assert v["b"].valor == pytest.approx(180.0) and v["c1"].valor == pytest.approx(50.0)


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
    """V1 20 × 50 biapoiada, TRRF 90: Tabela 4 entre 190/45 e 300/40 → c1 = 45 − 5·(200 − 190)/110 = 44,545 mm."""
    _proj, _ed, r = processado
    v = next(e for e in r.incendio.do_grupo(vi.VIGAS))
    d = _por(v.verificacoes)
    assert v.tipo == "Biapoiada" and d["b"].valor == pytest.approx(200.0)
    assert d["c1"].minimo == pytest.approx(44.545, abs=1e-3)
    assert (v.situacao == vi.ATENDE) == all(x.ok for x in v.verificacoes)


def test_pilar_do_global_bate_com_a_formula(processado):
    """O TRF do lance refeito com os dados que o relatório mostra (8.3)."""
    _proj, _ed, r = processado
    e = next(x for x in r.incendio.do_grupo(vi.PILARES) if any(v.grandeza == "TRF" for v in x.verificacoes))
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
