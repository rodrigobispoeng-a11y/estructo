"""RR.8 (15/12/2026, OBRA-3): no global com processos, a planta com pilar nascendo em viga refaz a grelha com o pórtico
(S.13c) e só então calcula as protendidas; a 1ª conta delas, jogada fora, saiu (OBRA-3: 3,7 + 4,9 s no processo
principal; vigas, protensão e documentos iguais aos da main, conferidos na obra inteira).

Oráculo: a planta do pilar nascendo recebe o cálculo das protendidas uma vez, na grelha que fica no resultado (a
refeita, com a normal do pórtico: 40,0 kN no caso isostático do teste S.13c); se a planta não refizer, ela o recebe
na grelha que ficou, como antes."""
from concurrent.futures import Future

from test_pilar_nascendo_normal_s13c import _caso, _carga_no_piso

import pytest


def _espiao(monkeypatch):
    from estructo.protensao import processamento as ppr
    original, chamadas = ppr.processar_protendidas, []

    def contar(projeto, edificio, proc, *a, **k):
        chamadas.append((proc.pavimento_id, id(proc)))
        return original(projeto, edificio, proc, *a, **k)
    monkeypatch.setattr(ppr, "processar_protendidas", contar)
    return chamadas


def test_planta_refeita_calcula_as_protendidas_uma_vez(monkeypatch):
    from estructo import execucao_global as eg
    chamadas = _espiao(monkeypatch)
    proj, ed, piso, p3 = _caso()
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=2)
    assert _carga_no_piso(r.vigas[piso.id], p3, "Permanente") == pytest.approx(40.0, abs=1e-3)
    do_piso = [c for c in chamadas if c[0] == piso.id]
    assert do_piso == [(piso.id, id(r.vigas[piso.id]))]
    outras = {c[0] for c in chamadas} - {piso.id}
    assert outras == {pid for pid in r.vigas if pid != piso.id}        # as demais, como antes, uma vez cada


def test_planta_que_nao_refaz_calcula_na_grelha_que_ficou(monkeypatch):
    from estructo import execucao_global as eg
    chamadas = _espiao(monkeypatch)

    def falha(ex, projeto, edificio, portico, refazer, trocar, vigas, grelhas, checar, arquivo=None):
        saida = {}
        for pid in refazer:
            f = Future()
            f.set_exception(RuntimeError("não refez"))
            saida[pid] = f
        return saida
    monkeypatch.setattr(eg, "_vigas_com_portico_em_paralelo", falha)
    proj, ed, piso, _p3 = _caso()
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=2)
    assert "não refez" in r.erros_vigas[piso.id]
    assert [c for c in chamadas if c[0] == piso.id] == [(piso.id, id(r.vigas[piso.id]))]
