"""Preferências do programa (D.1), gravadas por usuário em QSettings (grupo "preferencias").

Valem para o programa, não para o projeto: o perfil de unidades aqui é o padrão de projetos
novos; cada projeto guarda o seu.
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

from estructo.desenho import camadas as cm
from estructo.unidades import PERFIS
from estructo_ui.tema import TAMANHO_TEXTO_PADRAO, TAMANHOS_TEXTO

IDIOMAS = (("Português (Brasil)", "pt-BR"),)
TEMAS = (("Claro", "claro"),)               # escuro entra quando houver tokens validados
INTERVALOS_RECUPERACAO = (1, 2, 5, 10, 15, 30)   # minutos
INTERVALOS_SALVAMENTO = (1, 2, 5, 10, 15, 30, 60)   # minutos (J.23)
VERSOES_SALVAMENTO = (1, 3, 5, 10, 20)               # versões numeradas guardadas ao lado do projeto (J.23)
PROCESSOS_GLOBAL = (0,) + tuple(range(1, 16))        # 0 = automático (D-560); 1 a 15 = número fixo (24/11/2026)


def pasta_recuperacao_padrao() -> str:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return str(Path(base or Path.home() / ".estructo") / "recuperacao")


@dataclass
class Preferencias:
    perfil_unidades: str = "TQS"
    idioma: str = "pt-BR"
    tema: str = "claro"
    pasta_projetos: str = ""
    pasta_bibliotecas: str = ""
    recuperacao: bool = True
    intervalo_recuperacao: int = 5          # minutos
    pasta_recuperacao: str = ""             # vazio = pasta padrão do usuário
    vista_escura: bool = False              # fundo escuro nas vistas, como CAD/TQS (estudo 07/11/2026)
    # J.23 (pedido de 11/11/2026 22h32): salvamento automático incremental do projeto, com versões numeradas
    salvamento_automatico: bool = True
    intervalo_salvamento: int = 10          # minutos
    versoes_salvamento: int = 5
    # M.2b2 (ADR-0008, 3): servidor MCP para a IA, desligado por padrão; ligar ao abrir e nível inicial da sessão
    ia_mcp_ao_abrir: bool = False
    ia_mcp_nivel: str = "Proposta"
    # Processos do global (Eng. Rodrigo, 24/11/2026): 0 = automático pela memória livre (D-560); 1 a 15 = número fixo,
    # usado sempre, sem olhar a memória. É da máquina, não do projeto.
    processos_global: int = 0
    # D-640, lote 4 (27/11/2026): comandos ainda em construção somem do ribbon em vez de aparecer bloqueados
    ocultar_em_construcao: bool = False
    # IU.3 (pedido de 28/11/2026): tamanho do texto da interface (Pequeno 9 pt, Médio 10 pt, Grande 11 pt)
    tamanho_texto: str = TAMANHO_TEXTO_PADRAO

    def pasta_recuperacao_efetiva(self) -> str:
        return self.pasta_recuperacao or pasta_recuperacao_padrao()


def _valido(nome: str, valor) -> bool:
    if nome == "perfil_unidades":
        return valor in PERFIS
    if nome == "idioma":
        return valor in {v for _, v in IDIOMAS}
    if nome == "tema":
        return valor in {v for _, v in TEMAS}
    if nome == "intervalo_recuperacao":
        return valor in INTERVALOS_RECUPERACAO
    if nome == "intervalo_salvamento":
        return valor in INTERVALOS_SALVAMENTO
    if nome == "versoes_salvamento":
        return valor in VERSOES_SALVAMENTO
    if nome == "processos_global":
        return valor in PROCESSOS_GLOBAL
    if nome == "tamanho_texto":
        return valor in TAMANHOS_TEXTO
    if nome == "ia_mcp_nivel":
        return valor in ("Leitura", "Proposta", "Execução")
    return True


def ler(configuracoes: QSettings) -> Preferencias:
    """Lê com tolerância: valor ausente, de tipo errado ou fora das opções volta ao padrão."""
    padrao = Preferencias()
    valores = {}
    for f in fields(Preferencias):
        bruto = configuracoes.value(f"preferencias/{f.name}", getattr(padrao, f.name))
        atual = getattr(padrao, f.name)
        try:
            if isinstance(atual, bool):
                valor = bruto if isinstance(bruto, bool) else str(bruto).lower() in ("true", "1", "sim")
            elif isinstance(atual, int):
                valor = int(bruto)
            else:
                valor = str(bruto)
        except (TypeError, ValueError):
            valor = atual
        valores[f.name] = valor if _valido(f.name, valor) else atual
    return Preferencias(**valores)


def gravar(configuracoes: QSettings, preferencias: Preferencias) -> None:
    for f in fields(Preferencias):
        configuracoes.setValue(f"preferencias/{f.name}", getattr(preferencias, f.name))
    configuracoes.sync()


# --- tabelas de camadas do escritório (D.2) ----------------------------------------------
# Ficam por usuário, fora de projeto e de repositório (o LAYERST.DAT real é do escritório).
def ler_tabelas_camadas(configuracoes: QSettings) -> dict[str, cm.TabelaCamadas]:
    tabelas = {}
    for tipo in cm.TIPOS_DESENHO:
        texto = configuracoes.value(f"camadas/{tipo}/texto", "")
        if texto:
            try:
                tabelas[tipo] = cm.ler_texto(str(texto), tipo, str(configuracoes.value(f"camadas/{tipo}/origem", "")))
            except cm.ArquivoCamadasInvalido:
                pass   # gravado por versão anterior e inválido agora: some da lista e pode ser reimportado
    return tabelas


def gravar_tabelas_camadas(configuracoes: QSettings, tabelas: dict[str, cm.TabelaCamadas]) -> None:
    for tipo in cm.TIPOS_DESENHO:
        tabela = tabelas.get(tipo)
        if tabela is None:
            configuracoes.remove(f"camadas/{tipo}")
        else:
            configuracoes.setValue(f"camadas/{tipo}/texto", tabela.para_texto())
            configuracoes.setValue(f"camadas/{tipo}/origem", tabela.origem)
    configuracoes.sync()


# --- tabela de cargas do escritório (D.2C) ----------------------------------------------
# Também por usuário e fora do repositório: o arquivo transcreve a NBR 6120 (DUVIDAS D-09).
def ler_biblioteca_cargas(configuracoes: QSettings):
    from estructo.cargas import biblioteca as bc
    texto = configuracoes.value("cargas/texto", "")
    if not texto:
        return None
    try:
        return bc.ler_texto(str(texto), str(configuracoes.value("cargas/origem", "")))
    except bc.ArquivoCargasInvalido:
        return None   # gravada por versão anterior e inválida agora: pode ser reimportada


def gravar_biblioteca_cargas(configuracoes: QSettings, biblioteca) -> None:
    if biblioteca is None:
        configuracoes.remove("cargas")
    else:
        configuracoes.setValue("cargas/texto", biblioteca.para_texto())
        configuracoes.setValue("cargas/origem", biblioteca.arquivo)
    configuracoes.sync()


# --- hachuras predefinidas do usuário (pedido de 22/11/2026 21h05) ---------------------------
# Por usuário e fora do projeto; sem lista gravada valem as de fábrica.
def ler_hachuras(configuracoes: QSettings):
    from estructo.desenho import biblioteca_hachuras as bh
    texto = configuracoes.value("hachuras/texto", "")
    if not texto:
        return bh.FABRICA
    try:
        return bh.ler_texto(str(texto))
    except bh.BibliotecaInvalida:
        return bh.FABRICA


def gravar_hachuras(configuracoes: QSettings, lista) -> None:
    from estructo.desenho import biblioteca_hachuras as bh
    configuracoes.setValue("hachuras/texto", bh.para_texto(lista))
    configuracoes.sync()


# --- IU.TM1: conjuntos de propriedades salvos por nome (25/12/2026) ------------------------------------------------
# Por usuário e fora do projeto, como as hachuras: valem em qualquer obra.
def ler_conjuntos_de_propriedades(configuracoes: QSettings) -> list:
    from estructo import conjuntos_propriedades as cp
    texto = configuracoes.value("conjuntos_propriedades/texto", "")
    if not texto:
        return []
    try:
        return cp.ler_texto(str(texto))
    except cp.ConjuntosInvalidos:
        return []


def gravar_conjuntos_de_propriedades(configuracoes: QSettings, conjuntos) -> None:
    from estructo import conjuntos_propriedades as cp
    configuracoes.setValue("conjuntos_propriedades/texto", cp.para_texto(conjuntos))
    configuracoes.sync()
