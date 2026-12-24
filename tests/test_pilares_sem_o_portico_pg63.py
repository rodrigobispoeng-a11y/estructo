"""PG.63 (24/12/2026): o pórtico sai do processo principal enquanto os lances e a LISPIL são calculados e volta do arquivo
no fim (OBRA-7: 5 GB parados na memória durante os pilares). PG.64: as fundações leem as ações na base calculadas junto
com os esforços dos pilares, sem o pórtico. Oráculo: o mesmo global com o pórtico na memória."""
import copy
import gc
import weakref

import pytest
from test_andamento_global import _caso

from estructo import execucao_global as eg

GRUPOS = ("formas", "grelhas", "portico", "vigas", "pilares", "fundacoes")


@pytest.fixture
def sem_memoria_em_disco(monkeypatch):
    from estructo import memoria_global as mg
    from estructo.pilares import memoria_lances as ml
    monkeypatch.setattr(mg, "pasta", lambda: None)
    monkeypatch.setattr(ml, "pasta", lambda: None)


def _global(monkeypatch, caso, soltar: bool):
    """(resultado, pórticos ainda vivos quando os lances e quando as sapatas começam, contas do FAVt guardadas pelos
    pilares)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.pilares import dimensionamento as dm
    vistos, vivos, contas = [], [], []
    esforcos, lances, sapatas = pm.esforcos_do_dimensionamento, dm.dimensionar_pilares, ps.processar

    def esforcos_(projeto, edificio, portico):
        vistos.append(weakref.ref(portico[0]))
        saida = esforcos(projeto, edificio, portico)
        contas.append(portico.favt_dos_porticos)
        return saida

    def contar(f):
        def contada(*a, **k):
            gc.collect()
            vivos.append(sum(v() is not None for v in vistos))
            return f(*a, **k)
        return contada
    proj, ed = copy.deepcopy(caso)
    with monkeypatch.context() as m:
        m.setattr(eg, "_soltar_portico", lambda portico, arquivo: soltar and portico is not None and bool(arquivo))
        m.setattr(pm, "esforcos_do_dimensionamento", esforcos_)
        m.setattr(dm, "dimensionar_pilares", contar(lances))
        m.setattr(ps, "processar", contar(sapatas))
        r = eg.executar(proj, ed, GRUPOS, processos=2)
    assert not r.erros and not r.erros_vigas
    return r, vivos, contas[0]


def test_pilares_e_fundacoes_iguais_com_o_portico_fora_da_memoria(monkeypatch, sem_memoria_em_disco):
    caso = _caso()
    fica, vivos_fica, _ = _global(monkeypatch, caso, False)
    sai, vivos_sai, contas_sai = _global(monkeypatch, caso, True)
    assert vivos_fica == [1, 1] and vivos_sai == [0, 0]
    assert sai.pilares.portico.favt_dos_porticos is contas_sai       # o pórtico volta com as contas do FAVt
    assert repr(sai.pilares.resultados) == repr(fica.pilares.resultados)
    assert repr(sai.pilares.esforcos) == repr(fica.pilares.esforcos) and sai.pilares.avisos == fica.pilares.avisos
    assert sai.lispil and repr(sai.lispil) == repr(fica.lispil)
    assert repr(sai.sapatas) == repr(fica.sapatas) and sai.sapatas is not None
    assert sai.pilares.portico[0].hash == fica.pilares.portico[0].hash     # o pórtico inteiro voltou


def test_com_p_delta_o_portico_fica(monkeypatch, sem_memoria_em_disco):
    """Os casos do P-Δ não estão no arquivo do pórtico: soltá-lo faria as fundações resolverem tudo de novo."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    original = pm.esforcos_do_dimensionamento
    monkeypatch.setattr(pm, "esforcos_do_dimensionamento", lambda *a: (*original(*a)[:2], True))
    pedidos = []
    monkeypatch.setattr(pm, "soltar_contas_do_portico", lambda p: pedidos.append(p))
    monkeypatch.setattr(eg, "_soltar_portico", lambda portico, arquivo: portico is not None and bool(arquivo))
    proj, ed = _caso()
    r = eg.executar(proj, ed, GRUPOS, processos=2)
    assert not r.erros and not pedidos and r.sapatas is not None


def test_fundacao_que_nao_le_o_portico_mostra_o_erro_no_passo_dela(monkeypatch, sem_memoria_em_disco):
    from estructo.fundacoes.sapatas import processamento as ps

    def falhar(*_a):
        raise ValueError("ação sem apoio")
    monkeypatch.setattr(ps, "acoes_do_portico", falhar)
    monkeypatch.setattr(eg, "_soltar_portico", lambda portico, arquivo: portico is not None and bool(arquivo))
    proj, ed = _caso()
    r = eg.executar(proj, ed, GRUPOS, processos=2)
    assert r.erros == {eg.SAPATAS: "ação sem apoio"} and r.pilares.portico[0] is not None


def test_cancelar_antes_das_fundacoes_devolve_o_portico(monkeypatch, sem_memoria_em_disco):
    """Cancelar com o pórtico fora da memória: os pilares já calculados ficam na tela, e os relatórios deles o leem."""
    monkeypatch.setattr(eg, "_soltar_portico", lambda portico, arquivo: portico is not None and bool(arquivo))
    proj, ed = _caso()
    vistos = []
    r = eg.executar(proj, ed, GRUPOS, vistos.append, processos=2,
                    cancelar=lambda: any(a.passo == eg.PILARES and a.estado == "ok" for a in vistos))
    assert r.cancelado and r.pilares is not None and r.pilares.portico[0] is not None
    assert r.pilares.portico[0].casos and r.pilares.portico.favt_dos_porticos is not None
