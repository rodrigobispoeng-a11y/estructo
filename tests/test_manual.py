"""MA.1: o manual do Estructo (menu na janela Sobre, leitor, busca e PDF) e a conferência do texto contra o programa."""
from __future__ import annotations

import re

import pytest
from PySide6.QtCore import QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QTextCursor, QTextTable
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
    """O exemplo inteiro pelo Processar da tela: só a V4 do Superior não atende e a carga na fundação confere com a conta à
    mão (1 %)."""
    s = exemplo.Sobrado(janela).montar()
    r = s.processar_na_tela()
    total = s.total_de_cargas(r) / exemplo.TF
    assert total == pytest.approx(sum(_parcelas()), rel=0.01)
    assert f"O programa dá {total:.1f} tf".replace(".", ",") in FONTES["exemplo_sobrado"]
    from estructo import resultados_grupos as rgp
    contagem = {g.titulo: g.contagem() for g in rgp.grupos(s.edificio, r, janela.central) if g.elementos}
    assert {t: sum(c.values()) for t, c in contagem.items()} == {"Vigas": 15, "Pilares": 6, "Lajes": 4, "Sapatas": 6}
    for titulo, c in contagem.items():
        assert (c[rgp.NAO_ATENDE], c[rgp.SEM_DIMENSIONAMENTO]) == (int(titulo == "Vigas"), 0), titulo
    assert contagem["Vigas"][rgp.COM_AVISOS] == 5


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
    # o Qt perdia os parágrafos do fim do capítulo 13: todo título numerado e toda figura têm de chegar ao papel
    tudo = "".join("".join(folhas).split())
    for c in SUMARIO:
        pagina = manual.pagina(c, PAPEL)
        for falta in [s.titulo for s in pagina.secoes[1:]] + [f"Figura {n}." for n, *_ in pagina.figuras]:
            assert "".join(falta.split()) in tudo, f"{c.nome}: {falta}"


def test_pdf_que_nao_da_para_gravar_avisa(janela, tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    assert janela.abrir_manual().exportar_pdf(str(tmp_path / "nao_existe" / "m.pdf")) == ""
    assert len(avisos) == 1


@pytest.mark.parametrize("altura", [1400.0, 1000.0])
def test_pdf_nao_deixa_titulo_figura_nem_linha_partidos(manual, altura):
    from estructo_ui import relatorio_pdf as rp
    from estructo_ui.manual.pdf import _figura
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
        for quadro in [q for q in doc.rootFrame().childFrames() if isinstance(q, QTextTable)]:      # MA.4: só a borda na outra folha repetia o cabeçalho sobre o texto
            fim = layout.blockBoundingRect(quadro.lastCursorPosition().block()).bottom()
            assert fim // altura == (layout.frameBoundingRect(quadro).bottom() - 1) // altura, c.nome


# ---------------------------------------------------------------- capítulos 12 a 14 (MA.3)
def test_contas_a_mao_do_capitulo_12():
    """Parede, vento e empuxo refeitos pelos dados do enunciado (NBR 6120 e NBR 6123)."""
    parede = 2.7 * 2.80
    _escrito("cargas", f"= {_v(parede, 2)} kN/m", f"**{_v(parede / 9.80665, 3)} tf/m**", f"põe {_v(3 * parede / 9.80665, 2)} tf")
    s2 = 0.94 * (5 / 10) ** 0.10
    vk = 35 * s2
    q = 0.613 * vk ** 2 / 1000
    andar = 1.17 * q * 10.20 * 3.00
    _escrito("cargas", f"= {_v(s2, 3)}.", f"= {_v(vk)} m/s", f"= {_v(q, 3)} kN/m²", f"= {_v(andar)} kN = {_v(andar / 9.80665, 2)} tf",
             f"**{_v(2 * andar / 9.80665, 2)} tf** no total")
    solo, rua = 0.5 * 1.8 * 3.00, 0.5 * 0.5
    metro = solo * 3.00 / 2 + rua * 3.00
    _escrito("cargas", f"**{_v(solo)} tf/m²** na base", f"**{_v(rua, 2)} tf/m²**", f"= {_v(metro)} tf. ", f"recebe {metro * 5:.0f} tf")


def test_cargas_do_capitulo_12_entram_no_somatorio(janela):
    """As cargas lançadas pelas janelas somam o que o texto diz; o resto do sobrado é a tabela da figura."""
    from estructo.cargas.somatorios import somar
    s = exemplo.Sobrado(janela).montar()

    def totais():
        return {p.nome: {k: v / exemplo.TF for k, v in somar(janela.projeto, s.edificio, p.id).por_caso().items()} for p in s.edificio.pavimentos}
    antes = totais()
    assert sum(antes["Térreo"].values()) == pytest.approx(23.77, abs=0.01)
    assert sum(sum(v.values()) for v in antes.values()) == pytest.approx(108.64, abs=0.02)
    assert any(v == pytest.approx(17.50, abs=0.01) for v in antes["Térreo"].values()) and "**17,50 tf**" in FONTES["cargas"]
    s.com_cargas()
    depois = totais()
    ganho = {n: sum(depois[n].values()) - sum(antes[n].values()) for n in antes}
    assert ganho["Superior"] == pytest.approx(3.00 * 7.56 / 9.80665 + 2.00 * 1.50 * 0.25, abs=0.01)
    assert ganho["Cobertura"] == pytest.approx(10 / 9.80665, abs=0.01)
    regiao = s.pavimento("Superior").lajes[1].cargas[-1]
    assert regiao.natureza == "Variável" and regiao.regiao


def test_vento_e_estabilidade_dos_capitulos_12_e_13(janela):
    """O vento pela janela do edifício e o γz refeito à mão (NBR 6118, 15.5.3) com as forças do capítulo 12."""
    from estructo.analitico import estabilidade_guardada as eg
    s = exemplo.Sobrado(janela).montar().com_vento()
    assert [round(c.ca, 2) for c in s.edificio.vento.casos] == [1.17, 1.17, 0.89, 0.89]
    rel = eg.calcular(janela.projeto, s.edificio)
    caso = next(c for c in rel.casos if c.angulo == 90)
    andar = 1.17 * 0.613 * (35 * 0.94 * 0.5 ** 0.10) ** 2 / 1000 * 10.20 * 3.00 / 9.80665
    m1 = andar / 2 * 1 + andar * 4 + andar / 2 * 7
    assert caso.m1 / exemplo.TF == pytest.approx(m1, rel=0.005)
    assert caso.gama_z == pytest.approx(1 / (1 - 1.4 / 1.1 * caso.m2 / caso.m1), abs=0.001) == pytest.approx(1.015, abs=0.001)
    assert _v(1.05 * 1 + 2.11 * 4 + 1.05 * 7) == "16,8"
    _escrito("analise", "= 16,8 tf·m", f"**M1 = {_v(caso.m1 / exemplo.TF)}**", f"M2 = {_v(caso.m2 / exemplo.TF, 2)} tf·m")


def test_tabela_de_vigas_acusa_a_pior_fissura_do_trecho():
    """A fissura excedida, na face de baixo ou de cima, tira o OK da linha; sem fissura, o OK fica."""
    from types import SimpleNamespace as N

    from estructo.vigas.processamento import linhas_resultados

    def viga(*fissuras):
        secao = N(rotulo="Vão 1", s=1.0, md=10.0, resultado=N(ok=True, as_calc=1.0, as_adotada=1.0))
        return N(nome="V1", calculada=True, flechas=[], dimensionamento=N(flexao=[secao], cortante=[]),
                 fissuracao=N(excedidas=[N(rotulo=n, wk=w, resultado=N(wk_lim=0.3)) for n, w in fissuras]))

    def situacao(*fissuras):
        return linhas_resultados(N(vigas={"a": viga(*fissuras)}))[0][-1]
    assert situacao() == situacao(("Apoio P1", 0.4)) == "OK"
    assert situacao(("Vão 1 (negativo)", 0.31)) == "Verificar: fissura de 0,310 mm (limite 0,3 mm)"
    assert situacao(("Vão 1", 0.31), ("Vão 1 (negativo)", 0.35)).startswith("Verificar: fissura de 0,350 mm")


def test_grelha_do_pavimento_do_capitulo_13(janela, lajes_padrao_tqs_d2463):
    """Os três botões abrem o visualizador atual na grelha do andar (Eng. Rodrigo, 02/01/2027); flecha da L2 contra ℓ/250."""
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    s = exemplo.Sobrado(janela).montar()
    s.planta("Superior")
    sup = next(p for p in s.edificio.pavimentos if p.nome == "Superior")
    for comando, resultado, caso in (("analise.diagramas", "My", "Envoltória ELU"), ("analise.deformada", "D", "quase permanente"),
                                     ("analise.reacoes", "My", "ELU1")):
        antes = list(janela.janelas_3d)
        janela.registro.executar(comando)
        v = next(w for w in janela.janelas_3d if w not in antes)
        assert isinstance(v, VisualizadorEsforcos)
        assert (v.modelo.currentData(), v.resultado.currentData()) == (sup.id, resultado)
        assert caso in v.combinacao.currentText()
        assert v.acao_somatorio.isChecked() == (comando == "analise.reacoes")
        if v.acao_somatorio.isChecked():
            assert v.tabela.rowCount() > 0 and v.somatorio() is not None
        if comando == "analise.deformada":
            v.acao_flechas.setChecked(True)
            flechas = v.flechas
        v.close()
    l2 = max(flechas.lajes, key=lambda x: x.at)
    w = l2.at * 100
    assert l2.nome == "L2" and l2.lim_den == 250 and l2.ok
    _escrito("analise", f"**{_v(w, 2)} cm**", f"500 / 250 = **{_v(500 / 250, 2)} cm**")


def _no_meio(proc, nome: str, s: float) -> float:
    """O momento de cálculo da viga (tf·m) na abscissa `s`, da envoltória."""
    env = next(v for v in proc.vigas.values() if v.nome == nome).dimensionamento.envoltoria
    return max(m for x, m in zip(env.x, env.m_max) if abs(x - s) < 0.01) / exemplo.TF


@pytest.mark.lento
def test_viga_pilar_e_sapata_dos_capitulos_13_e_14(janela):
    """Pelo Processar da tela: as contas à mão do texto contra o programa, e a V4 antes e depois da correção."""
    import math

    from estructo import resultados_grupos as rgp
    from estructo.vigas.processamento import linhas_resultados
    s = exemplo.Sobrado(janela).montar()
    r = s.processar_na_tela()
    sup = s.pavimento("Superior").id
    linhas = {(x[0], x[1]): x for x in linhas_resultados(r.vigas[sup], "tf·m", "tf")}

    def md(viga, secao):
        return float(linhas[viga, secao][2].split()[0].replace(",", "."))
    # V1: q·L²/8 = meio do vão + média dos apoios
    q = 1.4 * (0.15 * 0.40 * 2.55 + 0.50 + 6.25 * (0.12 * 2.55 + 0.25) / 5.0)
    total, programa = q * 25 / 8, _no_meio(r.vigas[sup], "V1", 2.5) - (md("V1", "Apoio P1") + md("V1", "Apoio P2")) / 2
    assert programa == pytest.approx(total, rel=0.04)
    _escrito("analise", f"{_v(q, 3)} tf/m com o coeficiente", f"**{_v(total, 2)} tf·m**", f"**{_v(programa)} tf·m**")
    # As da V1 no P2, bloco retangular (NBR 6118, 17.2.2), C30 e CA-50
    fc = 0.85 * 0.300 / 1.4 * 15
    y = 34.8 - math.sqrt(34.8 ** 2 - 2 * 490 / fc)
    as_ = 490 / (5.0 / 1.15 * (34.8 - y / 2))
    assert linhas["V1", "Apoio P2"][3] == _v(as_, 2) and f"**{_v(as_, 2)} cm²**" in FONTES["dimensionamento"]
    # S2: tensão média sem o momento
    concreto = (1.95 * 0.35 + 0.25 / 3 * (1.95 + 0.08 + math.sqrt(1.95 * 0.08)))
    terra = 1.95 * 1.50 - concreto - 0.08 * 0.90
    media = (27.70 + concreto * 2.55 + terra * 1.8355) / 1.95
    _escrito("dimensionamento", f"({_v(concreto * 2.55)} tf)", f"({_v(terra * 1.8355)} tf)", f"**{_v(media)} tf/m²**")
    # a V4 não atende, na tabela e no relatório, com o motivo
    grupo = lambda res: next(g for g in rgp.grupos(s.edificio, res, janela.central) if g.chave == rgp.VIGAS)  # noqa: E731
    g = grupo(r)
    assert g.contagem()[rgp.NAO_ATENDE] == 1 and g.contagem()[rgp.COM_AVISOS] == 5
    v4 = next(e for e in g.elementos if e.nome == "V4" and e.local == "Superior")
    assert v4.situacao == rgp.NAO_ATENDE and "0,301 mm" in v4.motivos[0] and "0,301 mm" in FONTES["exemplo_sobrado"]
    assert linhas["V4", "Vão 1"][-1] == "Verificar: fissura de 0,301 mm (limite 0,3 mm)" and linhas["V1", "Vão 1"][-1] == "OK"
    sapatas = next(g for g in rgp.grupos(s.edificio, r, janela.central) if g.chave == rgp.SAPATAS)
    assert sapatas.contagem()[rgp.COM_AVISOS] == 6 and "sondagem" in sapatas.elementos[0].motivos[0]
    # com 50 cm as 15 atendem
    r2 = s.com_v4_mais_alta().processar_na_tela()
    assert grupo(r2).contagem()[rgp.NAO_ATENDE] == 0
    meio = next(f for v in r2.vigas[sup].vigas.values() if v.nome == "V4" for f in v.fissuracao.secoes if f.rotulo == "Vão 1")
    assert f"**{_v(meio.wk, 3)} mm**" in FONTES["dimensionamento"]
    novas = {(x[0], x[1]): x for x in linhas_resultados(r2.vigas[sup], "tf·m", "tf")}
    assert f"de {linhas['V4', 'Vão 1'][2].split()[0]} para {novas['V4', 'Vão 1'][2]}" in FONTES["dimensionamento"]


def _barras(n: int, phi_cm: float) -> float:
    import math
    return n * math.pi * phi_cm ** 2 / 4


@pytest.mark.lento
def test_bitolas_furo_e_folhas_dos_capitulos_15_a_17(janela, tmp_path):
    """A V4 com barras finas e com o furo da hidráulica, as áreas somadas à mão e as folhas do sobrado."""
    from estructo import resultados_grupos as rgp
    from estructo.modelo import comandos as cm
    s = exemplo.Sobrado(janela).montar()
    sup = s.pavimento("Superior")
    v4 = next(v for v in sup.vigas if v.nome == "V4")

    def situacao(r):
        """(vigas que não atendem, motivos da V4, fissura no vão, tabela «Adotada × calculada» da V4)."""
        g = next(g for g in rgp.grupos(s.edificio, r, janela.central) if g.chave == rgp.VIGAS)
        motivos = " ".join(next(e for e in g.elementos if e.nome == "V4" and e.local == "Superior").motivos)
        viga = next(v for v in r.vigas[sup.id].vigas.values() if v.nome == "V4")
        return g.contagem()[rgp.NAO_ATENDE], motivos, next(f.wk for f in viga.fissuracao.secoes if f.rotulo == "Vão 1")
    assert situacao(s.processar_na_tela())[2] == pytest.approx(0.301, abs=5e-4)
    _escrito("armaduras", f"**{_v(_barras(2, 1.6), 2)} cm²**", f"{_v(_barras(2, 1.6), 2)} / 3,18 = {_v(_barras(2, 1.6) / 3.18, 2)}")
    # a folha de cada assunto: 15 com a das perspectivas, que é a etapa demorada
    assert s.gerar_folhas(exemplo.FOLHAS_SEM_PERSPECTIVAS) == 14
    assert "**15 folhas**" in FONTES["documentacao"] and f"**{15 * 2} arquivos**" in FONTES["documentacao"]
    # barras finas: 10 mm resolve, 12,5 mm piora
    s.com_v4_de_barras_finas()
    n, _motivos, wk = situacao(s.processar_na_tela())
    assert n == 0
    _escrito("armaduras", f"5 × {_v(_barras(1, 1.0), 3)} = **{_v(_barras(5, 1.0), 2)} cm²**", f"**{_v(wk, 3)} mm** e as 15 vigas atendem")
    janela._executar_dominio(cm.alterar(s.edificio, v4.id, bitolas_impostas={"Vão 1": 12.5}))
    n, _motivos, wk = situacao(s.processar_na_tela())
    assert n == 1
    _escrito("armaduras", f"3 × {_v(_barras(1, 1.25), 3)} = **{_v(_barras(3, 1.25), 2)} cm²**", f"a fissura piora: **{_v(wk, 3)} mm**")
    # o ramal da hidráulica: três interferências, o furo de 15 cm não passa e o de 12,5 cm passa
    janela._executar_dominio(cm.alterar(s.edificio, v4.id, bitolas_impostas={}))
    s.com_hidraulica(tmp_path / "Sobrado-HID.ifc")
    janela.perguntar_criar_furos = lambda _n: True
    assert janela.verificar_interferencias() == 3 and "**três** itens" in FONTES["bim"]
    assert janela.verificar_interferencias() == 0
    furo, = sup.furos_viga
    assert (furo.largura, furo.distancia, furo.posicao) == pytest.approx((0.15, -0.05, 2.5))
    assert f"= **{_v(40 / 2 - 5 - 15 / 2)} cm**" in FONTES["bim"]
    assert "o banzo tracionado (7,5 cm)" in situacao(s.processar_na_tela())[1]
    janela._executar_dominio(cm.alterar(s.edificio, furo.id, largura=0.125))
    assert "uro F1" not in situacao(s.processar_na_tela())[1]


def test_contas_de_aco_dos_capitulos_15_e_16():
    _escrito("armaduras", f"6 × {_v(_barras(1, 1.0), 3)} = **{_v(_barras(6, 1.0), 2)} cm²**", f"15 × 0,785 = **{_v(_barras(15, 1.0), 2)} cm²**",
             f"{534 + 19 + 19} cm**")
    from estructo.modelo.pranchas import CriteriosPranchas
    k = CriteriosPranchas().acrescimo_peso
    _escrito("documentacao", f"{_v(k)} % a mais", f"**{400 * (1 + k / 100):.0f} kg**")


def test_ifc_de_ida_e_volta_e_volumetria_do_capitulo_17(janela, tmp_path):
    """O IFC do sobrado tem as 49 peças contadas à mão e volta com os mesmos elementos, sem as cargas; a base furada confere."""
    import math
    from collections import Counter

    import ifcopenshell

    from estructo.bim import edificio_ifc as ei
    from estructo.geometria.volumetria import volume
    s = exemplo.Sobrado(janela).montar()
    janela.perguntar_escopo_ifc, janela.perguntar_armaduras_ifc = (lambda _o: "edificio"), (lambda: False)
    caminho = str(tmp_path / "Sobrado.ifc")
    assert janela.exportar_ifc(s.edificio, caminho) == caminho
    conta = Counter(x.is_a() for x in ifcopenshell.open(caminho).by_type("IfcElement"))
    assert conta == {"IfcColumn": 6 * 3, "IfcBeam": 7 * 3, "IfcSlab": 4, "IfcFooting": 6}
    _escrito("bim", "6 pilares × 3 lances", "7 vãos × 3 pavimentos", f"**{sum(conta.values())} peças**")
    volta = ei.montar(ei.ler(caminho), "Volta", {}, janela.projeto.criterios, None).edificio
    lajes = [x for p in volta.pavimentos for x in p.lajes]
    assert (len(volta.pilares), sum(len(p.vigas) for p in volta.pavimentos), len(lajes),
            sum(len(p.sapatas) for p in volta.pavimentos)) == (6, 15, 4, 6)
    assert not any(x.cargas for x in lajes)
    s.com_base_furada()
    base, = s.pavimento("Cobertura").volumetria
    v = 2.0 * 1.5 * 0.15 - math.pi * 0.15 ** 2 * 0.15
    assert volume(base) == pytest.approx(v, rel=1e-3)          # o cilindro do programa é facetado
    _escrito("bim", f"**{_v(v, 3)} m³**", f"= {_v(v * 2.55, 2)} tf", f"**{_v(v * 2.55 / 3.0, 2)} tf/m²**")


# ---------------------------------------------------------------- telas corrigidas ao escrever os capítulos 15 a 17 (MA.4)
def test_unidades_dos_criterios_de_distribuicao(qtbot):
    from estructo_ui.janelas.criterios_pranchas import JanelaCriteriosPranchas
    w = JanelaCriteriosPranchas(exemplo.projeto_novo())
    qtbot.addWidget(w)
    textos = {k: c.text() for k, c in w.campos.items() if hasattr(c, "suffix")}
    assert [textos[k] for k in ("regularizacao_contrapiso", "ampliacao_chamada", "transparencia_desnivel_planta_pdf", "acrescimo_peso", "margem_esquerda")] == [
        "10,0 cm", "2,0 ×", "50 %", "7,5 %", "25,0 mm"]


def test_botoes_do_tqs_so_no_detalhe_importado():
    from estructo_ui.folha.edicao_documento import ribbon_do_editor

    def textos(**k):
        from PySide6.QtWidgets import QToolButton
        return " ".join(b.text().replace("\n", " ") for b in ribbon_do_editor(**k).findChildren(QToolButton))
    for tipo in ("armadura_viga", "armadura_pilar", "armadura_laje", "armadura_fundacao"):
        assert "Tornar editável" not in textos(tipo_documento=tipo) and "Tornar editável" in textos(tipo_documento=tipo, tqs=True)
