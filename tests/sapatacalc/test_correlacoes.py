"""Correlações SPT → propriedades do solo, contra contas manuais de cada expressão (os valores
esperados são calculados à mão a partir das fórmulas e tabelas citadas, não pela função)."""
import math

import pytest

import estructo.fundacoes.sapatas.sapatacalc.correlacoes as cr
from estructo.fundacoes.sapatas.sapatacalc.project import new_settlement, validate_bearing, validate_settlement


@pytest.mark.parametrize("tipo, N, esperado", [
    # areia N = 10: medianamente compacta (γ 19/20); φ′ = √200 + 15 = 29,142°; E = 3·0,90·10 = 27
    ("Areia", 10, dict(estado="medianamente compacta", gamma=19, gamma_sat=20,
                       phi=29.1421356, c=0, E=27.0, nu=0.35, drenado=True)),
    # silte arenoso N = 12 (granular): φ′ = √240 + 15 = 30,492°; E = 5·0,45·12 = 27
    ("Silte arenoso", 12, dict(estado="medianamente compacta", gamma=19, gamma_sat=20,
                               phi=30.4919334, c=0, E=27.0, nu=0.35, drenado=True)),
    # areia siltoargilosa N = 6 → linha «Areia siltosa» (K = 0,70): E = 3·0,7·6 = 12,6;
    # φ′ = √120 + 15 = 25,954°; pouco compacta (18/19)
    ("Areia siltoargilosa", 6, dict(estado="pouco compacta", gamma=18, gamma_sat=19,
                                    phi=25.9544512, c=0, E=12.6, nu=0.35, drenado=True)),
    # argila siltosa N = 8: média (17); Su = 80 kPa; E = 7·0,20·8 = 11,2
    ("Argila siltosa", 8, dict(estado="média", gamma=17, gamma_sat=17, phi=0, c=80, E=11.2,
                               nu=0.30, drenado=False)),
    # silte argiloso N = 6 (coesivo): Su = 10·N só vale para argilas (S-05) → c e φ None;
    # E = 5·0,25·6 = 7,5
    ("Silte argiloso", 6, dict(estado="média", gamma=17, gamma_sat=17, phi=None, c=None, E=7.5,
                               nu=0.30, drenado=False)),
    # argila N = 25: muito rija (NBR 6484:2020, 20–30; γ = 21); Su = 250; K da linha de menor K
    # (0,20): E = 7·0,2·25 = 35
    ("Argila", 25, dict(estado="muito rija", gamma=21, gamma_sat=21, phi=0, c=250, E=35.0,
                        nu=0.30, drenado=False)),
    # argila N = 31: dura (> 30)
    ("Argila", 31, dict(estado="dura", gamma=21, c=310)),
    # argila arenosa N = 2: muito mole (13); Su = 20; E = 7·0,30·2 = 4,2
    ("Argila arenosa", 2, dict(estado="muito mole", gamma=13, gamma_sat=13, phi=0, c=20,
                               E=4.2, nu=0.30, drenado=False)),
])
def test_correlacoes_contas_manuais(tipo, N, esperado):
    p = cr.propriedades(tipo, N)
    for chave, valor in esperado.items():
        atual = getattr(p, chave)
        assert atual == (pytest.approx(valor, rel=1e-6) if isinstance(valor, float) else valor), chave
    assert "não consultada nesta etapa" in p.fonte


def test_limites_de_n_e_de_phi():
    # N = 45 → 40 nas correlações: φ′ = √800 + 15 = 43,28° → 40°; E = 3·0,9·40 = 108
    p = cr.propriedades("Areia", 45)
    assert p.n == 40 and p.phi == 40 and p.E == pytest.approx(108)
    assert p.estado == "muito compacta" and (p.gamma, p.gamma_sat) == (20, 21)
    assert any("limitado a 40" in a for a in p.avisos) and any("40°" in a for a in p.avisos)
    assert any("fofa" in a for a in cr.propriedades("Areia", 3).avisos)


@pytest.mark.parametrize("tipo", ["Rocha sã", "Rocha alterada", None, "Aterro"])
def test_sem_correlacao_fica_none_com_aviso(tipo):
    p = cr.propriedades(tipo, 20)
    assert (p.gamma, p.gamma_sat, p.phi, p.c, p.E, p.nu) == (None,) * 6
    assert p.avisos and "informe" in p.avisos[0]


def test_sem_nspt_ou_n_zero():
    p = cr.propriedades("Areia", None)
    assert (p.gamma, p.phi, p.E) == (None, None, None) and p.nu == 0.35 and p.avisos
    p = cr.propriedades("Argila", 0)
    assert p.gamma == 13 and (p.c, p.phi, p.E) == (None, None, None) and p.avisos


def test_fontes_marcadas():
    for chave, texto in cr.FONTES.items():
        if chave != "zona":
            assert texto.endswith("(não consultada nesta etapa)"), chave


def test_n_medio_ponderado():
    # N a z vale para [z, z + 1) (NBR 6484:2020). 1,5–3,5 m: leitura 1 em [1, 2) (0,5 m × 4) +
    # leitura 2 em [2, 3) (1 m × 6) + leitura 3 em [3, 4) (0,5 m × 10) = 13 / 2 = 6,5
    n, av = cr.n_medio([[1, 4], [2, 6], [3, 10]], 1.5, 3.5)
    assert n == pytest.approx(6.5) and av == []
    n, av = cr.n_medio([[1, 4], [2, None], [3, 60]], 1, 4)       # 60 → 40; 2 m fora
    assert n == pytest.approx(22) and "2 m" in av[0]
    n, av = cr.n_medio([[1, 4]], 0, 2)                           # [0, 1) sem ensaio
    assert n == 4 and "parcialmente" in av[0]
    assert cr.n_medio([[1, None]], 1, 2)[0] is None


def test_n_medio_convencao_nbr6484_perfil_crescente():
    """Auditoria G11/S-02: perfil N = 4, 6, …, 14 (z = 1…6), zona 1,5–5,5 m. Com [z, z + 1):
    0,5·4 + 6 + 8 + 10 + 0,5·12 = 32 / 4 = 8,0 (o (z − 1, z] antigo dava 10,0)."""
    n, _ = cr.n_medio([[z, 2 + 2 * z] for z in range(1, 7)], 1.5, 5.5)
    assert n == pytest.approx(8.0)


def furo(**kw):
    d = {"name": "SP-01", "source": "laudo sintético",
         "nspt": [[1, 3], [2, 4], [3, 8], [4, 10], [5, 12], [6, 14], [7, 16], [8, 18]],
         "layers": [{"top": 0, "bottom": 2, "description": "Argila arenosa, mole",
                     "type": "Argila arenosa"},
                    {"top": 2, "bottom": 8, "description": "Areia fina, compacta", "type": "Areia"}],
         "water_depth": 3.0, "dry": False}
    d.update(kw)
    return d


def test_apoio_em_duas_camadas_com_agua():
    """Df = 1,5 m, B = L = 1,5 m: zona 1,5–4,5 m; argila 0,5 m e areia 2,5 m → areia governa.
    N a z em [z, z + 1): N = (0,5·3 + 4 + 8 + 0,5·10)/3,0 = 18,5/3 = 6,167 → arredondado 6:
    pouco compacta (18/19); φ′ = √(20·6,167) + 15 = 26,106°. 0.7.19 (GEO-03): N ≤ 8, ruptura local de
    Terzaghi, tg φ* = (2/3)·tg 26,106° → φ* = 18,091°."""
    b, av = cr.parametros_apoio(furo(), 1.5, 1.5, 1.5)
    assert set(b) == {"c", "phi", "gamma", "gamma_sat", "water_depth", "depth_factors", "source"}
    phi = math.radians(math.sqrt(20 * 18.5 / 3) + 15)
    assert b["phi"] == pytest.approx(math.degrees(math.atan(2/3*math.tan(phi))))
    assert any("Ruptura local" in x for x in av)
    assert (b["c"], b["gamma"], b["gamma_sat"], b["water_depth"]) == (0, 18, 19, 3.0)
    assert "[z, z + 1)" in b["source"]
    assert b["depth_factors"] is False
    assert "drenada" in b["source"] and "1,5 m a Df + 2B = 4,5 m" in b["source"]
    assert any("homogêneo" in a for a in av)
    validate_bearing(b)
    # menor lado manda na zona: L = 1,5 e B = 4 → mesma zona
    assert cr.parametros_apoio(furo(), 1.5, 4.0, 1.5)[0]["phi"] == b["phi"]


def test_apoio_nao_drenado_e_na():
    f = furo(layers=[{"top": 0, "bottom": 8, "description": "Argila siltosa, média",
                      "type": "Argila siltosa"}], water_depth=None,
             nspt=[[z, 6] for z in range(1, 9)])
    b, av = cr.parametros_apoio(f, 1.0, 2.0, 3.0)
    # S-01: sem N.A. e sem furo seco → N.A. na superfície (a favor da segurança), com aviso
    assert (b["c"], b["phi"], b["gamma"], b["gamma_sat"], b["water_depth"]) == (60, 0, 17, 17, 0.0)
    assert "não drenada" in b["source"] and "superfície" in b["source"]
    assert any("Nível d'água não identificado" in a and "superfície" in a for a in av)
    validate_bearing(b)
    b, av = cr.parametros_apoio(dict(f, dry=True), 1.0, 2.0, 3.0)
    assert b["water_depth"] is None and not any("Nível d'água" in a for a in av)


def test_apoio_em_rocha_ou_fora_do_furo():
    f = furo(layers=[{"top": 0, "bottom": 1, "description": "Areia", "type": "Areia"},
                     {"top": 1, "bottom": 8, "description": "Basalto são", "type": "Rocha sã"}])
    b, av = cr.parametros_apoio(f, 1.0, 1.0, 1.0)
    assert (b["c"], b["phi"], b["gamma"]) == (None, None, None)
    assert any("rocha" in a.lower() and "informe" in a for a in av)
    with pytest.raises(ValueError):
        validate_bearing(b)
    b, av = cr.parametros_apoio(furo(), 9.0, 1.0, 1.0)
    assert b["phi"] is None and any("não alcança" in a for a in av)


def test_camadas_recalque():
    """Df = 1,5: argila dividida na cota de apoio; N a z em [z, z + 1). 0–1,5: só a leitura 1
    (1–1,5 m) → N = 3, E = 7·0,30·3 = 6,3; 1,5–2: N = 3 → E = 6,3; 2–8: leituras 2…7 →
    N = (4 + 8 + 10 + 12 + 14 + 16)/6 = 10,667 → E = 3·0,9·10,667 = 28,8."""
    camadas, av = cr.camadas_recalque(furo(), 1.5)
    assert [(c["top"], c["bottom"]) for c in camadas] == [(0, 1.5), (1.5, 2), (2, 8)]
    assert [c["E"] for c in camadas] == pytest.approx([6.3, 6.3, 28.8])
    assert [c["nu"] for c in camadas] == [0.30, 0.30, 0.35]
    assert all(set(c) == {"top", "bottom", "E", "nu", "description"} for c in camadas)
    assert "Areia" in camadas[2]["description"]
    validate_settlement(dict(new_settlement(), layers=camadas), 1.5)


def test_aterro_sem_e_com_aviso():
    f = furo(layers=[{"top": 0, "bottom": 1, "description": "Aterro de entulho", "type": None},
                     {"top": 1, "bottom": 8, "description": "Areia", "type": "Areia"}])
    camadas, av = cr.camadas_recalque(f, 1.0)
    assert camadas[0]["E"] is None and camadas[0]["nu"] is None
    assert camadas[1]["E"] == pytest.approx(3 * 0.9 * (3 + 4 + 8 + 10 + 12 + 14 + 16) / 7)
    assert any("Aterro de entulho" in a for a in av)
    assert any("acima da base" in a for a in av)
    with pytest.raises(ValueError):
        validate_settlement(dict(new_settlement(), layers=camadas), 1.0)


def test_tabela_camadas():
    linhas = cr.tabela_camadas(furo())
    assert [tuple(l)[:3] for l in linhas] == [cr.COLUNAS_TABELA[:3]] * 2
    a, b = linhas
    # [z, z + 1): argila 0–2 só com a leitura 1 (N = 3: c = 30, E = 7·0,3·3 = 6,3); areia 2–8
    # com as leituras 2…7: N = 64/6 = 10,667 → 10,7, medianamente compacta (19/20)
    assert (a["Topo (m)"], a["Base (m)"], a["Tipo"], a["N médio"]) == (0, 2, "Argila arenosa", 3)
    assert (a["c (kPa)"], a["φ (°)"], a["E (MPa)"], a["ν"]) == (30, 0, 6.3, 0.30)
    assert (b["N médio"], b["γ (kN/m³)"], b["γsat (kN/m³)"]) == (10.7, 19, 20)
    assert b["φ (°)"] == round(math.sqrt(20 * 64 / 6) + 15, 1)
    assert len(cr.tabela_camadas(furo(), 1.5)) == 3


def test_tabela_teixeira_godoy_publicada():
    """TST-10 (0.7.22): K (MPa) e α de Teixeira & Godoy (1996), conferidos contra a tabela publicada
    (apud Cintra, Aoki e Albiero, 2011, Tab. 2.6; Velloso e Lopes, 2010), não contra a fórmula do código:
    E = α·K·N; areia N = 10 → 3·0,90·10 = 27 MPa; argila siltosa N = 5 → 7·0,20·5 = 7 MPa."""
    tabela_k = {"Areia com pedregulhos": 1.10, "Areia": 0.90, "Areia siltosa": 0.70, "Areia argilosa": 0.55,
                "Silte arenoso": 0.45, "Silte": 0.35, "Argila arenosa": 0.30, "Silte argiloso": 0.25,
                "Argila siltosa": 0.20}
    assert cr.K_TABELA == tabela_k
    assert cr.ALFA_E == {"Areia": 3.0, "Silte": 5.0, "Argila": 7.0}
    assert cr.propriedades("Areia", 10.).E == pytest.approx(27.)
    assert cr.propriedades("Argila siltosa", 5.).E == pytest.approx(7.)
