"""Flechas da grelha do pavimento, vigas e lajes (Eng. Rodrigo, 28/11/2026; D-721).

Oráculos à mão:
- αf sem t0 e sem armadura de compressão: ξ(70) − ξ(0) = 2 − 0 = 2 (NBR 6118:2023 17.3.2.1.2) → αf = 2; com
  ρ′ = 0,5 %: 2/(1 + 0,25) = 1,6.
- largura mínima: retângulo 6 × 4 → 4; o mesmo girado de 30° → 4; triângulo retângulo 3-4-5 → a altura sobre a
  hipotenusa, 3·4/5 = 2,4.
- laje 6 × 4 com w = 1 mm nos cantos e 9 mm no centro: ai = 9 mm, at = 27 mm, ℓ = 4 m, limite 4/250 = 16 mm → não
  passa; com 5 mm no centro, at = 15 mm ≤ 16 mm → passa.
- campo linear w = 0,001·x + 0,002·y nos nós: a interpolação dentro da laje reproduz o plano.
"""
import math

import pytest

from estructo.analitico import flechas_grelha as fg


def test_alpha_f():
    assert fg.alpha_f() == pytest.approx(2.0)
    assert fg.alpha_f(rho_c=0.005) == pytest.approx(1.6)


def test_largura_minima():
    ret = [(0, 0), (6, 0), (6, 4), (0, 4)]
    assert fg.largura_minima(ret) == pytest.approx(4.0)
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    assert fg.largura_minima([(x * c - y * s, x * s + y * c) for x, y in ret]) == pytest.approx(4.0)
    assert fg.largura_minima([(0, 0), (4, 0), (0, 3)]) == pytest.approx(2.4)


class _Laje:
    def __init__(self, id_, contorno):
        self.id, self.nome, self.contorno = id_, id_, contorno


class _Pav:
    def __init__(self, lajes):
        self.lajes = lajes


def _nos(centro_mm):
    nos = {"a": (0, 0, 0), "b": (6, 0, 0), "c": (6, 4, 0), "d": (0, 4, 0), "m": (3, 2, 0)}
    w = {"a": 0.001, "b": 0.001, "c": 0.001, "d": 0.001, "m": centro_mm / 1000}
    return nos, w


def test_flecha_da_laje_contra_o_limite():
    pav = _Pav([_Laje("L1", [(0, 0), (6, 0), (6, 4), (0, 4)])])
    nos, w = _nos(9.0)
    (f,), campos = fg.flechas_das_lajes(pav, w, nos, {"L1": set(nos)})
    assert (f.vao, f.ai, f.at, f.lim) == pytest.approx((4.0, 0.009, 0.027, 0.016))
    assert f.ponto == (3, 2) and not f.ok
    nos, w = _nos(5.0)
    (f,), _ = fg.flechas_das_lajes(pav, w, nos, {"L1": set(nos)})
    assert f.at == pytest.approx(0.015) and f.ok
    pts, tri = campos["L1"]
    assert tri and all(0.001 - 1e-12 <= p[2] <= 0.009 + 1e-12 for p in pts)


def test_campo_linear_reproduz_o_plano():
    cont = [(0, 0), (6, 0), (6, 4), (0, 4)]
    nos = [(x, y, 0.001 * x + 0.002 * y) for x in (0, 3, 6) for y in (0, 2, 4)]
    pts, tri = fg.campo_da_laje(cont, nos, passo=0.5)
    assert len(tri) == 2 * 12 * 8
    for x, y, w in pts:
        assert w == pytest.approx(0.001 * x + 0.002 * y, abs=1e-12)


def test_campo_so_dentro_do_contorno_em_l():
    cont = [(0, 0), (4, 0), (4, 2), (2, 2), (2, 4), (0, 4)]
    nos = [(x, y, 0.0) for x in (0, 2, 4) for y in (0, 2, 4)]
    pts, tri = fg.campo_da_laje(cont, nos, passo=0.5)
    assert len(tri) == 2 * (64 - 16)                   # o quadrante 2..4 × 2..4 fica de fora
    assert all(fg.dentro(((pts[a][0] + pts[c][0]) / 2, (pts[a][1] + pts[c][1]) / 2), cont) for a, _b, c in tri)


def test_botao_flechas_na_grelha_do_pavimento(qtbot):
    """Visualizador na grelha do Térreo do edifício-exemplo: «Flechas» calcula e mostra as lajes em cor contínua com
    isolinhas, as vigas pintadas, a legenda em cm e a tabela com todas as lajes e vãos de viga; «Planta» deixa plana,
    «Perspectiva» com a deformada; a transparência das lajes vai ao ator."""
    from estructo.analitico import vista as va
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    chave = next(k for _r, k in va.modelos_do_edificio(ed) if k and va.chave_da_grelha(k)[0] == pav.id)
    j = VisualizadorEsforcos(proj, ed, chave, "My", em_segundo_plano=False)
    qtbot.addWidget(j)
    assert "Flechas" in j.titulos_grupos and j.acao_flechas.isEnabled()
    j.acao_flechas.setChecked(True)
    fl = j.flechas
    assert fl is not None and len(fl.lajes) == len(pav.lajes)
    assert {"lajes", "isolinhas", "vigas", "legenda"} <= set(j._atores)
    assert j._atores["isolinhas"][0].n_linhas > 0
    assert j._atores["legenda"][0].GetTitle() == "Unidade: cm"
    assert j.tabela.rowCount() == len(fl.lajes) + len(fl.vigas)
    assert j.tabela.horizontalHeaderItem(5).text() == "Situação"
    # o ponto de flecha máxima (esfera e valor) e o máximo de cada laje escrito
    assert len(j._atores["maximo"]) == 2 and len(j._atores["valores"]) == len(fl.lajes)
    assert set(fl.verificacoes) == {"visual", "vibracao", "alvenaria"}
    # verificações da Tabela 13.3: trocar muda o campo, os limites e a tabela
    vis = fl.maximo
    alv = next(a for a in j.acoes_verificacao.actions() if a.data() == "alvenaria")
    alv.trigger()
    assert fl.atual == "alvenaria" and fl.maximo < vis and all(f.lim_den == 500 for f in fl.lajes)
    assert j.titulo_dados.text().startswith("Alvenarias (ℓ/500)")
    # reta entre dois pontos: dois cliques com «Reta» ligada desenham a reta e escrevem distorção e flecha relativa
    j.acao_reta.setChecked(True)
    assert j.vista.clique_livre is not None
    (x0, y0), (x1, y1) = fl.lajes[0].ponto, fl.lajes[-1].ponto
    j._ponto_da_reta((x0, y0, 0.0))
    j._ponto_da_reta((x1, y1, 0.0))
    assert j.linha_flechas is not None and "linha" in j._atores and "distorção" in j.titulo_dados.text()
    j.acao_reta.setChecked(False)
    assert j.linha_flechas is None and j.vista.clique_livre is None
    assert j._ampliacao() > 0
    planta = next(a for a in j.acoes_vista_flechas.actions() if a.data() == "topo")
    planta.trigger()
    assert j._ampliacao() == 0.0
    j.transparencia_lajes.setValue(40)
    assert j._atores["lajes"][0].GetProperty().GetOpacity() == pytest.approx(0.6)
    j.acao_isolinhas.setChecked(False)
    assert "isolinhas" not in j._atores
    j.acao_flechas.setChecked(False)
    assert "lajes" not in j._atores


def test_laje_em_balanco_pela_posicao_das_vigas():
    """À mão: laje 5 × 1,5 com viga só no lado de baixo (y = 0, eixo 0,1 m para fora) é balanço; com viga também
    em cima (lados opostos) não é; com vigas em dois lados vizinhos (canto) é; sem viga nenhuma não é. No balanço o
    limite é 2ℓ/250 = 2 × 1,5/250 = 12 mm."""
    cont = [(0, 0), (5, 0), (5, 1.5), (0, 1.5)]
    baixo = [((0, -0.1), (2.5, -0.1)), ((2.5, -0.1), (5, -0.1))]
    cima = [((0, 1.6), (5, 1.6))]
    esquerda = [((-0.1, 0), (-0.1, 1.5))]
    assert fg.em_balanco(cont, baixo)
    assert not fg.em_balanco(cont, baixo + cima)
    assert fg.em_balanco(cont, baixo + esquerda)
    assert not fg.em_balanco(cont, [])
    assert not fg.em_balanco(cont, [((0, -0.5), (5, -0.5))])          # longe demais (> 0,30 m)
    pav = _Pav([_Laje("L7", cont)])
    nos = {"a": (0, 0, 0), "b": (5, 0, 0), "c": (5, 1.5, 0), "d": (0, 1.5, 0)}
    w = {"a": 0.0, "b": 0.0, "c": 0.004, "d": 0.004}
    (f,), _ = fg.flechas_das_lajes(pav, w, nos, {"L7": set(nos)}, segmentos_vigas=baixo)
    assert f.balanco and f.lim == pytest.approx(0.012) and f.at == pytest.approx(0.012) and f.ok


def test_combinacoes_das_verificacoes():
    """À mão, QP = PP + Permanente + 0,3·Variável e FREQ = PP + Permanente + 0,4·Variável, αf = 2:
    visual = 3·QP; vibração = 0,4·Variável; alvenaria = 3·QP − PP = 2·PP + 3·Permanente + 0,9·Variável."""
    from estructo.analitico import combinacoes as cm
    qp = cm.CombinacaoAnalise("QP1", "quase permanente", (("PP", 1.0), ("Permanente", 1.0), ("Variável", 0.3)))
    fr = cm.CombinacaoAnalise("FREQ1", "frequente", (("PP", 1.0), ("Permanente", 1.0), ("Variável", 0.4)))
    tipos = {"PP": "permanente", "Permanente": "permanente", "Variável": "variável"}
    c = fg.combinacoes_das_verificacoes([fr, qp], tipos)
    assert dict(c["visual"].parcelas) == pytest.approx({"PP": 3.0, "Permanente": 3.0, "Variável": 0.9})
    assert dict(c["vibracao"].parcelas) == pytest.approx({"Variável": 0.4})
    assert dict(c["alvenaria"].parcelas) == pytest.approx({"PP": 2.0, "Permanente": 3.0, "Variável": 0.9})


def test_limite_das_alvenarias_com_teto_de_10_mm():
    """ℓ/500 ≤ 10 mm: laje 6 × 4 → 4/500 = 8 mm; laje 6 × 6 → 12 mm, fica 10 mm."""
    for cont, lim in (([(0, 0), (6, 0), (6, 4), (0, 4)], 0.008), ([(0, 0), (6, 0), (6, 6), (0, 6)], 0.010)):
        pav = _Pav([_Laje("L1", cont)])
        nos = {f"n{k}": (*p, 0) for k, p in enumerate(cont)}
        (f,), _ = fg.flechas_das_lajes(pav, dict.fromkeys(nos, 0.001), nos, {"L1": set(nos)}, lim_den=500,
                                       com_fluencia=False)
        assert f.lim == pytest.approx(lim) and f.at == pytest.approx(0.001)


def test_reta_entre_dois_pontos_distorcao_e_flecha_relativa():
    """Campo nos nós de uma malha de 1 m: parábola w = 0,01·x·(6 − x)/9 → de (0, 2) a (6, 2): wa = wb = 0,
    distorção 0 e flecha relativa 0,01 m em s = 3; plano w = 0,001·x → distorção 0,001 e flecha relativa 0."""
    nos = {f"{x},{y}": (float(x), float(y), 0.0) for x in range(7) for y in range(5)}

    def grelha(f):
        g = fg.FlechasGrelha("P", nos, [])
        g.verificacoes["visual"] = fg.Verificacao("visual", "", 250, "", "", {k: f(p[0]) for k, p in nos.items()})
        return g
    r = fg.linha_entre_pontos(grelha(lambda x: 0.01 * x * (6 - x) / 9), (0, 2), (6, 2), n=60)
    assert (r["L"], r["wa"], r["wb"], r["distorcao"]) == pytest.approx((6.0, 0.0, 0.0, 0.0), abs=1e-12)
    assert (r["flecha_relativa"], r["s_max"]) == pytest.approx((0.01, 3.0))
    r = fg.linha_entre_pontos(grelha(lambda x: 0.001 * x), (1, 1), (5, 1))
    assert r["distorcao"] == pytest.approx(0.001) and r["flecha_relativa"] == pytest.approx(0.0, abs=1e-12)
