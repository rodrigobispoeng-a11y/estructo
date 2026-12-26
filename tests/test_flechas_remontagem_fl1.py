"""FL.1 (15/12/2026, desempenho das flechas do processamento global): a grelha não linear monta o problema uma vez por
etapa e, a cada iteração, refaz só os elementos das barras com o fator de Iy mudado (`ResolucaoComTrocas`); o My das
estações sai das parcelas guardadas (`_termos_my`). Sem oráculo novo: o resultado tem de ser o MESMO, bit a bit, do
caminho anterior (`resolver_snapshot` do snapshot com os fatores, `cm._no_ponto`), que segue com os oráculos dele."""
from __future__ import annotations

import random
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import els_grelha as eg
from estructo.analitico.solver import snapshot as ss
from estructo.vigas import processamento as vp
from test_fatia_laje import caso
from test_solver_snapshot import _com_carga_lateral, _pilar_isolado


def _com_fiy(b, conjunto, f):
    return replace(b, modificadores=tuple((k, (v[0], v[1] * f, v[2], v[3]) if k == conjunto else v)
                                          for k, v in b.modificadores))


def _inteiro(s, trocadas, caso_):
    return ss.resolver_snapshot(replace(s, barras=tuple(trocadas.get(b.id, b) for b in s.barras), hash=""), caso_)


@pytest.fixture(scope="module")
def grelha():
    proj, ed, ter, _laje = caso(lx=4.0, ly=16.0, hv=3.0, h=0.10, carga=4.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    return proj, ed, proc


def test_grelha_com_trocas_igual_ao_resolver_inteiro(grelha, monkeypatch):
    """Lajes e vigas T (com Iyz): quatro rodadas de fatores sorteados em metade das barras, cada uma igual à montagem
    inteira, e o problema montado uma vez só."""
    _proj, _ed, proc = grelha
    s = proc.snapshot
    caso_ = "Permanente"
    conjunto = next(c.conjunto_id for c in s.casos if c.id == caso_)
    montagens = []
    original = ss._montar
    monkeypatch.setattr(ss, "_montar", lambda *a, **k: montagens.append(1) or original(*a, **k))
    rc = ss.ResolucaoComTrocas(s, caso_)
    monkeypatch.setattr(ss, "_montar", original)
    sorteio = random.Random(15)
    trocadas = {}
    secoes = {x.id: x for x in s.secoes}
    assert any(ss._com_iyz(secoes[b.secao_id]) for b in s.barras)        # a viga T (Iyz, sem girar) entra no teste
    monkeypatch.setattr(ss, "_montar", lambda *a, **k: montagens.append(1) or original(*a, **k))
    for _rodada in range(4):
        for b in sorteio.sample(list(s.barras), len(s.barras) // 2):
            trocadas[b.id] = _com_fiy(b, conjunto, sorteio.uniform(0.2, 1.0))
        com_trocas = rc.resolver(dict(trocadas))
        monkeypatch.setattr(ss, "_montar", original)
        inteiro = _inteiro(s, trocadas, caso_)
        monkeypatch.setattr(ss, "_montar", lambda *a, **k: montagens.append(1) or original(*a, **k))
        assert com_trocas == inteiro
    assert len(montagens) == 1


@pytest.mark.parametrize("ponta", ["i", "j"])
def test_ligacao_p1_refeita_com_a_barra(ponta):
    """A barra que cria a ligação P1 (S.13d2) leva a área, Iz e J dela à ligação: com outro modificador, a ligação se
    refaz junto (o resultado muda com o fator e é sempre o da montagem inteira)."""
    s = _pilar_isolado()
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=0.10, inercia=0.20 * 0.60 ** 3 / 12 / 50)
    s = _com_carga_lateral(ct.com_hash(replace(s, barras=(replace(s.barras[0], **{f"mola_{ponta}": mola}),))),
                           (1.0, 2.0, 0.0))
    conjunto = next(c.conjunto_id for c in s.casos if c.id == "Lateral")
    b = s.barras[0]
    rc = ss.ResolucaoComTrocas(s, "Lateral")
    vistos = set()
    for f in (1.0, 0.5, 0.31, 0.5, 1.0):
        b2 = replace(b, modificadores=tuple((k, (v[0] * f, v[1] * f, v[2] * f, v[3] * f) if k == conjunto else v)
                                            for k, v in b.modificadores))
        r = rc.resolver({b.id: b2})
        assert r == _inteiro(s, {b.id: b2}, "Lateral")
        vistos.add(tuple(map(tuple, r.deslocamentos.values())))
    assert len(vistos) == 3


def test_my_das_parcelas_igual_ao_no_ponto():
    """`_my_no_ponto` com `_termos_my` é o `cm._no_ponto(...)[4]` bit a bit (cargas uniformes inteiras e parciais,
    concentradas antes, no ponto e depois, momentos, zeros com sinal)."""
    sorteio = random.Random(7)
    for _ in range(300):
        L = sorteio.uniform(0.2, 6.0)
        unif = tuple((a, min(a + sorteio.uniform(0.0, L), L), tuple(sorteio.uniform(-9, 9) for _k in range(3)))
                     for a in (sorteio.uniform(0.0, L) for _u in range(sorteio.randint(0, 3))))
        pont = tuple((sorteio.choice((0.0, L / 2, L, sorteio.uniform(0.0, L))),
                      tuple(sorteio.choice((-0.0, sorteio.uniform(-9, 9))) for _k in range(3)),
                      tuple(sorteio.choice((0.0, -0.0, sorteio.uniform(-9, 9))) for _k in range(3)))
                     for _p in range(sorteio.randint(0, 3)))
        f = tuple(sorteio.choice((-0.0, 0.0, sorteio.uniform(-50, 50))) for _k in range(12))
        for x, lado in ((0.0, "esq"), (L / 2, "esq"), (L, "dir")):
            esperado = cm._no_ponto(f[0:3], f[3:6], x, unif, pont, lado)[4]
            obtido = eg._my_no_ponto(f[4], f[2], x, eg._termos_my(x, unif, pont, lado))
            assert repr(obtido) == repr(esperado)


class _SemTrocas:
    """O caminho de antes: cada iteração monta o snapshot inteiro com os fatores."""

    def __init__(self, snap, caso_, guardadas=None):
        self.snap, self.caso = snap, caso_

    def resolver(self, trocadas, parcial=False):
        return _inteiro(self.snap, trocadas, self.caso)


def test_flecha_por_parcelas_igual_ao_caminho_inteiro(grelha, monkeypatch):
    proj, ed, proc = grelha
    qp = next(c for c in proc.combinacoes if c.nome == "QP1")
    from estructo.fundacoes.blocos.processamento import tipos_dos_casos
    grupos = eg.grupos_da_flecha(qp, tipos_dos_casos(proc.snapshot))
    assert sum(1 for g in grupos if g) >= 2
    com = eg.resolver_por_parcelas(proc.snapshot, qp, proj, ed, None, grupos, etapas=3)
    monkeypatch.setattr(ss, "ResolucaoComTrocas", _SemTrocas)
    sem = eg.resolver_por_parcelas(proc.snapshot, qp, proj, ed, None, grupos, etapas=3)
    for a, b in zip(com, sem):
        assert (a is None) == (b is None)
        if a is not None:
            assert a.fatores == b.fatores and a.resultado == b.resultado and a.snapshot == b.snapshot
            assert a.etapas == b.etapas and a.iteracoes == b.iteracoes


def test_trocas_com_momento_imposto_igual_ao_resolver_inteiro(monkeypatch):
    """RR.31: grelha com momento imposto nas pontas das vigas nos pilares (AT.2c, critério 0,9): a resolução com trocas
    não volta mais ao `resolver_snapshot` inteiro (montagem única) e cada rodada, inclusive trocando a barra da ponta
    com o momento imposto, é a mesma bit a bit da montagem inteira."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_grelha_momento_imposto_at2c import _momentos_nos_pilares
    _saida, s = _momentos_nos_pilares(0.9)
    impostas = [b for b in s.barras if b.momento_imposto_i or b.momento_imposto_j]
    assert impostas
    caso_ = s.casos[0].id
    conjunto = next(c.conjunto_id for c in s.casos if c.id == caso_)
    montagens = []
    original = ss._montar
    monkeypatch.setattr(ss, "_montar", lambda *a, **k: montagens.append(1) or original(*a, **k))
    rc = ss.ResolucaoComTrocas(s, caso_)
    sorteio = random.Random(31)
    trocadas = {}
    for rodada in range(4):
        escolha = sorteio.sample(list(s.barras), len(s.barras) // 2) + (impostas if rodada % 2 else [])
        for b in escolha:
            trocadas[b.id] = _com_fiy(b, conjunto, sorteio.uniform(0.2, 1.0))
        com_trocas = rc.resolver(dict(trocadas))
        monkeypatch.setattr(ss, "_montar", original)
        inteiro = _inteiro(s, trocadas, caso_)
        monkeypatch.setattr(ss, "_montar", lambda *a, **k: montagens.append(1) or original(*a, **k))
        assert com_trocas == inteiro
    assert len(montagens) == 1


def test_resultado_parcial_igual_ao_completo(grelha):
    """RR.33: o `ResultadoParcial` das iterações tem os mesmos esforços, eixos e módulos do resultado inteiro, e o
    `completo()` dele é o `ResultadoSnapshot` inteiro, bit a bit (inclusive na 1.ª chamada, que monta o problema)."""
    _proj, _ed, proc = grelha
    s = proc.snapshot
    caso_ = "Permanente"
    conjunto = next(c.conjunto_id for c in s.casos if c.id == caso_)
    rc = ss.ResolucaoComTrocas(s, caso_)
    sorteio = random.Random(33)
    trocadas = {}
    for _rodada in range(3):
        parcial = rc.resolver(dict(trocadas), parcial=True)
        inteiro = _inteiro(s, trocadas, caso_)
        assert repr(parcial.esforcos) == repr(inteiro.esforcos)
        assert parcial.eixos == inteiro.eixos and parcial.modulos == inteiro.modulos and parcial.caso == inteiro.caso
        assert repr(parcial.completo()) == repr(inteiro)
        for b in sorteio.sample(list(s.barras), len(s.barras) // 2):
            trocadas[b.id] = _com_fiy(b, conjunto, sorteio.uniform(0.2, 1.0))
