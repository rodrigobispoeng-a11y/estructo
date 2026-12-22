"""PG.35 (11/12/2026): γz e FAVt sem somar a grelha inteira a cada combinação e com a memória de cada caso pega uma vez
por combinação. Oráculo: as contas de antes (`combinar(...).deslocamentos` e `deslocamento_combinado`), comparadas bit
a bit em todos os nós e em estações de todas as barras do pórtico."""
from __future__ import annotations

import pytest

# AT.3 (D-2242): oráculos com o desaprumo no pórtico (padrão de antes da troca ao TQS)
pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240")


def _portico():
    from test_fatia_laje import caso

    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    snap, resultados, combs, _av = pm.portico_resolvido(proj, ed)[:4]
    return snap, resultados, combs


def _hex(v):
    return tuple(x.hex() for x in v) if isinstance(v, tuple) else v


def test_deslocamentos_nodais_iguais_a_combinar():
    from estructo.analitico import combinacoes as cm
    _snap, resultados, combs = _portico()
    for c in combs:
        rc = cm.combinar(resultados, c)
        de, avisos = cm.deslocamentos_nodais(resultados, c)
        assert avisos == rc.avisos
        assert {n: _hex(de(n)) for n in rc.deslocamentos} == {n: _hex(v) for n, v in rc.deslocamentos.items()}
        with pytest.raises(KeyError):
            de("NO-QUE-NAO-EXISTE")


@pytest.mark.parametrize("guardados", [True, False])
def test_deslocador_igual_ao_deslocamento_combinado(guardados):
    import contextlib

    from estructo.analitico import combinacoes as cm
    snap, resultados, combs = _portico()
    estacoes = []
    for b in snap.barras:
        if b.tipo == "elo_rigido":
            continue
        L = cm._comprimento(snap, b)
        estacoes += [(b.id, x, lado) for x in (0.0, -0.0, L / 3, L / 2, L) for lado in ("esq", "dir")]

    def um(f, *a):
        try:
            return _hex(f(*a))
        except ValueError as erro:
            return str(erro)
    with cm.deslocamentos_guardados() if guardados else contextlib.nullcontext():
        for c in combs[:6]:
            em = cm.deslocador(snap, resultados, c)
            rapido = [um(em, *e) for e in estacoes]
            antes = [um(cm.deslocamento_combinado, snap, resultados, c, cm.Estacao(*e)) for e in estacoes]
            assert rapido == antes
            assert any(isinstance(x, tuple) for x in rapido)


def test_segunda_ordem_global_igual_a_de_antes(monkeypatch):
    """O γz de todas as combinações é o mesmo, bit a bit, da conta de antes (grelha inteira somada pelo `combinar`,
    `deslocamento_combinado` estação a estação e as pontas refeitas a cada chamada)."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import desaprumo as dp
    snap, resultados, combs = _portico()
    novo = dp.segunda_ordem_global(snap, resultados, combs)

    def nodais_de_antes(res, c):
        rc = cm.combinar(res, c)
        return rc.deslocamentos.__getitem__, rc.avisos

    def deslocador_de_antes(sn, res, c):
        return lambda barra, x, lado: cm.deslocamento_combinado(sn, res, c, cm.Estacao(barra, x, lado))
    monkeypatch.setattr(cm, "deslocamentos_nodais", nodais_de_antes)
    monkeypatch.setattr(cm, "deslocador", deslocador_de_antes)
    snap.__dict__.pop("_geometria_gz", None)
    antes = dp.segunda_ordem_global(snap, resultados, combs)
    assert repr(novo) == repr(antes)
    assert any(g.valor is not None for g in novo[0])
