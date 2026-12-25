"""SE.4b: o radier na tela e na prancha: fissuração, emendas e posições das barras, plantas, corte, punção, global, avisos, memória e janela.

Oráculos: as contas à mão escritas em cada teste, pelos itens da NBR 6118:2023 citados; e, no desenho, o que o cálculo dimensionou (barra por barra)."""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes import radier as ra
from estructo.fundacoes import radier_armacao as rar
from estructo.fundacoes import radier_resultados as rr
from estructo.lajes.dimensionamento import ParametrosLaje
from tools.bench import capturar_radier as cap

RETANGULO = [(0.0, 0.0), (12.0, 0.0), (12.0, 7.0), (0.0, 7.0)]
ELE = [(0.0, 0.0), (10.0, 0.0), (10.0, 4.0), (4.0, 4.0), (4.0, 8.0), (0.0, 8.0)]


@pytest.fixture
def par():
    return ParametrosLaje(fck=30.0, cobrimento=0.03, bitolas=ra.BITOLAS)


def _malha(direcao: str, bitola: float = 16.0, s: float = 0.20, face: str = ra.INFERIOR, h: float = 0.60) -> ra.Malha:
    return ra.Malha(face, direcao, d=h - 0.04, as_min=9.0, bitola=bitola, espacamento=s, m_resistente=200.0)


def _quantas(p) -> int:
    return sum(f.quantidade for f in p.faixas)


def _posicoes(contornos, par, direcoes=("x", "y"), h=0.60, **dados):
    malhas = [_malha(d, h=h, **dados) for d in direcoes]
    return malhas, rar.posicoes(malhas, [], contornos, h, par)


def test_fissuracao_a_mao(par):
    """ø 16 c/10 em h = 60, d = 55 cm, C30, M = 300 kN·m/m. fct,m = 0,3·30^(2/3) = 2,896 MPa; Mr = 1,5·0,7·2,896·0,6²/6 = 182 kN·m/m < 300: fissura.
    Estádio II com αe = 8: As = 20,11 cm²/m; x: 50·x² = 8·20,11·(55 − x) → x = 11,79 cm; z = 55 − x/3 = 51,07 cm; σs = 300e3/(20,11·51,07) =
    292,1 MPa. Equação das tensões: φ/(12,5·η1)·σs/Es·3σs/fctm = 16/28,125 · 292,1/210000 · 3·292,1/2,896 = 0,2394 mm; a da taxa: Acr = 10 × (3 +
    0,8 + 7,5·1,6 = 15,8) = 158 cm², ρr = 2,011/158 = 0,01273: 16/28,125 · 292,1/210000 · (4/0,01273 + 45) = 0,2843 mm. Vale a menor."""
    assert ra.fissuracao(300.0, 0.60, 0.55, par, [16.0], [0.10], 8.0) == pytest.approx(0.2394, rel=0.01)
    assert ra.fissuracao(181.0, 0.60, 0.55, par, [16.0], [0.10], 8.0) == 0.0


def test_traspasse_a_mao(par):
    """fctd = 0,7·2,896/1,4 = 1,448 MPa; fbd = 2,25·1,448 = 3,258 MPa; lb = 16/4·434,8/3,258 = 53,4 cm. Metade das barras emendadas: α0t = 1,8 →
    96,1 cm; todas: 2,0 → 106,8 cm. Em cima, h > 30 cm: aderência má, /0,7 → 137,3 cm. O desenho arredonda para cima."""
    assert rar.traspasse(16.0, par, ra.INFERIOR, 0.60, 0.5) == pytest.approx(0.961, abs=0.003)
    assert rar.traspasse(16.0, par, ra.INFERIOR, 0.60, 1.0) == pytest.approx(1.068, abs=0.003)
    assert rar.traspasse(16.0, par, ra.SUPERIOR, 0.60, 0.5) == pytest.approx(1.373, abs=0.003)


def test_malha_do_retangulo(par):
    """12 × 7 m, c = 3 cm: em y cabe numa barra de 694 cm com as dobras h − 2c = 54 cm (C = 802), 61 linhas em 11,94 m a 20 cm. Em x, 1194 + 2·54 passa
    da barra de 12 m: duas peças que cobrem 1194 cm mais o traspasse, nenhuma acima de 1200 cm com a dobra, em linhas alternadas. A peça menor tem 3 m com a dobra (nada de
    ponta de barra curta): 246 cm retos, e a outra 1194 + 97 − 246 = 1045 cm."""
    (mx, my), (pos, avisos) = _posicoes([RETANGULO], par)
    assert avisos == [] and my.emenda == 0
    y = [p for p in pos if p.direcao == "y"]
    assert [(p.trechos, _quantas(p)) for p in y] == [([54, 694, 54], math.ceil(1194 / 20) + 1)]
    x = [p for p in pos if p.direcao == "x"]
    assert sum(_quantas(p) for p in x) == 2 * (math.ceil(694 / 20) + 1)       # duas peças por linha
    assert all(sum(p.trechos) <= 1200 for p in x) and {p.espacamento for p in x} == {0.40}
    assert {sum(t for t in p.trechos if t != 54) for p in x} == {300 - 54, 1194 + 97 - (300 - 54)}
    # a 50 % de emendas na seção: a peça curta de uma linha fica longe da curta da vizinha
    assert mx.emenda == math.ceil(rar.traspasse(16.0, par, ra.INFERIOR, 0.60, 0.5) * 100)


@pytest.mark.parametrize("contornos,area", [([RETANGULO], 84.0), ([ELE], 56.0),
                                            ([RETANGULO, [(5.0, 3.0), (6.5, 3.0), (6.5, 4.5), (5.0, 4.5)]], 84.0 - 2.25),
                                            ([[(0.0, 0.0), (8.0, 0.0), (6.0, 6.0), (0.0, 6.0)]], 42.0)])
def test_peso_da_malha_pela_area(contornos, area, par):
    """Sem emenda (tudo até 12 m, ø 10 c/10) o comprimento reto da malha é a área sobre o espaçamento: vale para o L, o furo e a borda inclinada, a menos
    do cobrimento e da barra a mais em cada tira (tolerância de 6 %)."""
    _m, (pos, _a) = _posicoes(contornos, par, ("y",), bitola=10.0, s=0.10)
    reto = sum(max(p.trechos) * _quantas(p) for p in pos) / 100.0
    assert reto == pytest.approx(area / 0.10, rel=0.06)


@pytest.mark.parametrize("contorno", [ELE, [(0.0, 0.0), (8.0, 0.0), (6.0, 6.0), (0.0, 6.0)]])
def test_barra_desenhada_dentro_do_concreto(contorno, par):
    """A barra representativa fica dentro do radier: a do comprimento médio passa no meio da tira de borda inclinada (folga de 20 cm nela)."""
    _m, (pos, _a) = _posicoes([contorno], par)
    xs = max(q[0] for q in contorno)
    for p in pos:
        for f in p.faixas:
            for x, y in f.eixo:
                direita = xs if len(contorno) == 6 and y < 4.0 else 4.0 if len(contorno) == 6 else 8.0 - y / 3.0 + 0.20
                assert -1e-9 <= x <= direita + 1e-9


# --- pelo processamento global -----------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def global_():
    from estructo import execucao_global as eg
    proj = cap.projeto()
    ed = proj.edificios[0]
    return proj, ed, eg.executar(proj, ed, ("portico", "fundacoes"), detalhar=True)


@pytest.fixture(scope="module")
def radier(global_):
    (r,) = global_[2].radiers.radiers.values()
    return r


def test_passo_do_global(global_):
    _p, _e, r = global_
    assert "radier" in r.duracao and not r.erros and not r.radiers.erros
    assert "radier" in r.tipos_detalhados


def test_detalhar_de_novo_nao_muda_nada(global_):
    from estructo.aplicacoes import detalhar as dt
    from estructo.modelo import comandos as cm
    proj, ed, r = global_
    primeira = dt.detalhar(proj, ed, ("radier",), radiers=r.radiers)
    assert len(primeira.novos) == 9                       # duas plantas, o corte e seis pilares com armadura de punção
    cm.aplicar(ed, primeira.diferenca)
    assert dt.detalhar(proj, ed, ("radier",), radiers=r.radiers).diferenca.vazia
    cm.reverter(ed, primeira.diferenca)


def test_plantas_trazem_as_barras_do_calculo(global_, radier):
    """Cada posição sai no desenho com a quantidade e o comprimento dela; o peso das plantas é o do cálculo."""
    from estructo.aplicacoes import radier_desenho as rd
    proj, ed, r = global_
    docs, avisos = rd.documentos(proj, ed, r.radiers)
    assert avisos == []
    peso = 0.0
    for face in ra.FACES:
        (doc,) = [d for d in docs if d.aplicacao.get("face") == face]
        ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
        assert sorted((f.bitola, f.faixa[3], round(f.comprimento_cm)) for f in ferros) == sorted(
            (p.bitola, f.quantidade, sum(p.trechos)) for p in radier.posicoes if p.face == face for f in p.faixas)
        peso += sum(f.comprimento_cm / 100.0 * f.faixa[3] * math.pi * f.bitola ** 2 / 4e6 * 7850.0 for f in ferros)
        # marca igual só para barra igual
        assert len({f.marca for f in ferros}) == len({(f.marca, f.bitola, f.comprimento_cm) for f in ferros})
        titulo = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto.startswith("RADIER"))
        assert titulo.altura_texto == 4.0
        assert "TQS" not in " ".join(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto)
    assert peso == pytest.approx(radier.peso_aco, rel=0.005)


def test_corte_da_borda(global_, radier):
    """h = 60 e dobra de 54 = 60 − 2·3 cm; a malha em x encosta no cobrimento (eixo a 3 + 0,8 cm) nas duas faces e as chamadas trazem bitola e emenda."""
    from estructo.aplicacoes import radier_desenho as rd
    proj, ed, r = global_
    doc = next(d for d in rd.documentos(proj, ed, r.radiers)[0] if d.aplicacao.get("corte"))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]
    assert any("ø 16 C/20 (em x), emenda 97" in t for t in textos) and any("emenda 138" in t for t in textos)
    assert sum("(em y)" in t for t in textos) == 2


def test_folhas_inferior_e_superior(global_):
    """A armadura inferior e a superior em folhas separadas, e a planta das lajes sem o radier."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.aplicacoes import radier_desenho as rd
    proj, ed, r = global_
    docs = rd.documentos(proj, ed, r.radiers)[0]
    folhas = {d.aplicacao.get("face") or "outros": d.aplicacao["folha_lajes"] for d in docs if d.aplicacao.get("face")}
    assert len(set(folhas.values())) == 2
    assert not [d for d in ld.documentos(proj, ed, pavimentos={ed.pavimentos[0].id})[0] if d.tipo == "armadura_laje"]


def test_shaft_hospedado_conta_como_furo(global_):
    """Um shaft de 1,2 × 1,2 m hospedado no radier: sai do volume (84 − 1,44 = 82,56 m² × 0,6), corta as barras, repostas dos dois lados (D-2852)."""
    from estructo.modelo import elementos as el
    proj = cap.projeto()
    fund = proj.edificios[0].pavimentos[0]
    fund.aberturas.append(el.Abertura("A1", laje_id=fund.lajes[0].id, contorno=[(3.0, 2.8), (4.2, 2.8), (4.2, 4.0), (3.0, 4.0)]))
    r = ra.do_edificio(proj, proj.edificios[0])[0]
    assert r.volume == pytest.approx(82.56 * 0.60)
    assert r.solo.area == pytest.approx(82.56, rel=0.02)
    assert not any("furo" in a for a in r.avisos) and not any(z.avisos for z in r.reforcos_furos)
    assert {(z.face, z.direcao, z.lado) for z in r.reforcos_furos} == {(f, d, k) for f in ra.FACES for d in "xy" for k in (-1.0, 1.0)}
    assert {v.nome: v.atende for v in rr.verificacoes(r)}["Reforço em volta dos furos"]
    for p in r.posicoes:
        for f in p.faixas:
            (xa, ya), (xb, yb) = f.eixo
            # pontos ao longo da barra representativa, nenhum dentro do shaft
            assert not any(3.0 < xa + k * (xb - xa) / 200 < 4.2 and 2.8 < ya + k * (yb - ya) / 200 < 4.0 for k in range(201))


# --- resultados --------------------------------------------------------------------------------------------------------
def test_verificacoes_e_avisos(global_, radier):
    from dataclasses import replace
    vs = {v.nome: v for v in rr.verificacoes(radier)}
    assert radier.ok and all(v.atende for v in vs.values())
    assert {"Tensão no solo", "Distorção entre pilares", "Abertura de fissuras", "Armadura inferior em x", "Punção P1"} <= set(vs)
    assert vs["Tensão no solo"].solicitante == pytest.approx(radier.solo.maxima) and vs["Tensão no solo"].limite == 150.0
    proj, ed, r = global_
    assert rr.avisos_de_radiers(proj, ed, r.radiers) == []
    # a mesma tensão com a admissível pela metade não passa, e a Central aponta o radier
    baixo = replace(radier, solo=replace(radier.solo, admissivel=75.0, limite_taxa=75.0, taxa=radier.solo.maxima / 75.0))
    ruim = ra.ProcessamentoRadiers({radier.laje_id: baixo}, {"z": ("R9", radier.pavimento_id, "sem kv")})
    avisos = rr.avisos_de_radiers(proj, ed, ruim)
    assert [a.codigo for a in avisos] == ["RAD-01", "RAD-02"] and "tensão no solo" in avisos[1].mensagem


def test_memoria(radier):
    m = rr.memoria(radier)
    titulos = [s.titulo for s in m.secoes]
    assert titulos[0] == "Dados do radier" and any(t.startswith("Solo") for t in titulos) and any(t.startswith("Punção P1") for t in titulos)
    assert "TQS" not in repr(m) and m.pendencias == []


def test_mapa_passa_pelos_nos(radier):
    """A grade devolve o valor dos nós, NaN fora do concreto e, na envoltória, o máximo das combinações."""
    import numpy as np
    x0, y0, passo, z = rr.grade_do_mapa(radier, "tensao")
    assert np.nanmax(z) <= radier.solo.maxima + 1e-9 and np.nanmax(z) >= 0.97 * radier.solo.maxima
    no = max(radier.solo.nos, key=lambda n: max(n.tensao.values()) if 1 < n.x < 11 and 1 < n.y < 6 else 0.0)
    assert z[int((no.y - y0) / passo), int((no.x - x0) / passo)] == pytest.approx(max(no.tensao.values()), rel=0.02)
    assert (rr.grade_do_mapa(radier, "inferior_x")[3] >= 0.0).all()


def test_janela(qtbot, global_, radier):
    from PySide6.QtCore import QPointF

    from estructo_ui.janelas.resultados_radier import JanelaResultadosRadier
    j = JanelaResultadosRadier(global_[2].radiers, global_[1])
    qtbot.addWidget(j)
    j.show()
    assert j.tabela.rowCount() == len(rr.verificacoes(radier)) and "atende a todas" in j.resumo.text()
    # 101,1 kPa = 10,31 tf/m²: a tensão máxima na unidade da tela
    assert j.tabela.item(0, 1).text() == f"{radier.solo.maxima / 9.80665:.2f} tf/m²".replace(".", ",")
    assert j.combinacao.isVisible() and j.avisos.isHidden()
    centro = j.mapa._tela(6.0, 0.05)
    assert j.mapa.valor_em(centro) == pytest.approx(radier.solo.maxima / 9.80665, rel=0.03)
    assert j.mapa.valor_em(QPointF(1.0, 1.0)) is None
    j.botoes.button(2).click()
    assert not j.combinacao.isVisible() and j.mapa.unidade == "tf·m/m"
    j.grab()


def test_resultados_das_fundacoes_abrem_o_radier(qtbot, global_, monkeypatch):
    """Dimensionamento › Fundações › Resultados: com o radier calculado, abre a janela dele sem processar de novo."""
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    monkeypatch.setattr(j, "_edificio_de_trabalho", lambda: global_[1])
    j.processamentos_radier[global_[1].id] = global_[2].radiers
    (janela,) = j.mostrar_resultados_fundacoes()
    assert janela.objectName() == "resultadosRadier" and janela.isVisible()


# --- barras longas (revisão da SE.4b) ----------------------------------------------------------------------------------
@pytest.mark.parametrize("h", [0.6, 1.2, 1.5, 1.8])
@pytest.mark.parametrize("fck", [20.0, 30.0])
def test_pedacos_montam_a_barra_inteira(h, fck):
    """Para qualquer comprimento: os pedaços cobrem a barra com os traspasses, nenhum passa de 12 m com a dobra e o da ponta tem mais que a emenda."""
    p = ParametrosLaje(fck=fck, cobrimento=0.03, bitolas=ra.BITOLAS)
    d = rar.dobra_da_borda(h, 0.03)
    for face in ra.FACES:
        for total in range(900, 4000, 37):
            ps, l0, _alt = rar.pedacos(total, (d, d), 20.0, p, face, h)
            assert sum(ps) - l0 * (len(ps) - 1) == total
            assert all(c + (d if k in (0, len(ps) - 1) else 0) <= 1200 for k, c in enumerate(ps))
            assert len(ps) == 1 or min(ps) >= l0 + 50


def test_reforco_acima_de_12_m_sai_emendado(par):
    """14 m retos, 10 ø 16 c/20: 1400 + 97 cm de traspasse a 50 %, em duas linhas alternadas de 5 barras; o peso conta a emenda:
    10 · 14,97 m · 1,578 kg/m = 236 kg."""
    r = ra.Reforco(ra.INFERIOR, "x", (1.0, 15.0), (2.0, 3.8), 300.0, 20.0, 16.0, 0.20, 10)
    pos, avisos = rar.posicoes([], [r], [[(0.0, 0.0), (20.0, 0.0), (20.0, 8.0), (0.0, 8.0)]], 0.60, par)
    assert avisos == [] and r.emenda == 97
    assert sum(_quantas(p) for p in pos) == 20 and sum(p.trechos[1] * _quantas(p) for p in pos) == 10 * (1400 + 97)
    assert rar.peso(pos) == pytest.approx(10 * 14.97 * math.pi * 0.016 ** 2 / 4 * 7850, rel=0.001)
    assert all(1.0 - 1e-9 <= x <= 15.0 + 1e-9 for p in pos for f in p.faixas for x, _y in f.eixo)


@pytest.mark.parametrize("contorno,area", [([(0.0, 0.0), (14.0, 0.0), (8.0, 6.0), (0.0, 6.0)], 66.0),
                                           ([(0.0, 0.0), (16.0, 0.0), (0.0, 8.0)], 64.0)])
def test_borda_inclinada_com_barras_longas(contorno, area, par):
    """A barra mais longa da faixa decide a emenda: nenhum pedaço passa de 12 m com a dobra, nem com a variação da faixa (metade dela acima da média),
    e o comprimento reto, sem os traspasses, é a área sobre o espaçamento."""
    _m, (pos, _a) = _posicoes([contorno], par, ("x",))
    assert pos and all(sum(p.trechos) <= 1200 for p in pos)
    y_max = max(q[1] for q in contorno)
    faixas = [(f, p) for p in pos for f in p.faixas]
    for f, p in faixas:
        # a borda inclinada: x = x0 − y·(variação por metro); a barra mais longa da faixa está no menor y
        por_metro = (contorno[1][0] - (contorno[2][0] if len(contorno) == 4 else 0.0)) / y_max
        if f.variavel:
            meia = por_metro * abs(f.fim[1] - f.inicio[1]) / 2.0 * 100.0
            assert sum(p.trechos) + meia <= 1200 + 2
    linhas = math.ceil((y_max - 0.06) / 0.20) + 1
    cheio = area / 0.20 * 100.0                                    # cm
    retos = sum(p.trechos[1] * _quantas(p) for p in pos)
    emendadas = sum(_quantas(p) for p in pos if p.trechos[0] and not p.trechos[2] or p.trechos[2] and not p.trechos[0]) / 2
    assert retos - emendadas * 97 == pytest.approx(cheio, rel=0.04) and emendadas < linhas


def test_furos_sobrepostos_e_passando_da_borda():
    """Laje 10 × 8; furos [2,4]×[2,4] e [3,5]×[3,5] (união 7 m²) e um de x = −0,5 a 2 por y = 6 a 7 (2 m² dentro): 80 − 7 − 2 = 71 m²."""
    from types import SimpleNamespace

    def ret(a, b, c, d):
        return [(a, b), (c, b), (c, d), (a, d)]
    laje = SimpleNamespace(contorno=ret(0.0, 0.0, 10.0, 8.0), furos=[ret(2.0, 2.0, 4.0, 4.0), ret(3.0, 3.0, 5.0, 5.0), ret(-0.5, 6.0, 2.0, 7.0)])
    assert ra.area_livre(laje) == pytest.approx(71.0)
    par = ParametrosLaje(fck=30.0, cobrimento=0.03, bitolas=ra.BITOLAS)
    _m, (pos, avisos) = _posicoes(ra.contornos_livres(laje), par)
    assert avisos == []
    for p in pos:
        for f in p.faixas:
            (xa, ya), (xb, yb) = f.eixo
            for k in range(201):
                x, y = xa + k * (xb - xa) / 200, ya + k * (yb - ya) / 200
                assert 0.0 <= x <= 10.0 and 0.0 <= y <= 8.0
                assert not (2.0 < x < 4.0 and 2.0 < y < 4.0 or 3.0 < x < 5.0 and 3.0 < y < 5.0 or x < 2.0 and 6.0 < y < 7.0)


def test_resumo_do_comando_processar_traz_o_radier(global_):
    from estructo.aplicacao import catalogo as cat
    _p, ed, r = global_
    resumo = cat.resumo_do_global(ed, r, {})
    assert resumo["contagem"]["radiers"] == {"total": 1, "atendem": 1} and resumo["radiers"][0]["nome"] == "R1"


def test_ponta_de_borda_muito_inclinada_resolve():
    """17 m embaixo e 12 m em cima: a última linha da malha corta só a ponta, com uma barra sem cruzamento. Ela se liga pela borda e o solo devolve a
    carga toda: equilíbrio da combinação característica sobre a área do trapézio, 7 · (17 + 12)/2 = 101,5 m²."""
    proj = cap.projeto()
    fund = proj.edificios[0].pavimentos[0]
    fund.lajes[0].contorno = [(0.0, 0.0), (17.0, 0.0), (12.0, 7.0), (0.0, 7.0)]
    proc = ra.processar(proj, proj.edificios[0])
    assert not proc.erros
    (r,) = proc.radiers.values()
    assert r.volume == pytest.approx(101.5 * 0.60) and r.solo.area == pytest.approx(101.5, rel=0.02)
    retangulo = cap.projeto()
    z = ra.do_edificio(retangulo, retangulo.edificios[0])[0]
    # os mesmos pisos e pilares: a carga a mais é só o peso próprio dos 17,5 m² a mais, 25 · 0,60 kN/m²
    a_mais = r.solo.media["CAR1"] * r.solo.area - z.solo.media["CAR1"] * z.solo.area
    assert a_mais == pytest.approx(25.0 * 0.60 * 17.5, rel=0.03)
