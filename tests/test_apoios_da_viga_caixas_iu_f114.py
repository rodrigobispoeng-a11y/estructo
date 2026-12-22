"""IU.F114 (15/12/2026): `impossivel_dimensionar.apoios_da_viga` tira pela caixa os pilares longe do eixo antes do
polígono do shapely. Oráculo: a conta de antes (todos os pilares pelo shapely), reproduzida aqui, para toda viga de
todos os pavimentos dos dois edifícios de exemplo, e para vigas sorteadas que passam rente e por dentro dos pilares."""
from __future__ import annotations

import random
from pathlib import Path

import pytest

from estructo.aplicacoes import impossivel_dimensionar as imp

EXEMPLOS = sorted((Path(__file__).resolve().parents[1] / "exemplos").glob("*.estr"))


def _antes(edificio, pavimento_id, viga):
    from shapely.geometry import LineString, Polygon
    from estructo.modelo.blocos import secao_do_pilar
    pts = [tuple(map(float, p)) for p in getattr(viga, "pontos", []) or []]
    if edificio is None or len(pts) < 2:
        return []
    eixo = LineString(pts)
    saida = []
    for p in edificio.pilares:
        if not any(getattr(ln, "pavimento_id", None) == pavimento_id for ln in p.lances):
            continue
        try:
            secao = Polygon(secao_do_pilar(edificio, p, pavimento_id))
        except (ValueError, KeyError, IndexError, TypeError):
            continue
        if not secao.is_valid or not eixo.intersects(secao):
            continue
        trecho = eixo.intersection(secao)
        if trecho.is_empty or trecho.length <= 1e-6:
            continue
        ss = [eixo.project(q) for q in imp._pontos(trecho)]
        saida.append((min(ss), max(ss), p.nome))
    return sorted(saida)


@pytest.mark.parametrize("caminho", EXEMPLOS, ids=lambda c: c.stem)
def test_igual_a_conta_de_antes(caminho):
    from types import SimpleNamespace
    from estructo.modelo import arquivo
    from estructo.modelo.blocos import secao_do_pilar
    ed = arquivo.abrir(str(caminho)).edificios[0]
    rnd = random.Random(5)
    n = 0
    for pav in ed.pavimentos:
        for v in pav.vigas:
            assert imp.apoios_da_viga(ed, pav.id, v) == _antes(ed, pav.id, v)
            n += 1
        secoes = [secao_do_pilar(ed, p, pav.id) for p in ed.pilares
                  if any(getattr(ln, "pavimento_id", None) == pav.id for ln in p.lances)]
        for s in secoes[:20]:
            xs, ys = [q[0] for q in s], [q[1] for q in s]
            for _ in range(5):       # rente à face, pela face e atravessando
                y = rnd.choice([min(ys), max(ys), (min(ys) + max(ys)) / 2, max(ys) + 1e-7])
                v = SimpleNamespace(pontos=[(min(xs) - rnd.choice([0.0, 0.5, 2.0]), y),
                                            (max(xs) + rnd.choice([0.0, 1.0]), y)])
                assert imp.apoios_da_viga(ed, pav.id, v) == _antes(ed, pav.id, v)
                n += 1
    assert n > 10


def test_memoria_dos_vaos_numa_acao(monkeypatch):
    """Dentro de `trechos_viga.memoria()` os vãos de cada viga saem da conta uma vez (e iguais); fora, sempre a conta;
    a viga com o eixo mudado no meio não volta com os vãos velhos."""
    from estructo.modelo import arquivo, trechos_viga as tv
    ed = arquivo.abrir(str(EXEMPLOS[0])).edificios[0]
    vigas = [v for p in ed.pavimentos for v in p.vigas][:6]
    certos = [tv.vaos_da_viga(ed, v) for v in vigas]
    contas = []
    original = tv._cortes_dos_vaos
    monkeypatch.setattr(tv, "_cortes_dos_vaos", lambda e, v: (contas.append(v.id), original(e, v))[1])
    with tv.memoria():
        with tv.memoria():                            # aninhado: a mesma memória
            for _ in range(3):
                assert [tv.vaos_da_viga(ed, v) for v in vigas] == certos
        assert len(contas) == len(vigas)
        v = vigas[0]
        antes = list(v.pontos)
        v.pontos = [antes[0], ((antes[0][0] + antes[-1][0]) / 2, (antes[0][1] + antes[-1][1]) / 2)]
        try:
            assert tv.vaos_da_viga(ed, v) == original_vaos(ed, v, original)
        finally:
            v.pontos = antes
    assert tv._MEMORIA is None
    contas.clear()
    tv.vaos_da_viga(ed, vigas[0])
    tv.vaos_da_viga(ed, vigas[0])
    assert len(contas) == 2


def original_vaos(ed, v, conta):
    c = conta(ed, v)
    return list(zip(c, c[1:]))
