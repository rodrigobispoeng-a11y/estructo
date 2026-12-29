"""Declaração da ribbon sem Qt (I2 da revisão do código, 10/12/2026): os tipos (`ItemRibbon`, `GrupoRibbon`,
`AbaRibbon`, `Etapa`), os atalhos `_g`/`_p`/`_l`, os limites e os grupos comuns (aba Ver, Interface). As
etapas ficam em `ribbon_etapas/`, uma por arquivo; `ribbon.py` monta o widget e reexporta tudo."""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.estilo3d import EXIBICOES

GRANDE, PEQUENO = "grande", "pequeno"
# ACESSO-FERRAMENTAS seção 5: etapas, abas por etapa (contando Ver), grupos por aba, grandes por grupo
# abas_por_etapa: 7 → 8 por decisão do Eng. Rodrigo (09/11/2026, aba Desenho na etapa Modelo; D-45)
# abas_por_etapa_no_aco: as duas abas da estrutura metálica, só no edifício metálico (IU.RM1, D-3560)
LIMITES = {"etapas": 11, "abas_por_etapa": 8, "abas_por_etapa_no_aco": 10, "grupos_por_aba": 8, "grandes_por_grupo": 3}
# Aba com poucos comandos (pedido de 08/11/2026): até este total de comandos, os grupos que cabem inteiros em
# botões grandes (no máximo `grandes_por_grupo` comandos) mostram todos grandes, como na aba Modelo.
ITENS_ABA_ESPACOSA = 12


def tamanhos_na_tela(aba_ou_grupos) -> list[list[str]]:
    """Tamanho de cada comando na tela, por grupo. A declaração não muda: só a apresentação."""
    grupos = aba_ou_grupos.grupos if hasattr(aba_ou_grupos, "grupos") else aba_ou_grupos
    # o grupo Editar repetido nas abas de elemento (07/12/2026) não conta: a aba continua com os botões de antes
    total = sum(1 for g in grupos for i in g.itens if i.id not in COMANDOS_EM_VARIAS_ABAS)
    espacosa = total <= ITENS_ABA_ESPACOSA
    return [[GRANDE if espacosa and len(g.itens) <= LIMITES["grandes_por_grupo"] else i.tamanho for i in g.itens]
            for g in grupos]


@dataclass(frozen=True)
class ItemRibbon:
    id: str
    rotulo: str
    icone: str
    tamanho: str = PEQUENO
    palavras: tuple[str, ...] = ()     # sinônimos para a busca (ACESSO-FERRAMENTAS 5)
    funcionalidade: str = ""           # estructo.funcionalidades; vazio = sempre disponível
    lista_de: str = ""                 # 11/11/2026: o item mora na lista suspensa do botão com este id (cotas)


@dataclass(frozen=True)
class GrupoRibbon:
    nome: str
    itens: tuple[ItemRibbon, ...]
    criterios: tuple[str, ...] = ()    # chaves de estructo.criterios ligadas ao ⚙ do grupo


@dataclass(frozen=True)
class AbaRibbon:
    nome: str
    grupos: tuple[GrupoRibbon, ...] = field(default_factory=tuple)
    funcionalidade: str = ""           # a aba toda some com a funcionalidade desligada (3.12)
    copias: frozenset[str] = frozenset()   # IU.RM1: ids que moram em outra aba e aqui só se repetem


@dataclass(frozen=True)
class Etapa:
    numero: int
    nome: str
    icone: str
    abas: tuple[AbaRibbon, ...]        # sem a aba Ver, que é comum a todas


@dataclass(frozen=True)
class AbaContextual:
    """Aba `Modificar | <tipo>` (3.5): aparece só com seleção daquele tipo."""
    tipo: str
    nome: str
    grupos: tuple[GrupoRibbon, ...]


def _g(id_, rotulo, ic, *, palavras=(), funcionalidade=""):
    return ItemRibbon(id_, rotulo, ic, GRANDE, tuple(palavras), funcionalidade)


def _p(id_, rotulo, ic, *, palavras=(), funcionalidade=""):
    return ItemRibbon(id_, rotulo, ic, PEQUENO, tuple(palavras), funcionalidade)


# Pedido do Eng. Rodrigo (07/12/2026 14h01 Cuiabá): «adicione a opção de copiar, mover e espelhar para todos os
# elementos: vigas, pilares, escadas, fundações, muros, etc». Os mesmos comandos da aba Modelo › Modificar repetem-se
# no fim de cada aba de elemento (caminho derivado, um só comando; são os únicos ids que se repetem de propósito).
COMANDOS_EM_VARIAS_ABAS = ("editar.mover", "editar.copiar", "editar.espelhar")


def _grupo_editar_elementos():
    return GrupoRibbon("Editar", (_p("editar.mover", "Mover", "mover"), _p("editar.copiar", "Copiar", "copiar"),
                                  _p("editar.espelhar", "Espelhar", "espelhar")))


def _l(id_, rotulo, ic, lista_de, *, palavras=()):
    """Item da lista suspensa de outro botão (como o botão de cotas dos CADs, pedido de 11/11/2026 00h28)."""
    return ItemRibbon(id_, rotulo, ic, PEQUENO, tuple(palavras), "", lista_de)


# --- Declaração (ADR-0003; docs/interface/ACESSO-FERRAMENTAS.md 3.3 e 3.4) --------------
# Grupos na ordem da regra 3.1.2 (Criar · Modificar · Verificar · Processar · Resultados · Relatório).
# `criterios` de um grupo alimentam o ⚙ (D.2B.4); `palavras` de um item alimentam a busca.
COEFICIENTES = ("gama_c", "gama_s", "gama_f")
RIGIDEZ = ("inercia_pilares", "inercia_vigas", "inercia_lajes")


def _dimensionamento(tipo: str, nome: str, icone_: str, criterios: tuple[str, ...],
                     extra: tuple[GrupoRibbon, ...] = (), funcionalidade: str = "") -> AbaRibbon:
    """Aba de dimensionamento: os mesmos grupos em todo tipo de elemento (3.4, etapa 5)."""
    base = f"dimensionamento.{tipo}"
    return AbaRibbon(nome, extra + (
        GrupoRibbon("Processar", (_g(f"{base}.processar", "Dimensionar", f"dimensionar_{tipo}",
                                     palavras=("calcular",)),
                                  _p(f"{base}.processar_selecionados", "Só os selecionados", f"dimensionar_{tipo}_sel")),
                    criterios),
        GrupoRibbon("Resultados", (_g(f"{base}.resultados", "Resultados", "resultados_tabela"),
                                   _p(f"{base}.por_que", "Por quê?", "por_que", palavras=("origem", "explicar")))),
        GrupoRibbon("Relatório", (_g(f"{base}.memorial", "Memorial", "memorial_elemento", palavras=("memória de cálculo",)),)),
    ), funcionalidade)


# Decisão do Eng. Rodrigo (16/11/2026, thread «Interface e funções»): a aba Ver continua em todas as etapas só com as
# ferramentas de vista; o grupo Interface (configuração da janela) passa para Ferramentas › Ferramentas
GRUPO_INTERFACE = GrupoRibbon("Interface", (_g("janela.paineis", "Interface do usuário", "janela",
                                 palavras=("painéis", "ligar", "desligar", "mostrar")),
                              _p("ver.tema", "Tema claro / escuro", "tema", palavras=("escuro", "claro", "cores")),
                              _p("janela.restaurar_layout", "Restaurar layout padrão", "enquadrar"),
                              # D.2R: maximizar a área de trabalho (referência: Revit e TQS, 07/11/2026)
                              _p("ver.minimizar_ribbon", "Minimizar ribbon", "minimizar",
                                 palavras=("recolher", "área de trabalho")),
                              _p("ver.area_maxima", "Área de trabalho máxima", "maximizar",
                                 palavras=("tela cheia", "esconder painéis", "foco"))))

ABA_VER = AbaRibbon("Ver", (   # D.2M: no estilo da aba Vista do Revit (VIS-01 a VIS-03, MOD-05, MOD-06)
    GrupoRibbon("Janelas", (_g("ver.lado_a_lado", "Vistas lado a lado", "lado_a_lado",
                               palavras=("dividir", "planta e 3D", "elevação", "janelas divididas")),
                            _p("ver.vista3d_janela", "Vista 3D em janela separada", "vista3d"))),
    GrupoRibbon("Vista", (_g("ver.vista3d", "Vista 3D", "vista3d"), _p("ver.cortes", "Cortes", "ver_cortes"),
                          _p("ver.isolar", "Isolar / ocultar", "isolar"),
                          _p("ver.layers", "Layers", "layers", palavras=("camadas", "congelar", "bloquear", "layer")),
                          _p("ver.visibilidade", "Visibilidade e filtros", "visibilidade"),
                          _p("ver.parametros", "Modelos de vista", "parametros_visualizacao",
                             palavras=("parâmetros de visualização", "estilo de vista", "modelagem", "fôrmas", "verificação")),
                          _p("ver.chamada", "Chamada de detalhe", "chamada_detalhe"),
                          # pedido de 11/11/2026: Ctrl+P mostra a planta como sai impressa (penas por elemento)
                          _p("ver.plotagem", "Visualizar plotagem", "pranchas",
                             palavras=("impressão", "imprimir", "penas", "papel", "ctrl+p", "fôrmas")),
                          # 21/11/2026 23h40: estilos de plotagem (fôrmas, locação de pilares e de estacas, corte)
                          _p("ver.estilos_plotagem", "Estilos de plotagem", "pranchas",
                             palavras=("locação de estacas", "locação de pilares", "estilo de corte", "estilo")),
                          _p("ver.verificacao", "Visualizar verificação", "verificar",
                             palavras=("nós", "eixos", "apoios", "conferir", "ctrl+shift+v")))),
    # 25/12/2026: como a peça aparece no 3D (Shift+F1 a Shift+F6)
    GrupoRibbon("Estilo do 3D", tuple(_p(f"ver.exibicao_{k}", rotulo, f"estilo_3d_{k}",
                                         palavras=("estilo", "representação", "sólido", "aramado", "transparência", "ligação", "unifilar", "eixo", "barras"))
                                      for k, (rotulo, _dica) in EXIBICOES.items())),
    GrupoRibbon("Consultar", (_p("ver.distancia", "Distância", "distancia"), _p("ver.area", "Área e CG", "area_cg"),
                              _p("ver.inercia", "Inércia por pontos", "inercia"))),
))
