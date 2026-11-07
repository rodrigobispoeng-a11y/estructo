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
    no_corte: str = "#D5D9DF"             # encontro pilar × laje no corte esquemático (cinza claro)
    texto: str = "#1E2633"
    texto_secundario: str = "#5B6574"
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
    icone_pequeno_px: int = 16
    icone_grande_px: int = 32


CORES = Cores()
TIPOGRAFIA = Tipografia()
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
    """Folha de estilo Qt (QSS) do tema claro, gerada só a partir dos tokens."""
    c, t, e = CORES, TIPOGRAFIA, ESPACOS
    icones = PASTA_ICONES.as_posix()
    return f"""
* {{ font-family: "{t.familia}"; font-size: {t.tamanho_base_pt}pt; color: {c.texto}; }}
QMainWindow, QDialog {{ background: {c.fundo_janela}; }}
QWidget#barraTitulo {{ background: {c.marinho}; }}
QWidget#barraTitulo QLabel {{ color: {c.marinho_texto}; }}
QLabel#tituloObra {{ font-size: {t.tamanho_titulo_pt}pt; font-weight: 600; color: {c.marinho_texto}; }}
QLabel#ambiente {{ color: #C9D3E0; }}
QWidget#barraTitulo QToolButton {{ color: {c.marinho_texto}; }}
QWidget#barraTitulo QToolButton:hover {{ background: {c.marinho_realce}; border-color: {c.marinho_borda}; }}
QWidget#barraTitulo QToolButton::menu-indicator {{ image: none; }}
QListView#listaBusca {{ border: 1px solid {c.borda_forte}; }}
QListView#listaBusca::item {{ padding: 3px 8px; }}
QFrame#barraOpcoes {{ background: {c.ribbon_corpo}; border: none; border-bottom: 1px solid {c.borda};
    border-left: 4px solid {c.petroleo}; }}
QLabel#dicaBarraOpcoes {{ color: {c.texto_secundario}; }}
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
QTabWidget#ribbon > QTabBar::tab {{ background: {c.ribbon_abas}; padding: 6px 16px; border: none;
    font-size: {t.tamanho_aba_ribbon_pt}pt; }}
QTabWidget#ribbon > QTabBar::tab:selected {{ background: {c.ribbon_corpo}; font-weight: 700;
    border-bottom: 3px solid {c.petroleo_aba}; }}
QTabWidget#ribbon > QTabBar::tab:hover:!selected {{ background: #F3F5F9; }}
QLabel.rotuloGrupoRibbon {{ color: {c.texto_secundario}; }}
QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: {e.raio_px}px; padding: 2px 4px; }}
QToolButton:hover {{ background: #EEF6F5; border-color: {c.selecao_lista}; }}
QToolButton:pressed, QToolButton:checked {{ background: {c.selecao_lista}; border-color: {c.petroleo}; }}
QToolButton:disabled {{ color: {c.texto_desabilitado}; }}

QDockWidget {{ titlebar-close-icon: none; }}
QDockWidget::title {{ background: {c.cabecalho_painel}; padding: 6px 8px; text-align: left; font-weight: 600; }}
QWidget.painel {{ background: {c.fundo_painel}; }}

QTreeView, QTableView, QListView {{ background: {c.fundo_painel}; border: none;
    selection-background-color: {c.selecao_lista}; selection-color: {c.selecao_lista_texto};
    alternate-background-color: #F6F8FA; }}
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
QLineEdit:disabled, QComboBox:disabled {{ color: {c.texto_desabilitado}; background: {c.fundo_campo_somente_leitura}; }}
QLineEdit[estado="invalido"] {{ border: 1px solid {c.vermelho}; background: {c.vermelho_fundo}; }}
QLineEdit[estado="aviso"] {{ border: 1px solid {c.ambar}; background: {c.ambar_fundo}; }}

QPushButton {{ background: {c.fundo_campo}; border: 1px solid {c.borda_forte}; border-radius: {e.raio_px}px; padding: 4px 14px; }}
QPushButton:hover {{ border-color: {c.petroleo}; }}
QPushButton[papel="principal"] {{ background: {c.petroleo}; color: #FFFFFF; border: 1px solid {c.petroleo}; font-weight: 600; padding: 6px 18px; }}
QPushButton[papel="principal"]:hover {{ background: {c.petroleo_escuro}; }}
QPushButton[papel="principal"]:disabled {{ background: #9CC9C5; border-color: #9CC9C5; }}

QFrame[aviso="ambar"] {{ background: {c.ambar_fundo}; border: 1px solid {c.ambar}; border-radius: {e.raio_px}px; }}
QFrame[aviso="erro"] {{ background: {c.vermelho_fundo}; border: 1px solid {c.vermelho}; border-radius: {e.raio_px}px; }}
QFrame[aviso="info"] {{ background: #EEF6F5; border: 1px solid {c.petroleo}; border-radius: {e.raio_px}px; }}

QStatusBar {{ background: {c.fundo_vista}; border-top: 1px solid {c.borda}; }}
QCheckBox::indicator:checked {{ background: {c.petroleo}; border: 1px solid {c.petroleo}; border-radius: 2px; }}
QCheckBox::indicator:unchecked {{ background: {c.fundo_campo}; border: 1px solid {c.borda_forte}; border-radius: 2px; }}
QGroupBox {{ border: 1px solid {c.borda}; border-radius: {e.raio_px}px; margin-top: 12px; padding-top: 6px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; font-weight: 600; }}
QScrollBar:vertical {{ width: 10px; background: transparent; }}
QScrollBar::handle:vertical {{ background: {c.borda_forte}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
"""
