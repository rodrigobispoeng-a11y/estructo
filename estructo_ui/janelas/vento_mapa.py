"""Aba "Mapa de isopletas" do editor de vento (C.12.3b).

Mapa do Brasil com as UFs (Natural Earth, domínio público, `estructo.geografia`) e as isopletas do
arquivo do escritório (`estructo.cargas.isopletas`). Clicar num ponto mostra o marcador, a UF e o
resultado da consulta do domínio (V0 sugerido com a origem, ou "sem sugestão" com o motivo da
DUVIDAS D-16). O botão "Usar este V0" só preenche o campo V0 e a origem no formulário do editor;
quem grava é o OK do editor e depois o OK da janela Dados do edifício (um passo de desfazer).
Nada é aplicado sozinho.

Direito autoral: a figura das isopletas da NBR 6123 não acompanha o programa. Só o caminho do
arquivo vai para as preferências (D.1), como as camadas CAD; o conteúdo nunca é copiado.

Regra da consulta: só a conservadora (`REGRA_MAIOR`, D-16). A interpolação do domínio não é
oferecida aqui por não ser conservadora.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QScrollArea, QSizePolicy, QSplitter, QToolButton, QVBoxLayout, QWidget,
)

from estructo.cargas.isopletas import DUVIDA, REGRA_MAIOR, ConsultaV0, IsopletasInvalidas
from estructo.geografia import ContornoInvalido, contorno_padrao
from estructo_ui import isopletas as iso_ui
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.preferencias import Preferencias
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone
from estructo_ui.widgets.mapa_isopletas import MapaIsopletasWidget, texto_v0

CAMINHO_FORMATO = Path(__file__).resolve().parents[2] / "docs" / "formatos" / "isopletas.md"
SEM_ARQUIVO = ("Nenhum arquivo de isopletas importado. As isopletas da NBR 6123 vêm de um arquivo digitalizado "
               "pelo escritório a partir do seu exemplar licenciado da norma: por direito autoral, a figura não "
               "acompanha o programa. Importe o arquivo (GeoJSON) com o botão acima; o formato está em ")
CLIQUE = "Clique no mapa, no local da obra, para consultar V0."
NOTA_USAR = ("\"Usar este V0\" preenche o campo V0 e a origem no formulário à esquerda; nada é gravado até o OK "
             "do editor e o OK da janela Dados do edifício.")
FILTRO_ARQUIVO = "Isopletas GeoJSON (*.geojson *.json);;Todos os arquivos (*)"


def texto_faixa(norma: str | None) -> str:
    """Faixa permanente: de onde vêm as isopletas e qual regra a consulta usa."""
    return (f"Isopletas do arquivo do escritório ({norma or 'nenhum arquivo importado'}); "
            f"regra conservadora {DUVIDA} (maior valor entre as isopletas que cercam o ponto).")


def _graus(v: float) -> str:
    return f"{v:.4f}".replace(".", ",") + "°"


def texto_ponto(lon: float, lat: float) -> str:
    return f"lon {_graus(lon)}, lat {_graus(lat)}"


def texto_uf(uf) -> str:
    return f"{uf.sigla} ({uf.nome})" if uf is not None else "fora das UFs do Brasil"


class PainelMapaIsopletas(QWidget):
    """Mapa, arquivo e consulta. `usarV0(v0 m/s, origem)` quando o usuário confirma."""

    usarV0 = Signal(float, str)

    def __init__(self, preferencias: Preferencias, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("painelMapaIsopletas")
        self.preferencias = preferencias
        self.estado = iso_ui.EstadoIsopletas()
        self.consulta: ConsultaV0 | None = None
        self.ponto: tuple[float, float] | None = None
        self.uf_ponto = None
        self.erro_contorno = ""
        try:
            self.contorno = contorno_padrao()
        except ContornoInvalido as erro:   # arquivo distribuído estragado: mapa vazio, com o erro
            self.contorno = None
            self.erro_contorno = f"Contorno das UFs ilegível: {erro}"

        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(6, 6, 6, 6)
        self.faixa = faixa_aviso(texto_faixa(None), "ambar", "aviso")
        self.faixa.setObjectName("faixaIsopletas")
        self.texto_faixa_rotulo = self.faixa.findChildren(QLabel)[1]
        self.texto_faixa_rotulo.setObjectName("textoFaixaIsopletas")
        self.texto_faixa_rotulo.setWordWrap(True)
        self.faixa.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        coluna.addWidget(self.faixa)

        barra = QHBoxLayout()
        self.botao_importar = QPushButton(icone("abrir"), "Importar isopletas…")
        self.botao_importar.setObjectName("importarIsopletas")
        self.botao_importar.setToolTip("Arquivo GeoJSON digitalizado pelo escritório (docs/formatos/isopletas.md). "
                                       "Só o caminho é guardado nas preferências.")
        self.botao_esquecer = QPushButton("Deixar de usar")
        self.botao_esquecer.setObjectName("esquecerIsopletas")
        self.botao_esquecer.setToolTip("O mapa fica sem isopletas; o arquivo não é apagado nem alterado.")
        barra.addWidget(self.botao_importar)
        barra.addWidget(self.botao_esquecer)
        barra.addSpacing(12)
        self.mapa = MapaIsopletasWidget()
        for nome, dica, acao in (("zoom_menos", "Afastar", self.mapa.zoom_menos),
                                 ("zoom_mais", "Aproximar", self.mapa.zoom_mais),
                                 ("enquadrar", "Enquadrar o Brasil", self.mapa.enquadrar_brasil)):
            b = QToolButton()
            b.setIcon(icone(nome))
            b.setToolTip(dica)
            b.setObjectName(f"mapa_{nome}")
            b.clicked.connect(acao)
            barra.addWidget(b)
        self.botao_enquadrar_iso = QToolButton()
        self.botao_enquadrar_iso.setText("Isopletas")
        self.botao_enquadrar_iso.setToolTip("Enquadrar as linhas do arquivo")
        self.botao_enquadrar_iso.setObjectName("mapa_enquadrar_isopletas")
        self.botao_enquadrar_iso.clicked.connect(self.mapa.enquadrar_isopletas)
        barra.addWidget(self.botao_enquadrar_iso)
        barra.addSpacing(12)
        self.cursor = QLabel("")
        self.cursor.setObjectName("cursorMapa")
        self.cursor.setStyleSheet(f"color:{CORES.texto_secundario};")
        barra.addWidget(self.cursor, 1)
        coluna.addLayout(barra)

        divisor = QSplitter()
        divisor.addWidget(self.mapa)
        lateral = QScrollArea()
        lateral.setWidgetResizable(True)
        lateral.setFrameShape(QFrame.Shape.NoFrame)
        lateral.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lateral.setWidget(self._lateral())
        lateral.setMinimumWidth(300)
        divisor.addWidget(lateral)
        divisor.setStretchFactor(0, 1)
        divisor.setStretchFactor(1, 0)
        divisor.setSizes([560, 320])
        coluna.addWidget(divisor, 1)
        self.divisor = divisor

        if self.contorno is not None:
            self.mapa.definir_contorno(self.contorno)
        self.mapa.pontoClicado.connect(self.consultar)
        self.mapa.cursorMovido.connect(self._ao_mover_cursor)
        self.mapa.cursorSaiu.connect(lambda: self.cursor.setText(""))
        self.botao_importar.clicked.connect(self.importar_com_dialogo)
        self.botao_esquecer.clicked.connect(self.esquecer)
        self.botao_usar.clicked.connect(self.usar_v0)
        self.definir_estado(iso_ui.carregar(preferencias))

    # --- montagem ---------------------------------------------------------------------
    @staticmethod
    def _secundario(texto: str = "", nome: str = "") -> QLabel:
        r = QLabel(texto)
        r.setWordWrap(True)
        r.setStyleSheet(f"color:{CORES.texto_secundario};")
        r.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        if nome:
            r.setObjectName(nome)
        return r

    def _lateral(self) -> QWidget:
        conteudo = QWidget()
        coluna = QVBoxLayout(conteudo)
        coluna.setContentsMargins(0, 0, 4, 0)

        g = QGroupBox("Arquivo de isopletas")
        caixa = QVBoxLayout(g)
        self.sem_arquivo = QLabel()
        self.sem_arquivo.setObjectName("semArquivoIsopletas")
        self.sem_arquivo.setWordWrap(True)
        self.sem_arquivo.setTextFormat(Qt.TextFormat.RichText)
        self.sem_arquivo.setOpenExternalLinks(True)
        destino = CAMINHO_FORMATO.as_uri() if CAMINHO_FORMATO.exists() else ""
        link = (f'<a href="{destino}">docs/formatos/isopletas.md</a>' if destino
                else "docs/formatos/isopletas.md")
        self.sem_arquivo.setText(SEM_ARQUIVO + link + ".")
        caixa.addWidget(self.sem_arquivo)
        self.aviso_arquivo = faixa_aviso("", "ambar", "aviso")
        self.aviso_arquivo.setObjectName("avisoArquivoIsopletas")
        self.texto_aviso_arquivo = self.aviso_arquivo.findChildren(QLabel)[1]
        self.texto_aviso_arquivo.setWordWrap(True)
        caixa.addWidget(self.aviso_arquivo)
        self.erro_importacao = faixa_aviso("", "erro", "erro")
        self.erro_importacao.setObjectName("erroImportacaoIsopletas")
        self.texto_erro_importacao = self.erro_importacao.findChildren(QLabel)[1]
        self.texto_erro_importacao.setWordWrap(True)
        self.erro_importacao.hide()
        caixa.addWidget(self.erro_importacao)
        self.caminho = self._secundario(nome="caminhoIsopletas")
        caixa.addWidget(self.caminho)
        self.metadados = QWidget()
        f = QFormLayout(self.metadados)
        f.setContentsMargins(0, 0, 0, 0)
        self.rotulos_meta: dict[str, QLabel] = {}
        for chave, titulo in (("norma", "Norma"), ("fonte", "Fonte"), ("digitalizado_por", "Digitalizado por"),
                              ("data", "Data"), ("linhas", "Isopletas")):
            r = QLabel()
            r.setWordWrap(True)
            r.setObjectName(f"meta_{chave}")
            r.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.rotulos_meta[chave] = r
            f.addRow(titulo, r)
        caixa.addWidget(self.metadados)
        self.lista_avisos = QListWidget()
        self.lista_avisos.setObjectName("avisosIsopletas")
        self.lista_avisos.setMaximumHeight(130)
        self.lista_avisos.setWordWrap(True)
        self.lista_avisos.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        caixa.addWidget(self.lista_avisos)
        coluna.addWidget(g)

        g = QGroupBox("Ponto escolhido")
        caixa = QVBoxLayout(g)
        self.texto_ponto = self._secundario(CLIQUE, "pontoIsopletas")
        caixa.addWidget(self.texto_ponto)
        linha = QHBoxLayout()
        self.icone_resultado = QLabel()
        self.icone_resultado.setObjectName("iconeResultadoIsopletas")
        linha.addWidget(self.icone_resultado, 0, Qt.AlignmentFlag.AlignTop)
        self.resultado = QLabel()
        self.resultado.setObjectName("resultadoIsopletas")
        self.resultado.setWordWrap(True)
        self.resultado.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        linha.addWidget(self.resultado, 1)
        caixa.addLayout(linha)
        self.origem = self._secundario(nome="origemConsultaIsopletas")
        caixa.addWidget(self.origem)
        self.candidatas = self._secundario(nome="candidatasIsopletas")
        caixa.addWidget(self.candidatas)
        self.botao_usar = QPushButton("Usar este V0")
        self.botao_usar.setObjectName("usarV0Isopletas")
        self.botao_usar.setProperty("papel", "principal")
        caixa.addWidget(self.botao_usar, 0, Qt.AlignmentFlag.AlignLeft)
        self.confirmacao = self._secundario(nome="confirmacaoIsopletas")
        caixa.addWidget(self.confirmacao)
        caixa.addWidget(self._secundario(NOTA_USAR))
        coluna.addWidget(g)
        coluna.addStretch(1)
        return conteudo

    # --- arquivo ----------------------------------------------------------------------
    def definir_estado(self, estado: iso_ui.EstadoIsopletas) -> None:
        self.estado = estado
        m = estado.mapa
        self.mapa.definir_isopletas(m)
        self.texto_faixa_rotulo.setText(texto_faixa(m.norma if m else None))
        self.sem_arquivo.setVisible(m is None)
        self.aviso_arquivo.setVisible(bool(estado.aviso or self.erro_contorno))
        self.texto_aviso_arquivo.setText("\n".join(t for t in (self.erro_contorno, estado.aviso) if t))
        self.caminho.setText(f"Arquivo: {estado.caminho}" if estado.caminho else "")
        self.caminho.setVisible(bool(estado.caminho))
        self.metadados.setVisible(m is not None)
        self.botao_esquecer.setEnabled(bool(estado.caminho))
        self.botao_enquadrar_iso.setEnabled(m is not None)
        if m is not None:
            self.rotulos_meta["norma"].setText(m.norma)
            self.rotulos_meta["fonte"].setText(m.fonte)
            self.rotulos_meta["digitalizado_por"].setText(m.digitalizado_por)
            self.rotulos_meta["data"].setText(m.data)
            valores = ", ".join(texto_v0(v).removesuffix(" m/s") for v in m.valores)
            self.rotulos_meta["linhas"].setText(f"{len(m.isopletas)} linha(s); valores {valores} m/s")
        self._listar(estado.problemas, m.avisos if m else ())
        # o ponto escolhido continua; a consulta é refeita com o arquivo novo (ou some, sem arquivo)
        if self.ponto is not None:
            self.consultar(*self.ponto)
        else:
            self._mostrar_consulta()

    def _listar(self, erros, avisos) -> None:
        self.lista_avisos.clear()
        for p in erros:
            QListWidgetItem(icone("erro"), f"Erro: {p}", self.lista_avisos)
        for p in avisos:
            QListWidgetItem(icone("aviso"), f"Aviso: {p}", self.lista_avisos)
        self.lista_avisos.setVisible(self.lista_avisos.count() > 0)

    def importar_com_dialogo(self) -> bool:
        caminho, _ = QFileDialog.getOpenFileName(self, "Importar isopletas",
                                                 self.preferencias.pasta_para_dialogo("bibliotecas"), FILTRO_ARQUIVO)
        return self.importar(caminho) if caminho else False

    def importar(self, caminho: str) -> bool:
        """Lê o arquivo; válido: passa a usar (caminho nas preferências). Inválido: mensagem com os
        problemas, e o arquivo em uso (se houver) continua."""
        try:
            mapa = iso_ui.ler(caminho)
        except IsopletasInvalidas as erro:
            n = len(erro.problemas)
            self.texto_erro_importacao.setText(
                f"Arquivo {Path(caminho).name} recusado ({n} problema{'s' if n != 1 else ''}); "
                f"nada foi alterado. Corrija o arquivo (formato em docs/formatos/isopletas.md).")
            self.erro_importacao.show()
            self._listar(erro.problemas, ())
            return False
        self.erro_importacao.hide()
        self.definir_estado(iso_ui.adotar(self.preferencias, caminho, mapa))
        self.mapa.enquadrar_isopletas()
        return True

    def esquecer(self) -> None:
        self.erro_importacao.hide()
        self.definir_estado(iso_ui.esquecer(self.preferencias))

    # --- consulta ---------------------------------------------------------------------
    def _uf(self, lon: float, lat: float):
        return self.contorno.uf_em(lon, lat) if self.contorno is not None else None

    def _ao_mover_cursor(self, lon: float, lat: float) -> None:
        self.cursor.setText(f"{texto_ponto(lon, lat)} — {texto_uf(self._uf(lon, lat))}")

    def consultar(self, lon: float, lat: float) -> ConsultaV0 | None:
        """Ponto clicado: marcador, UF e consulta do domínio (regra conservadora)."""
        self.ponto = (lon, lat)
        self.uf_ponto = self._uf(lon, lat)
        self.mapa.definir_marcador(self.ponto)
        self.confirmacao.setText("")
        m = self.estado.mapa
        self.consulta = m.consultar(lon, lat, REGRA_MAIOR) if m is not None else None
        self._mostrar_consulta()
        return self.consulta

    def origem_sugerida(self) -> str:
        """Texto da origem para o campo: o da consulta do domínio e a UF do ponto."""
        if self.consulta is None or self.consulta.v0 is None:
            return ""
        uf = f"; UF {self.uf_ponto.sigla}" if self.uf_ponto is not None else ""
        return self.consulta.origem + uf

    def _mostrar_consulta(self) -> None:
        c = self.consulta
        if self.ponto is None:
            self.texto_ponto.setText(CLIQUE)
            self.icone_resultado.clear()
            self.resultado.setText("")
            self.origem.setText("")
            self.candidatas.setText("")
            self.botao_usar.setEnabled(False)
            return
        self.texto_ponto.setText(f"Ponto: {texto_ponto(*self.ponto)}\nUF: {texto_uf(self.uf_ponto)}")
        if self.estado.mapa is None:
            self.icone_resultado.setPixmap(icone("info").pixmap(16, 16))
            self.resultado.setText("Sem sugestão: nenhum arquivo de isopletas em uso. Importe o arquivo do "
                                   "escritório ou informe V0 manualmente.")
            self.origem.setText("")
            self.candidatas.setText("")
            self.botao_usar.setEnabled(False)
            self._reajustar()
            return
        if c.v0 is not None:
            self.icone_resultado.setPixmap(icone("ok").pixmap(16, 16))
            self.resultado.setText(f"<b>V0 sugerido: {texto_v0(c.v0)}</b> — {c.motivo}")
            self.origem.setText(f"Origem: {self.origem_sugerida()}")
        else:
            self.icone_resultado.setPixmap(icone("aviso").pixmap(16, 16))
            self.resultado.setText(f"<b>Sem sugestão</b> — {c.motivo}")
            self.origem.setText("")
        if c.candidatas:
            linhas = [f"{cand.papel}: {texto_v0(cand.v0)} a {cand.distancia_km:.1f} km".replace(".", ",")
                      for cand in c.candidatas]
            self.candidatas.setText("Isopletas consideradas: " + "; ".join(linhas) + ".")
        else:
            self.candidatas.setText("")
        self.botao_usar.setEnabled(c.v0 is not None)
        self._reajustar()

    def _reajustar(self) -> None:
        # textos de várias linhas mudaram: o formulário recalcula a altura (quebra de linha)
        for r in (self.texto_ponto, self.resultado, self.origem, self.candidatas, self.confirmacao):
            r.setVisible(bool(r.text()))
            r.updateGeometry()

    def usar_v0(self) -> bool:
        """Confirmação do usuário: entrega V0 e a origem ao formulário (não grava nada)."""
        c = self.consulta
        if c is None or c.v0 is None:
            return False
        self.usarV0.emit(float(c.v0), self.origem_sugerida())
        self.confirmacao.setText(f"V0 = {texto_v0(c.v0)} e a origem preenchidos no formulário. Confira e "
                                 "grave com o OK.")
        self._reajustar()
        return True


__all__ = ["PainelMapaIsopletas", "texto_faixa", "texto_ponto", "texto_uf", "SEM_ARQUIVO", "CAMINHO_FORMATO"]
