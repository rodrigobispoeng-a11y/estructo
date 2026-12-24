"""PG.75 (24/12/2026): com o pórtico fora do processo principal nos pilares (PG.63), o passo do radier recebia o pórtico vazio e resolvia outro
(OBRA-7: 601 s e o pico de memória do global). Oráculo: o mesmo global com o pórtico na memória."""
import copy

import pytest
from test_pilares_sem_o_portico_pg63 import sem_memoria_em_disco  # noqa: F401 (fixture)

from estructo import execucao_global as eg
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes import radier as ra
from tools.bench import capturar_radier as cap

GRUPOS = ("formas", "grelhas", "portico", "vigas", "pilares", "fundacoes")


def _global(monkeypatch, caso, soltar: bool):
    """(resultado, quem pediu para resolver o pórtico neste processo, quantas vezes ele voltou do arquivo dos pilares ao fim do radier)."""
    pedidos, voltas, ate = [], [], {}
    resolver, ler = pm.portico_resolvido, eg._portico_do_arquivo

    def resolver_(projeto, edificio, quem="pilares", *a, **k):
        pedidos.append(quem)
        return resolver(projeto, edificio, quem, *a, **k)

    def ler_(*a, **k):
        voltas.append(1)
        return ler(*a, **k)

    def aviso(a):
        if a.estado in ("ok", "erro"):
            ate[a.passo] = len(voltas)
    proj = copy.deepcopy(caso)
    with monkeypatch.context() as m:
        m.setattr(eg, "_soltar_portico", lambda portico, arquivo: soltar and portico is not None and bool(arquivo))
        m.setattr(pm, "portico_resolvido", resolver_)
        m.setattr(eg, "_portico_do_arquivo", ler_)
        r = eg.executar(proj, proj.edificios[0], GRUPOS, aviso, processos=2)
    return r, pedidos, ate[eg.RADIER] - ate[eg.PILARES]


@pytest.mark.usefixtures("sem_memoria_em_disco")
@pytest.mark.parametrize("modelo,estacas", [("VI", False), ("VI", True), ("IV", False)])
def test_radier_igual_com_o_portico_fora_da_memoria(monkeypatch, modelo, estacas):
    caso = cap.projeto(estacas=estacas)                                             # os ids são novos a cada chamada: o mesmo caso nas duas rodadas
    caso.edificios[0].modelo_estrutural = modelo
    fica, _p, _v = _global(monkeypatch, caso, False)
    sai, pedidos, voltas = _global(monkeypatch, caso, True)
    assert not fica.erros and not sai.erros
    assert pedidos == []                                             # o pórtico não se resolve de novo no processo principal
    assert sai.pilares.portico[0].hash == fica.pilares.portico[0].hash
    assert fica.radiers.radiers and repr(sai.radiers) == repr(fica.radiers)
    assert voltas == 0                                               # nem o relê do arquivo só para o radier


@pytest.mark.usefixtures("sem_memoria_em_disco")
def test_radier_que_falha_mostra_o_erro_no_passo_dele_com_o_portico_de_volta(monkeypatch):
    recebidos = []

    def falhar(_projeto, _edificio, portico=None):
        recebidos.append(portico is not None)
        raise RuntimeError("radier sem conta")
    monkeypatch.setattr(ra, "processar", falhar)
    r, pedidos, voltas = _global(monkeypatch, cap.projeto(), True)
    assert r.erros == {eg.RADIER: "radier sem conta"} and recebidos == [True, True] and pedidos == [] and voltas == 1
    assert r.pilares is not None and r.pilares.portico[0] is not None
