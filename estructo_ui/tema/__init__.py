"""Tokens visuais do Estructo (Conceito A) e folha de estilo Qt gerada a partir deles.

Origem das cores: amostras de `design/conceitos/estructo-modelagem-clara-v01.png` (B.1).
Estado nunca só por cor: todo aviso usa ícone e texto além da cor.
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path


@dataclass(frozen=True)
class Cores:
    marinho: str = "#122E4E"          # barra de título
    marinho_texto: str = "#FFFFFF"
    marinho_realce: str = "#24476F"   # passar o mouse na barra de título e na barra de etapas
    marinho_borda: str = "#3B5B80"
    fundo_janela: str = "#F4F5F8"
    fundo_painel: str = "#FBFCFD"
    fundo_vista: str = "#FFFFFF"
    fundo_vista_escuro: str = "#15191E"   # opção "fundo escuro" das vistas (como CAD/TQS)
    texto_vista_escuro: str = "#AEB6C2"
    fundo_campo: str = "#FFFFFF"
    fundo_campo_somente_leitura: str = "#F1F3F6"
    ribbon_abas: str = "#E9ECF2"
    ribbon_corpo: str = "#FFFFFF"
    cabecalho_painel: str = "#E8E9ED"
    grupo_inspector: str = "#ECEEF2"
    barra_ferramentas_vista: str = "#F7F7F9"
    borda: str = "#D3D8E0"
    borda_forte: str = "#B4BCC8"
    hachura_corte: str = "#A9B0BA"        # pavimento em edição no corte esquemático (hachura)
    hachura_corte_fundo: str = "#EEF0F3"  # fundo cinza claro sob a hachura
    no_corte: str = "#D5D9DF"             # estrutura (lajes, vigas e pilares) no corte esquemático
    texto: str = "#1E2633"
    texto_secundario: str = "#5B6574"
    caixa_ligacao: str = "#8C9196"        # MET.40: o cinza que se lê no fundo claro e no escuro
    texto_desabilitado: str = "#9AA3AF"
    # Conceito A usa #24928A; escurecido para texto branco com contraste >= 4,5:1 (WCAG 2.1 AA, 1.4.3)
    petroleo: str = "#1E7F78"          # botão principal, foco
    petroleo_escuro: str = "#17645F"   # botão pressionado
    petroleo_aba: str = "#089485"      # sublinhado da aba ativa
    selecao_vista: str = "#0BC8AF"     # objeto selecionado nas vistas
    selecao_lista: str = "#C2E6E3"     # item ativo na árvore e nas tabelas
    selecao_lista_texto: str = "#10302D"
    ambar: str = "#D98E04"             # aviso (ícone e borda)
    ambar_fundo: str = "#FDF6E3"
    vermelho: str = "#C62828"          # erro (ícone e borda)
    vermelho_fundo: str = "#FDECEC"
    verde_ok: str = "#2E7D32"
    # D.2M: cores que a folha de estilo usava escritas à mão viraram tokens (o tema escuro troca todas)
    ambiente_texto: str = "#C9D3E0"        # "Etapa › Aba" na barra de título
    ribbon_aba_hover: str = "#F3F5F9"
    hover_botao: str = "#EEF6F5"           # botão sob o mouse e faixa de informação
    linha_alternada: str = "#F6F8FA"
    principal_texto: str = "#FFFFFF"       # texto do botão principal
    principal_desabilitado: str = "#9CC9C5"
    # Q.8b9: vistas do bloco (planta, cortes e 3D do visualizador), antes escritas à mão nos módulos
    icone_preenchimento: str = "#DCE6EF"   # AB.1 (06/12/2026): preenchimento claro dos ícones em dois tons
    bloco_concreto: str = "#ECEEF1"        # bloco na planta e nos cortes
    bloco_pilar: str = "#96989C"           # pilar (com transparência na planta)
    bloco_estaca: str = "#D2C8B4"          # estaca sem a camada de aproveitamento
    bloco_rotulo_fundo: str = "#FFFFFF"    # caixa dos rótulos de força (clara também no escuro: texto na cor da força)
    # regra 14 (28/11/2026): o concreto (195/195/190) e o fundo #EEEEEE do Trimble; pilar e estaca um pouco mais escuros
    bloco_3d_concreto: str = "#C3C3BE"
    bloco_3d_pilar: str = "#999995"
    bloco_3d_estaca: str = "#ADADAA"
    bloco_3d_fundo_topo: str = "#EEEEEE"   # degradê do fundo do 3D (no claro, chapado: topo = base)
    bloco_3d_fundo_base: str = "#EEEEEE"


@dataclass(frozen=True)
class Tipografia:
    familia: str = "Segoe UI"          # padrão do Windows 11; Qt cai para a fonte do sistema se faltar
    tamanho_base_pt: int = 9
    tamanho_titulo_pt: int = 11
    tamanho_aba_ribbon_pt: int = 10


@dataclass(frozen=True)
class Espacos:
    unidade_px: int = 4
    raio_px: int = 3
    altura_campo_px: int = 24
    icone_pequeno_px: int = 20         # AB.1 (06/12/2026): ribbon 20/32 px (antes 16/28 fixos no código)
    icone_grande_px: int = 32


CORES = Cores()
# VIS-02 (pedido de 07/11/2026): escuro como o do Revit, laterais em azul-aço e vista em azul quase preto
CORES_ESCURO = Cores(
    marinho="#0D1826", marinho_texto="#E6EBF2", marinho_realce="#1F3550", marinho_borda="#2E4A6B",
    fundo_janela="#2B3847", fundo_painel="#324152", fundo_vista="#161C24", fundo_vista_escuro="#10151B",
    texto_vista_escuro="#AEB6C2", fundo_campo="#22303F", fundo_campo_somente_leitura="#2A3746",
    ribbon_abas="#263343", ribbon_corpo="#324152", cabecalho_painel="#283646", grupo_inspector="#3A4A5C",
    barra_ferramentas_vista="#2B3847", borda="#475A70", borda_forte="#5E7290", hachura_corte="#7D8896",
    hachura_corte_fundo="#2A3746", no_corte="#5A6676", texto="#E3E8EF", texto_secundario="#AFBACB",
    texto_desabilitado="#738195", petroleo="#1E7F78", petroleo_escuro="#17645F", petroleo_aba="#2CC0AE",
    selecao_vista="#0BC8AF", selecao_lista="#1E5A55", selecao_lista_texto="#E6F4F2", ambar="#F0A92B",
    ambar_fundo="#3B3222", vermelho="#EF6461", vermelho_fundo="#3D2629", verde_ok="#66BB6A",
    ambiente_texto="#AFC0D4", ribbon_aba_hover="#2F3E50", hover_botao="#2C4A4F", linha_alternada="#2E3C4C",
    principal_texto="#FFFFFF", principal_desabilitado="#3E5E63", icone_preenchimento="#3E5268",
    bloco_concreto="#2F3B48", bloco_pilar="#6B7480", bloco_estaca="#6E6656", bloco_rotulo_fundo="#E6EAEF",
    bloco_3d_concreto="#8A9199", bloco_3d_pilar="#6F757D", bloco_3d_estaca="#857F70",
    bloco_3d_fundo_topo="#1C232C", bloco_3d_fundo_base="#10151B",
)
TEMAS = {"claro": Cores(), "escuro": CORES_ESCURO}
_tema_atual = ["claro"]


def rgb(hexa: str) -> tuple[float, float, float]:
    """«#RRGGBB» → (r, g, b) de 0 a 1, para o VTK."""
    h = hexa.lstrip("#")
    return tuple(int(h[k:k + 2], 16) / 255 for k in (0, 2, 4))


def tema_atual() -> str:
    return _tema_atual[0]


def definir_tema(nome: str) -> None:
    """Troca os valores de CORES no lugar (quem importou CORES vê o tema novo). Telas criadas
    depois já nascem no tema; as abertas são reaplicadas por `estructo_ui.tema.qt.aplicar_tema`."""
    if nome not in TEMAS:
        raise ValueError(f"tema desconhecido: {nome}")
    origem = TEMAS[nome]
    for f in fields(Cores):
        object.__setattr__(CORES, f.name, getattr(origem, f.name))
    _tema_atual[0] = nome
TIPOGRAFIA = Tipografia()
# IU.3 (pedido de 28/11/2026, «tamanho de texto»): tamanho do texto da interface nas Configurações, por usuário.
# (base, títulos, abas do ribbon) em pt; o Pequeno é o tamanho de antes (9 pt) e o padrão das telas de teste.
TAMANHOS_TEXTO: dict[str, tuple[int, int, int]] = {"Pequeno": (9, 11, 10), "Médio": (10, 12, 11),
                                                   "Grande": (11, 13, 12)}
TAMANHO_TEXTO_PADRAO = "Médio"


def tamanho_texto_atual() -> str:
    atual = (TIPOGRAFIA.tamanho_base_pt, TIPOGRAFIA.tamanho_titulo_pt, TIPOGRAFIA.tamanho_aba_ribbon_pt)
    return next((n for n, v in TAMANHOS_TEXTO.items() if v == atual), "Pequeno")


def definir_tamanho_texto(nome: str) -> None:
    """Troca os tamanhos de TIPOGRAFIA no lugar, como `definir_tema` faz com as cores; as telas abertas são
    reaplicadas por `estructo_ui.tema.qt.aplicar_tema`."""
    if nome not in TAMANHOS_TEXTO:
        raise ValueError(f"tamanho de texto desconhecido: {nome}")
    base, titulo, aba = TAMANHOS_TEXTO[nome]
    object.__setattr__(TIPOGRAFIA, "tamanho_base_pt", base)
    object.__setattr__(TIPOGRAFIA, "tamanho_titulo_pt", titulo)
    object.__setattr__(TIPOGRAFIA, "tamanho_aba_ribbon_pt", aba)
ESPACOS = Espacos()

PASTA_ICONES = Path(__file__).parent / "icones"


def tokens() -> dict[str, str]:
    """Todos os tokens de cor, por nome (usado na página de amostra e nos testes)."""
    return {f.name: getattr(CORES, f.name) for f in fields(CORES)}


def caminho_icone(nome: str) -> Path:
    caminho = PASTA_ICONES / f"{nome}.svg"
    if not caminho.exists():
        raise KeyError(f"ícone inexistente: {nome}")
    return caminho


def icones_disponiveis() -> list[str]:
    return sorted(p.stem for p in PASTA_ICONES.glob("*.svg"))


def folha_de_estilo() -> str:
    """Folha de estilo Qt (QSS) do tema atual (claro ou escuro), gerada só a partir dos tokens."""
    c, t, e = CORES, TIPOGRAFIA, ESPACOS
    icones = PASTA_ICONES.as_posix()
    # 27/11/2026 (pedido do Eng. Rodrigo, «aprimore ícones, botões, listas suspensas, ajudas»): setas, marca de
    # seleção e ponto de opção desenhados no tema, no lugar dos do Fusion
    ctl = (PASTA_ICONES.parent / "controles").as_posix()
    tom = "escuro" if _tema_atual[0] == "escuro" else "claro"
    return f"""
* {{ font-family: "{t.familia}"; font-size: {t.tamanho_base_pt}pt; color: {c.texto}; }}
QMainWindow, QDialog {{ background: {c.fundo_janela}; }}
QWidget#barraTitulo {{ background: {c.marinho}; }}
QWidget#barraTitulo QLabel {{ color: {c.marinho_texto}; }}
QLabel#rotuloSelecao {{ font-size: {t.tamanho_titulo_pt}pt; font-weight: 600; }}
QLabel#tituloObra {{ font-size: {t.tamanho_titulo_pt}pt; font-weight: 600; color: {c.marinho_texto}; }}
QLabel#ambiente {{ color: {c.ambiente_texto}; }}
QWidget#barraTitulo QToolButton#botaoVersao {{ color: {c.ambiente_texto}; }}
QWidget#barraTitulo QToolButton#botaoVersao[novidade="true"] {{ color: {c.marinho_texto}; font-weight: 600; }}
QWidget#barraTitulo QToolButton {{ color: {c.marinho_texto}; }}
QWidget#barraTitulo QToolButton:hover {{ background: {c.marinho_realce}; border-color: {c.marinho_borda}; }}
QWidget#barraTitulo QToolButton::menu-indicator {{ image: none; }}
/* AB.7 (06/12/2026, pedido do Eng. Rodrigo: «atenção especial no botão de processamento global»): o Processar da
   barra superior é o botão principal do programa, cheio em petróleo como o botão padrão das janelas */
QWidget#barraTitulo QToolButton#topo_processar {{ background: {c.petroleo}; color: #FFFFFF; font-weight: 600;
    border: 1px solid {c.petroleo}; border-radius: {e.raio_px}px; padding: 3px 14px 3px 8px; margin: 2px 4px; }}
QWidget#barraTitulo QToolButton#topo_processar:hover {{ background: {c.petroleo_aba}; border-color: {c.petroleo_aba}; }}
QWidget#barraTitulo QToolButton#topo_processar:pressed {{ background: {c.petroleo_escuro}; }}
QWidget#barraTitulo QToolButton#topo_processar:disabled {{ background: {c.marinho_realce}; color: {c.ambiente_texto};
    border-color: {c.marinho_borda}; }}
QListView#listaBusca {{ border: 1px solid {c.borda_forte}; }}
QFrame#barraFlutuante3d {{ background: {c.fundo_painel}; border: 1px solid {c.borda_forte}; border-radius: 8px; }}
QFrame#separadorFlutuante3d {{ color: {c.borda}; }}
QFrame#barraFlutuante3d QToolButton {{ border: none; border-radius: 4px; padding: 3px; background: transparent; }}
QFrame#barraFlutuante3d QToolButton:hover {{ background: {c.fundo_vista}; }}
QFrame#barraFlutuante3d QToolButton:checked {{ background: {c.selecao_lista}; }}
QListView#listaBusca::item {{ padding: 3px 8px; }}
QFrame#barraOpcoes {{ background: {c.ribbon_corpo}; border: none; border-bottom: 1px solid {c.borda};
    border-left: 4px solid {c.petroleo}; }}
QLabel#dicaBarraOpcoes {{ color: {c.texto_secundario}; }}
QLabel#rotuloPropriedade[alterado="true"] {{ color: {c.ambar}; font-weight: 600; }}
QLabel#textoSecundario {{ color: {c.texto_secundario}; }}
QLabel#tituloVista {{ font-weight: 600; }}
QLabel#dicaVista {{ color: {c.texto_secundario}; padding: 6px; }}
QTreeWidget#itensPasta {{ background: {c.fundo_painel}; border: none; }}
QTreeWidget#itensPasta::item {{ border-bottom: 1px solid {c.borda}; padding: 4px 2px; }}
QTreeWidget#itensPasta::item:selected {{ background: {c.selecao_lista}; color: {c.selecao_lista_texto}; }}
QWidget#caminhoPasta {{ background: {c.cabecalho_painel}; }}
QToolButton#botaoCaminho {{ padding: 2px 4px; font-weight: 600; }}
QLabel#separadorCaminho {{ color: {c.texto_secundario}; }}
QLineEdit#buscaPasta {{ border: none; border-bottom: 1px solid {c.borda}; padding: 4px; }}
QToolButton#botaoAbrirEditor {{ border: 1px solid {c.petroleo}; padding: 2px 10px; margin-right: 6px; }}
QToolBar#barraEtapas {{ background: {c.marinho}; border: none; border-top: 1px solid {c.marinho_borda};
    padding: 2px 8px; spacing: 2px; }}
QToolBar#barraEtapas QToolButton {{ color: {c.marinho_texto}; padding: 3px 10px; }}
QToolBar#barraEtapas QToolButton:hover {{ background: {c.marinho_realce}; border-color: {c.marinho_borda}; }}
QToolBar#barraEtapas QToolButton:checked {{ background: {c.petroleo}; border-color: {c.petroleo}; color: {c.marinho_texto};
    font-weight: 700; }}

QTabWidget#ribbon::pane {{ background: {c.ribbon_corpo}; border: none; border-bottom: 1px solid {c.borda}; }}
QTabWidget#ribbon > QTabBar {{ background: {c.ribbon_abas}; }}
QWidget#cantoRibbon {{ background: {c.ribbon_abas}; }}      /* IU.RM2 */
QTabWidget#ribbon > QTabBar::tab {{ background: {c.ribbon_abas}; padding: 6px 16px; border: none;
    font-size: {t.tamanho_aba_ribbon_pt}pt; }}
QTabWidget#ribbon > QTabBar::tab:selected {{ background: {c.ribbon_corpo}; font-weight: 700;
    border-bottom: 3px solid {c.petroleo_aba}; }}
QTabWidget#ribbon > QTabBar::tab:hover:!selected {{ background: {c.ribbon_aba_hover}; }}
QTabWidget#ribbon QToolButton[popupMode="0"] {{ padding-left: 2px; padding-right: 2px; }}  /* AB.1: ícones maiores sem alargar o ribbon */
QLabel.rotuloGrupoRibbon {{ color: {c.texto_secundario}; font-size: {t.tamanho_base_pt - 1}pt; }}
QFrame#separadorGrupoRibbon {{ color: {c.borda}; }}
QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: {e.raio_px}px; padding: 2px 4px; }}
QToolButton:hover {{ background: {c.hover_botao}; border-color: {c.selecao_lista}; }}
QToolButton:pressed {{ background: {c.selecao_lista}; border-color: {c.petroleo}; }}
QToolButton:checked {{ background: {c.selecao_lista}; border-color: {c.selecao_lista}; color: {c.selecao_lista_texto}; }}
QToolButton:checked:hover {{ background: {c.selecao_lista}; border-color: {c.petroleo}; }}
QToolButton:disabled {{ color: {c.texto_desabilitado}; }}

QDockWidget {{ titlebar-close-icon: none; }}
/* AB.2 (06/12/2026): Central de critérios em cartões, chaves e seletores */
QFrame#cartaoCriterios {{ background: {c.fundo_campo}; border: 1px solid {c.borda}; border-radius: 8px; }}
QLabel#tituloCartaoCriterios {{ font-weight: 700; padding: 9px 14px; border-bottom: 1px solid {c.borda};
    color: {c.texto}; }}
QFrame#divisaoCriterios {{ background: {c.linha_alternada}; margin: 0 10px; }}
QWidget#seletorSegmentado QToolButton {{ border: 1px solid {c.borda_forte}; border-radius: 0; padding: 3px 12px;
    background: {c.fundo_campo}; margin-left: -1px; }}
QWidget#seletorSegmentado QToolButton[segmento="inicio"] {{ border-top-left-radius: 6px; border-bottom-left-radius: 6px;
    margin-left: 0; }}
QWidget#seletorSegmentado QToolButton[segmento="fim"] {{ border-top-right-radius: 6px; border-bottom-right-radius: 6px; }}
QWidget#seletorSegmentado QToolButton:hover {{ background: {c.hover_botao}; }}
QWidget#seletorSegmentado QToolButton:checked {{ background: {c.petroleo}; border-color: {c.petroleo};
    color: {c.principal_texto}; }}
QToolButton#pastilha {{ border: 1px solid {c.borda_forte}; border-radius: 10px; padding: 2px 9px;
    background: {c.fundo_campo}; }}
QToolButton#pastilha:checked {{ background: {c.selecao_lista}; border-color: {c.petroleo}; color: {c.selecao_lista_texto};
    font-weight: 600; }}
QToolButton#marcaAlterado {{ color: {c.borda_forte}; border: none; font-size: 11pt; }}
QToolButton#marcaAlterado[alterado="true"] {{ color: {c.ambar}; }}
QToolButton#marcaAlterado[alterado="true"]:hover {{ background: {c.ambar_fundo}; }}
QToolButton#outrosEscopos {{ color: {c.petroleo}; font-weight: 600; border: 1px solid {c.selecao_lista};
    border-radius: 9px; padding: 0 6px; }}
QLineEdit[erro="true"] {{ border: 1px solid {c.vermelho}; }}
QWidget#conteudoCartoes {{ background: {c.fundo_janela}; }}
QLabel#situacaoCriterio {{ color: {c.texto_secundario}; font-size: {t.tamanho_base_pt - 1}pt; }}
QLabel#vazioCriterios {{ color: {c.texto_secundario}; padding: 40px; }}
QLineEdit#buscaCriterios {{ padding: 5px 8px; border-radius: 6px; }}

QDockWidget::title {{ background: {c.cabecalho_painel}; padding: 6px 8px; text-align: left; font-weight: 600; }}
QWidget.painel {{ background: {c.fundo_painel}; }}

QTreeView, QTableView, QListView {{ background: {c.fundo_painel}; border: none;
    selection-background-color: {c.selecao_lista}; selection-color: {c.selecao_lista_texto};
    alternate-background-color: {c.linha_alternada}; }}
QTreeView::item {{ padding: 3px 2px; }}
QTreeView::item:selected, QTableView::item:selected {{ background: {c.selecao_lista}; color: {c.selecao_lista_texto}; }}
QHeaderView::section {{ background: {c.grupo_inspector}; border: none; border-right: 1px solid {c.borda};
    border-bottom: 1px solid {c.borda}; padding: 4px 6px; font-weight: 600; }}

QWidget#paginaRibbon {{ background: {c.ribbon_corpo}; }}
QTabBar::close-button {{ image: url("{icones}/fechar.svg"); subcontrol-position: right; }}
QTabBar::close-button:hover {{ background: {c.selecao_lista}; border-radius: 2px; }}
QDockWidget::close-button, QDockWidget::float-button {{ background: transparent; border: none; }}
QDockWidget::close-button:hover, QDockWidget::float-button:hover {{ background: {c.selecao_lista}; }}
QTabWidget#vistas::pane {{ border: 1px solid {c.borda}; background: {c.fundo_vista}; }}
QTabWidget#vistas > QTabBar::tab {{ background: {c.fundo_janela}; padding: 6px 12px; border: 1px solid {c.borda};
    border-bottom: none; margin-right: 2px; }}
QTabWidget#vistas > QTabBar::tab:selected {{ background: {c.fundo_vista}; font-weight: 600; }}
QToolBar {{ background: {c.barra_ferramentas_vista}; border: none; border-bottom: 1px solid {c.borda}; spacing: 2px; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {c.fundo_campo}; border: 1px solid {c.borda_forte};
    border-radius: {e.raio_px}px; min-height: {e.altura_campo_px - 6}px; padding: 1px 6px; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border: 1px solid {c.petroleo}; }}
QLineEdit:read-only {{ background: {c.fundo_campo_somente_leitura}; border-color: {c.borda}; }}
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{ color: {c.texto_desabilitado}; background: {c.fundo_campo_somente_leitura}; }}
QLineEdit[estado="invalido"] {{ border: 1px solid {c.vermelho}; background: {c.vermelho_fundo}; }}
QLineEdit[estado="aviso"] {{ border: 1px solid {c.ambar}; background: {c.ambar_fundo}; }}

QPushButton {{ background: {c.fundo_campo}; border: 1px solid {c.borda_forte}; border-radius: {e.raio_px}px; padding: 4px 14px; }}
QPushButton:hover {{ border-color: {c.petroleo}; }}
QPushButton:disabled {{ color: {c.texto_desabilitado}; border-color: {c.borda}; }}
QPushButton[papel="principal"] {{ background: {c.petroleo}; color: {c.principal_texto}; border: 1px solid {c.petroleo}; font-weight: 600; padding: 6px 18px; }}
QPushButton[papel="principal"]:hover {{ background: {c.petroleo_escuro}; }}
QPushButton[papel="principal"]:disabled {{ background: {c.principal_desabilitado}; border-color: {c.principal_desabilitado}; }}

QFrame[aviso="ambar"] {{ background: {c.ambar_fundo}; border: 1px solid {c.ambar}; border-radius: {e.raio_px}px; }}
QFrame[aviso="erro"] {{ background: {c.vermelho_fundo}; border: 1px solid {c.vermelho}; border-radius: {e.raio_px}px; }}
QFrame[aviso="info"] {{ background: {c.hover_botao}; border: 1px solid {c.petroleo}; border-radius: {e.raio_px}px; }}
QFrame[aviso="ok"] {{ background: {c.fundo_painel}; border: 1px solid {c.verde_ok}; border-radius: {e.raio_px}px; }}
QToolButton#botaoLicenca[aviso="erro"] {{ color: {c.vermelho}; font-weight: 600; }}
QToolButton#botaoLicenca[aviso="ambar"] {{ color: {c.ambar}; font-weight: 600; }}

QFrame#topoFerramenta {{ background: {c.fundo_painel}; border: none; border-bottom: 1px solid {c.borda}; }}
QLabel#tituloFerramenta {{ font-size: {t.tamanho_titulo_pt}pt; font-weight: 700; }}
QLabel#subtituloFerramenta {{ color: {c.texto_secundario}; }}
QLabel#mensagemEntrada {{ color: {c.vermelho}; }}
QFrame#barraContexto {{ background: {c.fundo_painel}; border: 1px solid {c.borda}; border-radius: {e.raio_px}px; }}
QFrame#separadorContexto {{ color: {c.borda}; }}
QToolButton#botaoCamadas {{ border: 1px solid {c.borda_forte}; padding: 2px 8px; }}
QToolButton#tituloSecao {{ background: {c.grupo_inspector}; border: none; border-bottom: 1px solid {c.borda};
    border-radius: 0; padding: 6px 8px; font-weight: 600; text-align: left; }}
QToolButton#tituloSecao:checked {{ background: {c.grupo_inspector}; border-color: {c.borda}; }}
QToolButton#tituloSecao:hover {{ background: {c.hover_botao}; }}
QFrame#conteudoSecao {{ background: {c.fundo_painel}; border: none; }}

QStatusBar {{ background: {c.fundo_vista}; border-top: 1px solid {c.borda}; }}
QCheckBox::indicator:checked {{ background: {c.petroleo}; border: 1px solid {c.petroleo}; border-radius: 2px; }}
QCheckBox::indicator:unchecked {{ background: {c.fundo_campo}; border: 1px solid {c.borda_forte}; border-radius: 2px; }}
QGroupBox {{ border: 1px solid {c.borda}; border-radius: {e.raio_px}px; margin-top: 12px; padding-top: 6px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; font-weight: 600; }}
QScrollBar:vertical {{ width: 10px; background: transparent; }}
QScrollBar::handle:vertical {{ background: {c.borda_forte}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ height: 10px; background: transparent; }}
QScrollBar::handle:horizontal {{ background: {c.borda_forte}; border-radius: 4px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {c.texto_secundario}; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QComboBox {{ padding-right: 6px; }}   /* a seta (20 px) já sai do campo de texto */
QComboBox:hover {{ border-color: {c.petroleo}; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 20px; border: none; }}
QComboBox::down-arrow {{ image: url("{ctl}/chevron_baixo_{tom}.svg"); width: 12px; height: 12px; }}
QComboBox::down-arrow:on {{ image: url("{ctl}/chevron_cima_{tom}.svg"); }}
QComboBox QAbstractItemView {{ background: {c.fundo_campo}; border: 1px solid {c.borda_forte}; padding: 2px;
    outline: 0; selection-background-color: {c.selecao_lista}; selection-color: {c.selecao_lista_texto}; }}
QComboBox QAbstractItemView::item {{ min-height: 22px; padding: 0 6px; }}
QSpinBox, QDoubleSpinBox {{ padding-right: 18px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right;
    width: 16px; border: none; border-left: 1px solid {c.borda}; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right;
    width: 16px; border: none; border-left: 1px solid {c.borda}; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::up-button:hover,
QDoubleSpinBox::down-button:hover {{ background: {c.hover_botao}; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url("{ctl}/chevron_cima_{tom}.svg"); width: 9px; height: 9px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url("{ctl}/chevron_baixo_{tom}.svg"); width: 9px; height: 9px; }}

QCheckBox, QRadioButton {{ spacing: 6px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 14px; height: 14px; }}
QCheckBox::indicator:checked {{ image: url("{ctl}/marca.svg"); }}
QCheckBox::indicator:hover {{ border-color: {c.petroleo}; }}
QCheckBox::indicator:checked:disabled {{ background: {c.texto_desabilitado}; border-color: {c.texto_desabilitado}; }}
QRadioButton::indicator:unchecked {{ background: {c.fundo_campo}; border: 1px solid {c.borda_forte}; border-radius: 7px; }}
QRadioButton::indicator:checked {{ background: {c.petroleo}; border: 1px solid {c.petroleo}; border-radius: 7px;
    image: url("{ctl}/ponto_radio.svg"); }}
QRadioButton::indicator:hover {{ border-color: {c.petroleo}; }}

QMenu {{ background: {c.fundo_campo}; border: 1px solid {c.borda_forte}; padding: 4px 0; }}
QMenu::item {{ padding: 5px 24px 5px 10px; border: 1px solid transparent; margin: 0 4px; border-radius: {e.raio_px}px; }}
QMenu::item:selected {{ background: {c.hover_botao}; border-color: {c.selecao_lista}; color: {c.texto}; }}
QMenu::item:disabled {{ color: {c.texto_desabilitado}; }}
QMenu::icon {{ padding-left: 8px; }}
QMenu::separator {{ height: 1px; background: {c.borda}; margin: 4px 10px; }}
QMenu::section {{ color: {c.texto_secundario}; font-weight: 600; padding: 6px 10px 2px 10px; }}
QMenu::indicator:checked {{ image: url("{ctl}/marca_menu.svg"); width: 14px; height: 14px; padding-left: 6px; }}
QMenu::right-arrow {{ image: url("{ctl}/chevron_direita_{tom}.svg"); width: 10px; height: 10px; padding-right: 6px; }}

QToolTip {{ background: {c.fundo_campo}; color: {c.texto}; border: 1px solid {c.borda_forte};
    border-left: 3px solid {c.petroleo}; padding: 6px 8px; }}

QToolButton[popupMode="1"] {{ padding-right: 14px; }}
QToolButton::menu-button {{ border: none; width: 14px; }}
QToolButton::menu-button:hover {{ background: {c.selecao_lista}; border-radius: {e.raio_px}px; }}
QToolButton::menu-arrow, QToolButton::menu-indicator {{ image: url("{ctl}/chevron_baixo_{tom}.svg"); width: 10px;
    height: 10px; }}
QToolButton::menu-indicator {{ subcontrol-origin: padding; subcontrol-position: right center; }}  /* AB.1: era bottom right, parecia «⌄» subscrito */
QToolButton[grande="true"][popupMode="2"] {{ padding-bottom: 10px; }}
QToolButton[grande="true"][popupMode="2"]::menu-indicator {{ subcontrol-position: bottom center; }}
QToolButton[grande="true"][popupMode="1"] {{ padding-right: 4px; padding-bottom: 10px; }}
QToolButton[grande="true"][popupMode="1"]::menu-button {{ subcontrol-position: bottom center; width: 100%; height: 10px; }}
"""
