"""Recorte 3D de um sólido por outro (decisão do Eng. Rodrigo de 28/11/2026: viga alavanca na sapata, escada na laje e
na viga). Oráculos: volumes calculados à mão em cada teste."""
import numpy as np
import pytest

from estructo.geometria.recorte_malha import cortador_da_malha, malha_do_solido, recortar_solido
from estructo.geometria.solidos import Prisma, SolidoMalha
from estructo.modelo.muros import volume_da_malha


def _caixa(ident, x0, y0, x1, y1, z0, z1, tipo="VigaAlavanca"):
    return Prisma(ident, ident, tipo, "pav", 1, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), (), z0, z1)


def _convexa(ident, pontos):
    from scipy.spatial import ConvexHull
    v = np.asarray(pontos, dtype=float)
    h = ConvexHull(v)
    tris = []
    for s, eq in zip(h.simplices, h.equations):
        a, b, c = v[s]
        if np.dot(np.cross(b - a, c - a), eq[:3]) < 0:
            s = s[::-1]
        tris.append(tuple(int(i) for i in s))
    vert = tuple(tuple(float(x) for x in q) for q in v)
    xs, ys = v[:, 0], v[:, 1]
    return SolidoMalha(ident, ident, "Sapata", "pav", 1,
                       ((xs.min(), ys.min()), (xs.max(), ys.min()), (xs.max(), ys.max()), (xs.min(), ys.max())), (),
                       float(v[:, 2].min()), float(v[:, 2].max()), True, vertices=vert, triangulos=tuple(tris),
                       arestas=(), volume_exato=h.volume)


def _volume(s):
    v, t, _ = malha_do_solido(s)
    return abs(volume_da_malha([tuple(q) for q in v], [tuple(int(i) for i in x) for x in t]))


def test_viga_cortada_por_caixa_com_topo_no_mesmo_nivel():
    # viga 4 × 0,2 × 0,5 (0,4 m³) entra 1 m numa caixa de topo no mesmo nível: fica 3 × 0,2 × 0,5 = 0,3 m³
    viga = _caixa("v", 0, -0.1, 4, 0.1, 0, 0.5)
    bloco = _caixa("b", 3, -1, 5, 1, -0.2, 0.5, tipo="Sapata")
    r = recortar_solido(viga, [bloco])
    # tolerância do método: a tampa sai a TOL = 1 µm da face (0,1 m² × 1 µm = 1e-7 m³)
    assert r.volume == pytest.approx(0.3, abs=1e-6)
    assert _volume(r) == pytest.approx(0.3, abs=1e-6)
    v = np.asarray(r.vertices)
    assert v[:, 0].max() == pytest.approx(3.0)                  # nada dentro do bloco


def test_viga_alavanca_cortada_na_rampa_da_sapata_chanfrada():
    # sapata: bloco de 4 × 4 (x 2..6, y −2..2) de z −0,5 a 0,1 e tronco de pirâmide até a plataforma 1 × 1
    # (x 3,5..4,5, y −0,5..0,5) em z 0,5. Viga y −0,1..0,1, x 0..4, z 0..0,5 (0,4 m³). Para |y| ≤ 0,1 o topo da sapata é
    # a rampa em x: z = 0,1 + 0,4 (x − 2) / 1,5 de x 2 a 3,5 e 0,5 de 3,5 a 4. Sobreposição =
    # 0,2 × [∫₀^1,5 (0,1 + 0,26667 t) dt + 0,5 × 0,5] = 0,2 × (0,15 + 0,3 + 0,25) = 0,14 m³; fica 0,4 − 0,14 = 0,26 m³
    pts = [(x, y, -0.5) for x in (2, 6) for y in (-2, 2)] + [(x, y, 0.1) for x in (2, 6) for y in (-2, 2)]
    pts += [(x, y, 0.5) for x in (3.5, 4.5) for y in (-0.5, 0.5)]
    sapata = _convexa("s", pts)
    assert cortador_da_malha(sapata) is not None
    viga = _caixa("v", 0, -0.1, 4, 0.1, 0, 0.5)
    r = recortar_solido(viga, [sapata])
    assert r.volume == pytest.approx(0.26, abs=1e-6)
    # a linha de encontro: arestas sobre a rampa (z = 0,1 + 0,4 (x − 2) / 1,5) dos dois lados da viga
    v = np.asarray(r.vertices)
    na_rampa = [tuple(v[i]) for a, b in r.arestas for i in (a, b)
                if 2.0 < v[i][0] < 3.5 and abs(v[i][2] - (0.1 + 0.4 * (v[i][0] - 2) / 1.5)) < 1e-6]
    assert len(na_rampa) >= 4


def test_malha_nao_convexa_nao_corta():
    # um L (dois blocos) não é convexo: fica como está (não apaga o que não se sabe recortar)
    pts = [(0, 0, 0), (2, 0, 0), (2, 1, 0), (0, 1, 0), (0, 0, 1), (2, 0, 1), (2, 1, 1), (0, 1, 1)]
    caixa = _convexa("c", pts)
    assert cortador_da_malha(caixa) is not None
    l = SolidoMalha("l", "l", "Sapata", "pav", 1, ((0, 0), (2, 0), (2, 2), (0, 2)), (), 0.0, 1.0, True,
                    vertices=((0, 0, 0), (2, 0, 0), (2, 1, 0), (1, 1, 0), (1, 2, 0), (0, 2, 0),
                              (0, 0, 1), (2, 0, 1), (2, 1, 1), (1, 1, 1), (1, 2, 1), (0, 2, 1)),
                    triangulos=((0, 2, 1), (0, 3, 2), (0, 5, 3), (3, 5, 4),
                                (6, 7, 8), (6, 8, 9), (6, 9, 11), (9, 10, 11),
                                (0, 1, 7), (0, 7, 6), (1, 2, 8), (1, 8, 7), (2, 3, 9), (2, 9, 8),
                                (3, 4, 10), (3, 10, 9), (4, 5, 11), (4, 11, 10), (5, 0, 6), (5, 6, 11)),
                    arestas=(), volume_exato=3.0)
    assert cortador_da_malha(l) is None


def test_sem_contato_devolve_o_proprio_solido():
    viga = _caixa("v", 0, -0.1, 4, 0.1, 0, 0.5)
    longe = _caixa("b", 10, -1, 12, 1, 0, 0.5, tipo="Sapata")
    assert recortar_solido(viga, [longe]) is viga


def test_dois_cortadores_que_se_sobrepoem_contam_uma_vez():
    # peça 4 × 1 × 1 (4 m³), x 0..4. Cortador A: x 1..2,5, y 0..1, z 0,5..2 (dentro da peça: 1,5 × 1 × 0,5 = 0,75).
    # Cortador B: x 2..3, y 0..1, z 0..0,8 (dentro: 1 × 1 × 0,8 = 0,8). A ∩ B na peça: x 2..2,5, z 0,5..0,8 = 0,15.
    # União = 0,75 + 0,8 − 0,15 = 1,4 m³; fica 4 − 1,4 = 2,6 m³ (a interseção dos cortadores não sai duas vezes)
    peca = _caixa("e", 0, 0, 4, 1, 0, 1, tipo="Escada")
    a = _caixa("a", 1, -0.5, 2.5, 1.5, 0.5, 2, tipo="Laje")
    b = _caixa("b", 2, -0.5, 3, 1.5, 0, 0.8, tipo="Viga")
    r = recortar_solido(peca, [a, b])
    assert r.volume == pytest.approx(2.6, abs=1e-5)
    assert _volume(r) == pytest.approx(2.6, abs=1e-5)
    r2 = recortar_solido(peca, [b, a])                         # a ordem dos cortadores não muda o resultado
    assert r2.volume == pytest.approx(2.6, abs=1e-5)


# P.12c-escada5: resto do Clipper no corte do lance de 17 cm da E1 do edifício-modelo pela viga de apoio, depois do
# `CleanPolygon` de 2 µm (pontos em m, no plano do triângulo). O espinho de ~1 µm de largura perdeu a ponta e deixou
# os vértices 3 e 4 a 0,19 µm e 0,55 µm do outro lado da aresta 7 → 0: laço que cruza a aresta, que o `triangular`
# recusava («polígono não triangulável»).
RESTO_E1_17CM = [(0.0, 0.0), (0.0, -0.202097), (3.885625, -2.699999), (3.907517, -2.699999), (4.081188, -2.820001),
                 (4.072295, -2.820001), (4.124999, -2.853882), (4.124999, -2.850274)]


def _shoelace(pts):
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                     for i in range(len(pts)))


def test_resto_com_laco_de_meio_micrometro_triangula():
    from estructo.geometria.recorte_malha import _triangular_pedaco
    from estructo.geometria.triangulacao import triangular
    with pytest.raises(ValueError):
        triangular(RESTO_E1_17CM)
    pedacos = _triangular_pedaco(RESTO_E1_17CM, [])
    area = sum(abs(_shoelace([pl[a], pl[b], pl[c]])) for pl, tris in pedacos for a, b, c in tris)
    # oráculo (à mão): a fórmula de Gauss no laço dá A_principal − A_laço (o laço gira ao contrário); o laço tem
    # menos de 0,6 µm × 0,2 m ≈ 1,2·10⁻⁷ m², então a área triangulada é a de Gauss a menos de 10⁻⁶ m²
    assert area == pytest.approx(abs(_shoelace(RESTO_E1_17CM)), abs=1e-6)
    assert abs(_shoelace(RESTO_E1_17CM)) == pytest.approx(0.42242, abs=1e-5)


def test_pedaco_que_ja_triangula_nao_muda():
    from estructo.geometria.recorte_malha import _triangular_pedaco
    from estructo.geometria.triangulacao import triangular
    quadrado = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    furo = [(0.25, 0.25), (0.25, 0.75), (0.75, 0.75), (0.75, 0.25)]
    assert _triangular_pedaco(quadrado, [furo]) == [triangular(quadrado, [furo])]


def test_recorte_degenerado_na_tela_nao_derruba_o_3d(monkeypatch):
    """05/12/2026 (monitoramento de travamentos): a escada E1 do Guilherme-Anna importado do TQS não triangulava no
    recorte em 3D e a vista 3D inteira falhava. Na tela (`tolerante`), a peça fica sem o recorte e o resto aparece;
    para volumes, cargas e IFC o erro continua subindo."""
    from estructo.geometria import encontros as enc
    from estructo.geometria import recorte_malha as rm
    escada = _caixa("e", 0, 0, 4, 1, 0, 1, tipo="Escada")
    laje = _caixa("l", 1, -0.5, 2.5, 1.5, 0.5, 2, tipo="Laje")

    def degenerado(p, cortadores):
        raise ValueError("polígono não triangulável (auto-interseção?)")
    monkeypatch.setattr(rm, "recortar_solido", degenerado)
    monkeypatch.setattr(enc, "_ULTIMO", [])
    with pytest.raises(ValueError):
        enc.recortar_encontros([escada, laje])
    enc.FALHAS_3D.clear()
    saida = enc.recortar_encontros([escada, laje], tolerante=True)
    assert saida["e"] == [escada] and "e" in enc.FALHAS_3D
    assert [p.id for p in saida["l"]] == ["l"]
