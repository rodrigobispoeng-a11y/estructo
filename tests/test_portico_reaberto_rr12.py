"""RR.12 (15/12/2026, pedido do Eng. Rodrigo: nada resolve a grelha ou o pórtico de novo depois do global sem mudança
no modelo): com a obra aberta de novo (nada na memória da sessão), o visualizador de esforços, a planta de cargas e a
estabilidade recebem o pórtico que o último global guardou em disco (PG.56), sem resolvê-lo.

Oráculo: o pórtico resolvido do zero, com a memória desligada, no próprio teste (pickle canônico e texto iguais).
Regra do G3: modelo mudado ou memória desligada resolve como antes.
"""
from __future__ import annotations

import pytest

from estructo import execucao_global as eg
from estructo.modelo import arquivo as arq
from test_global_rapido_pg23 import _caso_duas_plantas, _texto


@pytest.fixture
def memoria(tmp_path, monkeypatch):
    pasta = tmp_path / "memoria"
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", str(pasta))
    yield pasta
    eg.esquecer_porticos()


def _igual(a, b):
    """Snapshot, resultados, combinações e avisos com o mesmo texto (`repr` completo, números exatos: a regra do G3).
    Os bytes do pickle não servem aqui: o pórtico que volta do arquivo do processo e o de outra rodada só diferem em
    qual objeto igual é o mesmo (memória do pickle) e na ordem de conjuntos, não nos valores."""
    for x, y in zip(a[:4], b[:4]):
        assert _texto(x) == _texto(y)


def _proibir_resolver(monkeypatch):
    from estructo.aplicacoes import pilares_do_modelo as pm

    def falha(*_a, **_k):
        pytest.fail("resolveu o pórtico de novo com o modelo sem mudança")
    monkeypatch.setattr(pm, "portico_resolvido", falha)
    monkeypatch.setattr(eg, "_portico_em_processos", falha)


def _caso(tmp_path):
    """O caso de duas plantas como vem do arquivo (montado no código, a ordem de alguns dicionários de estilo é outra
    que a do arquivo)."""
    proj, _ed = _caso_duas_plantas()
    return _reaberto(proj, tmp_path, "caso.estr")


def _reaberto(proj, tmp_path, nome="obra.estr"):
    """A obra gravada e aberta de novo, sem nada da sessão na memória."""
    caminho = tmp_path / nome
    arq.salvar(proj, str(caminho))
    eg.esquecer_porticos()
    proj2 = arq.abrir(str(caminho))
    return proj2, proj2.edificios[0]


@pytest.mark.parametrize("processos", [1, 3])
def test_obra_reaberta_usa_o_portico_do_ultimo_global(memoria, monkeypatch, tmp_path, processos):
    proj, ed = _caso(tmp_path)
    r = eg.executar(proj, ed, eg.DIMENSIONAR["pilares"], processos=processos)
    assert r.ok, (r.erros, r.erros_vigas)
    proj2, ed2 = _reaberto(proj, tmp_path)

    with monkeypatch.context() as m:
        _proibir_resolver(m)
        consulta = eg.portico_para_consulta(proj2, ed2, "visualizador", processos=1)
        completo = eg.portico_completo(proj2, ed2)
        transferido = eg.portico_transferido(proj2, ed2, processos=1)
    assert completo is consulta                   # um só, guardado na sessão depois da 1ª leitura
    assert getattr(completo, "com_extras", False)
    assert transferido is getattr(consulta, "transferido", None)

    # oráculo: o pórtico que a sessão mostraria logo depois de um global do zero, sem memória (IU.F10, RR.10)
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", "")
    eg.esquecer_porticos()
    assert eg.executar(proj2, ed2, eg.DIMENSIONAR["pilares"], processos=processos).ok
    _igual(eg.portico_guardado(proj2, ed2), consulta)


def test_modelo_mudado_depois_de_reabrir_resolve(memoria, monkeypatch, tmp_path):
    proj, ed = _caso(tmp_path)
    assert eg.executar(proj, ed, eg.DIMENSIONAR["pilares"], processos=1).ok
    proj2, ed2 = _reaberto(proj, tmp_path)
    viga = next(v for p in ed2.pavimentos for v in p.vigas)
    viga.h = viga.h + 0.05
    chamadas = []
    from estructo.aplicacoes import pilares_do_modelo as pm
    original = pm.portico_resolvido
    monkeypatch.setattr(pm, "portico_resolvido", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    eg.portico_completo(proj2, ed2)
    assert chamadas == [1]


def test_sem_memoria_resolve_como_antes(memoria, monkeypatch, tmp_path):
    proj, ed = _caso(tmp_path)
    assert eg.executar(proj, ed, eg.DIMENSIONAR["pilares"], processos=1).ok
    proj2, ed2 = _reaberto(proj, tmp_path)
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", "")
    chamadas = []
    from estructo.aplicacoes import pilares_do_modelo as pm
    original = pm.portico_resolvido
    monkeypatch.setattr(pm, "portico_resolvido", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    assert eg.portico_guardado(proj2, ed2) is None
    eg.portico_completo(proj2, ed2)
    assert chamadas == [1]
