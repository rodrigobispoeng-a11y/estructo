"""Registro central de comandos (B.4): nome, ícone, atalho, aba do ribbon e ação.

Toda ação do programa passa por aqui: ribbon, pesquisa da barra superior, atalhos de teclado
e (depois) a linha de comando. Atalhos podem ser trocados pelo usuário e ficam salvos em
`QSettings` (chave `atalhos/<id>`). Comando sem ação registrada informa "em construção".
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QAction, QKeySequence

from estructo_ui.ribbon import ABA_VER, COMANDOS_EM_VARIAS_ABAS, CONTEXTUAIS, ETAPAS, AbaRibbon
from estructo_ui.tema.qt import icone
from estructo.cargas.biblioteca import normalizar
from estructo.estilo3d import EXIBICOES


FORA_DAS_ETAPAS = 0   # Arquivo, barra superior, barra de estado, aba Ver e abas contextuais


@dataclass(frozen=True)
class Comando:
    """Um comando e o seu único lugar (ACESSO-FERRAMENTAS 3.1 e 5)."""
    id: str
    rotulo: str
    icone: str
    aba: str = ""
    grupo: str = ""
    atalho_padrao: str = ""
    etapa: int = FORA_DAS_ETAPAS
    etapa_nome: str = ""
    contexto: tuple[str, ...] = ()     # tipos de seleção (aba contextual)
    criterios: tuple[str, ...] = ()    # critérios do ⚙ do grupo
    palavras: tuple[str, ...] = ()     # sinônimos para a busca
    funcionalidade: str = ""           # estructo.funcionalidades; vazio = sempre disponível

    @property
    def caminho(self) -> str:
        """Onde o comando mora, para a busca: 'Modelo › Estrutura › Criar'."""
        return " › ".join(p for p in (self.etapa_nome, self.aba, self.grupo) if p)


# Comandos fora do ribbon ou com atalho padrão (convenções do Windows)
ATALHOS_PADRAO = {
    "projeto.novo": "Ctrl+N",
    "projeto.abrir": "Ctrl+O",
    "projeto.salvar": "Ctrl+S",
    "editar.desfazer": "Ctrl+Z",
    "editar.refazer": "Ctrl+Y",
    "programa.pesquisar": "Ctrl+F",
    "modelagem.pilar": "P",
    "modelagem.viga": "V",
    "desenho.linha": "L",               # 09/11/2026 22h35: L é a Linha (a Laje fica com LA na linha de comando)
    "editar.mover": "F4",               # J.2d (PLA-16); no lançamento do pilar o F4 gira 90° (MOD-19)
    "editar.copiar": "Ctrl+Shift+C",    # J.2d (PLA-41): pede o ponto base
    "editar.estender": "F12",           # stretch (pedido de 10/11/2026)
    "editar.colar": "Ctrl+V",
    "ferramentas.medir": "Shift+F9",    # pedido de 11/11/2026 18h25 (e "D" + Enter na linha de comando)
}
# J.2d: atalhos que só valem nas vistas centrais (não roubam a tecla de campos e tabelas)
ATALHOS_DAS_VISTAS = ("editar.mover", "editar.copiar", "editar.colar", "editar.estender")
# Linha de comando (J.2d, PLA-16): abreviaturas digitadas + Enter
ABREVIATURAS = {"D": "ferramentas.medir", "DIST": "ferramentas.medir", "M": "editar.mover", "MV": "editar.mover", "CO": "editar.copiar",
                "CP": "editar.copiar",
                "COL": "editar.colar", "P": "modelagem.pilar", "V": "modelagem.viga", "LA": "modelagem.laje",
                "L": "desenho.linha", "ES": "editar.espelhar", "ESP": "editar.espelhar",
                "S": "editar.estender", "EST": "editar.estender", "RO": "editar.rodar", "ROT": "editar.rodar",
                "SC": "editar.escalar", "ESCA": "editar.escalar",
                # J.3g: formas da aba Desenho
                "PL": "desenho.polilinha", "REC": "desenho.retangulo", "POL": "desenho.poligono", "C": "desenho.circulo",
                "ARC": "desenho.arco", "EL": "desenho.elipse",
                # J.3h: textos e símbolos gravados
                "TX": "desenho.texto", "NV": "desenho.nivel", "IN": "desenho.inclinacao", "NT": "desenho.nota",
                "ME": "desenho.malha_eixos", "EI": "desenho.eixo",
                # cotas (11/11/2026)
                "CL": "desenho.cota_linear", "DIM": "desenho.cota_linear", "CA": "desenho.cota_alinhada",
                "CC": "desenho.cota_continua", "CAN": "desenho.cota_angular", "CAR": "desenho.cota_arco",
                "CR": "desenho.cota_raio", "CD": "desenho.cota_diametro", "EC": "desenho.estilo_cota",
                "EA": "desenho.estilos_anotacao", "DT": "desenho.detalhes_tipicos"}
# Nomes em inglês (pedido de 11/11/2026: "Mirror (espelhar)"): quem vem do AutoCAD acha o comando pelo nome que conhece
NOMES_INGLES = {"editar.mover": "Move", "editar.copiar": "Copy", "editar.colar": "Paste", "editar.espelhar": "Mirror",
                "editar.rodar": "Rotate", "editar.escalar": "Scale", "editar.estender": "Stretch", "editar.apagar": "Erase",
                "editar.desfazer": "Undo", "editar.refazer": "Redo", "desenho.linha": "Line",
                "desenho.polilinha": "Pline", "desenho.retangulo": "Rectangle", "desenho.poligono": "Polygon",
                "desenho.circulo": "Circle", "desenho.arco": "Arc", "desenho.elipse": "Ellipse",
                "desenho.texto": "Text", "ferramentas.medir": "Dist", "ver.plotagem": "Plot preview", "ver.verificacao": "Check view",
                "desenho.cota_linear": "Dimlinear", "desenho.cota_alinhada": "Dimaligned",
                "desenho.cota_continua": "Dimcontinue", "desenho.cota_angular": "Dimangular",
                "desenho.cota_arco": "Dimarc", "desenho.cota_raio": "Dimradius",
                "desenho.cota_diametro": "Dimdiameter", "desenho.estilo_cota": "Dimstyle",
                "desenho.estilos_anotacao": "Style"}
COMANDOS_EXTRAS = (
    Comando("projeto.novo", "Novo projeto", "novo", "Arquivo"),
    Comando("projeto.abrir", "Abrir projeto", "abrir", "Arquivo"),
    Comando("projeto.salvar", "Salvar projeto", "salvar", "Arquivo"),
    Comando("programa.configuracoes", "Preferências", "menu", "Arquivo",
            palavras=("configurações", "opções", "atalhos", "unidades", "recuperação")),
    Comando("programa.ajuda", "Ajuda dos comandos", "por_que", "Arquivo",          # D-640, lote 3 (27/11/2026)
            palavras=("ajuda", "help", "explicação", "como usar")),
    Comando("programa.manual", "Manual do Estructo", "manual", "Arquivo",         # MA.1 (02/01/2027)
            palavras=("manual", "tutorial", "exemplo", "como fazer", "documentação do programa")),
    Comando("programa.licenca", "Licença", "licenca", "Arquivo",                  # G15.2, D-920 (29/11/2026)
            palavras=("ativar", "ativação", "login", "computador", "máquina", "leitura e emissão")),
    Comando("programa.sobre", "Sobre o Estructo", "info", "Arquivo",
            palavras=("versão", "novidades", "atualização", "changelog")),
    Comando("editar.desfazer", "Desfazer", "desfazer", "Barra superior"),
    Comando("editar.refazer", "Refazer", "refazer", "Barra superior"),
    Comando("programa.pesquisar", "Pesquisar comando", "pesquisar", "Barra superior", palavras=("buscar",)),
    Comando("editar.colar", "Colar", "copiar", "Planta", palavras=("ctrl+v", "colar cópia")),
    Comando("modelagem.capturas", "Capturas", "capturas", "Barra de estado", palavras=("snap", "ortogonal")),
    # IU.7 (28/11/2026): fora do ribbon; moram na linha de contexto do modelador e na barra superior
    Comando("modelo.pavimento_atual", "Pavimento atual", "pavimento_atual", "Linha de contexto",
            palavras=("planta de trabalho", "nível")),
    Comando("modelo.pavimento_acima", "Pavimento acima", "pavimento_acima", "Linha de contexto"),
    Comando("modelo.pavimento_abaixo", "Pavimento abaixo", "pavimento_abaixo", "Linha de contexto"),
)
# Comandos de Ferramentas (FER-01): desde 09/11/2026 na etapa Ferramentas da ribbon (ribbon.ETAPAS)
MENU_FERRAMENTAS = ("ferramentas.compactar", "ferramentas.restaurar", "ferramentas.versoes",
                    "ferramentas.limpar_edificio", None,
                    "ferramentas.folhas", "ferramentas.listagens", None,
                    "ferramentas.carimbos", "ferramentas.notas", "ferramentas.blocos")
# Barra de etapas (3.3): Ctrl+1 a Ctrl+9 e Ctrl+0 para a 10ª (Protensão)
COMANDOS_ETAPA = tuple(Comando(f"etapa.{e.numero}", e.nome, e.icone, "Barra de etapas", palavras=("etapa",))
                       for e in ETAPAS)
ATALHOS_PADRAO.update({f"etapa.{e.numero}": f"Ctrl+{e.numero % 10}" for e in ETAPAS if e.numero <= 10})
ATALHOS_PADRAO["analise.processar"] = "F5"
ATALHOS_PADRAO["ver.minimizar_ribbon"] = "Ctrl+F1"   # D.2R, como no Office e no Revit
ATALHOS_PADRAO["ver.area_maxima"] = "F11"
ATALHOS_PADRAO["programa.ajuda"] = "F1"     # como no Windows: a ajuda do comando sob o mouse
ATALHOS_PADRAO["ver.plotagem"] = "Ctrl+P"          # pedido de 11/11/2026: visualização de plotagem
ATALHOS_PADRAO["ver.verificacao"] = "Ctrl+Shift+V"   # J.14b: estado verificação do esquema de plotagem
# 25/12/2026 (cartão do Eng. Rodrigo): estilos de exibição do 3D em sequência; F1, F2, F4 e F5 já têm dono
ATALHOS_PADRAO.update({f"ver.exibicao_{k}": f"Shift+F{n}" for n, k in enumerate(EXIBICOES, 1)})
# Ids da fila de 10 abas (B.2) que viraram outro comando no ADR-0003: continuam valendo.
APELIDOS = {
    "vigas.lancar": "modelagem.viga",
    "pilares.lancar": "modelagem.pilar",
    "lajes.lancar": "modelagem.laje",
    "fundacoes.lancar": "modelagem.fundacao",
}


class ConflitoDeAtalho(ValueError):
    pass


class RegistroComandos(QObject):
    executado = Signal(str)
    iniciado = Signal(str)                  # 11/11/2026: antes de executar (a barra de comando mostra nome e dica)
    emConstrucao = Signal(str)
    acaoDefinida = Signal(str)   # P.10: o ribbon libera o botão do comando que ganhou ação
    funcionalidadeDesligada = Signal(str)   # id do comando cuja funcionalidade está desligada (D.2B.6)
    foraDoTipoDeEstrutura = Signal(str)     # MET.20a: comando de concreto no edifício metálico
    bloqueadoPelaLicenca = Signal(str)      # G15.2 (D-920): comando que edita, no modo de leitura e emissão

    def __init__(self, configuracoes: QSettings, pai: QObject | None = None) -> None:
        super().__init__(pai)
        self.configuracoes = configuracoes
        self._comandos: dict[str, Comando] = {}
        self._acoes_executar: dict[str, Callable[[], None]] = {}
        self._qactions: dict[str, QAction] = {}
        # Funcionalidades ligadas no projeto aberto; a janela troca este predicado (D.2B.6)
        self.funcionalidade_ligada: Callable[[str], bool] = lambda _f: True
        # Licença (G15.2): no modo de leitura e emissão a janela troca por `estructo.licenca.modo.livre_em_leitura`
        self.livre_na_licenca: Callable[[str], bool] = lambda _id: True
        # MET.20a: comandos que o tipo de estrutura do edifício de trabalho tira da ribbon
        self.fora_do_tipo: frozenset[str] = frozenset()
        for etapa in ETAPAS:
            for aba in etapa.abas:
                self._registrar_aba(aba, etapa=etapa.numero, etapa_nome=etapa.nome)
        self._registrar_aba(ABA_VER)
        for contextual in CONTEXTUAIS:
            self._registrar_aba(AbaRibbon(f"Modificar | {contextual.nome}", contextual.grupos),
                                contexto=(contextual.tipo,))
        # Atalho personalizado gravado com o id antigo (B.4) passa para o id novo (revisão D.2B)
        for antigo, novo in APELIDOS.items():
            chave = f"atalhos/{antigo}"
            if configuracoes.contains(chave):
                if not configuracoes.contains(f"atalhos/{novo}"):
                    configuracoes.setValue(f"atalhos/{novo}", configuracoes.value(chave))
                configuracoes.remove(chave)
        for comando in COMANDOS_EXTRAS + COMANDOS_ETAPA:
            self.registrar(replace(comando, atalho_padrao=ATALHOS_PADRAO.get(comando.id, "")))

    def _registrar_aba(self, aba: AbaRibbon, **campos) -> None:
        for grupo in aba.grupos:
            for item in grupo.itens:
                if item.id in aba.copias:            # IU.RM1: o caminho é o da aba em que o comando mora
                    continue
                existente = self._comandos.get(item.id)
                if existente is not None and item.id in COMANDOS_EM_VARIAS_ABAS and not campos.get("contexto"):
                    continue                         # 07/12/2026: Mover, Copiar e Espelhar também nas abas de elemento
                if existente is not None and campos.get("contexto"):
                    # comando que reaparece numa aba contextual (Modificar das abas "Colocar", pilares nos
                    # cruzamentos de eixos, D.2R): um só comando, também válido no contexto (caminho derivado, 3.1.1)
                    self._comandos[item.id] = replace(existente, contexto=existente.contexto + campos["contexto"])
                    continue
                self.registrar(Comando(item.id, item.rotulo, item.icone, aba.nome, grupo.nome,
                                       ATALHOS_PADRAO.get(item.id, ""), criterios=grupo.criterios,
                                       palavras=item.palavras,
                                       funcionalidade=item.funcionalidade or aba.funcionalidade, **campos))

    # --- cadastro -------------------------------------------------------------------
    def registrar(self, comando: Comando) -> None:
        if comando.id in self._comandos:
            raise ValueError(f"comando duplicado: {comando.id}")
        self._comandos[comando.id] = comando

    def definir_acao(self, id_comando: str, funcao: Callable[[], None]) -> None:
        self._acoes_executar[self.obter(id_comando).id] = funcao
        self.acaoDefinida.emit(self.obter(id_comando).id)

    def obter(self, id_comando: str) -> Comando:
        try:
            return self._comandos[APELIDOS.get(id_comando, id_comando)]
        except KeyError:
            raise KeyError(f"comando inexistente: {id_comando}") from None

    def todos(self) -> list[Comando]:
        return list(self._comandos.values())

    def implementado(self, id_comando: str) -> bool:
        return APELIDOS.get(id_comando, id_comando) in self._acoes_executar


    # --- execução -------------------------------------------------------------------
    def disponivel(self, id_comando: str) -> bool:
        comando = self.obter(id_comando)
        if comando.id in self.fora_do_tipo:
            return False
        return not comando.funcionalidade or self.funcionalidade_ligada(comando.funcionalidade)

    def executar(self, id_comando: str) -> None:
        id_comando = self.obter(id_comando).id
        if not self.livre_na_licenca(id_comando):   # modo de leitura e emissão (D-920), também no atalho
            self.bloqueadoPelaLicenca.emit(id_comando)
            return
        if id_comando in self.fora_do_tipo:   # vale também para atalho de teclado
            self.foraDoTipoDeEstrutura.emit(id_comando)
            return
        if not self.disponivel(id_comando):
            self.funcionalidadeDesligada.emit(id_comando)
            return
        funcao = self._acoes_executar.get(id_comando)
        self.iniciado.emit(id_comando)
        if funcao is None:
            self.emConstrucao.emit(id_comando)
            return
        funcao()
        self.executado.emit(id_comando)

    # --- pesquisa -------------------------------------------------------------------
    def texto_de_pesquisa(self, comando: Comando) -> str:
        return f"{comando.rotulo} — {comando.caminho}" if comando.caminho else comando.rotulo

    def pesquisar(self, texto: str) -> list[Comando]:
        """Comandos cujo rótulo, caminho (etapa, aba, grupo) ou palavras-chave contêm o texto
        (sem acento, sem caixa). Os que começam pelo texto vêm primeiro."""
        alvo = normalizar(texto.strip())
        if not alvo:
            return []
        achados = []
        for c in self._comandos.values():
            rotulo = normalizar(c.rotulo)
            campos = " ".join((rotulo, normalizar(c.caminho), *(normalizar(p) for p in c.palavras)))
            if alvo in campos:
                achados.append((0 if rotulo.startswith(alvo) else 1, rotulo, c))
        return [c for _, _, c in sorted(achados, key=lambda t: (t[0], t[1]))]

    def sugestoes(self, texto: str, so_implementados: bool = True, limite: int = 40) -> list[tuple[Comando, str]]:
        """Lista suspensa da linha de comando (pedido de 11/11/2026): (comando, texto da linha) para o que foi
        digitado. Ordem: o acelerador (abreviatura igual ao texto) primeiro; depois as abreviaturas que começam pelo
        texto; os rótulos e os nomes em inglês que começam por ele; por fim as palavras do rótulo que começam por ele."""
        alvo = normalizar(texto.strip())
        if not alvo:
            return []
        abreviaturas: dict[str, list[str]] = {}
        for abrev, ident in ABREVIATURAS.items():
            abreviaturas.setdefault(ident, []).append(abrev)
        achados = []
        for c in self._comandos.values():
            if so_implementados and not (self.implementado(c.id) and self.disponivel(c.id)):
                continue
            abrevs = [normalizar(a) for a in abreviaturas.get(c.id, ())]
            rotulo, ingles = normalizar(c.rotulo), normalizar(NOMES_INGLES.get(c.id, ""))
            if alvo in abrevs:
                nivel = 0
            elif any(a.startswith(alvo) for a in abrevs):
                nivel = 1
            elif rotulo.startswith(alvo) or (ingles and ingles.startswith(alvo)):
                nivel = 2
            elif any(p.startswith(alvo) for p in rotulo.split()):
                nivel = 3
            else:
                continue
            achados.append((nivel, min((len(a) for a in abrevs), default=9), rotulo, c))
        achados.sort(key=lambda t: t[:3])
        saida = []
        for _n, _l, _r, c in achados[:limite]:
            texto_linha = c.rotulo + (f" ({NOMES_INGLES[c.id]})" if c.id in NOMES_INGLES else "")
            extras = [*abreviaturas.get(c.id, ()), self.atalho(c.id)]
            extras = list(dict.fromkeys(e for e in extras if e))
            if extras:
                texto_linha += "   " + " · ".join(extras)
            if c.caminho:
                texto_linha += f"   — {c.caminho}"
            saida.append((c, texto_linha))
        return saida

    # --- atalhos --------------------------------------------------------------------
    def atalho(self, id_comando: str) -> str:
        comando = self.obter(id_comando)
        id_comando, padrao = comando.id, comando.atalho_padrao
        return str(self.configuracoes.value(f"atalhos/{id_comando}", padrao))

    def definir_atalho(self, id_comando: str, sequencia: str) -> None:
        id_comando = self.obter(id_comando).id
        normalizada = QKeySequence(sequencia).toString() if sequencia else ""
        if normalizada:
            for outro in self._comandos:
                if outro != id_comando and QKeySequence(self.atalho(outro)).toString() == normalizada:
                    raise ConflitoDeAtalho(f"{normalizada} já é o atalho de '{self.obter(outro).rotulo}'")
        self.configuracoes.setValue(f"atalhos/{id_comando}", normalizada)
        self.configuracoes.sync()
        if id_comando in self._qactions:
            self._qactions[id_comando].setShortcut(QKeySequence(normalizada))

    def restaurar_atalhos_padrao(self) -> None:
        self.configuracoes.remove("atalhos")
        self.configuracoes.sync()
        for id_comando, acao in self._qactions.items():
            acao.setShortcut(QKeySequence(self.atalho(id_comando)))

    def qaction(self, id_comando: str, pai: QObject) -> QAction:
        """QAction do comando, com ícone e atalho efetivo (criada uma vez)."""
        id_comando = self.obter(id_comando).id
        if id_comando not in self._qactions:
            comando = self.obter(id_comando)
            acao = QAction(icone(comando.icone), comando.rotulo, pai)
            acao.setObjectName(f"acao_{id_comando}")
            acao.setShortcut(QKeySequence(self.atalho(id_comando)))
            acao.triggered.connect(lambda _=False, i=id_comando: self.executar(i))
            self._qactions[id_comando] = acao
        return self._qactions[id_comando]
