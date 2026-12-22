"""VI.12 EMP.2 (D-2274, 13/12/2026): a carga de empuxo solta nos pilares do pórtico (`analitico.empuxo_carga`).

Oráculos à mão (regra do módulo: elegíveis com a face a ≤ 1 m da linha; interno = meio vão de cada lado; ponta = meio
vão + meia dimensão do pilar ao longo da linha; larguras escaladas para somar o comprimento L da linha):
- pilares 20 × 20 em 0, 3 e 8, L = 8: w = 1,5 + 0,1 = 1,6 | 1,5 + 2,5 = 4,0 | 2,5 + 0,1 = 2,6; Σ = 8,2 →
  8·1,6/8,2 = 1,5610; 8·4/8,2 = 3,9024; 8·2,6/8,2 = 2,5366 m;
- em 0, 4, 8, L = 8: 2,1 | 4,0 | 2,1 → 2,0488 | 3,9024 | 2,0488; a mesma linha com L = 10 (de −1 a 9) → ×10/8,2:
  2,5610 | 4,8780 | 2,5610;
- 40 × 40 em 0 (a linha passa por dentro) e 20 × 20 em 4, L = 4: 2,0 + 0,2 = 2,2 | 2,0 + 0,1 = 2,1 → 2,0465 | 1,9535;
- faces a 0,80 / 1,00 / 1,05 m da linha (L = 8): só os dois primeiros, 2,1 | 2,1 → 4,0 | 4,0; o terceiro, nada.
Pressão uniforme 1 tf/m² num lance de 3 m: força por pilar = 9,80665 · 3 · w kN, na direção +y (aterro em y < 0).
Trapézio: pb = 20, pt = 5 kN/m² em h = 3 m, w = 2 m (um pilar só, L = 2): R = (20 + 5)/2 · 3 · 2 = 75 kN; braço do
centroide a partir da base = h(pb + 2pt)/(3(pb + pt)) = 3 · 30/75 = 1,2 m → momento na base 90 kN·m.
"""
from collections import defaultdict

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import combinacoes as cm
from estructo.analitico import portico
from estructo.analitico import empuxo_carga as ec
from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo import sapatas as sp
from estructo.modelo.elementos import CargaEmpuxo, Pilar, Viga, sincronizar_lances

TF = 9.80665


def test_larguras_da_regra():
    assert ec.larguras([(0, .2), (3, .2), (8, .2)], 8.0) == pytest.approx([8 * 1.6 / 8.2, 8 * 4 / 8.2, 8 * 2.6 / 8.2])
    assert ec.larguras([(0, .4), (4, .2)], 4.0) == pytest.approx([4 * 2.2 / 4.3, 4 * 2.1 / 4.3])
    assert ec.larguras([(5, .2)], 7.5) == [7.5]
    assert ec.larguras([], 3.0) == []


def test_distancia_da_face_a_linha():
    q = [(-.1, .8), (.1, .8), (.1, 1.0), (-.1, 1.0)]
    assert ec.distancia_poligono_segmento(q, (-4.0, 0.0), (4.0, 0.0)) == pytest.approx(0.8)
    assert ec.distancia_poligono_segmento(q, (-4.0, 0.9), (4.0, 0.9)) == 0.0          # cruza o pilar
    assert ec.distancia_poligono_segmento(q, (0.0, 0.85), (0.0, 0.95)) == 0.0         # por dentro


def _edificio(grupos, pressao=(TF, TF)):
    """grupos: [(pilares [(x, y, b, h)], linha ((xa, ya), (xb, yb)))]; Fundação (0) e Térreo (3), um lance."""
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    ter = Pavimento("Térreo", 3.0, 3.0, "Térreo")
    e = Edificio("Empuxo", "Residencial", pavimentos=[fund, ter])
    n = 0
    for pilares, linha in grupos:
        pts = []
        for x, y, b, h in pilares:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=ter.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = b, h
            e.pilares.append(p)
            fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60,
                                                      nome=f"S{n}"))
            pts.append((p.x, p.y))
        for a, z in zip(pts, pts[1:]):
            ter.vigas.append(Viga(f"V{len(ter.vigas) + 1}", b=0.15, h=0.50, pontos=[a, z]))
        ter.cargas_empuxo.append(CargaEmpuxo(list(linha), fund.id, g_base=pressao[0], g_topo=pressao[1]))
    return Projeto(obra=Obra("Empuxo EMP.2"), edificios=[e]), e


def _por_pilar(e, snap, cargas):
    barras = {b.id: b for b in snap.barras}
    nome = {p.id: p.nome for p in e.pilares}
    tot = defaultdict(lambda: [0.0, 0.0, 0.0])
    for c in cargas:
        t = tot[nome[barras[c.barra_id].origem[0].elemento_id]]
        for i in range(3):
            t[i] += c.forca[i]
    return tot


# aterro em y < 0: a linha anda no sentido −x para o aterro ficar à esquerda; y da linha a 0,20 m do eixo
GRUPOS = [
    ([(0, 0, .2, .2), (3, 0, .2, .2), (8, 0, .2, .2)], ((8, -.2), (0, -.2))),
    ([(20, 0, .2, .2), (24, 0, .2, .2), (28, 0, .2, .2)], ((29, -.2), (19, -.2))),
    ([(40, 0, .4, .4), (44, 0, .2, .2)], ((44, -.15), (40, -.15))),
    ([(60, .9, .2, .2), (64, 1.1, .2, .2), (68, 1.15, .2, .2)], ((68, 0), (60, 0))),
]
ESPERADO = {"P1": 8 * 1.6 / 8.2, "P2": 8 * 4 / 8.2, "P3": 8 * 2.6 / 8.2,
            "P4": 10 * 2.1 / 8.2, "P5": 10 * 4 / 8.2, "P6": 10 * 2.1 / 8.2,
            "P7": 4 * 2.2 / 4.3, "P8": 4 * 2.1 / 4.3,
            "P9": 4.0, "P10": 4.0}


def test_reparticao_nos_pilares_e_equilibrio():
    proj, e = _edificio(GRUPOS)
    snap = portico.gerar(proj, e)
    diag = []
    tot = _por_pilar(e, snap, ec.cargas_de_empuxo(e, snap, diag))
    assert not diag
    assert set(tot) == set(ESPERADO)                                   # P11 (face a 1,05 m) fica fora
    for nome, w in ESPERADO.items():
        assert tot[nome][0] == pytest.approx(0.0, abs=1e-9)
        assert tot[nome][1] == pytest.approx(TF * 3 * w, rel=1e-6)     # +y: afasta do aterro
    p = cg.carregar_portico(proj, e, snap)
    r = cm.resolver_casos(p)["Empuxo"]
    assert sum(v[1] for v in r.reacoes.values()) == pytest.approx(-TF * 3 * (8 + 10 + 4 + 8), rel=1e-6)


def test_trapezio_resultante_e_momento_na_base():
    proj, e = _edificio([([(0, 0, .2, .2)], ((1, -.2), (-1, -.2)))], pressao=(20.0, 5.0))
    snap = portico.gerar(proj, e)
    cargas = ec.cargas_de_empuxo(e, snap)
    geo = cg._Geometria(snap)
    f = m = 0.0
    for c in cargas:
        a, d, comp = geo.trecho(c.barra_id)
        z = a[2] + (d[2] - a[2]) * c.posicao / comp
        f += c.forca[1]
        m += c.forca[1] * z
    assert f == pytest.approx(75.0, rel=1e-6)
    assert m == pytest.approx(90.0, rel=1e-6)


def test_sem_pilar_perto_avisa():
    proj, e = _edificio([([(0, 0, .2, .2)], ((4, -3), (-4, -3)))])
    snap = portico.gerar(proj, e)
    diag = []
    assert ec.cargas_de_empuxo(e, snap, diag) == []
    assert [d.codigo for d in diag] == ["EMP-SEM-PILAR"]


def test_caso_2_combina_separado():
    proj, e = _edificio([([(0, 0, .2, .2)], ((1, -.2), (-1, -.2)))])
    e.pavimentos[1].cargas_empuxo[0].caso = 2
    p = cg.carregar_portico(proj, e, portico.gerar(proj, e))
    assert ("Empuxo 2", "permanente") in {(k.id, k.tipo) for k in p.casos}
