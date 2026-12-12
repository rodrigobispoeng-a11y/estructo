"""PG.36 (11/12/2026): dentro de `mesas_guardadas()` (o processamento global) o hash do edifício que vai nos snapshots
da grelha e do pórtico sai uma vez por edifício, critérios e norma. Oráculo: `revisoes.calcular_hash` chamado de novo
(o valor de antes), comparado em cada geração; mudar um critério (até só o id dele) ou a norma refaz o hash."""
from __future__ import annotations

from dataclasses import replace

from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _caso, _gerar


def test_hash_guardado_igual_ao_calculado(monkeypatch):
    from estructo.analitico import grelha, portico
    from estructo.modelo import revisoes
    proj, ed, cob, _laje = _caso()
    original, chamadas = revisoes.calcular_hash, []
    monkeypatch.setattr(revisoes, "calcular_hash", lambda p, e: chamadas.append(1) or original(p, e))
    with grelha.mesas_guardadas():
        a = _gerar(proj, ed, cob)
        n = len(chamadas)
        b = _gerar(proj, ed, cob)
        pa = portico.gerar(proj, ed)
        assert len(chamadas) == n                    # nem a grelha nem o pórtico refazem o hash
        assert a == b and pa == portico.gerar(proj, ed)
        assert a.hash_origem == pa.hash_origem == original(proj, ed)
        assert grelha.hash_do_modelo(proj, ed) == original(proj, ed)
        proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
        assert grelha.hash_do_modelo(proj, ed) == original(proj, ed)
        proj.criterios[-1] = replace(proj.criterios[-1], id="OUTRO-ID")      # o id entra no hash
        assert grelha.hash_do_modelo(proj, ed) == original(proj, ed)
    fora = _gerar(proj, ed, cob)
    assert grelha.hash_do_modelo(proj, ed) == original(proj, ed) == fora.hash_origem


def test_snapshot_igual_ao_de_fora_do_bloco():
    from estructo.analitico import grelha, portico
    proj, ed, cob, _laje = _caso()
    fora_g, fora_p = _gerar(proj, ed, cob), portico.gerar(proj, ed)
    with grelha.mesas_guardadas():
        dentro_g, dentro_p = _gerar(proj, ed, cob), portico.gerar(proj, ed)
    assert dentro_g == fora_g and dentro_p == fora_p
