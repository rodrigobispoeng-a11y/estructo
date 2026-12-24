"""PG.60 (24/12/2026): os casos do mesmo modelo com a estrutura montada uma vez (`solver.casos`). Oráculo: o
`resolver_snapshot` de cada caso, que monta tudo de novo; os números têm de sair iguais bit a bit."""
import struct
from dataclasses import fields, replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.analitico.solver import tabela
from estructo.analitico.solver.casos import ResolvedorDeCasos


@pytest.fixture(scope="module")
def portico():
    """Pórtico com transição (vigas com P1, pilares, offsets), mais um caso com todo tipo de carga, barras com GL liberado
    e o hiperestático no mesmo conjunto."""
    from estructo.analitico import grelha
    from estructo.aplicacoes import pilares_do_modelo as pm
    from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao
    proj, ed, *_ = _transicao()
    with grelha.mesas_guardadas():
        snap = pm.portico_resolvido(proj, ed, extras=False)[0]
    vigas = [b for b in snap.barras if b.tipo != "elo_rigido" and not b.offset_i and not b.mola_i and not b.mola_j]
    vert = snap.casos[0].conjunto_id
    novos, conc, eng, nod = [], [], [], []
    for k, b in enumerate(vigas[:12]):
        L = ss._comprimento(snap, b, {o.id: o for o in snap.offsets})
        novos.append(ct.CargaBarra(f"t{k}", "Todas", b.id, (0.3 * k, -0.7, -3.1 - k), (), (0.1 * L, 0.63 * L)))
        novos.append(ct.CargaBarra(f"u{k}", "Todas", b.id, (0.0, 1.0 / 3.0, -0.9), ()))
        conc.append(ct.CargaConcentrada(f"c{k}", "Todas", b.id, 0.37 * L, (1.1, 0.2, -7.7), (0.3, -0.1, 0.9), ()))
        eng.append(ct.EngastamentoBarra(f"e{k}", "Todas", b.id, (0.4, 1.7, -0.2), ()))
        nod.append(ct.CargaNodal(f"n{k}", "Todas", b.no_i, (2.0, -1.0, 0.5), (0.1, 0.2, 0.3), ()))
        nod.append(ct.CargaNodal(f"h{k}", "Lateral", b.no_i, (3.0, 0.7 * k, 0.0), (0.0, 0.0, 0.0), ()))
    soltas = {b.id for b in vigas[3:9]}
    barras = tuple(replace(b, liberacoes_j=(False, False, False, False, True, True)) if b.id in soltas else b
                   for b in snap.barras)
    return ct.com_hash(replace(snap, barras=barras, casos=(*snap.casos, ct.CasoAnalise("Todas", vert, "teste"),
                                                           ct.CasoAnalise("Vazio", vert, "sem carga"),
                                                           ct.CasoAnalise("Lateral", "ELU_horizontal", "outra rigidez")),
                               cargas=(*snap.cargas, *novos), cargas_concentradas=(*snap.cargas_concentradas, *conc),
                               engastamentos=(*snap.engastamentos, *eng), cargas_nodais=(*snap.cargas_nodais, *nod)))


def _bits(v):
    if isinstance(v, (tuple, list)):
        return tuple(_bits(x) for x in v)
    if hasattr(v, "items"):
        return [(k, _bits(x)) for k, x in v.items()]
    return (type(v).__name__, struct.pack("<d", v)) if isinstance(v, float) else v


def _iguais(a, b):
    for f in fields(ss.ResultadoSnapshot):
        x, y = getattr(a, f.name), getattr(b, f.name)
        assert type(x) is type(y) and _bits(x) == _bits(y), (a.caso, f.name)


@pytest.mark.parametrize("minimo_da_tabela", (2, 64))
def test_todos_os_casos_iguais_bit_a_bit(portico, monkeypatch, minimo_da_tabela):
    monkeypatch.setattr(tabela, "MINIMO", minimo_da_tabela)
    casos = [c.id for c in portico.casos]
    esperado = {c: ss.resolver_snapshot(portico, c) for c in casos}
    assert len({r.conjunto for r in esperado.values()}) == 2
    montados = []
    original = ss._montar
    monkeypatch.setattr(ss, "_montar", lambda s, c, *a, **kw: montados.append(c) or original(s, c, *a, **kw))
    resolver = ResolvedorDeCasos(minimo=0)
    for c in casos:
        _iguais(resolver(portico, c), esperado[c])
    seguidos = [r.conjunto for r in esperado.values()]
    assert len(montados) == 1 + sum(a != b for a, b in zip(seguidos, seguidos[1:]))      # uma vez por conjunto


def test_todas_as_cargas_com_eixos_principais(portico):
    """Seção com Iyz (L): os esforços giram dos eixos principais aos locais."""
    usadas = {b.secao_id for b in portico.barras if b.origem[0].motivo == "lance_pilar"}
    assert usadas
    snap = ct.com_hash(replace(portico, secoes=tuple(
        replace(s, iyz=0.3 * min(s.iy, s.iz)) if s.id in usadas else s for s in portico.secoes)))
    m = ss._montar(snap, "Todas", ss.m6118.AGREGADO_PADRAO)
    assert m.girados
    resolver = ResolvedorDeCasos(minimo=0)
    for c in ("Vazio", "Todas", snap.casos[0].id):
        _iguais(resolver(snap, c), ss.resolver_snapshot(snap, c))


def test_carga_recusada_sai_pela_tabela_de_capacidades(portico):
    b = next(b for b in portico.barras if b.tipo != "elo_rigido")
    ruim = replace(portico, cargas=(*portico.cargas, ct.CargaBarra("r", "Vazio", b.id, (0.0, 0.0, -1.0), (), (0.0, 99.0))))
    resolver = ResolvedorDeCasos(minimo=0)
    _iguais(resolver(ruim, "Todas"), ss.resolver_snapshot(ruim, "Todas"))
    with pytest.raises(ss.Bloqueado) as erro:
        resolver(ruim, "Vazio")
    assert erro.value.diagnosticos[0].codigo == "S2-CARGA"


def test_mecanismo_localizado_como_antes(portico):
    solto = replace(portico, vinculos=())
    with pytest.raises(nu.Mecanismo) as a:
        ss.resolver_snapshot(solto, "Todas")
    with pytest.raises(ss.MecanismoLocalizado) as b:
        ResolvedorDeCasos(minimo=0)(solto, "Todas")
    assert str(a.value) == str(b.value) and a.value.gls == b.value.gls


def test_deformacao_imposta_so_no_caso_dela(portico):
    """TR.1: o caso com deformação imposta (temperatura, retração) sai como no `resolver_snapshot`, e os outros não a veem."""
    vigas = [b for b in portico.barras if b.tipo != "elo_rigido"][:8]
    quente = ct.com_hash(replace(portico, deformacoes_impostas=tuple(
        ct.DeformacaoImposta(f"d{k}", "Vazio", b.id, 1.5e-4, (0.0, 2e-4, 0.0), ()) for k, b in enumerate(vigas))))
    resolver = ResolvedorDeCasos(minimo=0)
    for c in ("Todas", "Vazio", "Lateral", "Todas"):
        _iguais(resolver(quente, c), ss.resolver_snapshot(quente, c))
    assert _bits(resolver(quente, "Vazio").deslocamentos) != _bits(resolver(portico, "Vazio").deslocamentos)
