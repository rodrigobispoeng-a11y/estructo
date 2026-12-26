"""Flechas da grelha do pavimento, vigas e lajes (Eng. Rodrigo, 28/11/2026; D-724).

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


def test_laje_entre_viga_e_muro_nao_e_balanco():
    """À mão: a mesma laje 5 × 1,5 com viga embaixo e apoio em muro (ou pilar) em cima vence o vão: o limite é
    ℓ/250 = 6 mm, não os 12 mm do balanço. Apoio junto da viga (pilar no alinhamento dela) não muda o balanço."""
    cont = [(0, 0), (5, 0), (5, 1.5), (0, 1.5)]
    baixo = [((0, -0.1), (5, -0.1))]
    assert not fg.em_balanco(cont, baixo, [(2.0, 1.5)])
    assert fg.em_balanco(cont, baixo, [(2.0, 0.0), (0.0, 0.3)])
    nos = {"a": (0, 0, 0), "b": (5, 0, 0), "c": (5, 1.5, 0), "d": (0, 1.5, 0), "m": (2.5, 0.75, 0)}
    w = {"a": 0.0, "b": 0.0, "c": 0.0, "d": 0.0, "m": 0.003}
    (f,), _ = fg.flechas_das_lajes(_Pav([_Laje("L7", cont)]), w, nos, {"L7": set(nos)}, segmentos_vigas=baixo,
                                   nos_apoiados={"c", "d"})
    assert not f.balanco and f.lim == pytest.approx(0.006) and not f.ok


def test_vao_da_laje_pelo_contorno_da_ocorrencia():
    """Laje 4 × 4 com 4 × 3 só na 2ª ocorrência do tipo: ℓ = 4 m na 1ª e 3 m na 2ª (limites 16 e 12 mm)."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from estructo.modelo import pavimento_tipo as pt
    ed = Edificio("E", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação", id="FUN"),
                                                   Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=2, id="TIP")])
    pav = ed.pavimentos[1]

    def quadro(y):
        return [(0.0, 0.0), (4.0, 0.0), (4.0, y), (0.0, y)]
    pav.lajes.append(el.Laje("L1", id="L1", contorno=quadro(4.0), espessura=0.12))
    for k, y in enumerate((0.0, 3.0), 1):
        pav.vigas.append(el.Viga(f"V{k}", id=f"V{k}", pontos=[(0.0, y), (4.0, y)], b=0.20, h=0.40))
    pav.lajes[0].excecoes = {pt.chave("TIP", 2): {"contorno": quadro(3.0)}}
    for k, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (0.0, 3.0), (4.0, 3.0)), 1):
        p = el.Pilar(f"P{k}", id=f"P{k}", x=x, y=y, nasce_pavimento_id="FUN", morre_pavimento_id="TIP")
        el.sincronizar_lances(ed, p)
        ed.pilares.append(p)
    proj = Projeto(edificios=[ed])
    for ocorrencia, vao in ((1, 4.0), (2, 3.0)):
        (f,) = fg.calcular(proj, ed, "TIP", ocorrencia).verificacoes["visual"].lajes
        assert (f.vao, f.lim) == pytest.approx((vao, vao / 250))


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


def _grelha_parabola(amplitude: float):
    """Malha de 1 m, campo da verificação das alvenarias w = a·x·(6 − x)/9 (máximo a em x = 3)."""
    nos = {f"{x},{y}": (float(x), float(y), 0.0) for x in range(7) for y in range(5)}
    g = fg.FlechasGrelha("P", nos, [])
    w = {k: amplitude * p[0] * (6 - p[0]) / 9 for k, p in nos.items()}
    g.verificacoes["visual"] = fg.Verificacao("visual", "", 250, "", "", {k: 0.0 for k in nos})
    g.verificacoes["alvenaria"] = fg.Verificacao("alvenaria", "", 500, "", "", w)
    return g


def test_alinhamento_de_alvenaria_flecha_relativa_e_distorcao():
    """Oráculo à mão (Tabela 13.3, paredes: ℓ/500, 10 mm, θ = 0,0017 rad), campo da parábola acima:
    - parede de (0, 2) a (6, 2), a = 10 mm: wa = wb = 0, flecha relativa 10 mm em x = 3; limite min(6/500 = 12 mm,
      10 mm) = 10 mm → passa (no limite); distorção 0. Com a = 11 mm, 11 > 10 → não passa.
    - parede de (0, 2) a (3, 2), a = 10 mm: nós em x = 0..3 com w = 0; 5,556; 8,889; 10 mm; corda 0 → 10 mm; maior
      afastamento em x = 1 e 2: 5,556 − 3,333 = 2,222 mm ≤ min(3/500 = 6 mm, 10) → passa; distorção 10/3000 =
      0,00333 > 0,0017 → não passa.
    A verificação mostrada (visual, campo nulo) não entra: vale o campo das alvenarias."""
    parede = fg.Alinhamento("P1", ((0.0, 2.0), (6.0, 2.0)))
    t, = fg.verificar_alinhamentos(_grelha_parabola(0.010), [parede])
    assert (t.L, t.flecha_relativa, t.distorcao, t.lim) == pytest.approx((6.0, 0.010, 0.0, 0.010), abs=1e-12)
    assert t.ponto == pytest.approx((3.0, 2.0)) and t.ok
    t, = fg.verificar_alinhamentos(_grelha_parabola(0.011), [parede])
    assert not t.ok_flecha and not t.ok
    t, = fg.verificar_alinhamentos(_grelha_parabola(0.010), [fg.Alinhamento("P2", ((0.0, 2.0), (3.0, 2.0)))])
    assert t.flecha_relativa == pytest.approx(0.010 * (5 / 9 - 1 / 3)) and t.lim == pytest.approx(0.006)
    assert t.ok_flecha and t.distorcao == pytest.approx(0.010 / 3) and not t.ok_distorcao and not t.ok
    # polilinha em L: dois trechos, cada um com o seu ℓ
    ts = fg.verificar_alinhamentos(_grelha_parabola(0.010), [fg.Alinhamento("L", ((0, 0), (6, 0), (6, 4)))])
    assert [x.indice for x in ts] == [0, 1] and [x.L for x in ts] == pytest.approx([6.0, 4.0])


def test_alinhamentos_do_modelo_sao_as_paredes_lancadas():
    """Só as cargas lançadas como parede (origem da janela de paredes) viram alinhamento: na laje, a polilinha; na
    viga, o eixo no trecho carregado (viga de 0 a 8 m em x, parede de 2 a 5 m → (2, 0) a (5, 0)). Carga linear
    digitada (sem origem) fica de fora."""
    from types import SimpleNamespace as NS

    from estructo.cargas import alvenarias as av
    from estructo.modelo.elementos import CargaAplicada, CargaLinearLaje, Laje, Viga
    laje = Laje(nome="L1", cargas_lineares=[
        CargaLinearLaje(pontos=[(1, 1), (1, 4), (3, 4)], valor=7.56, descricao="parede",
                        origem=av.origem("CER14", 2.8)),
        CargaLinearLaje(pontos=[(0, 0), (2, 0)], valor=3.0)])
    viga = Viga(nome="V1", pontos=[(0.0, 0.0), (8.0, 0.0)],
                cargas=[CargaAplicada(valor=9.5, origem=av.origem("CON19", 2.8), trecho=(2.0, 5.0)),
                        CargaAplicada(valor=2.0)])
    als = fg.alinhamentos_do_pavimento(NS(lajes=[laje], vigas=[viga]))
    assert [(a.origem, a.elemento_id) for a in als] == [(fg.MODELO, laje.id), (fg.MODELO, viga.id)]
    assert als[0].pontos == ((1, 1), (1, 4), (3, 4))
    assert [c for p in als[1].pontos for c in p] == pytest.approx([2.0, 0.0, 5.0, 0.0])


def test_indicar_alinhamentos_de_alvenaria_na_vista(qtbot):
    """«Indicar parede» com dois cliques grava a parede no pavimento (comando de domínio) e ela aparece na vista (azul
    ou magenta, com o valor) e na tabela como «parede», verificada no campo das alvenarias mesmo com a verificação
    visual na tela; «Alvenarias» desligado tira da vista e da tabela; «Limpar paredes» apaga as indicadas."""
    from estructo.analitico import vista as va
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    chave = next(k for _r, k in va.modelos_do_edificio(ed) if k and va.chave_da_grelha(k)[0] == pav.id)
    j = VisualizadorEsforcos(proj, ed, chave, "My", em_segundo_plano=False)
    qtbot.addWidget(j)
    j.acao_flechas.setChecked(True)
    fl = j.flechas
    base = j.tabela.rowCount()
    modelo = len(j.trechos_alvenaria)
    j.acao_indicar_alvenaria.setChecked(True)
    assert j.vista.clique_livre is not None and j.acao_alvenarias.isChecked()
    (x0, y0), (x1, y1) = fl.lajes[0].ponto, fl.lajes[-1].ponto
    j._ponto_da_parede((x0, y0, 0.0))
    j._ponto_da_parede((x1, y1, 0.0))
    assert len(j.trechos_alvenaria) == modelo + 1 and "alvenarias" in j._atores
    gravada, = pav.alinhamentos_alvenaria
    assert gravada.nome == "Parede 1" and gravada.pontos == [(x0, y0), (x1, y1)]
    t = j.trechos_alvenaria[-1]
    from estructo.analitico import flechas_grelha as fg
    r = fg.linha_entre_pontos(fl, (x0, y0), (x1, y1), chave="alvenaria")
    assert t.flecha_relativa == pytest.approx(r["flecha_relativa"]) and fl.atual == "visual"
    assert j.tabela.rowCount() == base + 1 and j.tabela.item(base, 1).text() == "parede"
    assert "paredes" in j.titulo_dados.text()
    # «Reta» e «Indicar parede» se excluem
    j.acao_reta.setChecked(True)
    assert not j.acao_indicar_alvenaria.isChecked() and j.vista.clique_livre == j._ponto_da_reta
    j.acao_reta.setChecked(False)
    j.acao_alvenarias.setChecked(False)
    assert "alvenarias" not in j._atores and j.tabela.rowCount() == base - modelo
    j.acao_alvenarias.setChecked(True)
    j.limpar_alvenarias()
    assert len(j.trechos_alvenaria) == modelo and not pav.alinhamentos_alvenaria


def test_parede_indicada_vai_ao_arquivo_e_ao_desfazer(tmp_path):
    """A parede indicada é um elemento do pavimento: criar e apagar são comandos de domínio (desfazer volta), o arquivo
    grava e relê com os pontos, e ela entra nos alinhamentos do pavimento como «indicado»."""
    from estructo.modelo import Projeto, arquivo
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import AlinhamentoAlvenaria
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    obj = AlinhamentoAlvenaria(nome="Parede 1", pontos=[(1.0, 2.0), (4.0, 2.0)])
    dif = cm.criar(ed, obj, pav.id)
    cm.aplicar(ed, dif)
    al = [a for a in fg.alinhamentos_do_pavimento(pav) if a.origem == fg.INDICADO]
    assert [(a.nome, a.pontos, a.elemento_id) for a in al] == [("Parede 1", ((1.0, 2.0), (4.0, 2.0)), obj.id)]
    caminho = tmp_path / "paredes.estr"
    arquivo.salvar(proj, caminho)
    relido = arquivo.abrir(caminho)
    pav2 = next(p for p in relido.edificios[0].pavimentos if p.id == pav.id)
    assert pav2.alinhamentos_alvenaria == [obj]
    cm.reverter(ed, dif)
    assert not pav.alinhamentos_alvenaria
    assert isinstance(proj, Projeto)


def test_escalas_de_cores():
    """Oráculo à mão das paradas: arco-íris no meio = verde puro (0, 255, 0); cinza a 1/4: 30 + 0,25·205 = 81,25;
    viridis no máximo = (253, 231, 37); divergente: o zero é o branco (247) mesmo com faixa assimétrica −2…10, e −2
    é o azul da ponta (33, 102, 172); a legenda tem os rótulos da do TQS e a faixa do máximo com a cor do seu centro
    (viridis, centro de 0…14 na faixa de cima = 13,5 → t = 13,5/14)."""
    from estructo.analitico import visualizador_esforcos as ve

    def rgb(c):
        return [255 * x for x in c]
    assert rgb(ve.cor_escala("arco_iris", 5, 0, 10)) == pytest.approx([0, 255, 0])
    assert rgb(ve.cor_escala("cinza", 2.5, 0, 10)) == pytest.approx([81.25] * 3)
    assert rgb(ve.cor_escala("viridis", 10, 0, 10)) == pytest.approx([253, 231, 37])
    assert rgb(ve.cor_escala("divergente", 0, -2, 10)) == pytest.approx([247] * 3)
    assert rgb(ve.cor_escala("divergente", -2, -2, 10)) == pytest.approx([33, 102, 172])
    leg = ve.legenda_escala("viridis", 0, 14)
    assert leg.rotulos == ve.legenda_tqs(0, 14).rotulos and len(leg.cores) == ve.N_FAIXAS
    assert leg.cores[0] == pytest.approx(ve.cor_na_escala("viridis", 13.5 / 14))
    assert ve.legenda_escala("tqs", 0, 14) == ve.legenda_tqs(0, 14)


def test_trocar_escala_de_cores_na_vista(qtbot):
    """O menu «Cores» troca a escala: as lajes e a legenda saem na nova (a cor do ponto máximo da laje é a do topo
    da escala) e o texto do botão diz qual está; o padrão é a do TQS."""
    from estructo.analitico import visualizador_esforcos as ve
    from estructo.analitico import vista as va
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    chave = next(k for _r, k in va.modelos_do_edificio(ed) if k and va.chave_da_grelha(k)[0] == pav.id)
    j = VisualizadorEsforcos(proj, ed, chave, "My", em_segundo_plano=False)
    qtbot.addWidget(j)
    assert j.escala_cores == "tqs" and not j.acao_escala.isEnabled()
    j.acao_flechas.setChecked(True)
    assert j.acao_escala.isEnabled() and {a.data() for a in j.acoes_escala.actions()} == set(ve.ESCALAS)
    next(a for a in j.acoes_escala.actions() if a.data() == "viridis").trigger()
    assert j.escala_cores == "viridis" and j.acao_escala.text() == "Cores: Viridis"
    lut = j._atores["legenda"][0].GetLookupTable()
    topo = lut.GetTableValue(ve.N_FAIXAS - 1)[:3]
    # a tabela do VTK guarda a cor em 8 bits: até 1/255 por canal
    assert topo == pytest.approx(ve.legenda_escala("viridis", j.flechas.minimo * 100, j.flechas.maximo * 100).cores[0],
                                 abs=1 / 255)
    cores = j._atores["lajes"][0].GetMapper().GetInput().GetPointData().GetArray("cores")
    maior = max((cores.GetTuple3(i) for i in range(cores.GetNumberOfTuples())), key=lambda c: c[0] + c[1] - c[2])
    assert maior == pytest.approx((253, 231, 37), abs=2)
