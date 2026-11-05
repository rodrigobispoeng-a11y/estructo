"""Captura de telas para docs/capturas/ (modo offscreen, sem abrir janela).

Uso: python tools/capturar.py amostra docs/capturas/B1.png
     python tools/capturar.py principal docs/capturas/B2.png
     python tools/capturar.py "edificio:Gerais" docs/capturas/C9/02-aba-gerais.png 1366x768
O terceiro argumento (opcional) redimensiona a tela antes da captura.
     python tools/capturar.py --lote-d3 docs/capturas/D3
gera todas as capturas do aceite da interface (D.3, lista em ROTEIRO_D3).
As preferências do usuário ficam isoladas num ini temporário (ver `_isolar_preferencias`).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo_ui.tema.qt import aplicar_tema  # noqa: E402


def criar(nome: str):
    if nome == "amostra":
        from estructo_ui.amostra_tema import AmostraTema
        return AmostraTema()
    if nome == "principal":
        from estructo_ui.janela_principal import JanelaPrincipal
        return JanelaPrincipal()
    if nome == "principal_projeto":
        # aba Projeto do ribbon (C.9.2: comando "Novo edifício" no grupo Dados)
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.ribbon.setCurrentIndex(0)
        return janela
    if nome == "inspector":
        from PySide6.QtCore import QItemSelectionModel
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.arvore.selectionModel().select(janela.item_projeto.index(),
                                              QItemSelectionModel.SelectionFlag.ClearAndSelect)
        return janela
    if nome == "novo_projeto":
        from estructo_ui.janelas.projeto import AssistenteNovoProjeto
        assistente = AssistenteNovoProjeto()
        assistente.show()
        assistente.next()
        assistente.next()
        return assistente
    if nome == "edificio" or nome.startswith("edificio:"):
        # C.9.2: Dados do edifício. "edificio:<aba>" abre na aba pedida (padrão: Pavimentos).
        from estructo.modelo import (Corpo, Edificio, Incendio, Junta, Obra, Pavimento, Projeto,
                                      RegiaoDurabilidade)
        from estructo_ui.janelas.edificio import ABAS_EDIFICIO, JanelaEdificio
        exemplo = Edificio("Torre (exemplo)", "residencial", pavimentos=[
            Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10),
            Pavimento("Cobertura", 31.80, 3.0, "Cobertura"), Pavimento("Ático", 34.80, 2.5, "Outro")])
        projeto = Projeto(obra=Obra("exemplo"), edificios=[exemplo],
                          regioes=[RegiaoDurabilidade("Superestrutura", "II"), RegiaoDurabilidade("Fundação", "III")],
                          incendio=Incendio(60, "NBR 14432 tabela A.1 (exemplo)"))
        torre, garagem = Corpo("Torre"), Corpo("Garagem")
        exemplo.corpos, exemplo.juntas = [torre, garagem], [Junta("J1", torre.id, garagem.id, 0.025)]
        from estructo.modelo import Criterio
        from estructo_ui.janelas.materiais import BIBLIOTECA_PADRAO
        projeto.obra = Obra("Residencial Exemplo", "Cliente (exemplo)", "Recife", "PE", "Rua Exemplo, 100",
                            ["Eng. Rodrigo"])
        projeto.materiais = [m for m in BIBLIOTECA_PADRAO if m.nome in ("C30", "C35", "CA-50", "CA-60")]
        projeto.criterios = [Criterio("gama_c", 1.4, "escritório", autor="Eng. Rodrigo", data="05/11/2026")]
        projeto.revisao = 12
        janela = JanelaEdificio(exemplo, projeto=projeto)
        janela.tabela.selectRow(2)   # Tipo ×10
        aba = nome.partition(":")[2] or "Pavimentos"
        janela.mostrar_aba(aba)
        if aba == "Materiais":
            janela.materiais.tabela.selectRow(0)
        if os.environ.get("ESTRUCTO_ZOOM"):   # captura de etapa: corte aproximado
            janela.show()
            janela.painel_corte.definir_zoom(float(os.environ["ESTRUCTO_ZOOM"]))
        return janela
    if nome == "edificio_cotas" or nome.startswith("edificio_cotas:"):
        # C.9.4: exemplo com Fundação, título, descrição, número do projeto e datas; o Térreo recebe a
        # cota absoluta 812,40 m pelo "Definir cota" (as demais cotas acompanham). "edificio_cotas:<aba>".
        # ESTRUCTO_MODO_COTA=1: só ativa o modo, sem aplicar a cota (etapa anterior).
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto
        from estructo_ui.janelas.edificio import JanelaEdificio
        exemplo = Edificio("Torre (exemplo)", "residencial", pavimentos=[
            Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
            Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10), Pavimento("Cobertura", 31.80, 3.0, "Cobertura"),
            Pavimento("Ático", 34.80, 2.5, "Outro")],
            titulo="Torre Norte — Residencial Exemplo", descricao="Edifício residencial de exemplo.\n"
            "Cotas absolutas a partir do levantamento (exemplo).", criado_em="2026-11-05T09:12:00",
            modificado_em="2026-11-05T14:30:00")
        projeto = Projeto(obra=Obra("Residencial Exemplo", "Cliente (exemplo)", "Recife", "PE", "Rua Exemplo, 100",
                                    ["Eng. Rodrigo"]), numero="2026-031", edificios=[exemplo], revisao=12)
        janela = JanelaEdificio(exemplo, projeto=projeto)
        aba = nome.partition(":")[2] or "Pavimentos"
        janela.mostrar_aba(aba)
        terreo = exemplo.pavimentos[1].id
        janela.selecionar_pavimento(terreo)
        if os.environ.get("ESTRUCTO_MODO_COTA"):
            janela.painel_corte.botao_definir_cota.setChecked(True)
        else:
            janela.definir_cota(terreo, 1, 812.40)
        return janela
    if nome == "edificio_corte_modelo" or nome.startswith("edificio_corte_modelo:"):
        # C.9.7: corte no desenho-modelo, edifício FICTÍCIO (nomes e cotas inventados; nada do desenho
        # enviado pelo Eng. Rodrigo). "edificio_corte_modelo:<variante>" com variantes separadas por "+":
        # sapatas | provisorio | zoom | base (com zoom: rola ao pé) | ampliar | sel_fundacao | sel_rooftop | terreno |
        # sem_selecao | aba=<aba>
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto, Vento
        from estructo_ui.janelas.edificio import JanelaEdificio
        from estructo_ui.widgets.corte_esquematico import EstiloCorteProvisorio
        variantes = set(filter(None, nome.partition(":")[2].split("+")))
        exemplo = Edificio("Torre Fictícia", "residencial", pavimentos=[
            Pavimento("Fundação", -0.20, 0.0, "Fundação"), Pavimento("Térreo", -0.20, 3.40, "Térreo"),
            Pavimento("Lazer", 3.20, 3.60, "Outro"), Pavimento("Tipo", 6.80, 2.95, "Tipo", repeticoes=12),
            Pavimento("Rooftop", 42.20, 3.30, "Outro"), Pavimento("Reserva", 45.50, 2.40, "Outro"),
            Pavimento("Cobertura", 47.90, 3.0, "Cobertura")], titulo="Torre Fictícia (exemplo)")
        if "terreno" in variantes:
            exemplo.vento = Vento(cota_terreno=1.10, origens={"cota_terreno": "levantamento (exemplo)"})
        projeto = Projeto(obra=Obra("Exemplo fictício", autores=["Eng. Rodrigo"]), edificios=[exemplo])
        janela = JanelaEdificio(exemplo, projeto=projeto)
        aba = next((v.partition("=")[2] for v in variantes if v.startswith("aba=")), "Pavimentos")
        janela.mostrar_aba(aba)
        alvo = {"sel_fundacao": 0, "sel_rooftop": 4}
        indice = next((alvo[v] for v in variantes if v in alvo), 3)
        if "sem_selecao" not in variantes:
            janela.selecionar_pavimento(exemplo.pavimentos[indice].id)
        if "sapatas" in variantes:
            janela.painel_corte.seletor_fundacao.setCurrentIndex(janela.painel_corte.seletor_fundacao.findData("sapatas"))
        if "provisorio" in variantes:
            janela.painel_corte.definir_estilo(EstiloCorteProvisorio())
        if "zoom" in variantes:
            janela.show()
            janela.painel_corte.definir_zoom(2.0)
            if "base" in variantes:              # rola até o pé do desenho (solo e fundação)
                QApplication.processEvents()
                barra = janela.painel_corte.rolagem.verticalScrollBar()
                barra.setValue(barra.maximum())
        if "ampliar" in variantes:               # a janela ampliada do corte (botão "Ampliar")
            janela.resize(1366, 768)
            janela.show()
            ampliada = janela.painel_corte.ampliar()
            ampliada._janela_dona = janela       # mantém a janela viva enquanto a captura usa a ampliada
            return ampliada
        return janela
    if nome.startswith("edificio_atp:"):
        # C.9.5: aba Gerais com o grupo da ATP no estado pedido (os mesmos sinais da edição pelo usuário):
        # padrao | cc2_dispensa | cc2_sem_justificativa | cc3_aviso | vida_60 | perfil_2014
        janela = criar("edificio_cotas:Gerais")
        estado = nome.partition(":")[2]
        janela.atp_responsavel.setText("Eng. Avaliador (exemplo), CREA 000000")
        janela.atp_responsavel.textEdited.emit(janela.atp_responsavel.text())
        if estado in ("cc2_dispensa", "cc2_sem_justificativa", "cc3_aviso"):
            janela.classe.setCurrentIndex(janela.classe.findData("CC2"))
            janela.classe.activated.emit(janela.classe.currentIndex())
            janela.atp_dispensada.setChecked(True)
            if estado != "cc2_sem_justificativa":
                janela.atp_justificativa.setText("Acordo de dispensa assinado em 05/11/2026 (exemplo)")
                janela.atp_justificativa.textEdited.emit(janela.atp_justificativa.text())
        if estado == "cc3_aviso":
            janela.classe.setCurrentIndex(janela.classe.findData("CC3"))
            janela.classe.activated.emit(janela.classe.currentIndex())
        if estado in ("vida_60", "perfil_2014"):
            janela.vida_util.setValue(60)
        if estado == "perfil_2014":
            janela.norma.setCurrentText("NBR 6118:2014 (só validação)")
            janela.norma.activated.emit(janela.norma.currentIndex())
        return janela
    if nome == "edificio_novo":
        from estructo.modelo import Obra, Projeto
        from estructo_ui.janelas.edificio import JanelaEdificio, edificio_novo
        projeto = Projeto(obra=Obra("exemplo"))
        return JanelaEdificio(edificio_novo(projeto), projeto=projeto, novo=True)
    if nome == "materiais":
        from estructo.modelo import Obra, Projeto
        from estructo_ui.janelas.materiais import BIBLIOTECA_PADRAO, JanelaMateriais
        janela = JanelaMateriais(Projeto(obra=Obra("exemplo"), materiais=list(BIBLIOTECA_PADRAO)))
        janela.tabela.selectRow(1)
        return janela
    if nome == "secoes":
        from estructo.modelo import Obra, Projeto, Secao
        from estructo_ui.janelas.secoes import JanelaSecoes
        return JanelaSecoes(Projeto(obra=Obra("exemplo"), secoes=[
            Secao("V 20x60", "retangular", {"b": 0.20, "h": 0.60}),
            Secao("VT 20x60", "T", {"bw": 0.20, "h": 0.60, "bf": 0.80, "hf": 0.10})]))
    if nome == "durabilidade":
        from estructo.modelo import Incendio, Obra, Projeto, RegiaoDurabilidade
        from estructo_ui.janelas.durabilidade import JanelaDurabilidade
        return JanelaDurabilidade(Projeto(obra=Obra("exemplo"), regioes=[
            RegiaoDurabilidade("Superestrutura", "II"),
            RegiaoDurabilidade("Fundação", "III", cobrimentos_usuario={"em contato com o solo": 50.0},
                               justificativa="exemplo: exigência do contratante")],
            incendio=Incendio(60, "NBR 14432 tabela A.1 (exemplo)")))
    if nome == "criterios" or nome.startswith(("criterios:", "criterios_pesquisa:")):
        # C.10.2: "criterios:<tipo>" abre na seção do tipo (padrão: CR5, em Vigas);
        # "criterios_pesquisa:<texto>" mostra a pesquisa por código ou nome.
        from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
        from estructo_ui.janelas.criterios import JanelaCriterios
        e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
        projeto = Projeto(obra=Obra("exemplo", autores=["Eng. Rodrigo"]), edificios=[e], criterios=[
            Criterio("inercia_vigas", 0.5, "escritório", autor="Eng. Rodrigo", data="05/11/2026"),
            Criterio("inercia_vigas", 0.35, "pavimento", e.pavimentos[0].id, "Eng. Rodrigo", "05/11/2026"),
            Criterio("flecha_denominador", 300.0, "escritório", autor="Eng. Rodrigo", data="05/11/2026")])
        if nome.startswith("criterios:"):
            return JanelaCriterios(projeto, tipo=nome.partition(":")[2])
        janela = JanelaCriterios(projeto, codigo="CR5")
        if nome.startswith("criterios_pesquisa:"):
            janela.pesquisa.setText(nome.partition(":")[2])
        return janela
    if nome == "principal_criterios":
        # C.10.2: aba Critérios do ribbon (logo depois de Projeto)
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Critérios"))
        return janela
    if nome.startswith("principal_aba:"):
        # C.11: janela principal com a aba <nome> do ribbon aberta (ex.: "principal_aba:Reservatórios")
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index(nome.partition(":")[2]))
        return janela
    if nome in ("biblioteca_avisos", "biblioteca_avisos_comparacao"):
        # C.10.1b/C.10.2: aplicar uma biblioteca formato versão 1 com sobrescrita da flecha. Passa pelo
        # caminho real (JanelaPrincipal.aplicar_biblioteca); a caixa "Biblioteca aberta com avisos" é
        # remontada com o título e o texto que o programa mostrou, e a comparação é a janela real.
        import json
        import tempfile
        from PySide6.QtWidgets import QMessageBox
        from estructo.modelo import Criterio, Obra, Projeto
        from estructo.modelo import biblioteca as bib
        from estructo_ui.janela_principal import JanelaPrincipal
        from estructo_ui.janelas.biblioteca import JanelaAplicarBiblioteca
        caminho = Path(tempfile.mkdtemp()) / ("escritorio-antiga" + bib.EXTENSAO)
        caminho.write_text(json.dumps({"formato": bib.FORMATO, "versao_formato": 1, "biblioteca": {
            "nome": "Escritório (exemplo, formato 1)",
            "criterios": [{"chave": "flecha_denominador", "valor": 300.0, "escopo": "escritório",
                           "autor": "Eng. Rodrigo", "data": "01/10/2026", "id": "antiga"}]}}), encoding="utf-8")
        principal = JanelaPrincipal()
        principal.definir_projeto(Projeto(obra=Obra("exemplo", autores=["Eng. Rodrigo"]),
                                          criterios=[Criterio("gama_c", 1.4, "escritório")]))
        vistos: dict = {}
        original_info = QMessageBox.information
        original_exec = JanelaAplicarBiblioteca.exec
        QMessageBox.information = lambda _pai, titulo, texto, *a, **k: vistos.update(caixa=(titulo, texto))
        JanelaAplicarBiblioteca.exec = lambda self: vistos.update(janela=self) or 0
        try:
            principal.aplicar_biblioteca(str(caminho))
        finally:
            QMessageBox.information, JanelaAplicarBiblioteca.exec = original_info, original_exec
        if nome == "biblioteca_avisos_comparacao":
            return vistos["janela"]
        titulo, texto = vistos["caixa"]
        caixa = QMessageBox(QMessageBox.Icon.Information, titulo, texto, QMessageBox.StandardButton.Ok)
        caixa.setObjectName("caixaBibliotecaAvisos")
        return caixa
    if nome == "biblioteca":
        from estructo.modelo import Criterio, Material, Obra, Projeto
        from estructo.modelo.biblioteca import Biblioteca
        from estructo_ui.janelas.biblioteca import JanelaAplicarBiblioteca
        projeto = Projeto(obra=Obra("exemplo"), materiais=[Material("C30", "concreto", 30.0),
                                                           Material("CA-50", "aço passivo", 500.0, None, 78.5)],
                          criterios=[Criterio("gama_c", 1.5, "escritório")])
        lida = Biblioteca("Escritório (exemplo)", [Material("C30", "concreto", 30.0),
                                                   Material("CA-50", "aço passivo", 500.0, 200000.0, 78.5),
                                                   Material("C40", "concreto", 40.0)],
                          [Criterio("gama_c", 1.4, "escritório"), Criterio("flecha_denominador", 300.0, "escritório")])
        return JanelaAplicarBiblioteca(projeto, lida)
    tela = _criar_d3(nome)
    if tela is not None:
        return tela
    raise SystemExit(f"tela desconhecida: {nome}")


# --- D.3: cenários do aceite da interface -------------------------------------------------------
# Todos com dados de EXEMPLO (nenhum projeto real) e, para camadas CAD e isopletas, só os arquivos
# SINTÉTICOS de tests/dados/ (os arquivos reais do escritório nunca entram no repositório).
DADOS_TESTE = Path(__file__).resolve().parents[1] / "tests" / "dados"


def _edificio_exemplo(vento: bool = False, reducao: bool = False):
    import math
    from estructo.modelo import DirecaoVento, Edificio, LinhaReducao, Pavimento, ReducaoSobrecarga, Vento
    from estructo.normas.reducao_6120 import tabela_modelo_1980
    e = Edificio("Torre (exemplo)", "residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10), Pavimento("Cobertura", 31.80, 3.0, "Cobertura")],
        titulo="Torre Norte — Residencial Exemplo")
    if vento:
        e.vento = Vento(40.0, categoria="IV", classe="B", grupo_s3=2,
                        origens={"v0": "isopleta (exemplo)", "categoria": "urbana densa (exemplo)",
                                 "classe": "fachada 34 m (exemplo)", "grupo_s3": "residencial (exemplo)"},
                        direcoes=[DirecaoVento("X+", 0.0, 1.30, 20.0, {"ca": "figura 4 (exemplo)",
                                                                        "largura": "planta (exemplo)"}),
                                  DirecaoVento("Y+", math.pi / 2, 1.10, 30.0, {"ca": "figura 4 (exemplo)",
                                                                                "largura": "planta (exemplo)"})])
    if reducao:
        e.reducao_sobrecarga = ReducaoSobrecarga(True, [LinhaReducao(l.pisos, l.percentual, "conferido (exemplo)")
                                                        for l in tabela_modelo_1980()])
    return e


def _projeto_exemplo():
    from estructo.modelo import Criterio, Incendio, Obra, Projeto, RegiaoDurabilidade, Secao
    from estructo_ui.janelas.materiais import BIBLIOTECA_PADRAO
    return Projeto(obra=Obra("Residencial Exemplo", "Cliente (exemplo)", "Recife", "PE", "Rua Exemplo, 100",
                             ["Eng. Rodrigo"]), numero="2026-031", edificios=[_edificio_exemplo()],
                   materiais=[m for m in BIBLIOTECA_PADRAO if m.nome in ("C30", "C35", "CA-50", "CA-60")],
                   secoes=[Secao("V 20x60", "retangular", {"b": 0.20, "h": 0.60})],
                   regioes=[RegiaoDurabilidade("Superestrutura", "II")],
                   incendio=Incendio(60, "NBR 14432 tabela A.1 (exemplo)"),
                   criterios=[Criterio("gama_c", 1.4, "escritório", autor="Eng. Rodrigo", data="05/11/2026")])


def _principal(com_projeto: bool = True):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    janela.resize(1366, 768)
    if com_projeto:
        janela.definir_projeto(_projeto_exemplo())
    return janela


class Composicao:
    """Janela + janela flutuante (menu, lista da pesquisa) numa imagem só: o `grab()` de uma
    janela não inclui as janelas de nível superior abertas sobre ela. `preparar(base)` abre a
    flutuante depois do redimensionamento e devolve (widget, posição relativa à base)."""

    def __init__(self, base, preparar) -> None:
        self.base, self.preparar = base, preparar

    def resize(self, largura: int, altura: int) -> None:
        self.base.resize(largura, altura)

    def show(self) -> None:
        self.base.show()

    def grab(self):
        from PySide6.QtGui import QPainter
        app = QApplication.instance()
        for _ in range(5):
            app.processEvents()
        flutuante, posicao = self.preparar(self.base)
        for _ in range(5):
            app.processEvents()
        imagem = self.base.grab()
        pintor = QPainter(imagem)
        pintor.drawPixmap(posicao, flutuante.grab())
        pintor.end()
        return imagem


class Recorte:
    """Parte da janela, ampliada 2× (detalhes pequenos como os botões dos painéis)."""

    def __init__(self, base, qual: str) -> None:
        self.base, self.qual = base, qual

    def resize(self, largura: int, altura: int) -> None:
        self.base.resize(largura, altura)

    def show(self) -> None:
        self.base.show()

    def grab(self):
        from PySide6.QtCore import QRect, Qt
        from PySide6.QtGui import QPainter, QPixmap
        app = QApplication.instance()
        for _ in range(5):
            app.processEvents()
        j = self.base
        if self.qual == "d3_barra_de_estado":
            barra = j.statusBar()
            imagem = barra.grab()
        else:
            partes = []
            for dock in (j.painel_projeto, j.painel_propriedades):
                topo = dock.mapTo(j, dock.rect().topLeft())
                partes.append(j.grab(QRect(topo.x(), topo.y(), dock.width(), 34)))
            imagem = QPixmap(sum(p.width() for p in partes) + 24, max(p.height() for p in partes))
            imagem.fill(Qt.GlobalColor.white)
            pintor = QPainter(imagem)
            x = 0
            for p in partes:
                pintor.drawPixmap(x, 0, p)
                x += p.width() + 24
            pintor.end()
        return imagem.scaled(imagem.width() * 2, imagem.height() * 2,
                             Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


def _criar_d3(nome: str):
    base, _, arg = nome.partition(":")
    if base == "d3_principal":
        # "d3_principal:<aba>" com o projeto de exemplo; "d3_principal:vazio" sem projeto
        janela = _principal(com_projeto=arg != "vazio")
        if arg and arg != "vazio":
            janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index(arg))
        return janela
    if base == "d3_inspector":
        from PySide6.QtCore import QItemSelectionModel
        janela = _principal()
        janela.ribbon.setCurrentIndex(0)
        janela.arvore.selectionModel().select(janela.item_projeto.index(),
                                              QItemSelectionModel.SelectionFlag.ClearAndSelect)
        return janela
    if base == "d3_em_construcao":
        # comando ainda sem ação: aviso no painel Comandos e na barra de estado
        janela = _principal()
        janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Vigas"))
        janela.registro.executar("vigas.lancar")
        janela.painel_comandos.raise_()
        return janela
    if base == "d3_menu_paineis":
        janela = _principal()
        janela.ribbon.setCurrentIndex(0)

        def preparar(j):
            botao = j.ribbon.botoes["janela.paineis"]
            ponto = botao.mapTo(j, botao.rect().bottomLeft())
            j.menu_paineis.popup(j.mapToGlobal(ponto))
            return j.menu_paineis, ponto
        return Composicao(janela, preparar)
    if base in ("d3_pesquisa", "d3_pesquisa_enter"):
        # "d3_pesquisa:<texto>": texto digitado na pesquisa, com a lista de sugestões aberta (desde a
        # correção C1 do D.3; a lista vem de `JanelaPrincipal.sugerir_comandos`, a mesma busca do Enter).
        # "d3_pesquisa_enter:<texto>": Enter executa o primeiro comando achado (sem acento e sem caixa).
        janela = _principal()
        if base == "d3_pesquisa_enter":
            janela._executar_da_pesquisa(arg)
            janela.painel_comandos.raise_()
            return janela

        def preparar(j):
            from PySide6.QtCore import QPoint
            campo = j.barra_topo.pesquisa
            campo.setFocus()
            campo.setText(arg)
            j.sugerir_comandos(arg)
            lista = j.completador.popup()
            linhas = max(1, min(j.completador.completionCount(), 10))
            lista.resize(max(campo.width(), 420), lista.sizeHintForRow(0) * linhas + 8)
            ponto = campo.mapTo(j, campo.rect().bottomLeft())
            return lista, QPoint(min(ponto.x(), j.width() - lista.width()), ponto.y())
        return Composicao(janela, preparar)
    if base in ("d3_cabecalho_paineis", "d3_barra_de_estado"):
        # Recorte ampliado (2×) para conferir detalhes pequenos: cabeçalhos dos painéis Projeto e
        # Propriedades (V7: fechar e destacar com ícones próprios) ou a barra de estado (C2).
        janela = _principal()
        return Recorte(janela, base)
    if base == "d3_novo_projeto":
        # "d3_novo_projeto:<n>" página n (1 a 4) do assistente, com dados de exemplo
        from estructo_ui.janelas.projeto import AssistenteNovoProjeto
        a = AssistenteNovoProjeto()
        a.obra.setText("Residencial Exemplo")
        a.cliente.setText("Cliente (exemplo)")
        a.autores.setText("Eng. Rodrigo")
        a.edificio.setText("Torre Norte")
        a.cidade.setText("Recife")
        a.uf.setText("PE")
        a.show()
        for _ in range(int(arg or 1) - 1):
            a.next()
        return a
    if base == "d3_edificio_cargas":
        # aba Cargas com vento e redução já informados (resumos preenchidos)
        from estructo.modelo import Obra, Projeto
        from estructo_ui.janelas.edificio import JanelaEdificio
        e = _edificio_exemplo(vento=True, reducao=True)
        janela = JanelaEdificio(e, projeto=Projeto(obra=Obra("Residencial Exemplo"), edificios=[e]))
        janela.mostrar_aba("Cargas")
        return janela
    if base == "d3_vento":
        # "d3_vento:dados" | "forcas" | "mapa" (sem arquivo, clique em Brasília) | "isopletas" (sintéticas)
        from estructo_ui.janelas.vento import JanelaVento
        janela = JanelaVento(_edificio_exemplo(vento=True))
        if arg == "forcas":
            janela.abas_resultado.setCurrentIndex(1)
        if arg in ("mapa", "isopletas"):
            janela.mostrar_mapa()
            p = janela.painel_mapa
            if arg == "isopletas":
                p.importar(str(DADOS_TESTE / "isopletas_sintetico.geojson"))
                p.mapa.enquadrar_isopletas()
                p.mapa.pontoClicado.emit(10.3, 0.5)      # entre as isopletas sintéticas de 35 e 40 m/s
            else:
                p.mapa.pontoClicado.emit(-47.8825, -15.7942)   # Brasília (DF)
        return janela
    if base == "d3_reducao":
        # "d3_reducao:padrao" (desligada) | "ligada" (tabela conferida, quadro por ocorrência)
        from estructo_ui.janelas.reducao import JanelaReducao
        return JanelaReducao(_edificio_exemplo(reducao=arg == "ligada"))
    if base == "d3_configuracoes":
        # "d3_configuracoes:<aba>" (Geral, Atalhos, Pastas, Recuperação automática)
        from estructo_ui.comandos import RegistroComandos
        from estructo_ui.janela_principal import configuracoes_do_usuario
        from estructo_ui.janelas.configuracoes import JanelaConfiguracoes
        from estructo_ui.preferencias import valores_padrao
        janela = JanelaConfiguracoes(valores_padrao(), RegistroComandos(configuracoes_do_usuario()),
                                     perfil_do_projeto="TQS")
        janela.mostrar_aba(arg or "Geral")
        return janela
    if base == "d3_recuperacao":
        from estructo_ui.janelas.recuperacao import JanelaRecuperacao
        from estructo_ui.recuperacao import CopiaRecuperacao
        pasta = Path(os.environ.get("ESTRUCTO_PASTA_CAPTURA", "."))
        return JanelaRecuperacao([
            CopiaRecuperacao("residencial-exemplo", pasta / "residencial-exemplo.rec.json",
                             r"C:\Projetos\Residencial Exemplo.estructo.json", "Residencial Exemplo",
                             "2026-11-05T14:32:10", "s1"),
            CopiaRecuperacao("sem-nome", pasta / "sem-nome.rec.json", None, "Obra nova (exemplo)",
                             "2026-11-05T15:05:44", "s1")])
    if base == "d3_camadas":
        # "d3_camadas:vazia" | "formas" | "armaduras" | "problemas" (arquivo sintético com linhas recusadas)
        from estructo.exportacao.camadas_tqs import TipoDesenho
        from estructo_ui.camadas_cad import CamadasCad
        from estructo_ui.janela_principal import configuracoes_do_usuario
        from estructo_ui.janelas import camadas_cad as modulo
        from estructo_ui.preferencias import Preferencias
        camadas = CamadasCad(Preferencias(configuracoes_do_usuario()))
        camadas.carregar()
        janela = modulo.JanelaCamadasCad(camadas)
        if arg in ("formas", "armaduras"):
            janela.importar(TipoDesenho.FORMAS, str(DADOS_TESTE / "camadas_formas_sintetico.dat"))
            janela.importar(TipoDesenho.ARMADURAS, str(DADOS_TESTE / "camadas_armaduras_sintetico.dat"))
            janela.mostrar_tipo(TipoDesenho(TipoDesenho.FORMAS if arg == "formas" else TipoDesenho.ARMADURAS))
        if arg == "problemas":
            original = modulo.confirmar
            modulo.confirmar = lambda *a, **k: True        # o usuário aceita usar as regras válidas
            try:
                janela.importar(TipoDesenho.FORMAS, str(DADOS_TESTE / "camadas_invalido_sintetico.dat"))
            finally:
                modulo.confirmar = original
        return janela
    if base == "d3_modelador":
        # "d3_modelador:<modo>" lado_a_lado (padrão) | so_planta | empilhado | destacado | janela_3d
        from estructo_ui import modelador as md
        janela = _principal()
        janela.show()
        janela.entrar_no_modelador()
        janela.showNormal()
        janela.resize(1366, 768)
        comandos = {"so_planta": md.COMANDO_3D_SO_PLANTA, "empilhado": md.COMANDO_3D_EMPILHADO,
                    "destacado": md.COMANDO_3D_DESTACAR, "janela_3d": md.COMANDO_3D_DESTACAR}
        if arg in comandos:
            janela.registro.executar(comandos[arg])
        if arg == "janela_3d":
            return janela.area.janela_3d
        return janela
    return None


def _isolar_preferencias() -> None:
    """D.3: a captura nunca lê nem grava as preferências reais do usuário (layout, isopletas,
    camadas CAD, atalhos): tudo num ini temporário, como nos testes (tests/conftest.py).
    ESTRUCTO_CAPTURA_PREFERENCIAS_REAIS=1 desliga o isolamento."""
    if os.environ.get("ESTRUCTO_CAPTURA_PREFERENCIAS_REAIS"):
        return
    import tempfile
    from PySide6.QtCore import QSettings
    from estructo_ui import janela_principal, preferencias
    pasta = Path(tempfile.mkdtemp(prefix="estructo-captura-"))
    (pasta / "documentos").mkdir()
    os.environ["ESTRUCTO_PASTA_CAPTURA"] = str(pasta)
    janela_principal.configuracoes_do_usuario = lambda: QSettings(str(pasta / "usuario.ini"),
                                                                  QSettings.Format.IniFormat)
    preferencias.pasta_documentos = lambda: str(pasta / "documentos")
    preferencias.pasta_recuperacao_padrao = lambda: str(pasta / "recuperacao")


# Roteiro de capturas do D.3 (docs/capturas/D3/): (descrição, cenário, tamanho ou None = tamanho de abertura
# [, variáveis de ambiente]). O arquivo é NN-descrição.png, NN na ordem da lista (01, 02, ...).
TELA = "1366x768"
ROTEIRO_D3 = [
    ("janela-principal-sem-projeto", "d3_principal:vazio", TELA),
    ("janela-principal-com-projeto-exemplo", "d3_principal", TELA),
    ("ribbon-projeto", "d3_principal:Projeto", TELA),
    ("ribbon-criterios", "d3_principal:Critérios", TELA),
    ("ribbon-modelagem", "d3_principal:Modelagem", TELA),
    ("ribbon-vigas", "d3_principal:Vigas", TELA),
    ("ribbon-pilares", "d3_principal:Pilares", TELA),
    ("ribbon-lajes", "d3_principal:Lajes", TELA),
    ("ribbon-fundacoes", "d3_principal:Fundações", TELA),
    ("ribbon-reservatorios", "d3_principal:Reservatórios", TELA),
    ("ribbon-muros-de-arrimo", "d3_principal:Muros de arrimo", TELA),
    ("ribbon-protensao", "d3_principal:Protensão", TELA),
    ("ribbon-analise", "d3_principal:Análise", TELA),
    ("ribbon-detalhamento", "d3_principal:Detalhamento", TELA),
    ("ribbon-bim", "d3_principal:BIM", TELA),
    ("inspector-projeto", "d3_inspector", TELA),
    ("menu-paineis", "d3_menu_paineis", TELA),
    ("comando-em-construcao", "d3_em_construcao", TELA),
    ("pesquisa-lista-de-sugestoes-sem-acento", "d3_pesquisa:criterios", TELA),
    ("pesquisa-enter-executa-sem-acento", "d3_pesquisa_enter:consistencia", TELA),
    ("novo-projeto-1-identificacao", "d3_novo_projeto:1", None),
    ("novo-projeto-2-local", "d3_novo_projeto:2", None),
    ("novo-projeto-3-unidades-norma", "d3_novo_projeto:3", None),
    ("novo-projeto-4-resumo", "d3_novo_projeto:4", None),
    ("edificio-gerais", "edificio_atp:padrao", TELA),
    ("edificio-modelo", "edificio:Modelo", TELA),
    ("edificio-pavimentos-corte", "edificio:Pavimentos", TELA),
    ("edificio-materiais", "edificio:Materiais", TELA),
    ("edificio-cobrimentos-incendio", "edificio:Cobrimentos e incêndio", TELA),
    ("edificio-cargas", "d3_edificio_cargas", TELA),
    ("edificio-criterios", "edificio:Critérios", TELA),
    ("edificio-gerenciamento", "edificio_cotas:Gerenciamento", TELA),
    ("edificio-definir-cota-modo", "edificio_cotas:Pavimentos", TELA, {"ESTRUCTO_MODO_COTA": "1"}),
    ("edificio-cota-absoluta-aplicada", "edificio_cotas:Pavimentos", TELA),
    ("edificio-novo-com-fundacao", "edificio_novo", TELA),
    ("materiais", "materiais", TELA),
    ("secoes", "secoes", TELA),
    ("durabilidade-incendio", "durabilidade", TELA),
    ("criterios-vigas", "criterios", TELA),
    ("criterios-pesquisa", "criterios_pesquisa:flecha", TELA),
    ("biblioteca-comparacao", "biblioteca", None),
    ("vento-dados-e-resultados", "d3_vento:dados", TELA),
    ("vento-forcas-por-direcao", "d3_vento:forcas", TELA),
    ("vento-mapa-sem-arquivo-brasilia", "d3_vento:mapa", TELA),
    ("vento-mapa-isopletas-sinteticas", "d3_vento:isopletas", TELA),
    ("reducao-padrao-desligada", "d3_reducao:padrao", TELA),
    ("reducao-ligada-quadro", "d3_reducao:ligada", TELA),
    ("configuracoes-geral", "d3_configuracoes:Geral", None),
    ("configuracoes-atalhos", "d3_configuracoes:Atalhos", None),
    ("configuracoes-pastas", "d3_configuracoes:Pastas", None),
    ("configuracoes-recuperacao", "d3_configuracoes:Recuperação automática", None),
    ("recuperacao-aviso-na-abertura", "d3_recuperacao", None),
    ("camadas-cad-sem-tabelas", "d3_camadas:vazia", None),
    ("camadas-cad-formas", "d3_camadas:formas", None),
    ("camadas-cad-armaduras", "d3_camadas:armaduras", None),
    ("camadas-cad-problemas-da-leitura", "d3_camadas:problemas", None),
    ("modelador-planta-e-3d-lado-a-lado", "d3_modelador", TELA),
    ("modelador-so-planta", "d3_modelador:so_planta", TELA),
    ("modelador-empilhados", "d3_modelador:empilhado", TELA),
    ("modelador-3d-destacado", "d3_modelador:destacado", TELA),
    ("janela-3d-propria", "d3_modelador:janela_3d", "1000x640"),
    # Correções pedidas após a preparação do material (C1, V7, C2 de docs/interface/pendencias-conceito-a.md).
    # Cenário None = etapa histórica guardada (não é regerada; o lote só mantém a numeração).
    ("correcao-c1-antes-pesquisa-sem-lista", None, None),
    ("correcao-c1-depois-lista-de-sugestoes", "d3_pesquisa:consistencia", TELA),
    ("correcao-v7-cabecalhos-dos-paineis-fechar-visivel", "d3_cabecalho_paineis", TELA),
    ("correcao-c2-barra-de-estado-completo-com-avisos", "d3_barra_de_estado", TELA),
    ("correcao-c2-resumo-do-assistente-com-avisos", "d3_novo_projeto:4", None),
]


def lote_d3(pasta: Path) -> None:
    """Gera todas as capturas do D.3, cada uma num processo próprio (nenhum estado vaza entre telas)."""
    import subprocess
    pasta.mkdir(parents=True, exist_ok=True)
    for numero, entrada in enumerate(ROTEIRO_D3, start=1):
        descricao, cenario, tamanho = entrada[:3]
        arquivo = f"{numero:02d}-{descricao}"
        if cenario is None:
            continue
        ambiente = dict(os.environ, **(entrada[3] if len(entrada) > 3 else {}))
        comando = [sys.executable, __file__, cenario, str(pasta / f"{arquivo}.png")] + ([tamanho] if tamanho else [])
        subprocess.run(comando, check=True, env=ambiente)


def main() -> None:
    if sys.argv[1] == "--lote-d3":
        lote_d3(Path(sys.argv[2] if len(sys.argv) > 2 else "docs/capturas/D3"))
        return
    nome, destino = sys.argv[1], Path(sys.argv[2])
    app = QApplication.instance() or QApplication(sys.argv)
    aplicar_tema(app)
    _isolar_preferencias()
    tela = criar(nome)
    if len(sys.argv) > 3:
        largura, altura = (int(x) for x in sys.argv[3].lower().split("x"))
        tela.resize(largura, altura)
    tela.show()
    for _ in range(5):
        app.processEvents()
    destino.parent.mkdir(parents=True, exist_ok=True)
    tela.grab().save(str(destino))
    print(destino)


if __name__ == "__main__":
    main()
