"""IU.F10 (05/12/2026, interface fluida): o visualizador de esforços reaproveita o pórtico. Otimização que não muda
nenhum valor; oráculo de cada teste: a conta direta de antes (`portico_resolvido` completo), feita no próprio teste.

- `portico_resolvido(extras=False)` devolve a mesma tupla (snapshot, resultados, combinações, avisos), só sem o
  enrijecido e o VTN;
- o pórtico fica guardado pela chave do conteúdo do modelo: a mesma chave sem mudança, outra com qualquer mudança de
  cálculo (critério, material, elemento), a mesma com mudança só de desenho (título movido no grip, D-16);
- o global guarda o pórtico que resolveu e o visualizador abre com ele, sem resolver de novo.
"""
import copy
import pickle

import pytest


def _caso():
    from test_fatia_laje import caso                # planta com laje sobre vigas e pilares (fatia de lajes)
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    return proj, ed


@pytest.fixture(autouse=True)
def _limpo():
    from estructo import execucao_global as eg
    eg.esquecer_porticos()
    yield
    eg.esquecer_porticos()


def _mesmos_valores(a, b) -> None:
    assert a[0] == b[0]
    assert pickle.dumps(a[1]) == pickle.dumps(b[1])           # resultados dos casos bit a bit
    assert pickle.dumps(a[2]) == pickle.dumps(b[2])           # combinações
    assert list(a[3]) == list(b[3])


def test_sem_extras_mesma_tupla():
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _caso()
    completo = pm.portico_resolvido(proj, ed, "visualizador")
    leve = pm.portico_resolvido(proj, ed, "visualizador", extras=False)
    _mesmos_valores(completo, leve)
    assert leve.enrijecido is None and leve.vtn is None


def test_consulta_serial_igual_e_guardada(monkeypatch):
    from estructo import execucao_global as eg
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _caso()
    oraculo = pm.portico_resolvido(proj, ed, "visualizador")
    primeira = eg.portico_para_consulta(proj, ed, "visualizador", processos=1)
    _mesmos_valores(oraculo, primeira)
    monkeypatch.setattr(pm, "portico_resolvido", lambda *a, **k: pytest.fail("resolveu de novo"))
    assert eg.portico_para_consulta(proj, ed, "visualizador", processos=1) is primeira


def test_chave_muda_com_calculo_e_nao_com_desenho():
    from estructo import execucao_global as eg
    from estructo.modelo import Criterio, Material
    proj, ed = _caso()
    base = eg.chave_do_portico(proj, ed)
    assert base is not None and base == eg.chave_do_portico(proj, ed)

    p2 = copy.deepcopy(proj)                                  # só desenho: título da viga movido (D-16)
    v = next(v for pav in p2.edificios[0].pavimentos for v in pav.vigas)
    v.deslocamento_titulo = (0.3, 0.2)
    assert eg.chave_do_portico(p2, p2.edificios[0]) == base

    p3 = copy.deepcopy(proj)                                  # elemento: seção da viga
    v = next(v for pav in p3.edificios[0].pavimentos for v in pav.vigas)
    v.h = v.h + 0.05
    assert eg.chave_do_portico(p3, p3.edificios[0]) != base

    p4 = copy.deepcopy(proj)                                  # critério do projeto
    p4.criterios.append(Criterio(chave="portico_vtn", valor=False))
    assert eg.chave_do_portico(p4, p4.edificios[0]) != base

    p5 = copy.deepcopy(proj)                                  # dado do projeto fora do edifício (material)
    p5.materiais.append(Material(nome="C99", resistencia=99.0))
    assert eg.chave_do_portico(p5, p5.edificios[0]) != base


def test_guarda_no_maximo_dois():
    from estructo import execucao_global as eg
    for k in range(4):
        eg.guardar_portico(f"k{k}", (k,))
    assert list(eg._PORTICOS) == ["k2", "k3"]
    eg.guardar_portico(None, (9,))
    assert len(eg._PORTICOS) == 2


def test_global_guarda_e_visualizador_abre_com_ele(monkeypatch):
    from estructo import execucao_global as eg
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _caso()
    r = eg.executar(proj, ed, ("portico",))
    assert r.ok, r.erros
    guardado = eg.portico_guardado(proj, ed)
    assert guardado is not None
    _mesmos_valores(pm.portico_resolvido(proj, ed, "visualizador"), guardado)
    monkeypatch.setattr(pm, "portico_resolvido", lambda *a, **k: pytest.fail("resolveu de novo"))
    assert eg.portico_para_consulta(proj, ed, "visualizador", processos=1) is guardado
