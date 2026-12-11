"""PG.39 (11/12/2026, P4 do ranking): os casos da grelha de cima (pilar que nasce em viga, D-995) vêm do
`grelha.resolvido`: no global (dentro de `mesas_guardadas()`), os já resolvidos; fora dele, a mesma conta. Oráculo: a
grelha do piso resolvida fora do bloco (a conta de antes, `cm.resolver_casos` da grelha de cima), comparada inteira."""
from __future__ import annotations

from tests.test_pilar_nascendo_carga import _caso


def test_grelha_do_piso_igual_dentro_e_fora_do_global(monkeypatch):
    from estructo.analitico import grelha
    from estructo.analitico.solver import snapshot as ss
    from estructo.vigas import processamento as pv
    proj, ed, piso, cob, _p3, _va, _vb = _caso()
    fora = pv.resolver_grelha(proj, ed, piso.id, 1)
    original, chamadas = ss.resolver_snapshot, []
    monkeypatch.setattr(ss, "resolver_snapshot", lambda snap, caso, **kw: chamadas.append(snap.hash) or
                        original(snap, caso, **kw))
    with grelha.mesas_guardadas():
        de_cima = pv.resolver_grelha(proj, ed, cob.id, 1)          # a planta de cima, como no global
        n = len(chamadas)
        dentro = pv.resolver_grelha(proj, ed, piso.id, 1)
        assert de_cima.snapshot.hash not in chamadas[n:]           # os casos dela não se resolvem de novo
    assert dentro.snapshot == fora.snapshot
    assert repr(dentro.resultados) == repr(fora.resultados)
