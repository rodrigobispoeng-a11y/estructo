"""RR.39 (17/12/2026, OBRA-7 com o pórtico que não monta): a planta com pilar que nasce em viga que faz a 1ª conta (a
descida das grelhas de cima, D-995) depois do pórtico recebe prontas, além da dela (PG.23), as grelhas de cima que a
descida carrega (`_grelhas_de_cima`), já resolvidas na transferência; antes, cada processo as gerava, carregava e
resolvia de novo (~130 s por planta na OBRA-7).

Oráculos: o caso isostático do teste S.13c (à mão: a VB leva 10 kN/m em 4 m ao P3, que nasce na VA → 40,0 kN, pela
descida com o aviso K4-NASCENDO-DESCIDA, como no RR.18); e o mesmo global sem as grelhas de cima entregues (como antes),
com as vigas iguais."""
import pytest

from test_global_rapido_pg23 import _texto
from test_pilar_nascendo_normal_s13c import _caso, _carga_no_piso
from test_rr18_nascendo_sem_primeira import _codigos


def test_grelhas_de_cima_da_planta():
    from estructo import execucao_global as eg
    _proj, ed, piso, _p3 = _caso()
    de_cima = eg._grelhas_de_cima(ed, piso.id)
    assert de_cima and all(n == 0 and pid != piso.id for pid, _k, n in de_cima)
    outras = [p for p in ed.pavimentos if p.id != piso.id]
    assert all(eg._grelhas_de_cima(ed, p.id) == [] for p in outras)


def test_planta_com_as_grelhas_de_cima_entregues_igual_a_de_antes(monkeypatch):
    """`_pavimento_no_processo` com a grelha de cima entregue (resolvida em outro contexto, como na transferência):
    a descida não gera a grelha de cima de novo, e a planta sai igual à que gera tudo (como antes)."""
    from estructo import execucao_global as eg
    from estructo.analitico import grelha
    from estructo.vigas import processamento as pv
    proj, ed, piso, p3 = _caso()
    monkeypatch.setattr(pv, "_PROJETO_DO_PROCESSO", proj)
    (cima, k, nivel), = eg._grelhas_de_cima(ed, piso.id)
    with grelha.mesas_guardadas():
        pronta = grelha.resolver_grelha_completa(proj, ed, cima, k, nivel)
    antes = eg._pavimento_no_processo(ed.id, piso.id)
    geradas = []
    gerar = grelha.gerar
    monkeypatch.setattr(grelha, "gerar", lambda pj, e, pid, *a, **kw: geradas.append(pid) or gerar(pj, e, pid, *a, **kw))
    com = eg._pavimento_no_processo(ed.id, piso.id, None, ((cima, k, nivel) + tuple(pronta),))
    assert cima not in geradas and piso.id in geradas
    assert "K4-NASCENDO-DESCIDA" in _codigos(com)
    assert _carga_no_piso(com, p3, "Permanente") == pytest.approx(40.0, abs=1e-3)
    assert _texto(com.snapshot) == _texto(antes.snapshot)
    assert _texto(com.vigas) == _texto(antes.vigas) and _texto(com.resultados) == _texto(antes.resultados)


def test_planta_espera_as_grelhas_de_cima():
    """`_planta_depois_da_grelha` só manda a planta quando a dela e as de cima terminam, e manda as de cima prontas
    (a que falhou fica de fora: a planta a refaz, como antes)."""
    from concurrent.futures import Future

    from estructo import execucao_global as eg
    mandadas = []

    class _Executor:
        def submit(self, fn, *args):
            mandadas.append(args)
            f = Future()
            f.set_result("feito")
            return f
    dela, cima, falha = Future(), Future(), Future()
    externo = eg._planta_depois_da_grelha(_Executor(), "E", "P", dela, {("C", 1, 0): cima, ("D", 1, 0): falha})
    dela.set_result(("g", {"a": 1}))
    falha.set_exception(RuntimeError("não monta"))
    assert not mandadas
    cima.set_result(("gc", {"b": 2}))
    assert mandadas == [("E", "P", ("g", {"a": 1}), (("C", 1, 0, "gc", {"b": 2}),))]
    assert externo.result() == "feito"
