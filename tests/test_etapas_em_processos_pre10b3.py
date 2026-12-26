"""PRE.10b3: as etapas de montagem nos processos de trabalho do global dão o mesmo que uma depois da outra, e não deixam o pórtico vivo."""
import dataclasses
from concurrent.futures import Future

import numpy as np
import pytest

from estructo import execucao_global as eg
from estructo.aplicacoes import etapas_no_calculo as ec
from estructo.aplicacoes import pilares_do_modelo as pm
from tests.test_etapas_no_calculo_pre10 import _etapa, _resolver

ETAPAS = (_etapa({"A": 3, "B": 2}, {"A": 1, "B": 0}, nome="Etapa 1", vento=0.3, desaprumo=True),
          _etapa({"A": 5, "B": 5}, {"A": 3, "B": 3}, nome="Etapa 2", desaprumo=True))


def _igual(a, b, onde=""):
    if dataclasses.is_dataclass(a):
        assert type(a) is type(b), onde
        for f in dataclasses.fields(a):
            _igual(getattr(a, f.name), getattr(b, f.name), f"{onde}.{f.name}")
    elif isinstance(a, dict):
        assert list(a) == list(b), onde
        for k in a:
            _igual(a[k], b[k], f"{onde}[{k}]")
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b), onde
        for k, (x, y) in enumerate(zip(a, b)):
            _igual(x, y, f"{onde}[{k}]")
    elif isinstance(a, (float, np.ndarray)):
        assert a == pytest.approx(b, rel=1e-9, abs=1e-9), onde
    elif type(a).__module__.startswith("estructo"):
        _igual(vars(a), vars(b), onde)
    else:
        assert a == b, onde


@pytest.fixture(scope="module")
def modelo():
    return _resolver(*ETAPAS, antes=lambda _p, e: setattr(e.vento, "v0", 30.0))


def _global(p, e, monkeypatch, serial=False):
    if serial:
        monkeypatch.setattr(ec, "nos_processos", lambda *_a: False)
    r = eg.executar(p, e, ("portico", "vigas"), processos=3)
    assert not r.erros and not r.erros_vigas
    return r


def test_etapas_nos_processos_dao_o_mesmo(modelo, monkeypatch):
    p, e, um_a_um = modelo
    chamadas = []
    original = ec.entregar
    monkeypatch.setattr(ec, "entregar", lambda *a: chamadas.append(1) or original(*a))
    r = _global(p, e, monkeypatch)
    assert chamadas
    s = _global(p, e, monkeypatch, serial=True)
    assert r.avisos_portico == s.avisos_portico and any("Etapa 1: γz até" in a for a in r.avisos_portico)
    for pav in e.pavimentos:
        for v in pav.vigas:
            _igual([d for d in r.vigas[pav.id].vigas[v.id].esforco.diagramas if d.etapa], [d for d in s.vigas[pav.id].vigas[v.id].esforco.diagramas if d.etapa])


def test_etapa_fora_do_portico_da_acabada_e_igual(modelo):
    """O processo da etapa não tem o pórtico resolvido da estrutura acabada: usa só a geometria dele."""
    p, e, r = modelo
    for etapa, calculada in zip(e.pre_moldado.etapas, r.etapas):
        _igual(ec.uma_etapa(p, e, etapa), calculada)


def test_etapa_que_falha_no_processo_vira_aviso(modelo, tmp_path):
    p, e, _r = modelo
    portico = pm.portico_resolvido(p, e, extras=False)
    boa = ec.uma_etapa(p, e, e.pre_moldado.etapas[1])
    futuros = Future(), Future()
    futuros[0].set_exception(RuntimeError("a viga gira"))
    futuros[1].set_result(boa)
    caminho = str(tmp_path / "etapas.pk")
    ec.entregar(caminho, futuros)
    with ec.recebendo(caminho):
        ec.com_etapas(p, e, portico)
    assert [x.nome for x in portico.etapas] == ["Etapa 2"] and any("sem a etapa" in a and "a viga gira" in a for a in portico[3])


def test_portico_grande_recebe_as_etapas_no_outro_processo(modelo, monkeypatch, tmp_path):
    """O pórtico grande se fecha num processo novo: o arquivo das etapas vai com ele, em vez de ele as calcular de novo."""
    from estructo.aplicacoes import portico_em_etapas as pe
    p, e, r = modelo
    monkeypatch.setattr(pe, "grande", lambda _snap: True)
    a, b = Future(), Future()
    a.set_result("só para reconhecer a entrega")
    b.set_result(r.etapas[1])
    caminho, saida = str(tmp_path / "etapas.pk"), str(tmp_path / "portico.pk")
    ec.entregar(caminho, (a, b))
    with ec.recebendo(caminho):
        assert pe.resolvido(p, e, "teste", True, None, saida)
    portico = eg._portico_do_arquivo(saida)
    assert [x.nome for x in portico.etapas] == ["Etapa 2"] and any("só para reconhecer a entrega" in x for x in portico[3])


def test_os_diagramas_das_etapas_ficam_compactados(modelo):
    p, e, _r = modelo
    r = ec.uma_etapa(p, e, e.pre_moldado.etapas[0])
    diagramas = [d for ds in r.vigas.values() for d in ds]
    assert diagramas and all("_compacto" in vars(d) for d in diagramas)
    assert all(len(d.m) == len(d.x) for d in diagramas)


def test_os_pontos_da_envoltoria_minima_dividem_o_texto():
    from estructo.pilares.secoes_lance import secoes_envoltoria_minima
    pontos = secoes_envoltoria_minima("ELU1", 1000.0, 30.0, 20.0, 8)
    assert len(pontos) == 8 and len({id(s.porque) for s in pontos}) == 1


def test_a_etapa_nao_fica_na_memoria_da_segunda_ordem(modelo):
    p, e, _r = modelo
    marca = object()
    pm._SEGUNDA_ORDEM[0] = marca
    try:
        ec.uma_etapa(p, e, e.pre_moldado.etapas[0])
        assert pm._SEGUNDA_ORDEM[0] is marca
    finally:
        pm._SEGUNDA_ORDEM[0] = None
