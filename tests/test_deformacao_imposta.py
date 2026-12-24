"""TR.1 (VI.12): temperatura e retração como deformação livre imposta às barras (`contrato.DeformacaoImposta`).

Oráculos à mão, independentes do código:
- barra livre: alonga α·ΔT·L sem esforço (Timoshenko e Gere, *Mecânica dos Sólidos*, efeitos térmicos);
- barra presa nas pontas: N = −E·A·α·ΔT; com gradiente ΔT entre as faces afastadas de h, M = E·I·α·ΔT/h constante;
- viga biapoiada com gradiente: sem momento, flecha no meio α·ΔT·L²/(8h), a face mais quente convexa;
- pórtico simétrico de bases engastadas com a viga aquecida: método dos deslocamentos à mão (`test_portico_...`).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import modelo_vi
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss

from test_solver_snapshot import E_C30, _grelha_v1

ALFA = 1.0e-5
E, B, H = 2.5e7, 0.20, 0.50
A, IY, IZ = B * H, B * H ** 3 / 12, H * B ** 3 / 12
VIGA = dict(e=E, g=E / 2.4, a=A, iy=IY, iz=IZ, jt=1e-3, v_ref=(0.0, 0.0, 1.0))
PRESO = (True,) * 6


def _viga(L, partes, restricoes, imposta):
    nos = [(L * k / partes, 0.0, 0.0) for k in range(partes + 1)]
    els = [nu.Elemento(k, k + 1, imposta=imposta, **VIGA) for k in range(partes)]
    return nu.resolver(nu.Problema(nos, els, restricoes=restricoes))


def test_barra_livre_alonga_sem_esforco():
    r = _viga(6.0, 2, {0: PRESO}, (ALFA * 20.0, (0.0, 0.0, 0.0)))
    assert r.deslocamentos[2][0] == pytest.approx(1.2e-3, rel=1e-9)          # 1e-5 · 20 · 6
    assert all(abs(v) < 1e-6 for e in r.esforcos for v in e)


def test_barra_presa_comprimida():
    r = _viga(6.0, 2, {0: PRESO, 2: PRESO}, (ALFA * 20.0, (0.0, 0.0, 0.0)))
    # N = −2,5e7 · 0,10 · 2e-4 = −500 kN (compressão): a força na ponta i empurra a barra para +x
    assert r.esforcos[0][0] == pytest.approx(500.0, rel=1e-9)
    assert r.esforcos[0][6] == pytest.approx(-500.0, rel=1e-9)
    assert abs(r.deslocamentos[1][0]) < 1e-12


def test_retracao_traciona_a_barra_presa():
    r = _viga(6.0, 1, {0: PRESO, 1: PRESO}, (-ALFA * 15.0, (0.0, 0.0, 0.0)))
    assert r.esforcos[0][6] == pytest.approx(375.0, rel=1e-9)                 # E·A·15e-5, tração


def test_gradiente_na_viga_engastada():
    """Face de baixo 10 °C mais quente: κ0 = 1e-5·10/0,5 = 2e-4 1/m em torno de −y; M = E·I·κ = 2,5e7·2,08333e-3·2e-4
    = 10,4167 kN·m constante, sem cortante e sem deslocamento."""
    r = _viga(6.0, 2, {0: PRESO, 2: PRESO}, (0.0, (0.0, -2e-4, 0.0)))
    for e in r.esforcos:
        assert abs(e[4]) == pytest.approx(10.416667, rel=1e-6)
        assert e[10] == pytest.approx(-e[4], rel=1e-9)
        assert abs(e[2]) < 1e-8
    assert abs(r.deslocamentos[1][2]) < 1e-12


def test_gradiente_na_viga_biapoiada():
    """Biapoiada: M = 0 e a flecha para baixo (face de baixo mais quente, convexa): 2e-4·36/8 = 9e-4 m."""
    pino = (True, True, True, True, False, True)
    r = _viga(6.0, 2, {0: pino, 2: (False, True, True, True, False, True)}, (0.0, (0.0, -2e-4, 0.0)))
    assert r.deslocamentos[1][2] == pytest.approx(-9e-4, rel=1e-9)
    assert all(abs(v) < 1e-7 for e in r.esforcos for v in e)


def test_portico_de_bases_engastadas_com_a_viga_aquecida():
    """h = 3 m, L = 6 m, viga aquecida 20 °C com área enorme (alongamento livre): cada topo anda δ = α·ΔT·L/2 = 6e-4 m
    para fora. Com o giro θ do nó (kc = E·Ic/h, kb = E·Ib/L): pilar 4kcθ − 6kcδ/h, viga simétrica 2kbθ;
    θ = 3kcδ/h/(2kc + kb); momento do nó 2kbθ."""
    ic, h, L, delta = 0.30 ** 4 / 12, 3.0, 6.0, 6e-4
    kc, kb = E * ic / h, E * IY / L
    teta = 3 * kc * delta / h / (2 * kc + kb)
    pilar = dict(e=E, g=E / 2.4, a=1e4, iy=ic, iz=ic, jt=1e-3, v_ref=(1.0, 0.0, 0.0))
    viga = dict(VIGA, a=1e4, imposta=(ALFA * 20.0, (0.0, 0.0, 0.0)))
    p = nu.Problema([(0, 0, 0), (0, 0, h), (L, 0, h), (L, 0, 0)],
                    [nu.Elemento(0, 1, **pilar), nu.Elemento(1, 2, **viga), nu.Elemento(3, 2, **pilar)],
                    restricoes={0: PRESO, 3: PRESO})
    r = nu.resolver(p)
    assert r.deslocamentos[2][0] == pytest.approx(delta, rel=1e-3)
    assert r.deslocamentos[1][0] == pytest.approx(-delta, rel=1e-3)
    assert abs(r.esforcos[1][4]) == pytest.approx(2 * kb * teta, rel=1e-3)


def _com_imposta(s, eps, curvatura=(0.0, 0.0, 0.0)):
    ds = tuple(ct.DeformacaoImposta(f"D{b.id}", "Variável", b.id, eps, curvatura, ()) for b in s.barras)
    return ct.com_hash(replace(s, deformacoes_impostas=ds))


def test_snapshot_gradiente_na_viga_biapoiada_e_rigidez_trocada():
    """A viga V1 do snapshot (4 m, biapoiada na grelha): flecha 2e-4·16/8 = 4e-4 m sem momento, com qualquer rigidez."""
    s = _com_imposta(_grelha_v1(), 0.0, (0.0, -2e-4, 0.0))
    meio = next(n.id for n in s.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    r = ss.resolver_snapshot(s, "Variável")
    assert r.deslocamentos[meio][2] == pytest.approx(-4e-4, rel=1e-9)
    assert all(abs(v) < 1e-7 for e in r.esforcos.values() for v in e)
    # rigidez trocada (fissuração): o caminho rápido refaz as forças de engastamento com a inércia nova
    troca = ss.ResolucaoComTrocas(s, "Variável")
    troca.resolver({})
    b = s.barras[0]
    nova = replace(b, modificadores=tuple((c, (f[0], f[1] * 0.4, *f[2:])) for c, f in b.modificadores))
    rapido = troca.resolver({b.id: nova}).completo()
    assert rapido.deslocamentos[meio][2] == pytest.approx(-4e-4, rel=1e-9)
    assert all(abs(v) < 1e-7 for e in rapido.esforcos.values() for v in e)


def test_snapshot_barra_presa_usa_o_modulo_e_a_area_do_conjunto():
    s = _com_imposta(_grelha_v1(), 0.0, (0.0, -2e-4, 0.0))
    preso = replace(s, vinculos=tuple(replace(v, restricoes=PRESO, molas=()) for v in s.vinculos))
    r = ss.resolver_snapshot(ct.com_hash(preso), "Variável")
    m = E_C30 * 0.20 * 0.50 ** 3 / 12 * 2e-4
    assert {round(abs(e[4]), 6) for e in r.esforcos.values()} == {round(m, 6)}


def test_sem_deformacao_imposta_o_hash_nao_muda():
    s = _grelha_v1()
    assert '"deformacoes_impostas"' not in ct.texto_canonico(s)
    c = _com_imposta(s, 1e-4)
    assert '"deformacoes_impostas"' in ct.texto_canonico(c)
    assert ct.texto_canonico(c) == ct._texto_canonico_original(c) == ct._texto_canonico_direto(c)
    assert c.hash != ct.com_hash(s).hash


def test_barra_dividida_leva_a_mesma_deformacao():
    s = _com_imposta(_grelha_v1(), 1e-4, (0.0, 2e-4, 0.0))
    b = s.barras[0]
    novas = modelo_vi._cargas_nos_pedacos(s, {b.id: (1.0, [(0.0, 0.4, "B1"), (0.4, 1.0, "B2")])})
    pedacos = {d.barra_id: (d.eps, d.curvatura) for d in novas["deformacoes_impostas"]}
    assert pedacos["B1"] == pedacos["B2"] == (1e-4, (0.0, 2e-4, 0.0))
    assert b.id not in pedacos and len(pedacos) == len(s.barras) + 1


def test_barra_inexistente_bloqueia():
    s = _grelha_v1()
    d = ct.DeformacaoImposta("D", "Variável", "nao-existe", 1e-4, (0.0, 0.0, 0.0), ())
    with pytest.raises(ss.Bloqueado):
        ss.resolver_snapshot(ct.com_hash(replace(s, deformacoes_impostas=(d,))), "Variável")
