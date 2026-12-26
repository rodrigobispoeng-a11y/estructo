"""S.7b2: malha do muro de arrimo integrado em cascas, com a base sobre molas de Winkler ou engastada. Oráculos à mão:

1. Correlação de Bowles (*Foundation Analysis and Design*, 5.ª ed., 1996, seção 9-6): ks = 40·FS·qa; qa = 200 kPa,
   FS = 3: ks = 24 000 kN/m³.
2. Apoio elástico distribuído nas cascas da base: área das cascas da base = B·L, exata.
3. Muro reto sobre molas, base espessa (rígida diante do solo), força horizontal P por metro no topo: equilíbrio exato
   (Σ reações horizontais = P·L); rotação da base θ = M/(kv·I), com I = L·B³/12 e M = P·L·(z_topo − z_base) (a mola
   horizontal fica no plano da base e não dá braço); tensão no solo linear pela fórmula de Das (*Principles of
   Foundation Engineering*, 7.ª ed., cap. 8, base rígida, e ≤ B/6): σ = V/(B·L) ± 6·M/(B²·L), aqui com V = 0, no ponto
   centro dos elementos da primeira coluna (x = Δx/2); deslocamento horizontal da base P·L/(kh·B·L).
4. Muro engastado no topo da base e apoiado no topo (laje), empuxo triangular p0 no pé a 0 no topo: viga apoiada e
   engastada, reação no apoio p0·Hf/10 por metro (Timoshenko e Gere, *Mechanics of Materials*, tabela de vigas
   estaticamente indeterminadas), com Hf = H − h.
5. Muro em L em planta (canto em esquadria), peso próprio: kv·∫(−uz) dA na base (integrada no teste, Gauss 2 × 2) =
   Σ γ·t·área das cascas, exato, e a checagem K.6 não acha nó solto nem grupo sem apoio.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import checagem
from estructo.analitico import contrato as ct
from estructo.analitico import muro_casca as mc
from estructo.analitico.solver import casca as cs
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import muros as mu


def _muro(**kw):
    base = dict(pontos=[(0.0, 0.0), (4.0, 0.0)], altura=3.0, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, dfs=0.0)
    base.update(kw)
    return mu.Muro(**base)


def _snap(malha, cargas=(), concentradas=None, vinculos_extra=()):
    snap = ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "teste", (), tuple(malha.nos), (), (),
                               (ct.MaterialAnalitico("M", 30.0),), (), tuple(malha.vinculos) + tuple(vinculos_extra),
                               (ct.ConjuntoRigidez("ELU", "teste"),), (), (ct.CasoAnalise("PP", "ELU"),), (), (), (),
                               tuple(malha.cascas), tuple(cargas))
    return ct.com_hash(snap)


def _resolver(malha, cargas=(), nodais=None, vinculos_extra=()):
    """Resolve com cargas nodais (dict nó → 6 componentes) aplicadas pela via do núcleo."""
    snap = _snap(malha, cargas, vinculos_extra=vinculos_extra)
    if not nodais:
        return snap, ss.resolver_snapshot(snap, "PP")
    from estructo.analitico.solver import nucleo as nu
    original = nu.resolver
    indice = {n.id: k for k, n in enumerate(ss._nos_em_ordem(snap))}  # ordem do solver (A2: pela geometria)

    def com_nodais(p, metodo="auto"):
        for ident, f in nodais.items():
            p.cargas[indice[ident]] = tuple(f)
        return original(p, metodo)
    nu.resolver = com_nodais
    try:
        return snap, ss.resolver_snapshot(snap, "PP")
    finally:
        nu.resolver = original


def test_bowles():
    assert mc.kv_de_bowles(200.0) == pytest.approx(24000.0)


def _area(nos, c):
    x = [(nos[n].x, nos[n].y, nos[n].z) for n in c.nos]
    d1 = [x[2][i] - x[0][i] for i in range(3)]
    d2 = [x[3][i] - x[1][i] for i in range(3)]
    cr = (d1[1] * d2[2] - d1[2] * d2[1], d1[2] * d2[0] - d1[0] * d2[2], d1[0] * d2[1] - d1[1] * d2[0])
    return 0.5 * math.sqrt(sum(v * v for v in cr))


def _integral_z(nos, c, desloc):
    """∫ uz dA na casca horizontal pela regra de Gauss 2 × 2 do quadrilátero bilinear (independente do elemento)."""
    g = 1 / math.sqrt(3)
    total = 0.0
    xy = [(nos[n].x, nos[n].y) for n in c.nos]
    w = [desloc[n][2] for n in c.nos]
    cantos = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for xi, eta in ((-g, -g), (g, -g), (g, g), (-g, g)):
        n = [(1 + xi * a) * (1 + eta * b) / 4 for a, b in cantos]
        dxi = [a * (1 + eta * b) / 4 for a, b in cantos]
        deta = [b * (1 + xi * a) / 4 for a, b in cantos]
        j = [[sum(dxi[k] * xy[k][0] for k in range(4)), sum(dxi[k] * xy[k][1] for k in range(4))],
             [sum(deta[k] * xy[k][0] for k in range(4)), sum(deta[k] * xy[k][1] for k in range(4))]]
        total += sum(n[k] * w[k] for k in range(4)) * abs(j[0][0] * j[1][1] - j[0][1] * j[1][0])
    return total


def test_geometria_e_apoio_elastico():
    m = _muro()
    malha = mc.malha_do_muro(m, 10.0, material_id="M", conjuntos=("ELU",), tamanho=0.5, kv=24000.0, kh=12000.0)
    assert malha.z_topo == pytest.approx(10.0) and malha.z_pe == pytest.approx(7.2)
    assert malha.x_media == pytest.approx(0.4)
    # 8 divisões em 4 m; fuste de 7,2 a 10,0 com corte no topo da base, 7,4 (S.7c): 7,2–7,4 (1) e 7,4–10,0 (2,6 m → 6);
    # base em x: 0–0,3 até a face livre (1, P.6c9a), 0,3–0,4 (1), 0,4–0,5 até a face do aterro (1, S.7c) e 0,5–2,0 (3)
    assert len(malha.topo) == 9 and len(malha.fuste) == 8 * 7 and len(malha.base) == 8 * 6
    assert malha.vinculos == []
    nos = {n.id: n for n in malha.nos}
    base = [c for c in malha.cascas if c.id in malha.base]
    assert all(c.apoio_elastico == (12000.0, 24000.0) for c in base)
    assert sum(_area(nos, c) for c in base) == pytest.approx(2.0 * 4.0, rel=1e-9)
    snap = _snap(malha)
    eixos = ss.resolver_snapshot(snap, "PP").eixos_cascas
    # aterro à esquerda da linha (que vai em +X): +Y; e3 do fuste aponta do aterro para o lado livre (−Y)
    assert eixos[malha.fuste[0]][2] == pytest.approx((0.0, -1.0, 0.0))
    assert eixos[malha.base[0]][2] == pytest.approx((0.0, 0.0, 1.0))
    m2 = _muro(lado_aterro="Direito")
    malha2 = mc.malha_do_muro(m2, 10.0, material_id="M", conjuntos=("ELU",), kv=1.0, kh=1.0)
    assert ss.resolver_snapshot(_snap(malha2), "PP").eixos_cascas[malha2.fuste[0]][2] == \
        pytest.approx((0.0, 1.0, 0.0))
    assert not [d for d in checagem.checar(snap) if d.gravidade == "erro"]


def test_muro_sobre_molas_rotacao_e_tensao_de_das():
    m = _muro(altura=3.0, altura_base=1.0, largura_base=2.0, ponta=0.9)
    kv = kh = 24000.0
    malha = mc.malha_do_muro(m, 10.0, material_id="M", conjuntos=("ELU",), tamanho=0.25, kv=kv, kh=kh)
    P, L, B = 10.0, 4.0, 2.0
    topo = malha.topo
    nodais = {n: (0.0, -P * L / (len(topo) - 1) * (0.5 if k in (0, len(topo) - 1) else 1.0), 0, 0, 0, 0)
              for k, n in enumerate(topo)}
    snap, r = _resolver(malha, nodais=nodais)
    nos = {n.id: n for n in snap.nos}
    base = [c for c in malha.cascas if c.id in malha.base]
    # equilíbrio: a força do solo na base (solo_y nos eixos locais; e2 da base em ±Y) soma P·L
    fy = 0.0
    for c in base:
        e1, e2, _e3 = r.eixos_cascas[c.id]
        v = r.cascas[c.id]
        fy += (v[cs.ESFORCOS.index("solo_x")] * e1[1] + v[cs.ESFORCOS.index("solo_y")] * e2[1]) * _area(nos, c)
    assert fy == pytest.approx(P * L, rel=1e-6)
    M = P * L * (malha.z_topo - malha.z_pe)
    # x = 0 da seção: deslocamento_esquerda(0) = 0 − a = −0,9 (aterro à esquerda); x = B: 1,1
    y0, y1 = -0.9, 1.1
    nos_base = {n for c in base for n in c.nos}
    lin0 = [n for n in nos_base if abs(nos[n].y - y0) < 1e-9]
    lin1 = [n for n in nos_base if abs(nos[n].y - y1) < 1e-9]
    w0 = sum(r.deslocamentos[n][2] for n in lin0) / len(lin0)
    w1 = sum(r.deslocamentos[n][2] for n in lin1) / len(lin1)
    assert abs(w1 - w0) / B == pytest.approx(M / (kv * L * B ** 3 / 12), rel=0.03)
    # tensão no solo no centro dos elementos da primeira coluna (x = Δx/2), Das: σ = 6M/(B²L)·(1 − 2x/B) em módulo
    xs = sorted({round(nos[n].y, 9) for n in nos_base})
    x = (xs[1] - xs[0]) / 2
    das = 6 * M / (B ** 2 * L) * (1 - 2 * x / B)
    col = [c for c in base if max(nos[n].y for n in c.nos) <= xs[1] + 1e-9 and 0.5 < nos[c.nos[0]].x < 3.5]
    assert col
    for c in col:
        assert abs(r.cascas[c.id][cs.ESFORCOS.index("solo_z")]) == pytest.approx(das, rel=0.03)
    # translação horizontal da base: P·L / (kh·B·L)
    u = sum(r.deslocamentos[n][1] for n in nos_base) / len(nos_base)
    assert abs(u) == pytest.approx(P * L / (kh * B * L), rel=0.03)


def test_muro_engastado_e_apoiado_no_topo_sob_empuxo():
    m = _muro(altura=3.4, altura_base=0.4)
    malha = mc.malha_do_muro(m, 10.0, material_id="M", conjuntos=("ELU",), tamanho=0.25, engastada=True)
    assert malha.z_pe == pytest.approx(10.0 - 3.4 + 0.4)
    nos = {n.id: n for n in malha.nos}
    hf, p0, L = 3.0, 30.0, 4.0
    cascas = {c.id: c for c in malha.cascas}
    cargas = [ct.CargaSuperficie(f"E{k}", "PP", c, tuple(p0 * (malha.z_topo - nos[n].z) / hf
                                                         for n in cascas[c].nos), (0.0,) * 3, ())
              for k, c in enumerate(malha.fuste)]
    apoio = [ct.Vinculo(f"T{n}", n, (False, True, False, False, False, False), (), "kN/m", False, ())
             for n in malha.topo]
    snap, r = _resolver(malha, cargas, vinculos_extra=apoio)
    topo = sum(r.reacoes[n][1] for n in malha.topo)
    pe = sum(r.reacoes[n][1] for n in malha.pe)
    assert topo + pe == pytest.approx(p0 * hf / 2 * L, rel=1e-9)        # empuxo para −Y, reações em +Y
    assert topo == pytest.approx(p0 * hf / 10 * L, rel=0.02)
    # momento no pé: viga engastada e apoiada, M = p0·Hf²/15 (mesma tabela), na fileira do pé (a meia altura dela)
    zc = (malha.z_pe + min(n.z for n in malha.nos if n.z > malha.z_pe + 1e-9)) / 2 - malha.z_pe
    r_t = p0 * hf / 10
    m_c = r_t * (hf - zc) - p0 * (hf - zc) ** 3 / (6 * hf)       # corpo livre acima de zc (carga 0 no topo)
    fileira = [c for c in malha.fuste if all(nos[n].z < malha.z_pe + 2 * zc + 1e-6 for n in cascas[c].nos)]
    media = sum(r.cascas[c][cs.ESFORCOS.index("my")] for c in fileira) / len(fileira)
    # no pé, o momento traciona a face do aterro (−e3): my < 0, o mesmo sinal de m_c (que é negativo aqui)
    assert m_c < 0 and media == pytest.approx(m_c, rel=0.03)


def test_muro_em_l_na_planta_peso_proprio():
    m = _muro(pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], lado_aterro="Esquerdo")
    kv = 24000.0
    malha = mc.malha_do_muro(m, 10.0, material_id="M", conjuntos=("ELU",), tamanho=0.5, kv=kv, kh=kv)
    nos = {n.id: n for n in malha.nos}
    cargas, peso = [], 0.0
    for k, c in enumerate(malha.cascas):
        peso += 25.0 * c.espessura * _area(nos, c)
        cargas.append(ct.CargaSuperficie(f"G{k}", "PP", c.id, (0.0,) * 4, (0.0, 0.0, -25.0 * c.espessura), ()))
    snap, r = _resolver(malha, cargas)
    # reação do solo = kv·∫(−uz) dA na base, integrada no teste pelos deslocamentos (Gauss 2 × 2)
    reacao = -kv * sum(_integral_z(nos, c, r.deslocamentos) for c in malha.cascas if c.id in malha.base)
    assert reacao == pytest.approx(peso, rel=1e-9)
    erros = [d.codigo for d in checagem.checar(snap) if d.gravidade == "erro"]
    assert erros == []
    # o nó do canto do fuste é um só (esquadria): os dois trechos o compartilham
    assert len(malha.topo) == 9 + 6


def test_placa_sobre_winkler_sob_carga_uniforme():
    """Placa livre sobre Winkler (kv), carga uniforme q: translação de corpo rígido w = q/kv e solo_z = q, exatos
    (sem flexão: a matriz consistente equilibra a carga consistente nó a nó)."""
    nos = [ct.NoAnalitico(f"N{i}{j}", i * 0.5, j * 0.5, 0.0, ct.TODOS_GL, "", "", 0, ()) for j in range(3)
           for i in range(3)]
    cascas = [ct.CascaAnalitica(f"S{i}{j}", (f"N{i}{j}", f"N{i + 1}{j}", f"N{i + 1}{j + 1}", f"N{i}{j + 1}"), 0.3, "M",
                                (("ELU", (1.0, 1.0)),), (), "muro_base", (5000.0, 20000.0))
              for j in range(2) for i in range(2)]
    cargas = [ct.CargaSuperficie(f"G{c.id}", "PP", c.id, (0.0,) * 4, (0.0, 0.0, -50.0), ()) for c in cascas]
    snap = ct.com_hash(ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "t", (), tuple(nos), (), (),
                                           (ct.MaterialAnalitico("M", 30.0),), (), (), (), (),
                                           (ct.CasoAnalise("PP", "ELU"),), (), (), (), tuple(cascas), tuple(cargas)))
    r = ss.resolver_snapshot(snap, "PP")
    for n in nos:
        assert r.deslocamentos[n.id][2] == pytest.approx(-50.0 / 20000.0, rel=1e-9)
    for c in cascas:
        assert r.cascas[c.id][cs.ESFORCOS.index("solo_z")] == pytest.approx(50.0, rel=1e-9)
        assert abs(r.cascas[c.id][cs.ESFORCOS.index("mx")]) < 1e-9


def test_recusas():
    with pytest.raises(ValueError, match="kv e kh"):
        mc.malha_do_muro(_muro(), 10.0, material_id="M", conjuntos=("ELU",))
    with pytest.raises(ValueError, match="sem trecho"):
        mc.malha_do_muro(_muro(pontos=[]), 10.0, material_id="M", conjuntos=("ELU",), engastada=True)
