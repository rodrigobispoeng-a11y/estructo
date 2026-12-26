"""RR.18 (15/12/2026, OBRA-7): no global com processos (3 ou mais) e o pórtico a caminho, a planta com pilar que nasce
em viga não faz a 1ª conta (a grelha com a carga do pilar pela descida das grelhas de cima, D-995), que se jogava fora
quando ela se refaz com a normal do pórtico (S.13c). OBRA-7: ~900 s de processador nos processos de trabalho.

Oráculos (caso isostático do teste S.13c, à mão: a VB leva 10 kN/m em 4 m ao P3, que nasce na VA → 40,0 kN):
- a planta fica com a grelha refeita pelo pórtico (40,0 kN, sem o aviso K4-NASCENDO-DESCIDA da descida), como antes;
- a 1ª rodada dos processos não leva a planta; as plantas ficam na ordem do edifício;
- se a refeita falhar, a planta faz a 1ª conta (descida, com o aviso) e fica com o erro da refeita, como antes."""
from concurrent.futures import Future

import pytest

from test_pilar_nascendo_normal_s13c import _caso, _carga_no_piso


def _espiar_plantas(monkeypatch):
    from estructo import execucao_global as eg
    original, rodadas = eg._grelhas_em_paralelo, []

    def espiao(executor, edificio, pavs, *a, **k):
        rodadas.append([p.id for p in pavs])
        return original(executor, edificio, pavs, *a, **k)
    monkeypatch.setattr(eg, "_grelhas_em_paralelo", espiao)
    return rodadas


def _codigos(proc):
    return {d.codigo for d in proc.snapshot.diagnosticos}


def test_planta_com_pilar_nascendo_so_pelo_portico(monkeypatch):
    from estructo import execucao_global as eg
    rodadas = _espiar_plantas(monkeypatch)
    proj, ed, piso, p3 = _caso()
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    assert not r.erros_vigas and not r.erros
    assert rodadas and piso.id not in rodadas[0] and len(rodadas) == 1
    proc = r.vigas[piso.id]
    assert _carga_no_piso(proc, p3, "Permanente") == pytest.approx(40.0, abs=1e-3)
    assert "K4-NASCENDO" in _codigos(proc) and "K4-NASCENDO-DESCIDA" not in _codigos(proc)
    assert list(r.vigas) == [p.id for p in ed.pavimentos if p.vigas]


def test_refeita_que_falha_faz_a_primeira_conta(monkeypatch):
    from estructo import execucao_global as eg
    rodadas = _espiar_plantas(monkeypatch)

    def falha(ex, projeto, edificio, portico, refazer, trocar, vigas, grelhas, checar, arquivo=None):
        saida = {}
        for pid in refazer:
            f = Future()
            f.set_exception(RuntimeError("não refez"))
            saida[pid] = f
        for pid in trocar:
            f = Future()
            f.set_result(vigas[pid].vigas)
            saida[pid] = f
        return saida
    monkeypatch.setattr(eg, "_vigas_com_portico_em_paralelo", falha)
    proj, ed, piso, p3 = _caso()
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=3)
    assert "não refez" in r.erros_vigas[piso.id]
    assert rodadas[-1] == [piso.id]
    proc = r.vigas[piso.id]
    assert "K4-NASCENDO-DESCIDA" in _codigos(proc)
    assert _carga_no_piso(proc, p3, "Permanente") == pytest.approx(40.0, abs=1e-3)
    assert list(r.vigas) == [p.id for p in ed.pavimentos if p.vigas]
