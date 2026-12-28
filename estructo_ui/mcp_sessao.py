"""M.2b (ADR-0008, 2 e 3): a borda Qt do servidor MCP.

- `Despachante`: passa uma função do thread do servidor para o thread da interface (fila atendida por um `QTimer` e
  `threading.Event`, com espera máxima e cancelamento) e espera o resultado; o modelo e o `Historico` continuam num
  thread só.
- `SessaoIA`: liga e desliga o servidor HTTP local (127.0.0.1, token), guarda a `Sessao` do domínio com o executor da
  janela (`executar_dominio_ia`, pelo `QUndoStack`, Ctrl+Z desfaz a ação da IA) e avisa a tela (`mudou`).
- `PainelPropostasIA`: nível da sessão (escolha do engenheiro), lista das propostas, Aceitar e Recusar.
- `BotaoIA`: indicação na barra de estado (desligada; ligada com o nível e o número de propostas) e menu.
"""
from __future__ import annotations

import queue
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QPushButton,
                               QRadioButton, QToolButton, QVBoxLayout, QWidget)

from estructo.mcp.sessao import NIVEIS, NIVEL_EXECUCAO, NIVEL_PROPOSTA, Sessao
from estructo.modelo.comandos import ComandoRecusado

CLIENTE_HTTP = "cliente MCP local"


class Despachante(QObject):
    """`despachante(funcao)`: roda no thread deste objeto (o da interface) e devolve o resultado ou relança o erro.

    Do thread do servidor, o pedido entra numa fila (`queue.Queue`) que um `QTimer` do thread da interface esvazia a
    cada `INTERVALO_MS` enquanto o servidor está ligado (`iniciar`/`fechar`), sem sinal emitido de um thread que o Qt
    não conhece; o servidor espera até `espera` segundos; se a
    interface não responder nesse tempo (ex.: ela está desligando o servidor e esperando o thread dele), o pedido é
    cancelado antes de rodar e volta como recusa, sem mexer no modelo e sem travar os dois threads."""

    INTERVALO_MS = 5

    def __init__(self, parent=None, espera: float = 60.0) -> None:
        super().__init__(parent)
        self.espera = espera
        self._dono = threading.get_ident()      # criado no thread da interface
        self.fechado = False          # servidor desligando: pedidos pendentes não rodam mais
        self._caixas: dict[int, dict] = {}
        self._trava = threading.Lock()
        self._fila: queue.Queue = queue.Queue()
        self._relogio = QTimer(self)
        self._relogio.setInterval(self.INTERVALO_MS)
        self._relogio.timeout.connect(self._esvaziar)

    def iniciar(self) -> None:
        """Servidor ligando: a interface passa a atender a fila."""
        self.fechado = False
        self._relogio.start()

    def _esvaziar(self) -> None:
        while True:
            try:
                caixa = self._fila.get_nowait()
            except queue.Empty:
                return
            self._rodar(caixa)

    def _rodar(self, caixa) -> None:
        with caixa["trava"]:
            if caixa["cancelado"] or self.fechado:
                caixa["cancelado"] = True
                caixa["pronto"].set()
                return
            caixa["rodando"] = True
        try:
            caixa["resultado"] = caixa["funcao"]()
        except BaseException as erro:  # noqa: BLE001 (o erro volta para o thread que pediu)
            caixa["erro"] = erro
        finally:
            caixa["pronto"].set()

    def __call__(self, funcao):
        if threading.get_ident() == self._dono:      # já no thread da interface (identidade do Python, não do Qt)
            return funcao()
        caixa = {"funcao": funcao, "pronto": threading.Event(), "trava": threading.Lock(), "cancelado": False,
                 "rodando": False}
        with self._trava:                            # conferir e registrar juntos: `fechar` não passa no meio
            if self.fechado:
                raise ComandoRecusado("o servidor MCP está desligando; nada foi feito")
            self._caixas[id(caixa)] = caixa
        try:
            return self._esperar(caixa)
        finally:
            with self._trava:
                self._caixas.pop(id(caixa), None)

    def fechar(self) -> None:
        """Antes de parar o servidor: o que ainda não começou é cancelado na hora (o thread do servidor sai da espera
        e a interface não fica esperando por ele)."""
        with self._trava:
            self.fechado = True
            caixas = list(self._caixas.values())
        self._relogio.stop()
        for caixa in caixas:
            with caixa["trava"]:
                if not caixa["rodando"]:
                    caixa["cancelado"] = True
                    caixa["pronto"].set()

    def _esperar(self, caixa):
        self._fila.put(caixa)
        if not caixa["pronto"].wait(self.espera):
            with caixa["trava"]:
                if not caixa["rodando"]:
                    caixa["cancelado"] = True
                    raise ComandoRecusado("o Estructo não respondeu a tempo; nada foi feito")
            caixa["pronto"].wait()                   # já começou: espera terminar (o modelo nunca fica pela metade)
        if caixa["cancelado"]:
            raise ComandoRecusado("o servidor MCP desligou; nada foi feito")
        if "erro" in caixa:
            raise caixa["erro"]
        return caixa.get("resultado")


def _botoes_do_mouse():
    from PySide6.QtWidgets import QApplication
    return QApplication.mouseButtons()


def interface_ocupada() -> str:
    """M.2b2 (ADR-0008, 4): o pedido da IA não entra no meio de um gesto do engenheiro. Vazio = pode seguir."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    if QApplication.activeModalWidget() is not None:
        return "há uma janela de diálogo aberta"
    if QApplication.activePopupWidget() is not None:
        return "há um menu aberto"
    if _botoes_do_mouse() != Qt.MouseButton.NoButton:
        return "o engenheiro está arrastando com o mouse"
    from estructo_ui.janelas import em_segundo_plano
    if em_segundo_plano.em_curso:              # IU.F44: um cálculo ou o Ctrl+S lendo o modelo noutra linha
        return "há um cálculo ou uma gravação em curso"
    return ""


MAXIMO_CHAMADAS = 20


class SessaoIA(QObject):
    """Uma sessão MCP sobre o projeto aberto na janela. Desligada por padrão (ADR-0008, 3)."""

    mudou = Signal()

    def __init__(self, janela, parent=None) -> None:
        super().__init__(parent or janela)
        self.janela = janela
        self.nivel = NIVEL_PROPOSTA
        self.sessao: Sessao | None = None
        self.http = None
        self.despachar = Despachante(self)
        self.tekla = TelaTekla(self)                   # TK.6: os comandos da ponte com o Tekla
        self.ultimas_chamadas: list[str] = []          # M.3b: as últimas ferramentas chamadas, para o painel

    @property
    def ligada(self) -> bool:
        return self.http is not None and self.http.ligado

    def _executor(self, dif, chave, origem) -> None:
        self.janela.executar_dominio_ia(dif, chave, origem)
        self.mudou.emit()

    def _sessao_do_projeto(self) -> Sessao:
        """A sessão segue o projeto aberto: trocar de projeto descarta as propostas do anterior."""
        projeto = self.janela.projeto
        if projeto is None:
            raise ComandoRecusado("nenhum projeto aberto no Estructo")
        if self.sessao is None or self.sessao.projeto is not projeto:
            self.sessao = Sessao(projeto, nivel=self.nivel, historico=self.janela.historico, cliente=CLIENTE_HTTP,
                                 executor=self._executor, desfazer_da_ia=False,
                                 processador=self._processar_com_tela, ao_chamar=self._ao_chamar,
                                 emissor=self._emitir_com_tela, atualizador=self._atualizar_folhas_com_tela,
                                 tekla=self.tekla, biblioteca=self._mudar_biblioteca)
        self.sessao.historico = self.janela.historico      # a janela pode recriar o histórico do mesmo projeto
        return self.sessao

    def _no_projeto(self, funcao):
        """Executada no thread da interface pelo despachante: confere o projeto e avisa a tela."""
        def rodar():
            motivo = interface_ocupada()
            if motivo:
                raise ComandoRecusado(f"{motivo} no Estructo; tente de novo em seguida")
            self._sessao_do_projeto()
            try:
                return funcao()
            finally:
                self.mudou.emit()
        return self.despachar(rodar)

    def _mudar_biblioteca(self, fazer) -> None:
        from estructo_ui.principal import perfis_e_materiais as pm
        pm.mudar(self.janela, fazer)

    def _emitir_com_tela(self, projeto, edificio, folha_ids, formatos, pasta):
        """M.4b (D-872): a janela Emitir abre com o pedido da IA marcado; a emissão (e a revisão das folhas, pelo
        desfazer da lista de emissão) só acontece no Emitir do engenheiro. None = fechou sem emitir."""
        if projeto is not self.janela.projeto:
            raise ComandoRecusado("o projeto aberto mudou; nada foi emitido")
        return self.janela.emitir_folhas(pasta or None, edificio=edificio,
                                         pedido_ia=(folha_ids, formatos, CLIENTE_HTTP))

    def _atualizar_folhas_com_tela(self, projeto, edificio, folha_ids):
        """SF.4: o «Atualizar folhas» da tela, com a janela de andamento; no nível Proposta o engenheiro confirma antes.
        None = não aceitou."""
        if projeto is not self.janela.projeto:
            raise ComandoRecusado("o projeto aberto mudou; nada foi atualizado")
        if self.nivel != NIVEL_EXECUCAO:
            titulos = [f.titulo for f in edificio.folhas if f.id in folha_ids]
            if not self.janela.confirmar_atualizar_folhas_ia(titulos, CLIENTE_HTTP):
                return None
        return self.janela.atualizar_folhas(edificio, folha_ids)

    def _capturar_png(self, vista: str) -> bytes:
        """M.2d: o PNG do que o engenheiro vê (no thread da interface). Planta e 3D: as do modelador ativo, senão a
        primeira aberta; sem nenhuma, recusa."""
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        j = self.janela
        if vista == "planta":
            plantas = [p for p in j._plantas() if p.isVisible()] or j._plantas()
            if not plantas:
                raise ComandoRecusado("nenhuma planta aberta no Estructo (abra o modelador)")
            imagem = plantas[0].grab().toImage()
        elif vista == "3d":
            from estructo_ui.vista3d.marcacoes import imagem_da_vista
            vistas = [v for v in j._vistas_3d() if getattr(v, "renderer", None) is not None]
            if not vistas:
                raise ComandoRecusado("nenhuma vista 3D aberta no Estructo")
            imagem = imagem_da_vista(vistas[0].renderer)
        else:
            imagem = j.grab().toImage()
        dados = QByteArray()
        buffer = QBuffer(dados)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        imagem.save(buffer, "PNG")
        buffer.close()
        return bytes(dados)
    def _processar_com_tela(self, projeto, edificio, grupos):
        """M.3b (D-870, Eng. Rodrigo 28/11/2026: «roda direto, com andamento»): o mesmo Processar da tela, na janela de
        andamento com as etapas passo a passo e o Cancelar; o cálculo fica fora da linha da interface (#567) e os
        resultados vão para a Central como no botão. None = cancelado."""
        if projeto is not self.janela.projeto:
            raise ComandoRecusado("o projeto aberto mudou; nada foi processado")
        return self.janela.processar_global(grupos, titulo=f"Processamento pela IA ({CLIENTE_HTTP})", edificio=edificio)

    def _ao_chamar(self, nome: str, parametros: dict) -> None:
        """Cada ferramenta que a IA chama aparece na barra de estado e no painel, na hora em que começa."""
        from estructo.aplicacao.catalogo import CATALOGO
        entrada = CATALOGO.get(nome)
        texto = f"IA: {nome}" + (f" ({entrada.nivel})" if entrada is not None else "")
        self.ultimas_chamadas.append(texto)
        del self.ultimas_chamadas[:-MAXIMO_CHAMADAS]
        barra = getattr(self.janela, "statusBar", None)
        if callable(barra):
            barra().showMessage(texto, 8000)
        self.mudou.emit()

    def ligar(self, gravar_conexao: bool = True) -> str:
        from estructo.mcp.http_local import ServidorHTTPLocal
        from estructo.mcp.servidor import criar_servidor
        if self.ligada:
            return self.http.url
        self._sessao_do_projeto()
        self.despachar.iniciar()
        procuracao = _SessaoAtual(self)
        self.http = ServidorHTTPLocal(criar_servidor(procuracao, despachar=self._no_projeto, capturar=self._capturar_png))
        try:
            self.http.iniciar()
        except BaseException:
            self.despachar.fechar()
            self.http = None
            raise
        if gravar_conexao:
            self.http.gravar_conexao()
        self.mudou.emit()
        return self.http.url

    def desligar(self) -> None:
        self.despachar.fechar()           # antes de esperar o thread: pedido pendente não roda e não trava
        if self.http is not None:
            self.http.parar()
        self.http = None
        self.mudou.emit()

    # --- ações do engenheiro (thread da interface) ----------------------------------------------------------------
    def trocar_nivel(self, nivel: str) -> None:
        if nivel not in NIVEIS:
            raise ValueError(nivel)
        self.nivel = nivel
        if self.sessao is not None:
            self.sessao.nivel = nivel
        self.mudou.emit()

    def propostas(self) -> list[dict]:
        if self.sessao is None or self.sessao.projeto is not self.janela.projeto:
            return []
        return self.sessao.listar_propostas()

    def aceitar(self, ident: str) -> str:
        """"" se aceitou; senão o motivo (obsoleta, recusada pela validação)."""
        try:
            self._sessao_do_projeto().aceitar(ident)
            return ""
        except ComandoRecusado as recusa:
            return str(recusa)
        finally:
            self.mudou.emit()

    def previa(self, ident: str):
        return self._sessao_do_projeto().previa(ident)

    def recusar(self, ident: str) -> None:
        try:
            self._sessao_do_projeto().recusar(ident)
        finally:
            self.mudou.emit()


class TelaTekla:
    """TK.6 (D-3332): a ponte com o Tekla para a sessão da IA. A leitura corre em segundo plano; o que muda algo passa pela janela do ribbon."""

    def __init__(self, dono: SessaoIA) -> None:
        from estructo.tekla import ponte_windows
        self.dono, self.ponte = dono, ponte_windows

    def rodar(self, funcao, texto: str):
        from estructo_ui.janelas.em_segundo_plano import executar
        return executar(funcao, texto, self.dono.janela, "Tekla")

    def pedir(self, modo: str, projeto, edificio, pedido) -> bool:
        from estructo.mcp.sessao import ACEITA
        from estructo_ui import comandos_tekla as ct
        j, pedido.cliente = self.dono.janela, CLIENTE_HTTP
        if projeto is not j.projeto:
            raise ComandoRecusado("o projeto aberto mudou; nada foi feito")
        if modo != "importar":
            return {"atualizar": ct.atualizar, "enviar": ct.enviar}[modo](j, self.ponte, pedido, edificio)
        feito = ct.importar(j, self.ponte, pedido)
        if feito:                                    # a obra nova também guarda de onde veio
            self.dono._sessao_do_projeto()._registrar("tekla_importar", {"nome": pedido.nome}, ACEITA)
        return feito


class _SessaoAtual:
    """O servidor guarda este objeto: cada chamada vai para a `Sessao` do projeto aberto naquele momento."""

    def __init__(self, dono: SessaoIA) -> None:
        self._dono = dono

    def __getattr__(self, nome):
        return getattr(self._dono._sessao_do_projeto(), nome)


class PainelPropostasIA(QWidget):
    """Nível da sessão e propostas da IA (ADR-0008, 4)."""

    def __init__(self, sessao_ia: SessaoIA, parent=None) -> None:
        super().__init__(parent)
        self.sessao_ia = sessao_ia
        self._chave_previa = None
        self.setObjectName("painelPropostasIA")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(8, 8, 8, 8)
        self.estado = QLabel()
        self.estado.setObjectName("estadoIA")
        self.estado.setWordWrap(True)
        coluna.addWidget(self.estado)
        linha_nivel = QHBoxLayout()
        linha_nivel.addWidget(QLabel("Nível:"))
        self.grupo_nivel = QButtonGroup(self)
        self.botoes_nivel = {}
        for nivel in NIVEIS:
            b = QRadioButton(nivel)
            b.setToolTip({"Leitura": "A IA só consulta o modelo.",
                          "Proposta": "A IA propõe; o engenheiro aceita ou recusa cada proposta.",
                          "Execução": "A IA executa comandos que se desfazem; Ctrl+Z desfaz. A biblioteca do escritório continua pedindo o aceite."}[nivel])
            self.grupo_nivel.addButton(b)
            self.botoes_nivel[nivel] = b
            linha_nivel.addWidget(b)
            b.toggled.connect(lambda marcado, n=nivel: marcado and self.sessao_ia.trocar_nivel(n))
        linha_nivel.addStretch(1)
        coluna.addLayout(linha_nivel)
        self.lista = QListWidget()
        self.lista.setObjectName("listaPropostasIA")
        coluna.addWidget(self.lista, 1)
        self.detalhe = QLabel()                    # BP.3: o que entra na biblioteca do escritório, que não se desfaz
        self.detalhe.setObjectName("detalhePropostaIA")
        self.detalhe.setTextFormat(Qt.TextFormat.PlainText)
        self.detalhe.setWordWrap(True)
        self.detalhe.hide()
        coluna.addWidget(self.detalhe)
        botoes = QHBoxLayout()
        self.aceitar = QPushButton("Aceitar")
        self.recusar = QPushButton("Recusar")
        self.aceitar.setObjectName("aceitarPropostaIA")
        self.recusar.setObjectName("recusarPropostaIA")
        self.aceitar.clicked.connect(self._aceitar)
        self.recusar.clicked.connect(self._recusar)
        botoes.addStretch(1)
        botoes.addWidget(self.recusar)
        botoes.addWidget(self.aceitar)
        coluna.addLayout(botoes)
        self.mensagem = QLabel("")
        self.mensagem.setWordWrap(True)
        coluna.addWidget(self.mensagem)
        # M.3b (pedido de 28/11/2026, «mostrar as etapas que estão sendo executadas passo a passo»): as últimas
        # ferramentas que a IA chamou, a mais nova no fim
        coluna.addWidget(QLabel("Atividade da IA:"))
        self.atividade = QListWidget()
        self.atividade.setObjectName("atividadeIA")
        self.atividade.setMaximumHeight(120)
        coluna.addWidget(self.atividade)
        sessao_ia.mudou.connect(self.atualizar)
        self.lista.currentRowChanged.connect(lambda _r: self._ao_trocar())
        self.atualizar()

    def ao_mostrar(self, visivel: bool) -> None:
        """Painel fechado: a prévia sai da planta e do 3D; reaberto, volta a da proposta selecionada."""
        self._chave_previa = None
        if visivel:
            self._mostrar_previa()
        else:
            self.sessao_ia.janela.mostrar_previa_ia(None)

    def _ao_trocar(self) -> None:
        item = self.lista.currentItem()
        detalhe = item.data(Qt.ItemDataRole.UserRole + 1) if item is not None else ""
        self.detalhe.setText(detalhe or "")
        self.detalhe.setVisible(bool(detalhe))
        self._botoes()
        self._mostrar_previa()

    def _mostrar_previa(self) -> None:
        """M.2b2: a proposta selecionada aparece tracejada na planta e translúcida no 3D."""
        ident = self._atual()
        projeto = self.sessao_ia.janela.projeto
        chave = (ident, id(projeto), getattr(projeto, "revisao", None))
        if chave == self._chave_previa:              # nada mudou: não refaz a cópia do projeto
            return
        self._chave_previa = chave
        previa = None
        if ident:
            try:
                previa = self.sessao_ia.previa(ident)
            except ComandoRecusado:
                previa = None
        self.sessao_ia.janela.mostrar_previa_ia(previa)

    def atualizar(self) -> None:
        s = self.sessao_ia
        if s.ligada:
            self.estado.setText(f"Servidor MCP ligado em {s.http.url}")
        else:
            self.estado.setText("Servidor MCP desligado (barra de estado › IA › Ligar)")
        b = self.botoes_nivel[s.nivel]
        if not b.isChecked():
            b.blockSignals(True)
            b.setChecked(True)
            b.blockSignals(False)
        if [self.atividade.item(i).text() for i in range(self.atividade.count())] != s.ultimas_chamadas:
            self.atividade.clear()
            self.atividade.addItems(s.ultimas_chamadas)
            self.atividade.scrollToBottom()
        atual = self.lista.currentItem().data(Qt.ItemDataRole.UserRole) if self.lista.currentItem() else None
        self.lista.blockSignals(True)              # um recálculo da prévia só, no fim
        self.lista.clear()
        for p in s.propostas():
            n = sum(len(v) for v in p["ids"].values())
            item = QListWidgetItem(f"{p['proposta']} · {p['descricao'].removeprefix('IA: ')}")
            item.setToolTip(f"{p['descricao']}\nferramenta {p['ferramenta']}; " + ("vale para todos os projetos" if "biblioteca" in p else
                            f"{n} elemento{'s' if n != 1 else ''}; planejada na revisão {p['revisao']}"))
            item.setData(Qt.ItemDataRole.UserRole + 1, p.get("detalhe") if "biblioteca" in p else None)
            item.setData(Qt.ItemDataRole.UserRole, p["proposta"])
            self.lista.addItem(item)
            if p["proposta"] == atual:
                self.lista.setCurrentItem(item)
        if self.lista.currentRow() < 0 and self.lista.count():
            self.lista.setCurrentRow(0)
        self.lista.blockSignals(False)
        self._ao_trocar()

    def _botoes(self) -> None:
        tem = self.lista.currentItem() is not None
        self.aceitar.setEnabled(tem)
        self.recusar.setEnabled(tem)

    def _atual(self) -> str | None:
        item = self.lista.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _aceitar(self) -> None:
        ident = self._atual()
        if ident:
            na_biblioteca = self.lista.currentItem().data(Qt.ItemDataRole.UserRole + 1)
            motivo = self.sessao_ia.aceitar(ident)
            self.mensagem.setText(f"Não aceita: {motivo}" if motivo else
                                  f"{ident} aceita e gravada na biblioteca do escritório." if na_biblioteca is not None else f"{ident} aceita (Ctrl+Z desfaz).")

    def _recusar(self) -> None:
        ident = self._atual()
        if ident:
            self.sessao_ia.recusar(ident)
            self.mensagem.setText(f"{ident} recusada.")


class BotaoIA(QToolButton):
    """Barra de estado: "IA desligada" ou "IA: <nível> · n propostas", com menu Ligar/Desligar e Propostas."""

    def __init__(self, sessao_ia: SessaoIA, abrir_painel, parent=None) -> None:
        super().__init__(parent)
        self.sessao_ia = sessao_ia
        self.setObjectName("botaoIA")
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self)
        self.acao_ligar = menu.addAction("Ligar o servidor MCP (127.0.0.1)")
        self.acao_ligar.triggered.connect(self._alternar)
        menu.addAction("Propostas e nível…").triggered.connect(abrir_painel)
        self.setMenu(menu)
        self.erro = ""
        sessao_ia.mudou.connect(self.atualizar)
        self.atualizar()

    def _alternar(self) -> None:
        self.erro = ""
        try:
            self.sessao_ia.desligar() if self.sessao_ia.ligada else self.sessao_ia.ligar()
        except (ComandoRecusado, RuntimeError, OSError) as erro:
            self.erro = str(erro)
            self.atualizar()

    def atualizar(self) -> None:
        s = self.sessao_ia
        self.acao_ligar.setText("Desligar o servidor MCP" if s.ligada else "Ligar o servidor MCP (127.0.0.1)")
        if not s.ligada:
            self.setText("IA: desligada")
            self.setToolTip(self.erro or "Servidor MCP desligado.")
            return
        n = len(s.propostas())
        self.setText(f"IA: {s.nivel}" + (f" · {n} proposta{'s' if n != 1 else ''}" if n else ""))
        self.setToolTip(f"Servidor MCP em {s.http.url}; conexão em {s.http._arquivo or 'memória'}")

