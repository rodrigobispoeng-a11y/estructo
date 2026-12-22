"""D-1743 (Eng. Rodrigo, 10/12/2026 23h23 UTC, Cobertura da OBRA-2: «a armadura da laje ficou deslocada»): no desenho
de armação de lajes do TQS o desenhista moveu a ala direita da planta (+500/−180 cm na OBRA-2); os ferros dela voltam
às lajes do modelo (`armadura_lajes.deslocamentos_das_lajes` e `ajustar_partes_movidas`).

Caso sintético, à mão: ala esquerda L1 (0–4 m × 0–3 m) e L2 (4–8 × 0–3), ala direita L3 (20–24 × 0–3) e L4 (24–28 ×
0–3), bordas nos eixos de vigas de 14 cm (meia largura 7). No desenho, a ala direita foi movida de (−500; +180) cm:
títulos de L3/L4 em (2200 − 500; 150 + 180) = (1700; 330) e (2100; 330); as faces das vigas da ala direita no desenho
em x = 2000 ± 7 − 500, 2400 ± 7 − 500, 2800 ± 7 − 500 e y = 0 ± 7 + 180, 300 ± 7 + 180. O deslocamento que volta é
(+500; −180) cm, exato pelo refino nas faces."""
import pytest

from estructo.tqs import armadura_lajes as al

LAJES = [("L1", [(0, 0), (4, 0), (4, 3), (0, 3)]), ("L2", [(4, 0), (8, 0), (8, 3), (4, 3)]),
         ("L3", [(20, 0), (24, 0), (24, 3), (20, 3)]), ("L4", [(24, 0), (28, 0), (28, 3), (24, 3)])]
TITULOS = [["L1", 210.0, 160.0], ["L2", 590.0, 140.0], ["L3", 1720.0, 310.0], ["L4", 2085.0, 335.0]]


def _faces():
    pts = []
    for x in (2000, 2400, 2800):
        for s in (-7, 7):
            pts += [(x + s - 500, 0 + 180 - 7), (x + s - 500, 300 + 180 + 7)]
    for y in (0, 300):
        for s in (-7, 7):
            pts += [(2000 - 500 - 7, y + s + 180), (2800 - 500 + 7, y + s + 180)]
    return pts


def test_deslocamento_da_ala_movida_d1743():
    d = al.deslocamentos_das_lajes(TITULOS, LAJES, _faces(), (7.0,))
    assert set(d) == {"L3", "L4"}
    assert d["L3"] == pytest.approx((500.0, -180.0)) and d["L4"] == pytest.approx((500.0, -180.0))


def test_sem_parte_movida_nada_muda():
    tit = [["L1", 210.0, 160.0], ["L2", 590.0, 140.0], ["L3", 2220.0, 130.0], ["L4", 2585.0, 155.0]]
    assert al.deslocamentos_das_lajes(tit, LAJES, (), (7.0,)) == {}


def test_ferros_da_ala_movida_voltam_as_lajes_d1743():
    # N1 na L3 do desenho, de (1550; 300) com faixa (1600; 200)–(1600; 400) → (2050; 120), faixa (2100; 20)–(2100; 220);
    # N2 na L1 fica onde está
    dados = {al.SUPERIOR: {"ferros": [
        {"n": 1, "x": 1550.0, "y": 300.0, "faixas": [[1600.0, 200.0, 1600.0, 400.0]], "arquivo": "ARN0001.DWG"},
        {"n": 2, "x": 100.0, "y": 100.0, "faixas": [], "arquivo": "ARN0001.DWG"}],
        "titulos": {"ARN0001.DWG": TITULOS}, "vertices": {"ARN0001.DWG": _faces()}, "avisos": []}}
    avisos = al.ajustar_partes_movidas(dados, LAJES, (7.0,))
    n1, n2 = dados[al.SUPERIOR]["ferros"]
    assert (n1["x"], n1["y"]) == pytest.approx((2050.0, 120.0))
    assert n1["faixas"] == [pytest.approx([2100.0, 20.0, 2100.0, 220.0])]
    assert (n2["x"], n2["y"]) == (100.0, 100.0)
    assert len(avisos) == 1 and "D-1743" in avisos[0] and "+500/-180 cm" in avisos[0]


def test_vigotas_da_ala_movida_voltam_as_lajes_d1743():
    """OBRA-2 Cobertura (22/12/2026): as vigotas, os títulos e as letras dos blocos vêm do mesmo desenho (ARP) e ficavam
    na posição movida, fora das lajes. À mão, com (+500; −180) cm na ala direita:
    - VT3A (L3), horizontal: u = x e v = y → u 1510–1890 → 2010–2390, v 300–309 → 120–129, texto (1600; 312) → (2100; 132);
    - VT4A (L4), texto a 90°: u = y e v = −x → u somado de −180 (190–470 → 10–290) e v de −500 (−2110/−2101 → −2610/−2601);
    - VT1A (L1) fica; «h=16» logo depois do «L3» vai com ele; a letra em (2100; 330), sobre a L4 do desenho, vai a
      (2600; 150) com o círculo."""
    import math

    from estructo.tqs import vigotas_tqs as vt
    arq = "ARP0001.DWG"

    def vig(nome, x, y, ang, u0, u1, v0, v1):
        return {"nome": nome, "x": x, "y": y, "angulo": ang, "u0": u0, "u1": u1, "v0": v0, "v1": v1, "lap_e": 10.0,
                "lap_d": 10.0, "arquivo": arq}
    dados = {"tipos": [{"laje": "L1", "vigota": "VT1A"}, {"laje": "L3", "vigota": "VT3A"},
                       {"laje": "L4", "vigota": "VT4A"}],
             "vigotas": [vig("VT1A", 100.0, 112.0, 0.0, 10.0, 390.0, 100.0, 109.0),
                         vig("VT3A", 1600.0, 312.0, 0.0, 1510.0, 1890.0, 300.0, 309.0),
                         vig("VT4A", 2098.0, 250.0, math.pi / 2, 190.0, 470.0, -2110.0, -2101.0)],
             "nomes": [{"texto": "L1", "x": 210.0, "y": 160.0, "angulo": 0.0, "arquivo": arq},
                       {"texto": "h=16", "x": 210.0, "y": 140.0, "angulo": 0.0, "arquivo": arq},
                       {"texto": "L3", "x": 1720.0, "y": 310.0, "angulo": 0.0, "arquivo": arq},
                       {"texto": "h=16", "x": 1720.0, "y": 290.0, "angulo": 0.0, "arquivo": arq}],
             "letras": [{"letra": "A", "x": 2100.0, "y": 330.0, "circulo": [2100.0, 330.0, 12.5], "arquivo": arq}]}
    desl = al.deslocamentos_das_lajes(TITULOS, LAJES, _faces(), (7.0,))
    aviso = vt.ajustar_partes_movidas(dados, {arq: desl}, LAJES)
    v1, v3, v4 = dados["vigotas"]
    assert (v1["x"], v1["u0"], v1["v0"]) == (100.0, 10.0, 100.0)
    assert [v3[k] for k in ("x", "y", "u0", "u1", "v0", "v1")] == pytest.approx([2100, 132, 2010, 2390, 120, 129])
    assert [v4[k] for k in ("x", "y", "u0", "u1", "v0", "v1")] == pytest.approx([2598, 70, 10, 290, -2610, -2601])
    assert [(n["x"], n["y"]) for n in dados["nomes"]] == [pytest.approx(p) for p in (
        (210, 160), (210, 140), (2220, 130), (2220, 110))]
    le = dados["letras"][0]
    assert (le["x"], le["y"]) == pytest.approx((2600, 150)) and le["circulo"] == pytest.approx([2600, 150, 12.5])
    assert "2 vigota(s)" in aviso and "D-1743" in aviso


def test_vigotas_sem_parte_movida_nao_mudam():
    from estructo.tqs import vigotas_tqs as vt
    dados = {"tipos": [], "vigotas": [], "nomes": [], "letras": []}
    assert vt.ajustar_partes_movidas(dados, {}, LAJES) is None
