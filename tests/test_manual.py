"""MA.1: o manual do Estructo (menu na janela Sobre, leitor, busca e PDF) e a conferência do texto contra o programa."""
from __future__ import annotations

import re

import pytest
from PySide6.QtCore import QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from estructo_ui.manual.conteudo import Manual
from estructo_ui.manual.pdf import PAPEL, juntar
from estructo_ui.manual.sumario import CAPITULOS, FIGURAS, SUMARIO, capitulo
from tools.manual import exemplo

FONTES = {c.chave: (CAPITULOS / f"{c.chave}.md").read_text(encoding="utf-8") for c in SUMARIO if c.pronto}
TEXTO = "\n".join(FONTES.values())


@pytest.fixture
def janela(qtbot, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    return j


@pytest.fixture
def manual(janela):
    return Manual(janela.registro, janela.dicas_extras())


# ---------------------------------------------------------------------- texto
def test_sumario_e_arquivos_batem():
    assert {p.stem for p in CAPITULOS.glob("*.md")} == set(FONTES)
    assert len({c.numero for c in SUMARIO}) == len({c.chave for c in SUMARIO}) == len(SUMARIO)


def test_figuras_citadas_existem_e_nenhuma_sobra():
    citadas = set(re.findall(r"^!\[[^\]]+\]\(([^)]+)\)", TEXTO, re.M))
    assert citadas == {p.name for p in FIGURAS.glob("*.png")}


def test_todas_as_marcas_sao_resolvidas(manual):
    """Comando que mudou de nome ou capítulo que saiu quebra aqui, não na tela do usuário."""
    for c in SUMARIO:
        pagina = manual.pagina(c, PAPEL)
        assert not re.search(r"\{(cmd|onde|tecla|cap):|\{atalhos\}|\{abreviaturas\}|\*\*", pagina.html), c.nome
        assert pagina.secoes


def test_todo_comando_esta_em_algum_capitulo(manual, janela):
    html = "".join(manual.pagina(c, PAPEL).html for c in SUMARIO)
    faltam = [c.id for c in janela.registro.todos() if f"name='cmd.{c.id}'" not in html]
    assert faltam == []


def test_texto_nao_cita_outro_programa_de_calculo(manual):
    """Os textos de tela não citam o TQS; só a troca de arquivos com ele, que é o assunto do capítulo de BIM."""
    assert "TQS" not in TEXTO
    for c in SUMARIO:
        if c.chave not in ("bim", "tela"):
            assert "TQS" not in manual.pagina(c, PAPEL).html, c.nome


def test_abas_e_rotulos_dos_dados_do_edificio(qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio
    p = exemplo.projeto_novo()
    w = JanelaEdificio(p.edificios[0], None, p)
    qtbot.addWidget(w)
    nomes = [w.abas.tabText(i) for i in range(w.abas.count())]
    tabela = FONTES["projeto"].split("| Aba |")[1].split("\n\n")[0]
    assert re.findall(r"^\| ([^|]+?) \|", tabela, re.M) == nomes


# ------------------------------------------------------------- exemplo guiado
def test_numeros_do_exemplo_sao_os_do_roteiro():
    t = FONTES["exemplo_sobrado"]
    br = lambda v: f"{v:.2f}".replace(".", ",")  # noqa: E731
    s = exemplo.SAPATA
    assert f"abas iguais de {br(s['aba'])} m, h1 = {br(s['altura'])} m e h0 = {br(s['altura_borda'])} m" in t
    assert f"σadm = {exemplo.TENSAO_ADMISSIVEL / exemplo.TF:.0f} tf/m² e Df = {br(exemplo.PROFUNDIDADE)} m" in t
    for x in exemplo.X:
        for y in exemplo.Y:
            assert (x, y) == (0, 0) or f"#{100 * x:.0f};{100 * y:.0f}" in t


def _tela(qtbot, janela, monkeypatch):
    """A planta do Superior do exemplo, na tela; a janela de inserção é aceita como está. Nesta largura a entrada
    de distância da barra da viga fica escondida no «»»: o que se digita na planta tem de valer do mesmo jeito."""
    monkeypatch.setattr(janela, "abrir_janela_insercao", lambda _w: True)
    janela.resize(1380, 800)
    janela.show()
    s = exemplo.Sobrado(janela)
    pl = s.planta("Superior")
    janela.activateWindow()
    qtbot.waitUntil(lambda: pl.canvas.isVisible() and janela.isActiveWindow())

    def digitar(texto):
        pl.canvas.setFocus()
        for letra in texto:
            QTest.keyClicks(QApplication.focusWidget() or pl.canvas, letra)
        QTest.keyClick(QApplication.focusWidget() or pl.canvas, Qt.Key.Key_Return)

    def clicar(x, y):
        v, p = pl.canvas.viewport(), pl.canvas.mapFromScene(QPointF(x, y))
        QTest.mouseMove(v, p)
        QTest.mouseClick(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)
    return s, pl, digitar, clicar


def test_passos_2_e_3_com_as_teclas_e_os_cliques_do_texto(qtbot, janela, monkeypatch):
    """Digita as coordenadas lidas do próprio capítulo e clica no centro dos pilares, como manda o texto."""
    s, pl, digitar, clicar = _tela(qtbot, janela, monkeypatch)
    passo2 = FONTES["exemplo_sobrado"].split("## Passo 2")[1].split("Esc")[0]
    janela.iniciar_comando("modelagem.pilar")
    for texto in re.findall(r"`(#?\d+;\d+)`", passo2):
        digitar(texto)
    assert sorted((round(p.x, 6), round(p.y, 6)) for p in s.edificio.pilares) == sorted((x, y) for x in exemplo.X
                                                                                        for y in exemplo.Y)
    pl.cancelar()
    pl.enquadrar()
    for a, b in exemplo.VIGAS:
        janela.iniciar_comando("modelagem.viga")
        janela.barra_opcoes.campos["captura"].definir_valor("Desligada")
        clicar(*a)
        clicar(*b)
        pl.concluir_e_selecionar()
    vigas = [[(round(x, 6) + 0.0, round(y, 6) + 0.0) for x, y in v.pontos] for v in s.pavimento("Superior").vigas]
    assert vigas == [[tuple(map(float, p)) for p in v] for v in exemplo.VIGAS]


def test_medidas_digitadas_do_capitulo_5(qtbot, janela, monkeypatch):
    """A tabela «Digitar medidas» e o exemplo da viga paralela com o ponto de referência."""
    s, pl, digitar, clicar = _tela(qtbot, janela, monkeypatch)
    s.lancar()
    pl.enquadrar()
    janela.iniciar_comando("modelagem.viga")
    janela.barra_opcoes.campos["captura"].definir_valor("Desligada")
    QTest.keyClick(pl.canvas, Qt.Key.Key_A)
    clicar(0, 0)
    digitar("0;120")
    assert pl.pontos_viga[-1] == pytest.approx((0.0, 1.2), abs=1e-6) and len(pl.pontos_viga) == 1
    pl.ponto_cursor = (4.0, 1.2)
    digitar("350")
    assert pl.pontos_viga[-1] == pytest.approx((3.5, 1.2), abs=1e-6)
    digitar("200;150")
    assert pl.pontos_viga[-1] == pytest.approx((5.5, 2.7), abs=1e-6)
    digitar("#200;150")
    assert pl.pontos_viga[-1] == pytest.approx((2.0, 1.5), abs=1e-6)
    digitar("400<30")
    assert pl.pontos_viga[-1] == pytest.approx((2.0 + 4 * 3 ** 0.5 / 2, 3.5), abs=1e-6)
    digitar("3,5")
    assert pl.pontos_viga[-1] == pytest.approx((2.0 + 4 * 3 ** 0.5 / 2 + 0.03, 3.55), abs=1e-6)
    pl.cancelar()


def _parcelas():
    """Conta à mão do capítulo 3 (tf), refeita aqui pelos dados do enunciado: concreto 25 kN/m³ = 2,55 tf/m³."""
    g, area, vigas = 2.55, 10 * 5, 2 * 10 + 3 * 5
    return [area * (0.12 * g + 0.10 + 0.15), area * (0.12 * g + 0.10 + 0.10), 2 * vigas * 0.50,
            3 * vigas * 0.15 * 0.40 * g, 6 * 7.0 * 0.20 * 0.40 * g, -2 * vigas * 0.15 * 0.12 * g]


def test_conta_a_mao_do_total_de_cargas():
    tabela = FONTES["exemplo_sobrado"].split("| Parcela |")[1].split("\n\n")[0]
    escritos = [float(v.replace("−", "-").replace(",", ".")) for v in re.findall(r"\| ([−\d]+,\d) \|$", tabela, re.M)]
    assert escritos == [round(v, 1) for v in _parcelas()]
    assert f"**{sum(_parcelas()):.1f}**".replace(".", ",") in tabela


@pytest.mark.lento
def test_sobrado_processado_da_o_que_o_texto_diz(janela):
    """O exemplo inteiro pela interface: tudo atende e a carga na fundação confere com a conta à mão (1 %)."""
    s = exemplo.Sobrado(janela).montar()
    r = s.processar()
    total = s.total_de_cargas(r) / exemplo.TF
    assert total == pytest.approx(sum(_parcelas()), rel=0.01)
    assert f"O programa dá {total:.1f} tf".replace(".", ",") in FONTES["exemplo_sobrado"]
    from estructo import resultados_grupos as rgp
    contagem = {g.titulo: g.contagem() for g in rgp.grupos(s.edificio, r) if g.elementos}
    assert {t: sum(c.values()) for t, c in contagem.items()} == {"Vigas": 15, "Pilares": 6, "Lajes": 4, "Sapatas": 6}
    for titulo, c in contagem.items():
        assert c[rgp.NAO_ATENDE] == c[rgp.SEM_DIMENSIONAMENTO] == 0, titulo
    assert contagem["Vigas"][rgp.COM_AVISOS] == 6


def _escrito(capitulo: str, *trechos: str) -> None:
    for t in trechos:
        assert t in FONTES[capitulo], t


def _v(x: float, casas: int = 1) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def test_contas_a_mao_do_capitulo_9():
    """As três contas do capítulo 9 refeitas pelos dados do enunciado (P4 = 13,27 tf, P5 = 28,35 tf, do programa)."""
    # bloco: triângulo de estacas com 2,57 m² de planta × 0,65 m de altura
    n5, peso = 28.35, 2.57 * 0.65 * 2.55
    _escrito("fundacoes", f"{_v(n5)} / 12 = {_v(n5 / 12)}", f"pesa {_v(peso)} tf",
             f"({_v(n5)} + {_v(peso)}) / 3 = **{_v((n5 + peso) / 3)} tf**")
    # divisa: momentos em torno do P5; e = B/2 − bp/2
    n4, e, vao = 13.27, 1.20 / 2 - 0.20 / 2, 5.0
    r1 = n4 * vao / (vao - e)
    area = 1.20 * 1.60
    terra = (area - 0.2 * 0.4) * (1.50 - 0.60) * 18 / 9.80665
    proprio = (area * 0.60 * 2.55 + terra) / area
    _escrito("fundacoes", f"{_v(n4, 2)} × 5,00 / (5,00 − {_v(e, 2)}) = **{_v(r1, 2)} tf**", f"= {_v(r1 - n4, 2)} tf", f"= {_v(r1 / area)} tf/m²",
             f"mais {_v(proprio)} tf/m²", f"{_v(r1 / area + proprio)} tf/m², abaixo de 20")
    # radier: carga do capítulo 3 mais o peso próprio, sobre 66 m²
    cargas, radier = sum(_parcelas()), 66 * 0.40 * 2.55
    _escrito("fundacoes", f"pesa {_v(cargas)} tf", f"= {_v(radier)} tf",
             f"{_v(cargas + radier)} / 66 = **{_v((cargas + radier) / 66)} tf/m²**")


@pytest.mark.lento
def test_bloco_do_capitulo_9_processado(janela):
    from estructo import resultados_grupos as rgp
    s = exemplo.Sobrado(janela).montar().com_bloco()
    r = s.processar()
    b = next(iter(r.blocos.blocos.values()))
    g = next(g for g in rgp.grupos(s.edificio, r) if g.chave == rgp.BLOCOS)
    assert b.ok and g.elementos[0].situacao == rgp.COM_AVISOS and "não verificada" in g.elementos[0].motivos[0]
    assert g.elementos[0].valores[2:4] == ("3 ø30", "205 × 178 × 65")
    assert g.elementos[0].valores[4] / exemplo.TF == pytest.approx(28.35, abs=0.05)
    r_max = max(e.r_max for e in b.resultado.envoltoria.estacas) / 1.4 / exemplo.TF
    assert r_max == pytest.approx(11.37, abs=0.05) and "R máx = 11,3 tf" in FONTES["fundacoes"]


@pytest.mark.lento
def test_divisa_do_capitulo_9_processada(janela):
    s = exemplo.Sobrado(janela).montar().com_divisa()
    r = s.processar()
    a = next(iter(r.sapatas.alavancas.values()))
    n4 = next(c["N"] for c in a.calculo["projeto"]["actions"] if c["case"] == "CAR1") / exemplo.TF
    assert a.ok and n4 == pytest.approx(13.27, abs=0.02) and a.dados.z == pytest.approx(5.0)


@pytest.mark.lento
def test_radier_do_capitulo_9_processado(janela):
    from estructo import resultados_grupos as rgp
    s = exemplo.Sobrado(janela).montar().com_radier()
    r = s.processar()
    rad = next(iter(r.radiers.radiers.values()))
    total = sum(n.tensao["CAR1"] * n.area for n in rad.solo.nos) / exemplo.TF
    assert rad.ok and total == pytest.approx(sum(_parcelas()) + 66 * 0.40 * 2.55, rel=0.01)
    assert f"**{_v(rad.solo.maxima / exemplo.TF)} tf/m²**" in FONTES["fundacoes"]
    # o radier se confere no grupo dele: entre as lajes, sem o reforço, saía como «armadura insuficiente»
    grupos = {g.chave: g for g in rgp.grupos(s.edificio, r)}
    assert [e.situacao for e in grupos[rgp.RADIER].elementos] == [rgp.ATENDE]
    assert {e.situacao for e in grupos[rgp.PILARES].elementos} == {rgp.SEM_DIMENSIONAMENTO}
    _escrito("fundacoes", "o relatório põe todos eles em «Sem dimensionamento»")
    assert len(grupos[rgp.LAJES].elementos) == 4 and not grupos[rgp.LAJES].contagem()[rgp.NAO_ATENDE]


def test_circulos_do_capitulo_10_levam_o_pilar_ao_cruzamento(qtbot, janela, monkeypatch):
    """Centro clicado, raio digitado com o mouse afastado; o pilar cai no cruzamento (triângulo 3-4-5)."""
    s, pl, digitar, clicar = _tela(qtbot, janela, monkeypatch)
    s.lancar()
    pl.enquadrar()
    raios = re.findall(r"`(\d+)`", FONTES["desenho"].split("> Exemplo: um pilar fica")[1].split("\n")[0])
    for x, raio in zip((0, 5), raios, strict=True):
        janela.registro.executar("desenho.circulo")
        clicar(x, 0)
        QTest.mouseMove(pl.canvas.viewport(), pl.canvas.mapFromScene(QPointF(2.5, 1)))
        digitar(raio)
    antes = {p.id for p in s.edificio.pilares}
    janela.iniciar_comando("modelagem.pilar")
    clicar(1.82, 2.39)
    novo = next(p for p in s.edificio.pilares if p.id not in antes)
    assert (novo.x, novo.y) == pytest.approx((1.8, 2.4), abs=1e-6)
    _escrito("desenho", "(1,80; 2,40)")


def test_isolar_do_capitulo_11_depois_de_outro_clique(qtbot, janela, monkeypatch):
    """Caixa na planta e Shift no título das lajes: sobram vigas e pilares, também com um clique dado antes."""
    s, pl, _digitar, clicar = _tela(qtbot, janela, monkeypatch)
    s.lancar()
    pl.enquadrar()
    pav = s.pavimento("Superior")
    v, tela = pl.canvas.viewport(), lambda x, y: pl.canvas.mapFromScene(QPointF(x, y))
    for antes in ((2.5, 1.0), (2.5, 0.0)):                  # no vazio e na V1
        clicar(*antes)
        a, b = tela(-1, 6), tela(11, -1)
        QTest.mousePress(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
        QTest.mouseMove(v, (a + b) / 2)
        QTest.mouseMove(v, b)
        QTest.mouseRelease(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
        assert {x.id for x in pav.lajes} <= janela._selecao_3d
        for laje in pav.lajes:
            janela._ao_clicar_no_3d(laje.id, True)          # o que a planta manda no Shift + clique do título
        assert janela._selecao_3d == {x.id for x in (*s.edificio.pilares, *pav.vigas)}


def test_inercia_do_capitulo_11_com_as_teclas_do_texto(qtbot, janela, monkeypatch):
    from PySide6.QtWidgets import QDialog, QTableWidget
    s, pl, digitar, _clicar = _tela(qtbot, janela, monkeypatch)
    valores = []
    monkeypatch.setattr(QDialog, "exec", lambda d: valores.extend(
        t.item(i, 1).text() for t in d.findChildren(QTableWidget) for i in range(t.rowCount())) or 0)
    janela.registro.executar("ver.inercia")
    for texto in re.findall(r"`(\d+;\d+)`", FONTES["vistas"]):
        digitar(texto)
    QTest.keyClick(pl.canvas, Qt.Key.Key_Return)
    esperado = f"{0.15 * 0.40 ** 3 / 12:.6f} m⁴".replace(".", ",")
    assert esperado in valores and f"Ix = {esperado}" in FONTES["vistas"]


# ---------------------------------------------------------------------- telas
def test_menu_na_sobre_abre_o_capitulo(janela):
    janela.abrir_sobre()
    sobre = janela.janela_sobre
    textos = [a.text() for a in sobre.menu_manual.actions() if a.text()]
    assert any("Abrir o manual" in t for t in textos) and any("PDF" in t for t in textos)
    submenus = [a.menu() for a in sobre.menu_manual.actions() if a.menu()]
    acoes = [a for m in submenus for a in m.actions()]
    assert len(acoes) == len(SUMARIO)
    next(a for a in acoes if "Pilares" in a.text()).trigger()
    assert janela.janela_manual.isVisible() and "6. Pilares" in janela.janela_manual.texto.toPlainText()


def test_ajuda_f1_leva_ao_capitulo_do_comando(janela):
    janela.abrir_manual(comando="lajes.escada")
    assert "8. Lajes, escadas e rampas" in janela.janela_manual.texto.toPlainText()


def test_busca_acha_comando_e_assunto(manual):
    assert manual.buscar("copiar planta")[0].titulo == "Copiar planta"
    assert manual.buscar("mirror")[0].titulo == "Espelhar"
    assert any(a.capitulo == "exemplo_sobrado" for a in manual.buscar("total de cargas"))
    assert manual.buscar("xyzw") == []


def test_links_do_texto_abrem_no_leitor(janela):
    janela.abrir_manual("primeiros_passos")
    m = janela.janela_manual
    m.texto.anchorClicked.emit(QUrl("#cap/vigas"))
    assert "7. Vigas" in m.texto.toPlainText()
    m.voltar()
    assert "1. Primeiros passos" in m.texto.toPlainText()


# ------------------------------------------------------------------------ PDF
def test_pdf_sai_com_capa_e_sumario(manual, tmp_path):
    from pypdf import PdfReader

    from estructo_ui.manual.pdf import exportar
    r = exportar(str(tmp_path / "m.pdf"), manual, "1.0", "02/01/2027")
    folhas = [" ".join(p.extract_text().split()) for p in PdfReader(str(tmp_path / "m.pdf")).pages]
    assert len(folhas) == r.folhas and "Sumário" in folhas[1]
    for chave, n in r.secoes:
        assert capitulo(chave).titulo.split(":")[0] in folhas[n - 1]
    assert min(len(f.split()) for f in folhas[1:]) > 30               # nenhuma folha em branco


def test_pdf_que_nao_da_para_gravar_avisa(janela, tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    assert janela.abrir_manual().exportar_pdf(str(tmp_path / "nao_existe" / "m.pdf")) == ""
    assert len(avisos) == 1


def test_pdf_nao_deixa_titulo_figura_nem_linha_partidos(manual):
    from estructo_ui import relatorio_pdf as rp
    from estructo_ui.manual.pdf import _figura
    altura = 1400.0
    for c in SUMARIO:
        doc = rp.documento(manual.pagina(c, PAPEL).html, type("F", (), {"altura_pagina": altura}), None, _figura)
        juntar(doc, altura)
        layout, bloco = doc.documentLayout(), doc.begin()

        def folha(b, fim=False):
            r = layout.blockBoundingRect(b)
            return int((r.bottom() - 1 if fim else r.top() + 4) // altura)
        while bloco.isValid():
            seguinte = bloco.next()
            solto = QTextCursor(bloco).currentTable() is None
            if solto and (bloco.blockFormat().headingLevel() or "\ufffc" in bloco.text()):
                assert folha(bloco) == folha(bloco, True) == folha(seguinte), f"{c.nome}: {bloco.text()}"
            bloco = seguinte
