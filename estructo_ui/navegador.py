"""Navegador de edifícios e vista principal (ADR-0003 rev. 2, 07/11/2026).

Como o Gerenciador do TQS, a tela inicial tem três partes:
- Árvore de edifícios: Edifício › Espacial, Pilares, Fundações, Pavimentos › pavimento (a planta
  de formas é o próprio pavimento) › Vigas, Lajes, Escadas. Ela só escolhe a pasta.
- Itens da pasta: os PRODUTOS da pasta escolhida (modelo, desenhos, listagens, relatórios) em
  seções recolhíveis, com busca, caminho clicável e o estado de cada item.
- Vista principal: mostra o item escolhido. Só visualização: o clique seleciona (e, com o 3D,
  gira e aproxima); o duplo clique ou o botão "Abrir no …" abre o editor numa aba da janela.

Nada aqui desenha modelo nem resultado: o desenho entra depois do ADR do renderer (G02); as
miniaturas são esquemas fixos por tipo, não o modelo do usuário. Sem cálculo, os únicos produtos
são os modelos ("sem processamento"); as seções vazias dizem «Nenhum item ainda» e o próximo passo para terem itens (D-640, lote 5).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

import shiboken6

from PySide6.QtCore import QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QApplication, QComboBox, QHBoxLayout, QLabel, QLineEdit, QMenu, QSizePolicy, QSplitter, QToolBar, QToolButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar

# Pastas da árvore (como o Gerenciador do TQS): (chave, rótulo, ícone)
PASTAS_DO_EDIFICIO = (
    ("espacial", "Espacial", "vista3d"),
    ("pilares", "Pilares", "pilar"),
    ("fundacoes", "Fundações", "fundacoes"),
    # pedido do Eng. Rodrigo (07/11/2026)
    ("contencoes", "Contenções", "camadas"),
    ("piscinas", "Piscinas e reservatórios", "piscina"),          # PS.3b: as piscinas de todos os pavimentos
    ("pre_moldados", "Pré-moldados", "viga"),     # PRE.4: só no edifício pré-moldado
    ("metalicas", "Estrutura metálica", "viga"),  # MET.22: só no edifício metálico
)
# D.2O.1 (ANO-01, ANO-04): pendências de revisão e compatibilização por disciplina, depois de Pavimentos
PASTAS_DE_REVISAO = (
    ("anotacoes", "Anotações", "anotacao"),
    ("compatibilizacao", "Compatibilização", "compatibilizacao"),
    # D.2O.2 (MEM-01, DOC-02): memorial em casca e lista de emissão das folhas do edifício
    ("memorial", "Memorial", "notas"),
    ("emissao", "Lista de emissão", "pranchas"),
)
# Capítulos do memorial de cálculo (PLANEJAMENTO 7.4): conteúdo no G10
CAPITULOS_MEMORIAL = ("Dados do projeto", "Critérios e materiais", "Ações e combinações", "Análise estrutural",
                      "Dimensionamento e detalhamento", "Anexos e capturas")
PASTAS_DO_PAVIMENTO = (
    ("vigas", "Vigas", "viga"),
    ("lajes", "Lajes", "laje"),
    # PL.1 (Eng. Rodrigo, 15/12/2026): os relatórios de pilares no layout do TQS, com os lances do pavimento
    ("pilares_pavimento", "Pilares", "pilar"),
    ("grelha", "Grelha", "visualizador_esforcos"),   # PV.1 (15/12/2026): grelha ELU e ELS do pavimento
    ("escadas", "Escadas", "pavimentos"),
    # pedido do Eng. Rodrigo (07/11/2026), como a pasta do pavimento no TQS
    ("elementos_especiais", "Elementos especiais", "abertura"),
    ("reservatorios", "Reservatórios", "fundacoes"),
    ("volumetria", "Volumetria", "vol_caixa"),     # N.2: sólidos sem caráter estrutural (PLANEJAMENTO 15.4)
    ("plantas", "Plantas", "planta"),
    ("referencias", "Referências externas", "planta"),   # P.17g (21/11/2026): DXF ligados ao pavimento
    ("listagens", "Listagens", "resultados"),
    ("desenhos", "Desenhos", "pranchas"),
    ("dados", "Dados", "info"),
    ("criterios_pavimento", "Critérios", "criterios"),
)
ROTULO_PASTA = {chave: rotulo for chave, rotulo, _ in PASTAS_DO_EDIFICIO + PASTAS_DE_REVISAO + PASTAS_DO_PAVIMENTO}
TAMANHO_MINIATURA = 72
ATRASO_PREVIA_SETA = 80     # ms: FA.4, a prévia do item corrente mudado pela seta (o último, com a seta presa)

# Estado de cada produto (marca à direita do item, como o ✓ / lápis do TQS)
ESTADOS = {
    "em_dia": ("✓", "Em dia"),
    "desatualizado": ("⚠", "Desatualizado: dados mudaram depois do processamento"),
    # P.15a: Detalhar elementos não sobrescreve o detalhe editado ou verificado que o cálculo daria diferente
    "detalhe_desatualizado": ("⚠", "Desatualizado: o cálculo refeito daria outro desenho; o detalhe editado ou "
                                   "verificado não foi sobrescrito"),
    "editado": ("✎", "Editado à mão depois do processamento"),
    # SF.1 (Eng. Rodrigo, 19/12/2026): a folha montada cujo desenho ficou para trás do modelo ou de um detalhe
    "folha_desatualizada": ("⚠", "Desatualizada: o modelo ou um detalhe mudou depois que a folha foi montada; "
                                 "atualize pelo «Gerar detalhamento» ou por «Atualizar folha»"),
    "fora_do_projeto": ("⛔", "Desenho fora do projeto: tirado da folha de propósito, não sai na emissão"),
    "sem_calculo": ("○", "Sem processamento"),
    # P.7j (DOC-17, DOC-22): o detalhe verificado (símbolo verde, cadeado na miniatura) e o que mudou depois disso
    "verificado": ("✓", "Verificado e detalhado: cadeado contra edição acidental"),
    "necessita_verificacao": ("⚠", "Necessita verificação: editado depois de verificado"),
}
COR_VERIFICADO = "#2E7D32"
ESTADO_DO_DETALHE = {"Verificada": "verificado", "Necessita verificação": "necessita_verificacao",
                     "Gerada": "em_dia", "Editada": "editado"}    # P.15a: o gerado não é «editado à mão»

# Etapa (e aba do ribbon) que a pasta escolhida traz, como a aba do sistema ativo no TQS
ETAPA_DA_PASTA = {
    "edificio": (2, None), "pavimentos": (2, None), "pavimento": (2, None),
    "espacial": (4, None),
    "pilares": (5, "Pilares"), "fundacoes": (5, "Fundações"),
    "vigas": (5, "Vigas"), "lajes": (5, "Lajes"), "escadas": (5, "Outros"), "grelha": (4, None),
    "pilares_pavimento": (5, "Pilares"),
    "contencoes": (5, "Outros"), "piscinas": (5, "Outros"),
    "pre_moldados": (7, None), "metalicas": (7, None),
    "elementos_especiais": (5, "Outros"), "reservatorios": (5, "Outros"),
    "volumetria": (8, "Volumetria"),
    "referencias": (2, "Modelo"), "referencia_externa": (2, "Modelo"),
    "plantas": (7, None), "listagens": (7, None), "desenhos": (7, None),
    "dados": (1, None), "criterios_pavimento": (1, None),
    "anotacoes": (7, None), "compatibilizacao": (8, "IFC e coordenação"),
    "memorial": (7, None), "emissao": (7, None), "folha": (7, None),
}
ANOTACOES, COMPATIBILIZACAO = "Anotações", "Compatibilização"   # editores (janela de anotações)
LISTA_EMISSAO = "Lista de emissão"                              # janela da lista (D.2O.2)
RELATORIOS = "Relatórios"                                       # janela única de relatórios (R.1, 28/11/2026)
VISUALIZADOR_GRELHA = "Visualizador de esforços"                # PV.1: grelha ELU/ELS do pavimento (o do TQS)
DESENHO_GRELHA = "Desenho da grelha"      # GR.1 (Eng. Rodrigo, 15/12/2026): o modelo da grelha como o GRE####.DWG do TQS
# PV.1 (Eng. Rodrigo, 15/12/2026): cada produto do pavimento fica na subpasta do seu tipo, como no gerenciador do
# TQS (armaduras e pranchas de lajes em Lajes, de vigas em Vigas, grelha ELU/ELS em Grelha, quantitativos em
# Listagens); as pranchas da emissão vão para a subpasta pelo conteúdo da folha, as outras ficam só em Desenhos
CONTEUDOS_DA_PASTA = {"vigas": ("Armação de vigas", "Armação de vigas protendidas"),
                      "lajes": ("Armação de lajes", "Armação de lajes protendidas"),
                      "plantas": ("Formas", "Locação", "Cargas")}
# (título, finalidade das combinações, resultado inicial no visualizador de esforços, descrição)
GRELHAS_DO_PAVIMENTO = (("Grelha ELU", "ELU", "My", "Momento fletor, envoltória das combinações últimas"),
                        ("Grelha ELS", "ELS", "D", "Deslocamentos, envoltória quase permanente"))
# R.1 (pedido do Eng. Rodrigo, 28/11/2026): a pasta de cada grupo traz o relatório dele; (título, página)
RELATORIOS_DA_PASTA = {"pilares": (("Relatório de pilares", "grupo/pilares"),),
                       "vigas": (("Relatório de vigas", "grupo/vigas"),),
                       "lajes": (("Relatório de lajes", "grupo/lajes"),),
                       "fundacoes": (("Relatório de sapatas", "grupo/sapatas"),
                                     ("Relatório de blocos", "grupo/blocos")),
                       "contencoes": (("Relatório de muros", "grupo/muros"),
                                      ("Relatório de cortinas", "grupo/cortinas")),
                       "pre_moldados": (("Relatório das peças", "pecas"),)}      # PRE.4
# marca do item da folha: emitida em dia ✓, a atualizar ⚠, em edição ou aguardando ✎ (folha não tem cálculo)
ESTADO_DA_FOLHA = {"Emitida": "em_dia", "Atualizar": "desatualizado"}
EDITOR_FOLHAS = "Editor de folhas"                              # conteúdo da folha no G11A
EDITOR_ARMADURAS = "Editor de armaduras"                        # P.7i: detalhe de armadura do projeto (DOC-16)
MIME_DETALHE = "application/x-estructo-detalhe"                 # P.7c2: arrastar o detalhe para a folha (id)
# P.7i (DOC-15): seção da pasta onde entram os detalhes de armadura do projeto
SECAO_DOS_DETALHES = {"vigas": "Armação de vigas", "lajes": "Armação de lajes", "escadas": "Armação de escadas", "pilares": "Armação de pilares",
                      "fundacoes": "Armação de fundações", "contencoes": "Armação de contenções",
                      "desenhos": "Desenhos de armação", "edificio": "Desenhos",
                      "pre_moldados": "Desenhos das peças", "metalicas": "Montagem e fabricação"}


def proximo_arranjo(atual: str) -> str:
    """Pedido de 16/11/2026 (substitui o ciclo de 11/11/2026): dois cliques no vazio do modelador alternam entre só a
    planta e a planta com o 3D ao lado. De qualquer arranjo com mais janelas, o primeiro duplo clique deixa só a planta.
    Os dois cliques no 3D maximizam e devolvem a vista dividida (`EditorEmConstrucao.alternar_maximizada`)."""
    return "Planta e 3D" if atual == "Só planta" else "Só planta"


@dataclass(frozen=True)
class Alvo:
    """O que a vista principal mostra e qual editor o duplo clique abre."""
    titulo: str          # ex.: "Estrutura 3D", "Planta de formas"
    local: str           # ex.: "Torre › Tipo (×8)"
    editor: str          # nome do editor, ex.: "Modelador estrutural"
    etapa: int           # etapa em que o editor trabalha (ACESSO-FERRAMENTAS 3.3)
    miniatura: str       # tipo de miniatura
    ref: str = ""        # P.7i: id do documento de desenho (detalhe de armadura) que o editor abre
    # 26/11/2026: nó do modelo ("edificio", id) ou ("pavimento", id do edifício, id), para a miniatura estática do
    # próprio modelo (3D do edifício, planta do pavimento); fora da comparação e da chave da aba
    origem: tuple = field(default=(), compare=False)
    # R.1 (28/11/2026): a página da janela de Relatórios (ex.: «grupo/sapatas»). Campo próprio: `ref` é só documento de
    # desenho, e quem procura detalhes na pasta filtra por `ref` (um relatório não é detalhe).
    pagina: str = ""

    @property
    def modelador(self) -> bool:
        return self.editor == MODELADOR

    @property
    def chave(self) -> tuple[str, ...]:
        # cada folha tem a sua aba, mesmo com várias na mesma planta (D.2O.2)
        if self.ref:
            return (self.editor, self.ref)
        return (self.editor, self.local, self.titulo) if self.editor == EDITOR_FOLHAS else (self.editor, self.local)


MODELADOR = "Modelador estrutural"
# J.5: lados da janela Elevação (vistas ortogonais da cena 3D)
LADOS_ELEVACAO = (("frente", "Frente"), ("direita", "Direita"), ("tras", "Trás"), ("esquerda", "Esquerda"))


@dataclass(frozen=True)
class Produto:
    titulo: str
    descricao: str
    alvo: Alvo
    estado: str = "sem_calculo"


@dataclass
class Secao:
    titulo: str
    produtos: list[Produto] = field(default_factory=list)


_GERAR = "Gere em Documentação › Folhas › Gerar detalhamento."
_DETALHAR = "Gere em Armaduras › Detalhar elementos, depois de dimensionar."
_PROCESSAR = "Aparecem depois de processar o edifício (Análise › Processar, F5)."


def proximo_passo(titulo: str) -> str:
    """Seção vazia dos Itens da pasta (D-640, lote 5, 27/11/2026): o que fazer para ela ganhar itens."""
    t = titulo.lower()
    if t.startswith(("fôrmas das peças", "desenhos de fôrma", "plantas de cargas", "plantas de locação", "folhas")):
        return _GERAR
    if t.startswith("pranchas"):
        return "Gere em Documentação › Folhas › Gerar detalhamento (pranchas)."
    if t.startswith(("armação", "desenhos de armação", "armaduras")):
        return _DETALHAR
    if t.startswith(("listagens", "relatórios", "quantitativos", "pórtico", "estabilidade", "grelha")):
        return _PROCESSAR
    if t.startswith("escadas"):
        return "Lance em Modelo › Lajes › Escada."
    if t.startswith("contenções"):
        return "Lance em Geotecnia › Contenções."
    if t.startswith("desenhos"):
        return f"{_GERAR[:-1]} ou em Armaduras › Detalhar elementos."
    if t.startswith(("piscinas", "elementos especiais", "reservatórios")):
        return "Lance o elemento no modelador."
    return ""


def chave_da_pasta(dado) -> str | None:
    """Chave da pasta de um nó da árvore (edificio, pavimento, vigas…), ou None."""
    if not isinstance(dado, tuple) or not dado:
        return None
    if dado[0] in ("pasta_edificio", "grupo"):
        return dado[-1]
    return dado[0]


def etapa_da_pasta(dado) -> tuple[int, str | None] | None:
    return ETAPA_DA_PASTA.get(chave_da_pasta(dado))


def _local(dado, rotulos: dict[str, str]) -> str:
    nome = lambda i: rotulos.get(i, "(sem nome)")  # noqa: E731
    if dado[0] in ("pavimento", "grupo", "folha"):
        return f"{nome(dado[1])} › {nome(dado[2])}"
    if len(dado) > 1:
        return nome(dado[1])
    return rotulos.get("", "")


def alvo_do_item(dado, rotulos: dict[str, str]) -> Alvo | None:
    """Alvo da vista principal para um nó da árvore; None se o nó não é parte da estrutura."""
    chave = chave_da_pasta(dado)
    if chave is None:
        return None
    local = _local(dado, rotulos)
    if chave == "edificios":
        return Alvo("Estrutura 3D", rotulos.get("", "Todos os edifícios"), MODELADOR, 2, "edificio")
    if chave in ("edificio", "pavimentos"):
        return Alvo("Estrutura 3D", local, MODELADOR, 2, "edificio", origem=("edificio", dado[1]))
    if chave == "pavimento":
        return Alvo("Planta de formas", local, MODELADOR, 2, "formas", origem=("pavimento", dado[1], dado[2]))
    if chave == "espacial":
        return Alvo("Pórtico espacial", local, "Visualizador de pórtico", 4, "edificio")
    if chave in ("plantas", "volumetria", "referencias", "referencia_externa"):   # N.2 e P.17g: na planta
        return Alvo("Planta de formas", local, MODELADOR, 2, "formas")
    if chave == "grelha":                       # PV.1: a pasta abre a grelha ELU do pavimento
        return _alvo_da_grelha(dado, local, GRELHAS_DO_PAVIMENTO[0])
    if chave == "pilares_pavimento":            # PL.1: a pasta abre o relatório de pilares do pavimento
        return _alvo_relatorio_pilares(dado, local)
    if chave in ("listagens", "desenhos"):
        rotulo = ROTULO_PASTA[chave]
        return Alvo(rotulo, local, f"Visualizador de {rotulo.lower()}", 7, chave)
    if chave == "dados":
        return Alvo("Dados do pavimento", local, "Dados do edifício", 1, "pavimento")
    if chave == "criterios_pavimento":
        return Alvo("Critérios do pavimento", local, "Critérios", 1, "criterios")
    if chave == "folha":
        return Alvo(rotulos.get(dado[3], "(sem título)"), local, EDITOR_FOLHAS, 7, "folha")
    if chave == "memorial":
        return Alvo("Memorial de cálculo", local, "Editor do memorial", 7, "memorial")
    if chave == "emissao":
        return Alvo("Lista de emissão", local, LISTA_EMISSAO, 7, "emissao")
    if chave == "anotacoes":
        return Alvo("Anotações", local, ANOTACOES, 7, "anotacoes")
    if chave == "compatibilizacao":
        return Alvo("Compatibilização", local, COMPATIBILIZACAO, 8, "compatibilizacao")
    if chave in ROTULO_PASTA:
        rotulo = ROTULO_PASTA[chave]
        return Alvo(rotulo, local, f"Editor gráfico de {rotulo.lower()}", 6, chave)
    return None


# PL.1: relatórios de pilares no layout do TQS na pasta Pilares do pavimento: (título, descrição, página sem o pavimento)
RELATORIOS_PILARES_TQS = (("Relatório de pilares", "Pilares › Pilar › Análise local, como o relatório do TQS",
                           "tqs/pilares"),)


# PL.2: as listagens de texto de pilares no layout do TQS (gravam o .LST)
LISTAGENS_PILARES_TQS = (("SELEC - Seleção de bitolas", "Lance a lance: seção, ferros, estribo, T, λ, ν, 2ª ordem",
                          "tqs/selec"),
                         ("CARPIL - Esforços do pórtico", "Caso 1 (cargas verticais): esforços locais, ΣN por piso e "
                          "reações", "tqs/carpil"),
                         ("LISPIL - Armadura por bitola", "Cada lance com cada bitola: barras, As, ρ e o esforço que "
                          "governa", "tqs/lispil"))


def exportavel(alvo) -> bool:
    """PL.4: o produto é um relatório ou listagem de pilares no layout do TQS (exporta em PDF e TXT)."""
    return getattr(alvo, "editor", None) == RELATORIOS and (getattr(alvo, "pagina", "") or "").startswith("tqs/")


def paginas_exportaveis(dado) -> list[tuple[str, str]]:
    """PL.4: [(título, página)] da pasta Pilares do pavimento (`("grupo", edifício, pavimento, "pilares_pavimento")`),
    o que o botão direito na árvore exporta de uma vez; [] nas outras pastas."""
    if not (isinstance(dado, tuple) and len(dado) == 4 and dado[3] == "pilares_pavimento"):
        return []
    return [(t, f"{pag}/{dado[2]}") for t, _d, pag in RELATORIOS_PILARES_TQS + LISTAGENS_PILARES_TQS]


def _alvo_relatorio_pilares(dado, local: str, item=RELATORIOS_PILARES_TQS[0]) -> Alvo:
    titulo, _descricao, pagina = item
    return Alvo(titulo, local, RELATORIOS, 7, "relatorio_pilares", pagina=f"{pagina}/{dado[2]}")


def alvo_desenho_grelha(dado, local: str) -> Alvo:
    """GR.1: o desenho da grelha do pavimento (janela própria, sem processar: a grelha é a do modelo)."""
    return Alvo(DESENHO_GRELHA, local, DESENHO_GRELHA, 4, "grelha", origem=("grelha_desenho", dado[1], dado[2]))


def _alvo_da_grelha(dado, local: str, grelha) -> Alvo:
    titulo, finalidade, _resultado, _descricao = grelha
    return Alvo(titulo, local, VISUALIZADOR_GRELHA, 4, "grelha", origem=("grelha", dado[1], dado[2], finalidade))


def alvo_da_disciplina(alvo: Alvo, disciplina: str) -> Alvo:
    """Produto da pasta Compatibilização: abre a janela já na disciplina (título "… EST × HID")."""
    return Alvo(f"Compatibilização {disciplina}", alvo.local, COMPATIBILIZACAO, alvo.etapa, alvo.miniatura)


def disciplina_do_alvo(alvo: Alvo) -> str:
    from estructo.modelo.anotacoes import DISCIPLINAS
    return next((d for d in DISCIPLINAS if alvo.titulo.endswith(d)), "")


def produtos_das_folhas(folhas, rotulos: dict[str, str]) -> list[Produto]:
    """As folhas (nós ("folha", edifício, pavimento, id) da árvore) como produtos, com o estado da emissão. A
    miniatura é a da própria folha (`origem`, PV.1)."""
    saida = []
    for f in folhas:
        if not f or f[0] != "folha":
            continue
        alvo = alvo_do_item(f, rotulos)
        alvo = Alvo(alvo.titulo, alvo.local, alvo.editor, alvo.etapa, alvo.miniatura, origem=("folha", f[1], f[3]))
        estado = ESTADO_DA_FOLHA.get(rotulos.get(f"status:{f[3]}"), "editado")
        if rotulos.get(f"desatualizada:{f[3]}") and estado != "desatualizado":     # SF.1 (o «Atualizar» fica)
            estado = "folha_desatualizada"
        saida.append(Produto(rotulos.get(f[3], "(sem título)"), rotulos.get(f"estado:{f[3]}", "Folha"), alvo, estado))
    return saida


def produto_do_detalhe(detalhe, local: str) -> Produto:
    """P.7i: um detalhe de armadura do projeto (`arvore_detalhes.Detalhe`) como produto da pasta, com a miniatura do
    próprio desenho; duplo clique abre o editor de armaduras (DOC-16)."""
    descricao = detalhe.descricao + (" • na folha" if detalhe.em_folha else "")
    estado = ESTADO_DO_DETALHE.get(getattr(detalhe, "verificacao", ""), "editado")
    if getattr(detalhe, "desatualizado", False):     # P.15a: o cálculo refeito daria outro desenho (não sobrescrito)
        estado = "detalhe_desatualizado"
    if getattr(detalhe, "fora_do_projeto", False):   # 25/11/2026: tirado da folha de propósito
        estado = "fora_do_projeto"
        descricao += " • fora do projeto"
    return Produto(detalhe.nome, descricao, Alvo(detalhe.nome, local, EDITOR_ARMADURAS, 6, "documento",
                                                 detalhe.documento_id), estado)


def produtos_da_pasta(dado, rotulos: dict[str, str], filhos=(), detalhes=(), extras=None,
                      processado: bool = False) -> list[Secao]:
    """Seções e produtos da pasta, na ordem do Gerenciador do TQS.

    `filhos` = dados dos nós filhos (edifícios do projeto, pavimentos do edifício), para as
    pastas cujos produtos são os modelos de cada filho. `detalhes` = produtos dos detalhes de armadura da pasta
    (P.7i), que entram na seção de armação dela. `extras` = {título da seção: produtos} que o projeto dá à pasta
    (PV.1: as armaduras de lajes e as pranchas do pavimento). `processado`: há o resultado do global do edifício (a
    grelha do pavimento fica «em dia»)."""
    secoes = _produtos_da_pasta(dado, rotulos, filhos, processado)
    for secao in secoes:
        if extras and extras.get(secao.titulo):
            secao.produtos = list(secao.produtos) + list(extras[secao.titulo])
    _relatorios_da_pasta(dado, rotulos, secoes)
    if detalhes:
        nome = SECAO_DOS_DETALHES.get(chave_da_pasta(dado), "Desenhos")
        secao = next((x for x in secoes if x.titulo == nome), None)
        if secao is None:
            secao = Secao(nome)
            secoes.insert(1 if secoes else 0, secao)
        secao.produtos = list(secao.produtos) + list(detalhes)
    return secoes


def _relatorios_da_pasta(dado, rotulos: dict[str, str], secoes: list[Secao]) -> None:
    """R.1: os relatórios do grupo na seção «Relatórios» da pasta (e a janela geral na pasta do edifício)."""
    chave = chave_da_pasta(dado)
    if chave == "edificio":
        itens = (("Relatórios do edifício", "inicio"),)
        descricao = "Validação por grupo, resumo estrutural e de materiais"
    elif chave in RELATORIOS_DA_PASTA:
        itens = RELATORIOS_DA_PASTA[chave]
        descricao = ("Comprimento, folgas, volume e peso de cada peça" if chave == "pre_moldados"
                     else "Aproveitamento, taxas e situação por elemento")
    else:
        return
    local = _local(dado, rotulos)
    nome = "Listagens" if chave == "edificio" else "Relatórios"
    secao = next((x for x in secoes if x.titulo == nome), None)
    if secao is None:
        secao = Secao(nome)
        secoes.append(secao)
    secao.produtos = list(secao.produtos) + [Produto(t, descricao, Alvo(t, local, RELATORIOS, 7, "listagens",
                                                                               pagina=pag))
                                             for t, pag in itens]


def _produtos_da_pasta(dado, rotulos: dict[str, str], filhos=(), processado: bool = False) -> list[Secao]:
    chave = chave_da_pasta(dado)
    if chave is None:
        return []
    def modelo(d, titulo=None):
        a = alvo_do_item(d, rotulos)
        return Produto(titulo or a.titulo, a.local or "", a)
    if chave == "edificios":
        return [Secao("Edifícios", [modelo(f, rotulos.get(f[1], "(sem nome)")) for f in filhos])]
    if chave == "edificio":
        return [Secao("Edifício 3D", [modelo(dado)]), Secao("Desenhos"), Secao("Listagens")]
    if chave == "pavimentos":
        return [Secao("Plantas de formas", [Produto(rotulos.get(f[2], "(sem nome)"), "Planta de formas",
                                                    alvo_do_item(f, rotulos)) for f in filhos])]
    if chave == "pavimento":
        return [Secao("Modelo estrutural", [modelo(dado)])]
    if chave == "espacial":
        edificio = ("edificio", dado[1])
        return [Secao("Pórtico espacial"), Secao("Estabilidade global"),
                Secao("Edifício 3D", [modelo(edificio)])]
    if chave in ROTULO_PASTA:
        rotulo = ROTULO_PASTA[chave].lower()
        if chave == "escadas":
            return [Secao("Escadas"), Secao("Relatórios")]
        if chave == "contencoes":
            return [Secao("Contenções"), Secao("Armação de contenções"), Secao("Relatórios")]
        if chave == "pre_moldados":       # PRE.4
            return [Secao("Desenhos das peças"), Secao("Relatórios")]
        if chave == "metalicas":          # MET.22
            return [Secao("Montagem e fabricação")]
        if chave == "piscinas":
            return [Secao("Piscinas"), Secao("Armação de piscinas"), Secao("Relatórios")]
        if chave == "elementos_especiais":
            return [Secao("Elementos especiais"), Secao("Relatórios")]
        if chave == "reservatorios":
            return [Secao("Reservatórios"), Secao("Armação"), Secao("Relatórios")]
        if chave == "grelha":             # PV.1: grelha ELU e ELS do pavimento, com a miniatura do resultado
            local = _local(dado, rotulos)
            estado = "em_dia" if processado else "sem_calculo"
            # GR.1: o desenho do modelo (barras, ligações com os pilares, propriedades) vem antes dos resultados
            modelo_grelha = Produto(DESENHO_GRELHA, "Barras, ligações com os pilares e propriedades das barras",
                                    alvo_desenho_grelha(dado, local), "em_dia")
            return [Secao("Grelha", [modelo_grelha] + [Produto(g[0], g[3], _alvo_da_grelha(dado, local, g), estado)
                                                       for g in GRELHAS_DO_PAVIMENTO])]
        if chave == "pilares_pavimento":  # PL.1: relatórios de pilares no layout do TQS, só com os lances do pavimento
            local = _local(dado, rotulos)
            estado = "em_dia" if processado else "sem_calculo"
            return [Secao("Relatórios", [Produto(t, d, _alvo_relatorio_pilares(dado, local, (t, d, pag)), estado)
                                         for t, d, pag in RELATORIOS_PILARES_TQS]),
                    Secao("Listagens", [Produto(t, d, _alvo_relatorio_pilares(dado, local, (t, d, pag)), estado)
                                        for t, d, pag in LISTAGENS_PILARES_TQS])]
        if chave == "plantas":
            pavimento = ("pavimento", dado[1], dado[2])
            return [Secao("Plantas de formas", [Produto("Planta de formas", "Modelo estrutural",
                                                        alvo_do_item(pavimento, rotulos))]),
                    Secao("Pranchas"), Secao("Plantas de cargas"), Secao("Plantas de locação")]
        if chave == "listagens":          # PV.1: os quantitativos do pavimento (sempre em dia: modelo e detalhes)
            local = _local(dado, rotulos)
            quant = Produto("Quantitativos do pavimento", "Concreto, fôrmas e aço por grupo e por peça",
                            Alvo("Quantitativos do pavimento", local, RELATORIOS, 7, "quantitativos",
                                 pagina=f"materiais/{dado[2]}"), "em_dia")
            return [Secao("Listagens de cálculo"), Secao("Quantitativos", [quant])]
        if chave == "desenhos":   # D.2O.2: as folhas criadas na planta (DOC-13)
            return [Secao("Folhas", produtos_das_folhas(filhos, rotulos)), Secao("Desenhos de fôrma"),
                    Secao("Desenhos de armação")]
        if chave == "dados":
            return [Secao("Dados do pavimento", [Produto("Cota, altura e fck", "Dados do edifício › Pavimentos",
                                                         alvo_do_item(dado, rotulos))])]
        if chave == "memorial":
            m = alvo_do_item(dado, rotulos)
            return [Secao("Memorial de cálculo", [Produto("Memorial de cálculo", "Gerado do modelo e completado à mão", m)]),
                    Secao("Capítulos", [Produto(c, "Em construção", m) for c in CAPITULOS_MEMORIAL])]
        if chave == "emissao":
            return [Secao("Emissão", [Produto("Lista de emissão", "Folhas do edifício com status e revisão",
                                              alvo_do_item(dado, rotulos))])]
        if chave == "anotacoes":
            return [Secao("Anotações", [Produto("Lista de anotações", "Pendências de revisão do edifício",
                                                alvo_do_item(dado, rotulos))]),
                    Secao("Auditoria final")]
        if chave == "compatibilizacao":
            from estructo.modelo.anotacoes import DESCRICAO_DISCIPLINA, DISCIPLINAS
            base = alvo_do_item(dado, rotulos)
            return [Secao("Disciplinas", [Produto(d, DESCRICAO_DISCIPLINA[d].capitalize(), alvo_da_disciplina(base, d))
                                          for d in DISCIPLINAS]),
                    Secao("Relatórios para outras disciplinas")]
        if chave == "criterios_pavimento":
            return [Secao("Critérios do pavimento", [Produto("Valores por pavimento", "Critérios (escopo pavimento)",
                                                             alvo_do_item(dado, rotulos))])]
        if chave in CONTEUDOS_DA_PASTA:   # PV.1: vigas e lajes com as pranchas delas
            relatorios = []
            if chave == "vigas" and len(dado) == 4:   # R.8: o relatório geral de vigas do pavimento
                titulo = "Relatório geral de vigas"
                relatorios = [Produto(titulo, "Geometria, flexão, cisalhamento, torção e reações de cada vão",
                                      Alvo(titulo, _local(dado, rotulos), RELATORIOS, 7, "geral_vigas",
                                           pagina=f"geral/vigas/{dado[2]}"), "em_dia" if processado else "sem_calculo")]
            return [Secao(f"Armação de {rotulo}"), Secao("Pranchas"), Secao("Relatórios", relatorios),
                    Secao("Listagens")]
        return [Secao(f"Armação de {rotulo}"), Secao("Relatórios"), Secao("Listagens")]
    return []


# --- miniaturas ----------------------------------------------------------------------------
def miniatura(tipo: str, tamanho: int = TAMANHO_MINIATURA, escuro: bool = False, andares: int | None = None) -> QPixmap:
    """Esquema fixo do tipo de item (não é o modelo): traço fino, cores do tema."""
    imagem = QPixmap(tamanho * 2, tamanho * 2)   # 2× para telas de alta densidade
    imagem.setDevicePixelRatio(2)
    imagem.fill(QColor(CORES.fundo_vista_escuro if escuro else CORES.fundo_vista))
    p = QPainter(imagem)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    t = float(tamanho)
    p.setPen(QPen(QColor(CORES.borda), 1))
    p.drawRect(QRectF(0.5, 0.5, t - 1, t - 1))
    traco = QPen(QColor(CORES.texto_vista_escuro if escuro else CORES.texto_secundario), 1.2)
    destaque = QPen(QColor(CORES.petroleo), 1.6)
    p.setPen(traco)
    m = t * 0.18
    if tipo in ("edificio", "pavimento"):
        andares = (max(1, min(int(andares), 24)) if andares else 4) if tipo == "edificio" else 1
        altura = (t - 2 * m) / (andares + 0.6)
        dx, dy = t * 0.16, t * 0.10       # isométrico simples
        base = t - m
        for k in range(andares + 1):
            y = base - k * altura
            p.setPen(destaque if (tipo == "pavimento" or k == andares) else traco)
            p.drawPolygon(QPolygonF([QPointF(m, y), QPointF(t - m - dx, y), QPointF(t - m, y - dy),
                                     QPointF(m + dx, y - dy)]))
        p.setPen(traco)
        topo = base - andares * altura
        for x, desloc in ((m, 0.0), (t - m - dx, 0.0), (t - m, dy), (m + dx, dy)):
            p.drawLine(QPointF(x, base - desloc), QPointF(x, topo - desloc))
    elif tipo == "formas":
        # planta: contorno, quatro pilares e vigas entre eles
        p.drawRect(QRectF(m, m, t - 2 * m, t - 2 * m))
        p.setPen(destaque)
        for x in (m, t - m):
            for y in (m, t - m):
                p.drawRect(QRectF(x - 3, y - 3, 6, 6))
        p.setPen(traco)
        p.drawLine(QPointF(t / 2, m), QPointF(t / 2, t - m))
    elif tipo == "anotacoes":                 # balão com linhas de texto (D.2O.1)
        p.setPen(destaque)
        p.drawPolyline([QPointF(m, m), QPointF(t - m, m), QPointF(t - m, t * 0.66), QPointF(t * 0.42, t * 0.66),
                        QPointF(t * 0.28, t - m), QPointF(t * 0.28, t * 0.66), QPointF(m, t * 0.66), QPointF(m, m)])
        p.setPen(traco)
        for k, fim in enumerate((t - 2 * m, t * 0.6)):
            y = m + (k + 1) * t * 0.15
            p.drawLine(QPointF(m * 1.6, y), QPointF(fim, y))
    elif tipo == "folha":                     # folha com margem e carimbo no canto (D.2O.2)
        p.setPen(destaque)
        p.drawRect(QRectF(m, m * 1.4, t - 2 * m, t - 2.8 * m))
        p.setPen(traco)
        p.drawRect(QRectF(t * 0.55, t - 1.4 * m - t * 0.16, t - m - t * 0.55, t * 0.16))
    elif tipo == "grelha":                    # PV.1: malha de barras com as vigas no contorno e no meio
        p.setPen(QPen(QColor(CORES.petroleo), 0.8))
        for k in range(1, 6):
            d = m + k * (t - 2 * m) / 6
            p.drawLine(QPointF(m, d), QPointF(t - m, d))
            p.drawLine(QPointF(d, m), QPointF(d, t - m))
        p.setPen(destaque)
        p.drawRect(QRectF(m, m, t - 2 * m, t - 2 * m))
        p.drawLine(QPointF(t / 2, m), QPointF(t / 2, t - m))
    elif tipo == "quantitativos":             # PV.1: tabela com colunas de barras
        p.drawRect(QRectF(m, m, t - 2 * m, t - 2 * m))
        for k in range(1, 4):
            y = m + k * (t - 2 * m) / 4
            p.drawLine(QPointF(m, y), QPointF(t - m, y))
        p.setPen(destaque)
        for k, h in enumerate((0.55, 0.8, 0.35)):
            x = m + (k + 1) * (t - 2 * m) / 4
            p.drawLine(QPointF(x, t - m), QPointF(x, t - m - h * (t - 2 * m)))
    elif tipo == "relatorio_pilares":         # PL.1: tabela com o cabeçalho cheio e a barra da taxa em cada linha
        larg = t - 2 * m
        p.fillRect(QRectF(m, m, larg, larg * 0.2), QColor(CORES.petroleo))
        p.drawRect(QRectF(m, m, larg, larg))
        for k in range(1, 5):
            y = m + larg * (0.2 + 0.2 * k)
            if k < 4:
                p.drawLine(QPointF(m, y), QPointF(t - m, y))
            p.fillRect(QRectF(m + larg * 0.62, y - larg * 0.13, larg * (0.08 + 0.07 * k), larg * 0.06),
                       QColor(CORES.petroleo))
    elif tipo == "compatibilizacao":          # duas disciplinas sobrepostas
        r = (t - 2 * m) * 0.33
        p.setPen(destaque)
        p.drawEllipse(QPointF(t / 2 - r * 0.55, t / 2), r, r)
        p.setPen(traco)
        p.drawEllipse(QPointF(t / 2 + r * 0.55, t / 2), r, r)
    elif tipo == "pilares":
        p.setPen(destaque)
        for k in range(3):
            x = m + k * (t - 2 * m) / 2
            p.drawRect(QRectF(x - 4, m, 8, t - 2 * m))
    elif tipo == "vigas":
        p.setPen(destaque)
        p.drawRect(QRectF(m, t * 0.40, t - 2 * m, t * 0.18))
        p.setPen(traco)
        for x in (m, t - m):
            p.drawRect(QRectF(x - 4, t * 0.58, 8, t * 0.24))
    elif tipo == "lajes":
        p.drawRect(QRectF(m, m, t - 2 * m, t - 2 * m))
        p.setPen(QPen(QColor(CORES.petroleo), 0.8))
        passo = t / 9
        for k in range(1, 12):
            d = k * passo
            p.drawLine(QPointF(max(m, m + d - (t - 2 * m)), min(t - m, m + d)),
                       QPointF(min(t - m, m + d), max(m, m + d - (t - 2 * m))))
    elif tipo == "fundacoes":
        # dois blocos com estacas
        p.setPen(destaque)
        for x0 in (m, t / 2 + 2):
            p.drawRect(QRectF(x0, m, t / 2 - m - 2, t * 0.30))
        p.setPen(traco)
        for x in (m + 5, t / 2 - 7, t / 2 + 7, t - m - 5):
            p.drawLine(QPointF(x, m + t * 0.30), QPointF(x, t - m))
    elif tipo == "escadas":
        p.setPen(destaque)
        degrau = (t - 2 * m) / 5
        caminho = [QPointF(m, t - m)]
        for k in range(5):
            caminho += [QPointF(m + k * degrau, t - m - (k + 1) * degrau), QPointF(m + (k + 1) * degrau, t - m - (k + 1) * degrau)]
        p.drawPolyline(QPolygonF(caminho))
    else:
        p.drawRect(QRectF(m, m, t - 2 * m, t - 2 * m))
    p.end()
    return imagem


class _ListaItens(QTreeWidget):
    """A lista dos produtos da pasta. P.7c2: o detalhe do projeto se arrasta para a folha (o id no MIME_DETALHE)."""

    def mimeData(self, itens):  # noqa: N802 (nome do Qt)
        from PySide6.QtCore import QMimeData
        refs = [p.alvo.ref for p in (i.data(0, Qt.ItemDataRole.UserRole) for i in itens)
                if isinstance(p, Produto) and p.alvo.ref]
        if not refs:
            return None
        dados = QMimeData()
        dados.setData(MIME_DETALHE, refs[0].encode())
        dados.setText(refs[0])
        return dados

    def mimeTypes(self):  # noqa: N802
        return [MIME_DETALHE]


class PainelItens(QWidget):
    """Itens da pasta: caminho clicável, busca e seções recolhíveis com os produtos da pasta."""
    itemEscolhido = Signal(object)    # Alvo do produto escolhido
    itemAberto = Signal(object)       # duplo clique: Alvo a abrir no editor
    verificarPedido = Signal(object)  # P.7j: menu do detalhe, Verificar (Alvo)
    refazerPedido = Signal(object)    # P.15b: menu do detalhe, Refazer pelo cálculo (Alvo)
    tipoEstriboPedido = Signal(object)  # D-413: menu do detalhe de viga, Tipo de estribo (Alvo)
    voltarFolhaPedido = Signal(object)  # 25/11/2026: desenho fora do projeto (⛔), Voltar para a folha de origem (Alvo)
    folhaNovaPedido = Signal(object)    # 25/11/2026: desenho fora do projeto (⛔), Pôr em folha nova (Alvo)
    memorialPedido = Signal(list, str)   # P.9d: memorial dos escolhidos (lista de Alvo, nível: 28/11/2026)
    exportarPedido = Signal(object, str)  # PL.4: relatório de pilares em PDF ou TXT (Alvo, "pdf" | "txt")
    pastaEscolhida = Signal(object)   # clique no caminho: dado do nó da árvore

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("painelItens")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        self.caminho = QWidget()
        self.caminho.setObjectName("caminhoPasta")
        self.caminho.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._linha_caminho = QHBoxLayout(self.caminho)
        self._linha_caminho.setContentsMargins(6, 2, 6, 2)
        self._linha_caminho.setSpacing(0)
        # caminho sem "Compati…ção" nem corte no começo: as pastas iniciais que não cabem vão para o menu "…"
        # (como no Explorador do Windows); a pasta atual fica sempre à vista
        self.botao_reticencias = QToolButton()
        self.botao_reticencias.setObjectName("reticenciasCaminho")
        self.botao_reticencias.setText("…")
        self.botao_reticencias.setAutoRaise(True)
        self.botao_reticencias.setToolTip("Pastas anteriores")
        self.botao_reticencias.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.botao_reticencias.setStyleSheet("QToolButton::menu-indicator { image: none; width: 0; }")
        self.botao_reticencias.setMenu(QMenu(self.botao_reticencias))
        self.separador_reticencias = QLabel("›")
        self.separador_reticencias.setObjectName("separadorCaminho")
        self.caminho.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.botoes_caminho: list[QToolButton] = []
        self._separadores: list[QLabel | None] = []
        self._dados_caminho: list[tuple[str, object]] = []
        coluna.addWidget(self.caminho)
        self.busca = QLineEdit()
        self.busca.setObjectName("buscaPasta")
        self.busca.setPlaceholderText("Buscar na pasta…")
        self.busca.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(self.filtrar)
        coluna.addWidget(self.busca)
        self.lista = _ListaItens()
        self.lista.setObjectName("itensPasta")
        self.lista.setDragEnabled(True)                     # P.7c2: o detalhe vai para a folha
        # P.9d: Ctrl e Shift escolhem vários detalhes (memorial detalhado dos escolhidos)
        self.lista.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.lista.setDragDropMode(QTreeWidget.DragDropMode.DragOnly)
        self.lista.setColumnCount(2)
        self.lista.setHeaderHidden(True)
        self.lista.setIconSize(QSize(TAMANHO_MINIATURA, TAMANHO_MINIATURA * 3 // 4))
        self.lista.setIndentation(0)
        self.lista.setRootIsDecorated(True)
        self.lista.setUniformRowHeights(False)
        self.lista.header().setStretchLastSection(False)
        self.lista.header().setSectionResizeMode(0, self.lista.header().ResizeMode.Stretch)
        self.lista.header().setSectionResizeMode(1, self.lista.header().ResizeMode.ResizeToContents)
        self.lista.itemClicked.connect(self._ao_clicar)
        self.lista.itemDoubleClicked.connect(self._ao_clicar_duas_vezes)
        # FA.4 (Eng. Rodrigo, 17/12/2026 8h41 Cuiabá): «navegar com a seta entre os desenhos na árvore deve também
        # alternar a prévia na tela principal». O item corrente mudado pelo teclado mostra a prévia, como o clique
        # (o clique continua no `itemClicked`); com a seta presa, só o último item parado por `ATRASO_PREVIA_SETA` ms.
        self._pela_seta = QTimer(self)
        self._pela_seta.setSingleShot(True)
        self._pela_seta.setInterval(ATRASO_PREVIA_SETA)
        self._pela_seta.timeout.connect(self._mostrar_o_corrente)
        self.lista.currentItemChanged.connect(self._ao_mudar_o_corrente)
        self.lista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lista.customContextMenuRequested.connect(self._menu_do_item)
        coluna.addWidget(self.lista, 1)
        self.secoes: list[Secao] = []
        self.setMinimumWidth(260)
        # P.7i: (alvo, tamanho, escuro) -> QPixmap | None, a miniatura do desenho do detalhe (a janela principal liga)
        self.miniatura_de = None
        # 26/11/2026: (origem, largura, altura) -> QPixmap | None, a miniatura estática do modelo (3D do edifício,
        # planta do pavimento); sem ela, o esquema fixo
        self.miniatura_modelo = None

    def acoes_do_item(self, item) -> list[tuple[str, object]]:
        """P.7j: (rótulo, função) do menu do botão direito; o detalhe de armadura tem Abrir e Verificar."""
        produto = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        if not isinstance(produto, Produto):
            return []
        acoes = [("Abrir", lambda: self.itemAberto.emit(produto.alvo))]
        if exportavel(produto.alvo):
            # PL.4 (Eng. Rodrigo, 15/12/2026): exportar os relatórios de pilares em PDF e TXT pelo botão direito
            acoes.append(("Exportar PDF…", lambda: self.exportarPedido.emit(produto.alvo, "pdf")))
            acoes.append(("Exportar TXT…", lambda: self.exportarPedido.emit(produto.alvo, "txt")))
        if produto.estado == "fora_do_projeto":
            # pedido de 25/11/2026: o desenho tirado da folha volta por aqui
            acoes.append(("Voltar para a folha de origem", lambda: self.voltarFolhaPedido.emit(produto.alvo)))
            acoes.append(("Pôr em folha nova", lambda: self.folhaNovaPedido.emit(produto.alvo)))
        if produto.alvo.editor == EDITOR_ARMADURAS:
            if produto.estado == "verificado":
                acoes.append(("Verificado ✓", None))
            else:
                acoes.append(("Verificar", lambda: self.verificarPedido.emit(produto.alvo)))
            # níveis do memorial (pedido do Eng. Rodrigo, 28/11/2026): intermediário (enxuto) ou completo
            acoes.append(("Memorial intermediário…",
                          lambda: self.memorialPedido.emit(self.alvos_escolhidos(item), "Intermediário")))
            acoes.append(("Memorial completo…",
                          lambda: self.memorialPedido.emit(self.alvos_escolhidos(item), "Completo")))
            if "viga" in produto.descricao.lower():
                # D-413 (pedido do Eng. Rodrigo, 18/11/2026): o tipo do estribo (normal, fechado, aberto, em C)
                acoes.append(("Tipo de estribo…", lambda: self.tipoEstriboPedido.emit(produto.alvo)))
            if produto.estado in ("detalhe_desatualizado", "editado", "necessita_verificacao", "verificado"):
                # P.15b (D-391): volta o detalhe ao cálculo de agora, descartando a edição (a janela confirma)
                acoes.append(("Refazer pelo cálculo", lambda: self.refazerPedido.emit(produto.alvo)))
        return acoes

    def alvos_escolhidos(self, item=None) -> list:
        """P.9d: os detalhes de armadura escolhidos na lista (o do clique entra mesmo fora da seleção)."""
        itens = list(self.lista.selectedItems())
        if item is not None and item not in itens:
            itens.append(item)
        alvos = []
        for i in itens:
            p = i.data(0, Qt.ItemDataRole.UserRole)
            if isinstance(p, Produto) and p.alvo.editor == EDITOR_ARMADURAS and p.alvo not in alvos:
                alvos.append(p.alvo)
        return alvos

    def _menu_do_item(self, ponto) -> None:
        acoes = self.acoes_do_item(self.lista.itemAt(ponto))
        if not acoes:
            return
        menu = QMenu(self.lista)
        for rotulo, funcao in acoes:
            acao = menu.addAction(rotulo)
            if funcao is None:
                acao.setEnabled(False)
            else:
                acao.triggered.connect(funcao)
        menu.exec(self.lista.viewport().mapToGlobal(ponto))

    def _miniatura(self, alvo: Alvo, tamanho: int = TAMANHO_MINIATURA) -> QPixmap:
        figura = self.miniatura_de(alvo, tamanho, False) if (alvo.ref and self.miniatura_de) else None
        if figura is None and alvo.origem and self.miniatura_modelo:
            figura = self.miniatura_modelo(alvo.origem, tamanho, tamanho * 3 // 4)
        return figura if figura is not None else miniatura(alvo.miniatura, tamanho)

    def atualizar_miniaturas(self) -> None:
        """26/11/2026: uma miniatura do modelo nasceu ou foi refeita: os ícones da lista acompanham."""
        for i in range(self.lista.topLevelItemCount()):
            cab = self.lista.topLevelItem(i)
            for j in range(cab.childCount()):
                item = cab.child(j)
                produto = item.data(0, Qt.ItemDataRole.UserRole)
                if isinstance(produto, Produto) and produto.alvo.origem:
                    item.setIcon(0, QIcon(self._miniatura(produto.alvo)))

    # --- conteúdo --------------------------------------------------------------------------
    def mostrar(self, caminho: list[tuple[str, object]], secoes: list[Secao], atual: Alvo | None = None) -> None:
        self._montar_caminho(caminho)
        self.secoes = secoes
        self.lista.clear()
        fonte_secao = self.lista.font()
        fonte_secao.setBold(True)
        for secao in secoes:
            cab = QTreeWidgetItem([f"{secao.titulo} ({len(secao.produtos)})" if secao.produtos else secao.titulo, ""])
            cab.setFont(0, fonte_secao)
            cab.setFlags(Qt.ItemFlag.ItemIsEnabled)
            cab.setData(0, Qt.ItemDataRole.UserRole, None)
            self.lista.addTopLevelItem(cab)
            if not secao.produtos:
                passo = proximo_passo(secao.titulo)
                vazio = QTreeWidgetItem([f"   Nenhum item ainda.\n   {passo}" if passo else "   Nenhum item ainda.",
                                         ""])
                vazio.setFlags(Qt.ItemFlag.NoItemFlags)
                vazio.setToolTip(0, passo or "Esta seção ainda não tem itens.")
                fonte_vazio = self.lista.font()
                fonte_vazio.setItalic(True)
                vazio.setFont(0, fonte_vazio)
                cab.addChild(vazio)
            for produto in secao.produtos:
                simbolo, dica = ESTADOS[produto.estado]
                # AB.1 (06/12/2026): descrição igual ao título (edifício cujo nome é o da obra) não se repete
                descricao = produto.descricao if produto.descricao.strip() != produto.titulo.strip() else ""
                item = QTreeWidgetItem([f"{produto.titulo}\n{descricao}" if descricao else produto.titulo, simbolo])
                item.setIcon(0, QIcon(self._miniatura(produto.alvo)))
                item.setData(0, Qt.ItemDataRole.UserRole, produto)
                item.setToolTip(0, f"{produto.titulo} • {produto.descricao}" if produto.descricao else produto.titulo)
                item.setToolTip(1, dica)
                item.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
                if produto.estado == "verificado":
                    item.setForeground(1, QColor(COR_VERIFICADO))
                cab.addChild(item)
                if atual is not None and produto.alvo == atual:
                    self.lista.setCurrentItem(item)
            cab.setExpanded(True)
        self.filtrar(self.busca.text())

    def _montar_caminho(self, caminho: list[tuple[str, object]]) -> None:
        while self._linha_caminho.count():
            w = self._linha_caminho.takeAt(0).widget()
            if w is not None and w not in (self.botao_reticencias, self.separador_reticencias):
                w.hide()                 # 21/11/2026: sem isso, o botão antigo aparecia sob o novo até ser apagado
                w.deleteLater()
        self._linha_caminho.addWidget(self.botao_reticencias)
        self._linha_caminho.addWidget(self.separador_reticencias)
        self.botoes_caminho = []
        self._separadores = []
        self._dados_caminho = list(caminho)
        for i, (rotulo, dado) in enumerate(caminho):
            sep = None
            if i:
                sep = QLabel("›")
                sep.setObjectName("separadorCaminho")
                self._linha_caminho.addWidget(sep)
            self._separadores.append(sep)
            botao = QToolButton()
            botao.setText(rotulo)
            botao.setAutoRaise(True)
            botao.setObjectName("botaoCaminho")
            botao.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            botao.clicked.connect(lambda _=False, d=dado: self.pastaEscolhida.emit(d))
            self._linha_caminho.addWidget(botao)
            self.botoes_caminho.append(botao)
        self._linha_caminho.addStretch(1)
        self.caminho.setFixedHeight(max(b.sizeHint().height() for b in [self.botao_reticencias, *self.botoes_caminho])
                                    + 4)
        self._encolher_caminho()

    def ocultas_no_caminho(self) -> int:
        """Quantas pastas do começo do caminho estão no menu "…"."""
        return sum(1 for b in self.botoes_caminho if b.isHidden())

    def _encolher_caminho(self) -> None:
        """Esconde as primeiras pastas que não cabem na largura do painel e as põe no menu "…"."""
        if not self.botoes_caminho:
            self.botao_reticencias.hide()
            self.separador_reticencias.hide()
            return
        margens = self._linha_caminho.contentsMargins()
        livre = self.width() - margens.left() - margens.right()
        larguras = [b.sizeHint().width() + (s.sizeHint().width() if s is not None else 0)
                    for b, s in zip(self.botoes_caminho, self._separadores)]
        reserva = self.botao_reticencias.sizeHint().width() + self.separador_reticencias.sizeHint().width()
        ultimo = self.botoes_caminho[-1]
        ultimo.setText(self._dados_caminho[-1][0])     # texto inteiro de volta antes de medir
        ultimo.setToolTip("")
        larguras[-1] = ultimo.sizeHint().width() + (self._separadores[-1].sizeHint().width()
                                                    if self._separadores[-1] is not None else 0)
        ocultas = 0
        total = sum(larguras)
        if total > livre:
            # esconde do começo até caber, mas a pasta atual (a última) sempre fica
            total = sum(larguras) + reserva
            while ocultas < len(larguras) - 1 and total > livre:
                total -= larguras[ocultas]
                ocultas += 1
            if ocultas and self._separadores[ocultas] is not None:
                total -= self._separadores[ocultas].sizeHint().width()   # o "›" do menu ocupa o lugar dele
        if total > livre:
            # só a pasta atual já não cabe: encurta com "…" no fim e deixa o nome inteiro na dica
            nome = self._dados_caminho[-1][0]
            texto = ultimo.fontMetrics().horizontalAdvance(nome) - (total - livre)
            ultimo.setText(ultimo.fontMetrics().elidedText(nome, Qt.TextElideMode.ElideRight, max(texto, 0)))
            ultimo.setToolTip(nome)
        for i, (b, s) in enumerate(zip(self.botoes_caminho, self._separadores)):
            b.setVisible(i >= ocultas)
            if s is not None:
                s.setVisible(i > ocultas)
        self.botao_reticencias.setVisible(bool(ocultas))
        self.separador_reticencias.setVisible(bool(ocultas))
        menu = self.botao_reticencias.menu()
        menu.clear()
        for rotulo, dado in self._dados_caminho[:ocultas]:
            menu.addAction(rotulo).triggered.connect(lambda _=False, d=dado: self.pastaEscolhida.emit(d))

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self._encolher_caminho()

    def filtrar(self, texto: str) -> None:
        termo = texto.strip().lower()
        for i in range(self.lista.topLevelItemCount()):
            cab = self.lista.topLevelItem(i)
            for k in range(cab.childCount()):
                filho = cab.child(k)
                produto = filho.data(0, Qt.ItemDataRole.UserRole)
                if produto is None:
                    filho.setHidden(bool(termo))
                else:
                    filho.setHidden(bool(termo) and termo not in f"{produto.titulo} {produto.descricao}".lower())

    # --- leitura (telas e testes) ------------------------------------------------------------
    def titulos_das_secoes(self) -> list[str]:
        return [s.titulo for s in self.secoes]

    def produtos_visiveis(self) -> list[QTreeWidgetItem]:
        itens = []
        for i in range(self.lista.topLevelItemCount()):
            cab = self.lista.topLevelItem(i)
            itens += [cab.child(k) for k in range(cab.childCount())
                      if cab.child(k).data(0, Qt.ItemDataRole.UserRole) is not None and not cab.child(k).isHidden()]
        return itens

    def rotulos(self) -> list[str]:
        return [i.data(0, Qt.ItemDataRole.UserRole).titulo for i in self.produtos_visiveis()]

    def caminho_texto(self) -> str:
        return " › ".join(rotulo for rotulo, _ in self._dados_caminho)

    # --- eventos ---------------------------------------------------------------------------
    def _ao_clicar(self, item: QTreeWidgetItem, _coluna: int = 0) -> None:
        produto = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(produto, Produto):
            self.itemEscolhido.emit(produto.alvo)

    def _ao_mudar_o_corrente(self, atual, _anterior=None) -> None:
        if atual is None or not self.lista.hasFocus() or QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            return                                  # mudado pelo mouse (o `itemClicked` mostra) ou pelo programa
        self._pela_seta.start()

    def _mostrar_o_corrente(self) -> None:
        item = self.lista.currentItem()
        if item is not None and not item.isHidden():
            self._ao_clicar(item)

    def _ao_clicar_duas_vezes(self, item: QTreeWidgetItem, _coluna: int = 0) -> None:
        produto = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(produto, Produto):
            self.itemAberto.emit(produto.alvo)


class _BarraJanela(QToolBar):
    """Barra da janela do editor: dois cliques nela maximizam a vista (pedido de 10/11/2026)."""
    duploClique = Signal()

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if evento.button() == Qt.MouseButton.LeftButton:
            self.duploClique.emit()


class _CorpoVista(QWidget):
    """Área de desenho da vista: o clique seleciona (o 3D entra com o G02); duplo clique abre."""
    duploClique = Signal()

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if evento.button() == Qt.MouseButton.LeftButton:
            self.duploClique.emit()


class _FiltroPreviaPlanta(QObject):
    """Prévia da planta na janela principal (pedido do Eng. Rodrigo, 29/11/2026: «como prévia do modelador e não como
    imagem estática»): só olha. A roda e o botão do meio fazem o zoom e o arrasto do modelador; o botão esquerdo também
    arrasta (não há o que selecionar); um clique não faz nada; dois cliques com o esquerdo abrem o modelador com a
    planta em Verificação («abrir o modelador em verificação», «dois cliques abre o modelador», «um clique não faz
    nada»); o direito não abre menu."""

    def __init__(self, planta, abrir) -> None:
        super().__init__(planta)
        self.planta, self.abrir = planta, abrir

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802 (nome do Qt)
        from PySide6.QtCore import QEvent
        tipo = evento.type()
        canvas = self.planta.canvas
        if tipo == QEvent.Type.MouseButtonDblClick:
            if evento.button() == Qt.MouseButton.LeftButton:
                self.abrir()
            elif evento.button() == Qt.MouseButton.MiddleButton:
                self.planta.enquadrar()
            return True
        if tipo == QEvent.Type.MouseButtonPress:
            if evento.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
                canvas.comecar_arrasto(evento.position())
            return True
        if tipo == QEvent.Type.MouseMove:
            if canvas._arrasto is not None:
                canvas.continuar_arrasto(evento.position())
            return True
        if tipo == QEvent.Type.MouseButtonRelease:
            canvas.terminar_arrasto()
            return True
        if tipo in (QEvent.Type.ContextMenu, QEvent.Type.KeyPress):
            return True
        return False


class _FiguraVista(QLabel):
    """Figura (miniatura ou prévia do detalhe) que não impõe o próprio tamanho como mínimo. Bug de 16/11/2026: a prévia
    nasce do tamanho livre do corpo; como mínimo, ela empurrava a janela alguns pixels, o resizeEvent redesenhava a
    prévia maior e a janela «andava» para a direita sem parar, com a seleção lenta (um desenho a cada 120 ms)."""

    def minimumSizeHint(self) -> QSize:  # noqa: N802 (nome do Qt)
        return QSize(16, 16)


class VistaPrincipal(QWidget):
    """Vista única da tela inicial: mostra o alvo escolhido; duplo clique ou botão abrem o editor."""
    abrirEditor = Signal(object)    # Alvo
    abrirEmModeloVista = Signal(object, str)    # Alvo, modelo de vista da Planta (29/11/2026: clique na prévia)
    elementoClicado = Signal(str, bool)      # I.4: clique na vista 3D (ID, Ctrl)
    areaEscolhida = Signal(object, bool)     # MET.40: a caixa da ligação escolhe várias peças
    menuPedido3d = Signal(object, object, str)      # R.15: botão direito num elemento da vista 3D
    abrirEmJanela = Signal()                 # I.6: vista 3D em janela própria
    pedirEstilos = Signal(object)            # I.6d: Estilos de visualização (a vista 3D que pediu)
    comandoModelo = Signal(str)              # barra flutuante do 3D (10/11/2026): ID do comando do ribbon

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("vistaPrincipal")
        self.alvo: Alvo | None = None
        self.miniatura_de = None          # P.7i: miniatura do desenho do detalhe (a janela principal liga)
        self.miniatura_modelo = None      # 26/11/2026: miniatura estática do modelo (planta do pavimento)
        # pedido de 14/11/2026: (alvo, largura, altura, escuro) -> QPixmap | None, o detalhe em quase toda a área
        self.previa_de = None
        self.fundo_escuro = False
        self.vista3d = None               # I.3: criada na primeira vez que há edifício para mostrar
        self.edificio = None
        self.planta = None                # 29/11/2026: planta viva do pavimento, criada na primeira vez
        self.acoes: dict = {}
        coluna = QVBoxLayout(self)
        self._coluna = coluna
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        barra = QToolBar()
        barra.setIconSize(QSize(18, 18))
        for nome in ("selecionar", "vista3d", "mao", "zoom_mais", "zoom_menos", "enquadrar", "camadas"):
            acao = barra.addAction(icone(nome), nome)
            acao.setEnabled(nome == "selecionar")
            self.acoes[nome] = acao
        # 29/11/2026: com a planta do pavimento na vista, aproximar, afastar e enquadrar valem nela
        dicas = {"zoom_mais": "Aproximar a planta", "zoom_menos": "Afastar a planta",
                 "enquadrar": "Enquadrar a planta inteira (ou dois cliques com o botão do meio)"}
        for nome, dica in dicas.items():
            self.acoes[nome].setToolTip(dica)
            self.acoes[nome].triggered.connect(lambda _=False, n=nome: self._acao_planta(n))
        self.titulo = QLabel()
        self.titulo.setObjectName("tituloVista")
        barra.addSeparator()
        barra.addWidget(self.titulo)
        espaco = QWidget()
        espaco.setSizePolicy(espaco.sizePolicy().horizontalPolicy().Expanding, espaco.sizePolicy().verticalPolicy())
        barra.addWidget(espaco)
        self.botao_abrir = QToolButton()
        self.botao_abrir.setObjectName("botaoAbrirEditor")
        self.botao_abrir.setText("Abrir no editor")
        self.botao_abrir.clicked.connect(self._abrir)
        barra.addWidget(self.botao_abrir)
        coluna.addWidget(barra)
        self.corpo = _CorpoVista()
        self.corpo.setObjectName("corpoVista")
        self.corpo.duploClique.connect(self._abrir)
        caixa = QVBoxLayout(self.corpo)
        caixa.addStretch(1)
        self.figura = _FiguraVista()
        self.figura.setObjectName("figuraVista")
        self.figura.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caixa.addWidget(self.figura, 0, Qt.AlignmentFlag.AlignCenter)
        self._caixa_corpo = caixa
        self.dica = QLabel()
        self.dica.setObjectName("dicaVista")
        self.dica.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caixa.addWidget(self.dica, 0, Qt.AlignmentFlag.AlignCenter)
        self.aviso = faixa_aviso("Vista 3D em construção")
        self.aviso.setObjectName("avisoConstrucao_3d")
        caixa.addWidget(self.aviso, 0, Qt.AlignmentFlag.AlignCenter)
        caixa.addStretch(1)
        coluna.addWidget(self.corpo, 1)
        self.definir_fundo_escuro(False)
        self.mostrar(None)

    # --- vista 3D do edifício (I.3) ---------------------------------------------------------
    def definir_modelo(self, edificio, pavimento_id: str | None = None) -> None:
        """Edifício da "Estrutura 3D" (None: volta à figura). Mesmo objeto já carregado: a câmera fica."""
        self._mostrar_planta(False)
        if edificio is None:
            self.edificio = None
            if self.vista3d is not None:
                self.vista3d.setVisible(False)
            self.corpo.setVisible(True)
            return
        if self.vista3d is None:
            from estructo_ui.vista3d.widget import Vista3D
            self.vista3d = Vista3D(self, self.fundo_escuro)
            self.vista3d.elementoClicado.connect(self.elementoClicado)
            self.vista3d.areaEscolhida.connect(self.areaEscolhida)
            self.vista3d.menuPedido3d.connect(self.menuPedido3d)
            self.vista3d.abrirEmJanela.connect(self.abrirEmJanela)
            self.vista3d.pedirEstilos.connect(self.pedirEstilos)
            self.vista3d.comandoModelo.connect(self.comandoModelo)
            self._coluna.addWidget(self.vista3d, 1)
        if edificio is not self.edificio:
            self.edificio = edificio
            self.vista3d.carregar(edificio, pavimento_id, modo="edificio")
        elif pavimento_id != self.vista3d.cena.pavimento_ativo:
            self.vista3d.definir_pavimento(pavimento_id)
        self.corpo.setVisible(False)
        self.vista3d.setVisible(True)

    # --- planta do pavimento, como no modelador (pedido do Eng. Rodrigo, 29/11/2026) ---------------------------------
    def definir_planta(self, edificio, pavimento_id: str | None, modelos: list | None = None) -> None:
        """O pavimento escolhido na árvore aparece na planta do modelador, com zoom e arrasto, no lugar da imagem
        guardada, no estilo de visualização «Fôrmas» com fundo preto (Eng. Rodrigo, 29/11/2026). Dois cliques abrem o
        modelador com a planta em «Verificação». Mesmo edifício e pavimento: o zoom fica. None: volta à figura."""
        if edificio is None or not any(p.id == pavimento_id for p in edificio.pavimentos):
            self._mostrar_planta(False)
            return
        if self.planta is None:
            from estructo_ui.planta import VistaPlanta
            self.planta = VistaPlanta(self, True)
            self.planta.fundo_fixo = "#000000"              # fundo preto em qualquer tema
            self.planta.setObjectName("previaPlanta")
            self.planta.barra.setVisible(False)             # Selecionar, Medir, Corte: só no modelador
            filtro = _FiltroPreviaPlanta(self.planta, self._abrir_em_verificacao)
            self.planta.canvas.viewport().installEventFilter(filtro)
            self.planta.canvas.installEventFilter(filtro)    # teclas (o modelador usa para os comandos)
            self.planta.canvas.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
            self.planta.canvas.viewport().setToolTip("Dois cliques: abrir o modelador em Verificação. Arrastar: mover a vista.")
            self._coluna.addWidget(self.planta, 1)
        from estructo.vistas import modelos_iniciais
        formas = next((m for m in (modelos or []) if m.nome == "Fôrmas"),
                      next(m for m in modelos_iniciais() if m.nome == "Fôrmas"))
        mudou_estilo = self.planta.modelo_vista != formas
        self.planta.modelo_vista = formas                   # como o modelador aplica o modelo de vista da janela
        self.planta.hachuras_ligadas = formas.hachuras
        self.planta.botao_hachuras.setChecked(formas.hachuras)
        if edificio is not self.planta.edificio or pavimento_id != self.planta.pavimento_ativo:
            self.planta.carregar(edificio, pavimento_id)
        elif mudou_estilo:
            self.planta.redesenhar()
        self._mostrar_planta(True)
        if self.vista3d is not None:
            self.vista3d.setVisible(False)
        self.corpo.setVisible(False)
        QTimer.singleShot(0, self._enquadrar_planta_nova)

    def _abrir_em_verificacao(self) -> None:
        if self.alvo is not None:
            self.abrirEmModeloVista.emit(self.alvo, "Verificação")

    def _enquadrar_planta_nova(self) -> None:
        if self.planta is not None and self.planta.isVisible() and getattr(self.planta, "_enquadrar_pendente", False):
            self.planta.enquadrar()

    def _mostrar_planta(self, visivel: bool) -> None:
        if self.planta is not None:
            self.planta.setVisible(visivel)
        for nome in ("zoom_mais", "zoom_menos", "enquadrar"):
            self.acoes[nome].setEnabled(visivel)

    def _acao_planta(self, nome: str) -> None:
        if self.planta is None or not self.planta.isVisible():
            return
        if nome == "enquadrar":
            self.planta.enquadrar()
            return
        centro = self.planta.canvas.viewport().rect().center()
        self.planta.zoom_em(QPointF(centro), 1.25 if nome == "zoom_mais" else 1 / 1.25)

    def fechar(self) -> None:
        """Fechamento da janela principal: libera a janela VTK."""
        if self.vista3d is not None and shiboken6.isValid(self.vista3d):
            self.vista3d.fechar()

    def recarregar_modelo(self) -> None:
        """Plantas, cotas ou o edifício mudaram fora de uma diferença: monta a cena de novo, sem mexer na câmera."""
        if self.vista3d is not None and self.edificio is not None:
            self.vista3d.carregar(self.edificio, self.vista3d.cena.pavimento_ativo, enquadrar=False)
        if self.planta is not None and self.planta.edificio is not None:
            self.planta.carregar(self.planta.edificio, self.planta.pavimento_ativo, enquadrar=False)

    def aplicar_diferenca(self, diferenca) -> None:
        if self.vista3d is not None and self.edificio is not None:
            self.vista3d.aplicar(diferenca)
        if self.planta is not None and self.planta.edificio is not None:
            self.planta.aplicar(diferenca)

    def definir_fundo_escuro(self, escuro: bool) -> None:
        """Preferência do usuário: fundo escuro como no CAD e no TQS (o resto do tema fica claro)."""
        self.fundo_escuro = escuro
        if self.vista3d is not None:
            self.vista3d.definir_fundo_escuro(escuro)
        fundo = CORES.fundo_vista_escuro if escuro else CORES.fundo_vista
        texto = CORES.texto_vista_escuro if escuro else CORES.texto_secundario
        self.corpo.setStyleSheet(f"QWidget#corpoVista {{ background:{fundo}; }} "
                                 f"QLabel#dicaVista {{ color:{texto}; }}")
        self.mostrar(self.alvo)

    def mostrar(self, alvo: Alvo | None) -> None:
        self.alvo = alvo
        self.botao_abrir.setEnabled(alvo is not None)
        self.aviso.setVisible(True)
        if alvo is None:
            self.titulo.setText("  Estrutura 3D")
            self.figura.setPixmap(miniatura("edificio", 140, self.fundo_escuro))
            self.dica.setText("Abra um projeto e escolha um edifício na árvore")
            self.botao_abrir.setText("Abrir no editor")
            return
        self.titulo.setText(f"  {alvo.titulo} • {alvo.local}" if alvo.local else f"  {alvo.titulo}")
        self._planta_do_alvo(alvo)
        figura = self._previa(alvo)
        if figura is None and alvo.ref and self.miniatura_de:
            figura = self.miniatura_de(alvo, 140, self.fundo_escuro)
        do_modelo = False
        if figura is None and alvo.origem and self.miniatura_modelo:   # 26/11/2026: a planta guardada do pavimento
            # PV.1: a grelha e a folha do pavimento ocupam a área da vista, como a prévia do detalhe
            tamanho = self.area_da_previa() if alvo.origem[0] in ("grelha", "folha") else (288, 216)
            figura = self.miniatura_modelo(alvo.origem, *tamanho)
            do_modelo = figura is not None
        self.figura.setPixmap(figura if figura is not None else miniatura(alvo.miniatura, 140, self.fundo_escuro))
        lista = alvo.editor in (ANOTACOES, COMPATIBILIZACAO)   # D.2O.1: janela de lista, sem desenho
        self.aviso.setVisible(not lista and not alvo.ref and not do_modelo)   # P.7i: o detalhe mostra o próprio desenho
        if alvo.editor == RELATORIOS:   # PV.1: relatório (quantitativos) não tem vista 3D a construir
            self.aviso.setVisible(False)
        if lista:
            self.botao_abrir.setText("Abrir lista")
            self.dica.setText(f"Duplo clique ou “Abrir lista” abre a lista de {alvo.editor.lower()}")
            return
        destino = "modelador" if alvo.modelador else "editor"
        self.botao_abrir.setText(f"Abrir no {destino}")
        self.dica.setText(f"Duplo clique ou “Abrir no {destino}” abre o {alvo.editor[0].lower()}{alvo.editor[1:]}")

    def _planta_do_alvo(self, alvo: Alvo) -> None:
        """PV.1: na pasta do pavimento, a planta viva só fica à vista com a planta de formas escolhida; os outros
        produtos (armaduras, grelha, pranchas, quantitativos) mostram a figura deles, e a planta volta ao escolher de
        novo a planta de formas do mesmo pavimento (sem recarregar)."""
        if self.planta is None or (self.vista3d is not None and not self.vista3d.isHidden()):
            return
        origem = alvo.origem
        da_planta = (len(origem) == 3 and origem[0] == "pavimento" and self.planta.edificio is not None
                     and self.planta.edificio.id == origem[1] and self.planta.pavimento_ativo == origem[2])
        if da_planta == self.planta.isHidden():
            self._mostrar_planta(da_planta)
            self.corpo.setVisible(not da_planta)

    def area_da_previa(self) -> tuple[int, int]:
        """O retângulo livre do corpo para a prévia do detalhe: tudo, menos a dica e as margens."""
        m = self._caixa_corpo.contentsMargins()
        livre_h = self.corpo.height() - m.top() - m.bottom() - self.dica.sizeHint().height() - 2 * self._caixa_corpo.spacing()
        return max(self.corpo.width() - m.left() - m.right(), 16), max(livre_h, 16)

    def _previa(self, alvo):
        """Pedido de 14/11/2026: o detalhe ocupa quase toda a área da vista (o desenho completo, como na folha)."""
        if not (alvo.ref and self.previa_de):
            return None
        largura, altura = self.area_da_previa()
        return self.previa_de(alvo, largura, altura, self.fundo_escuro)

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt): a prévia acompanha o tamanho da vista
        super().resizeEvent(evento)
        if self.alvo is not None and self.alvo.ref and self.previa_de:
            if not hasattr(self, "_relogio_previa"):
                from PySide6.QtCore import QTimer
                self._relogio_previa = QTimer(self)
                self._relogio_previa.setSingleShot(True)
                self._relogio_previa.setInterval(120)
                self._relogio_previa.timeout.connect(lambda: self.mostrar(self.alvo))
            self._relogio_previa.start()

    def _abrir(self) -> None:
        if self.alvo is not None:
            self.abrirEditor.emit(self.alvo)


class EditorEmConstrucao(QWidget):
    """Aba de editor na janela principal (decisão 1a). O modelador mostra as janelas do arranjo
    escolhido em Ver › Vistas lado a lado (planta e 3D, planta e elevação ou só planta, MOD-05),
    cada uma com o seu modelo de vista (MOD-06); os editores gráficos, a vista do elemento. O desenho
    entra no G02/G05A: por enquanto, a moldura identificada."""
    modeloTrocado = Signal(str, str)        # (janela, modelo de vista)
    elementoClicado = Signal(str, bool)     # I.4: clique na janela 3D (ID, Ctrl)
    areaEscolhida = Signal(object, bool)    # MET.40
    menuPedido3d = Signal(object, object, str)     # R.15: botão direito num elemento da janela 3D
    abrirEmJanela = Signal()
    pedirEstilos = Signal(object)
    comandoModelo = Signal(str)             # barra flutuante do 3D (10/11/2026)
    vista3dCriada = Signal(object)          # IU.LM1: a janela principal liga os layers à vista 3D nova
    plantaCriada = Signal(object)           # J.1: a janela principal liga a planta nova às Capturas e às coordenadas
    propriedadesPedidas = Signal(str)       # 10/11/2026: dois cliques num elemento da planta
    arranjoPedido = Signal(str)             # 11/11/2026: dois cliques no vazio do modelador trocam as janelas

    def __init__(self, alvo: Alvo, modelos: list | None = None, arranjo: str | None = None,
                 fonte_3d=None) -> None:
        super().__init__()
        from estructo.vistas import ARRANJO_PADRAO, modelos_iniciais
        self.alvo = alvo
        self.fonte_3d = fonte_3d          # I.3: () -> (edifício, pavimento ativo) para a janela 3D do modelador
        self.vistas3d: dict[str, QWidget] = {}
        self.lado_elevacao = "frente"               # J.5: o lado escolhido fica ao refazer as janelas
        self.plantas: dict[str, QWidget] = {}      # J.1: planta de lançamento do modelador
        self.setObjectName("abaEditor")
        self.modelos = [copy.deepcopy(m) for m in modelos] if modelos else modelos_iniciais()
        self.modelo_por_janela: dict[str, str] = {}
        self.janelas: dict[str, QWidget] = {}
        self.arranjo = arranjo or ARRANJO_PADRAO
        self._coluna = QVBoxLayout(self)
        self._coluna.setContentsMargins(0, 0, 0, 0)
        self._coluna.setSpacing(0)
        self.divisor: QSplitter | None = None
        self.definir_arranjo(self.arranjo)

    def nomes_das_janelas(self) -> tuple[str, ...]:
        from estructo.vistas import janelas_do_arranjo
        return janelas_do_arranjo(self.arranjo) if self.alvo.modelador else (self.alvo.titulo,)

    def definir_arranjo(self, arranjo: str) -> None:
        from estructo.vistas import janelas_do_arranjo
        janelas_do_arranjo(arranjo)                 # arranjo desconhecido falha alto
        self.arranjo = arranjo
        antiga = self.plantas.get("Planta") if self.divisor is not None else None
        estado = antiga.estado_da_vista() if antiga is not None and shiboken6.isValid(antiga) and antiga.isVisible() \
            else None
        if self.divisor is not None:
            self.fechar_vistas3d()
            self.divisor.setParent(None)
            self.divisor.deleteLater()
        self.janelas = {}
        self.plantas = {}
        self.divisor = QSplitter(Qt.Orientation.Horizontal)
        for nome in self.nomes_das_janelas():
            self.janelas[nome] = self._janela(nome)
            self.divisor.addWidget(self.janelas[nome])
        self._coluna.addWidget(self.divisor, 1)
        nova = self.plantas.get("Planta")
        if estado is not None and nova is not None:     # 11/11/2026: a planta refeita fica no mesmo zoom e centro
            QTimer.singleShot(0, lambda: nova.restaurar_vista(estado) if shiboken6.isValid(nova) else None)

    def definir_modelos(self, modelos: list) -> None:
        """Modelos do projeto mudaram (Parâmetros de visualização, desfazer ou refazer): refaz as janelas.
        Janela que usava um modelo que deixou de existir volta ao modelo padrão dela."""
        if [copy.deepcopy(m) for m in modelos] == self.modelos:
            return
        self.modelos = [copy.deepcopy(m) for m in modelos]
        nomes = {m.nome for m in self.modelos}
        self.modelo_por_janela = {j: m for j, m in self.modelo_por_janela.items() if m in nomes}
        self.definir_arranjo(self.arranjo)

    def _modelo(self, nome: str):
        from estructo.vistas import modelo_padrao_da_janela
        escolhido = self.modelo_por_janela.get(nome) or modelo_padrao_da_janela(nome)
        return next((m for m in self.modelos if m.nome == escolhido), self.modelos[0] if self.modelos else None)

    def _janela(self, nome: str) -> QWidget:
        janela = QWidget()
        coluna = QVBoxLayout(janela)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        modelo = self._modelo(nome)
        barra = None
        if self.alvo.modelador:
            barra = _BarraJanela()
            barra.setObjectName("barraJanela")
            barra.duploClique.connect(lambda n=nome: self.alternar_maximizada(n))
            barra.addWidget(QLabel(f"  {nome}  "))
            barra.addWidget(QLabel("Modelo de vista "))
            combo = QComboBox()
            combo.setObjectName(f"modeloVista_{nome}")
            for m in self.modelos:
                combo.addItem(m.nome)
            if modelo is not None:
                combo.setCurrentText(modelo.nome)
            combo.currentTextChanged.connect(lambda texto, n=nome: self._trocar_modelo(n, texto))
            barra.addWidget(combo)
            coluna.addWidget(barra)
        painel = QWidget()
        painel.setObjectName("corpoVista")
        escuro = modelo is not None and modelo.fundo == "Escuro"
        painel.setProperty("fundo", "escuro" if escuro else "claro")
        pintar(painel, lambda: f"QWidget#corpoVista {{ background:{CORES.fundo_vista_escuro if escuro else CORES.fundo_vista}; }}")
        caixa = QVBoxLayout(painel)
        caixa.addStretch(1)
        aviso = faixa_aviso(f"{self.alvo.editor} • {nome} em construção")
        aviso.setObjectName("avisoEditor")
        caixa.addWidget(aviso, 0, Qt.AlignmentFlag.AlignCenter)
        caixa.addStretch(1)
        coluna.addWidget(painel, 1)
        janela.corpo = painel
        if self.alvo.modelador and nome in ("3D", "Elevação") and self.fonte_3d is not None:
            edificio, pavimento = self.fonte_3d()
            if edificio is not None:
                from estructo_ui.vista3d.widget import Vista3D
                vista = Vista3D(janela, escuro)
                vista.elementoClicado.connect(self.elementoClicado)
                vista.areaEscolhida.connect(self.areaEscolhida)
                vista.menuPedido3d.connect(self.menuPedido3d)
                vista.duploCliqueVazio.connect(lambda n=nome: self.alternar_maximizada(n))
                vista.abrirEmJanela.connect(self.abrirEmJanela)
                vista.pedirEstilos.connect(self.pedirEstilos)
                vista.comandoModelo.connect(self.comandoModelo)
                vista.setProperty("fundo", painel.property("fundo"))
                if nome == "Elevação":
                    # J.5 (MOD-05): o edifício inteiro de frente, em projeção ortogonal; o lado se escolhe na barra
                    vista.carregar(edificio, pavimento, modo="edificio", enquadrar=False)
                    vista.vista_padrao(self.lado_elevacao)
                    if self.alvo.modelador and barra is not None:
                        lado = QComboBox()
                        lado.setObjectName("ladoElevacao")
                        for chave, rotulo in LADOS_ELEVACAO:
                            lado.addItem(rotulo, chave)
                        lado.setCurrentIndex(lado.findData(self.lado_elevacao))
                        lado.currentIndexChanged.connect(
                            lambda _i, c=lado, v=vista: self._trocar_lado_elevacao(v, c.currentData()))
                        barra.addWidget(QLabel("  Lado "))
                        barra.addWidget(lado)
                else:
                    vista.carregar(edificio, pavimento, modo="vizinhos")
                if barra is not None:
                    # 11/11/2026: os controles da vista vão para a barra flutuante; a barra da janela sai e as
                    # escolhas dela (modelo de vista, lado da elevação) entram no grupo Vista, pelos mesmos combos
                    vista.adicionar_opcoes_da_janela(
                        "Modelo de vista", [(combo.itemText(k), combo.itemText(k)) for k in range(combo.count())],
                        combo.currentText(), combo.setCurrentText)
                    lado = barra.findChild(QComboBox, "ladoElevacao")
                    if lado is not None:
                        vista.adicionar_opcoes_da_janela(
                            "Lado da elevação", [(lado.itemText(k), lado.itemData(k)) for k in range(lado.count())],
                            lado.currentData(), lambda d, c=lado: c.setCurrentIndex(c.findData(d)))
                    barra.setVisible(False)
                painel.setVisible(False)
                coluna.addWidget(vista, 1)
                janela.corpo = vista
                self.vistas3d[nome] = vista
                self.vista3dCriada.emit(vista)
        if self.alvo.modelador and nome == "Planta" and self.fonte_3d is not None:
            edificio, pavimento = self.fonte_3d()
            if edificio is not None:
                from estructo_ui.planta import VistaPlanta
                planta = VistaPlanta(janela, escuro)
                planta.guardar_cenas = True             # M2b: a planta de trabalho guarda a cena de cada pavimento
                planta.ligar_pre_aquecimento()          # M2b2: e monta as dos outros com a máquina parada
                planta.elementoClicado.connect(self.elementoClicado)
                planta.duploClique.connect(lambda ident: self.propriedadesPedidas.emit(ident) if ident
                                           else self.arranjoPedido.emit(proximo_arranjo(self.arranjo)))
                planta.setProperty("fundo", painel.property("fundo"))
                if modelo is not None:
                    planta.modelo_vista = modelo            # 10/11/2026: elementos e textos do modelo valem
                    planta.hachuras_ligadas = modelo.hachuras
                    planta.botao_hachuras.setChecked(modelo.hachuras)
                planta.carregar(edificio, pavimento)
                if barra is not None:
                    # 21/11/2026 (pedido do Eng. Rodrigo, mais área útil, como o Revit): as ferramentas da planta
                    # (Selecionar, Medir, Corte, entrada de coordenadas) sobem para a barra da janela, numa linha só
                    barra.addSeparator()
                    barra.acao_ferramentas = barra.addWidget(planta.barra)
                painel.setVisible(False)
                coluna.addWidget(planta, 1)
                janela.corpo = planta
                self.plantas[nome] = planta
                self.plantaCriada.emit(planta)
        return janela

    def _trocar_lado_elevacao(self, vista, lado: str) -> None:
        self.lado_elevacao = lado
        vista.vista_padrao(lado)

    def alternar_maximizada(self, nome: str) -> bool:  # 3D e barra da janela; o vazio da planta troca o arranjo
        """Dois cliques no vazio da vista (ou na barra dela), pedido de 10/11/2026: a vista ocupa o editor todo; de
        novo, volta ao arranjo. Devolve se ficou maximizada."""
        outras = [j for n, j in self.janelas.items() if n != nome]
        maximizar = any(not j.isHidden() for j in outras)
        for j in outras:
            j.setVisible(not maximizar)
        return maximizar and bool(outras)

    def maximizada(self) -> str | None:
        visiveis = [n for n, j in self.janelas.items() if not j.isHidden()]
        return visiveis[0] if len(visiveis) == 1 and len(self.janelas) > 1 else None

    def aplicar_diferenca(self, diferenca) -> None:
        """IU.F145 (20/12/2026): as plantas primeiro; se uma delas ficou em duas etapas (IU.F105, o quadro do clique e a
        planta inteira logo depois), as vistas 3D esperam esse quadro (`Vista3D.aplicar`, `depois_do_quadro`)."""
        plantas = [v for v in self.plantas.values() if shiboken6.isValid(v)]
        for planta in plantas:
            planta.aplicar(diferenca)
        planta = next((p for p in plantas if getattr(p, "_etapa2_pendente", False)
                       and hasattr(getattr(p, "canvas", None), "depois_de_pintar") and p.canvas.isVisible()), None)
        canvas = planta.canvas if planta is not None else None
        for vista in list(self.vistas3d.values()):
            if not shiboken6.isValid(vista):
                continue
            if canvas is not None and hasattr(vista, "adiar_para_depois_do_quadro"):
                vista.aplicar(diferenca, depois_do_quadro=canvas.depois_de_pintar,   # IU.F148: e a planta terminar
                              esperar=lambda p=planta: shiboken6.isValid(p) and getattr(p, "_etapa2_pendente", False))
            else:
                vista.aplicar(diferenca)

    def _fechar_vista3d(self, nome: str) -> None:
        """A janela VTK precisa de Finalize antes de o widget sumir (senão o contexto OpenGL fica para trás)."""
        vista = self.vistas3d.pop(nome, None)
        if vista is not None and shiboken6.isValid(vista):
            vista.fechar()

    def fechar_vistas3d(self) -> None:
        for nome in list(self.vistas3d):
            self._fechar_vista3d(nome)

    def recarregar_3d(self) -> None:
        if self.fonte_3d is None:
            return
        edificio, pavimento = self.fonte_3d()
        # J.7: a Elevação também remonta (antes ficava com as plantas e as repetições de antes da configuração)
        for nome in [n for n in self.janelas if n in ("3D", "Elevação") and self.alvo.modelador]:
            vista = self.vistas3d.get(nome)
            if edificio is None or vista is None:      # projeto fechado, ou edifício que surgiu: refaz a janela
                if edificio is not None or vista is not None:
                    self._refazer_janela(nome)
            elif nome == "Elevação":
                outro = edificio is not vista.cena.edificio
                vista.carregar(edificio, pavimento, enquadrar=False)
                if outro:
                    vista.vista_padrao(self.lado_elevacao)
            else:
                vista.carregar(edificio, pavimento, enquadrar=edificio is not vista.cena.edificio)
        for nome in [n for n in self.janelas if n == "Planta" and self.alvo.modelador]:
            planta = self.plantas.get(nome)
            if edificio is None or planta is None:
                if edificio is not None or planta is not None:
                    self._refazer_janela(nome)
            else:
                planta.carregar(edificio, pavimento, enquadrar=edificio is not planta.edificio)

    def _refazer_janela(self, nome: str) -> None:
        antigo = self.janelas[nome]
        self._fechar_vista3d(nome)
        self.plantas.pop(nome, None)
        novo = self._janela(nome)
        self.divisor.replaceWidget(self.divisor.indexOf(antigo), novo)
        antigo.deleteLater()
        self.janelas[nome] = novo

    def _trocar_modelo(self, nome: str, modelo: str) -> None:
        if not modelo or self.modelo_por_janela.get(nome) == modelo:
            return
        self.modelo_por_janela[nome] = modelo
        self._refazer_janela(nome)
        self.modeloTrocado.emit(nome, modelo)


__all__ = ["Alvo", "EditorEmConstrucao", "PainelItens", "Produto", "Secao", "VistaPrincipal",
           "alvo_do_item", "etapa_da_pasta", "miniatura", "produtos_da_pasta"]
