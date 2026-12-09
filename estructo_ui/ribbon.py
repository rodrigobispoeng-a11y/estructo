"""Ribbon por etapa (ADR-0003): 10 etapas (rev. 3), abas de cada etapa com a aba Ver comum, grupos em
ordem fixa, comandos grandes e pequenos (até 3 por coluna).

O Qt não tem ribbon nativo (ADR-0002); este widget é montado a partir de uma descrição
declarativa (`ETAPAS`, `ABA_VER`, `CONTEXTUAIS`). O registro de comandos (B.4) lê a mesma
declaração. Limites de crescimento em ACESSO-FERRAMENTAS seção 5 (`LIMITES`, conferidos em teste).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from PySide6.QtCore import QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QSizePolicy, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from estructo_ui import expandir_ao_passar
from estructo_ui.tema import CORES, ESPACOS, TIPOGRAFIA
from estructo_ui.tema.qt import icone

GRANDE, PEQUENO = "grande", "pequeno"
# ACESSO-FERRAMENTAS seção 5: etapas, abas por etapa (contando Ver), grupos por aba, grandes por grupo
# abas_por_etapa: 7 → 8 por decisão do Eng. Rodrigo (09/11/2026, aba Desenho na etapa Modelo; D-45)
LIMITES = {"etapas": 11, "abas_por_etapa": 8, "grupos_por_aba": 8, "grandes_por_grupo": 3}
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
    GrupoRibbon("Consultar", (_p("ver.distancia", "Distância", "distancia"), _p("ver.area", "Área e CG", "area_cg"),
                              _p("ver.inercia", "Inércia por pontos", "inercia"))),
))

ETAPAS: tuple[Etapa, ...] = (
    Etapa(1, "Projeto", "edificio", (
        AbaRibbon("Projeto", (
            GrupoRibbon("Dados", (_g("projeto.edificio", "Edifício", "edificio", palavras=("obra", "dados")),
                                  _p("projeto.novo_edificio", "Novo edifício", "novo_edificio",
                                     palavras=("template", "criar edifício", "duplicar")),
                                  _p("projeto.unidades", "Unidades", "unidades",
                                     palavras=("unidades", "tf", "kN", "SI", "casas decimais")),
                                  _p("projeto.pavimentos", "Pavimentos", "pavimentos", palavras=("níveis", "pé-direito")))),
            # 22/11/2026 (Eng. Rodrigo): sem o botão Seções; a seção é do elemento, a lista da barra vem do modelo
            GrupoRibbon("Materiais", (_g("projeto.materiais", "Materiais", "materiais",
                                         palavras=("concreto", "aço", "fck")),)),
            GrupoRibbon("Durabilidade e incêndio", (_p("projeto.durabilidade", "Durabilidade", "durabilidade",
                                                       palavras=("cobrimento", "agressividade")),
                                                    _p("projeto.incendio", "Incêndio", "incendio",
                                                       palavras=("TRRF", "fogo"), funcionalidade="incendio"))),
            GrupoRibbon("Funcionalidades", (_p("projeto.funcionalidades", "Funcionalidades", "funcionalidades",
                                               palavras=("protensão", "ligar", "desligar")),)),
        )),
        AbaRibbon("Critérios", (
            GrupoRibbon("Central", (_g("projeto.criterios", "Central de critérios", "criterios",
                                       palavras=("coeficientes", "parâmetros")),
                                    _p("projeto.criterios_alterados", "Alterados do padrão", "criterios_alterados",
                                       palavras=("sobrescritas",))),
                        COEFICIENTES + RIGIDEZ + ("gama_z_nos_fixos", "flecha_denominador")),
        )),
        AbaRibbon("Bibliotecas", (
            GrupoRibbon("Biblioteca do escritório", (_p("projeto.biblioteca_aplicar", "Aplicar biblioteca", "aplicar_biblioteca"),
                                                     _p("projeto.biblioteca_salvar", "Salvar como biblioteca", "salvar_biblioteca"))),
            GrupoRibbon("Tabela de cargas", (_g("projeto.tabela_cargas", "Tabela de cargas", "tabela_cargas",
                                                palavras=("NBR 6120", "biblioteca de cargas", "peso específico",
                                                          "revestimento", "sobrecarga")),)),
            GrupoRibbon("Camadas CAD", (_g("programa.camadas", "Camadas CAD", "camadas",
                                           palavras=("LAYERST", "layer", "DXF")),
                                        # J.14c: níveis, hachuras, linhas e penas dos três estados
                                        _p("projeto.esquema_plotagem", "Esquema de plotagem", "plotagem",
                                           palavras=(".LAYER", "penas", "níveis", "cores", "plotagem", "CTB")),
                                        # J.14d: layer, cor, tipo de linha e espessura no DWG
                                        _p("projeto.config_dwg", "Configuração do DWG", "config_dwg",
                                           palavras=("DWG", "DXF", "layer", "lineweight", "exportar")))),
        )),
    )),
    Etapa(2, "Modelo", "pilar", (
        # Aba Modelo (D.2J, pedido de 07/11/2026, MOD-03): como a aba Modelo do modelador do TQS
        AbaRibbon("Modelo", (
            # IU.7 (Eng. Rodrigo, 28/11/2026): o pavimento de trabalho se troca só no combo da barra superior e na
            # linha de contexto do modelador (combo e setas ↑↓); «Pavimento atual/acima/abaixo» saíram do ribbon e
            # continuam como comandos (comandos.COMANDOS_EXTRAS), para a busca, os atalhos e as setas
            GrupoRibbon("Planta", (_g("modelagem.referencia", "Referência externa", "referencia_externa",
                                      palavras=("DWG", "IFC", "arquitetura", "xref")),
                                   _p("modelo.referencias_visiveis", "Ligar/desligar referências", "referencias_visiveis"),
                                   _p("modelagem.copiar_planta", "Copiar planta", "copiar_planta",
                                      palavras=("entre pavimentos", "replicar")),
                                   _p("modelo.transformacao_global", "Transformação global", "transformacao_global",
                                      palavras=("mover planta", "rodar planta")),
                                   _p("modelo.regerar", "Regerar", "regerar", palavras=("redesenhar",)))),
            GrupoRibbon("Elementos", (_p("modelagem.numeracao", "Renumerar", "renumerar", palavras=("numeração",)),
                                      _p("modelagem.padrao_titulos", "Padrão de títulos", "padrao_titulo",
                                         palavras=("prefixo", "sufixo", "nomenclatura", "nome")),
                                      _p("modelo.capturas", "Modos de captura", "captura", palavras=("snap", "osnap")),
                                      _p("editar.filtro", "Filtro de seleção", "filtro",
                                         palavras=("só vigas", "só pilares", "bloquear seleção")),
                                      # pedido de 11/11/2026 19h49: acesso rápido aos filtros mais usados
                                      _p("editar.filtro_pilares", "Só pilares", "filtro_pilares",
                                         palavras=("filtro", "selecionar pilares")),
                                      _p("editar.filtro_vigas", "Só vigas", "filtro_vigas",
                                         palavras=("filtro", "selecionar vigas")),
                                      _p("editar.filtro_lajes", "Só lajes", "filtro_lajes",
                                         palavras=("filtro", "selecionar lajes")),
                                      _p("editar.filtro_fundacoes", "Só fundações", "filtro_fundacoes",
                                         palavras=("filtro", "selecionar fundações", "sapatas", "blocos")),
                                      # pedido de 11/11/2026 20h52
                                      _p("editar.filtro_cargas", "Só cargas", "filtro_cargas",
                                         palavras=("filtro", "selecionar cargas")))),
            GrupoRibbon("Configurações", (_g("modelo.parametros_visualizacao", "Parâmetros de visualização", "parametros_visualizacao",
                                             palavras=("eixos na plotagem", "auxiliares", "grupo padrão")),)),
            GrupoRibbon("Consistência", (_g("modelagem.consistencia", "Consistência da planta", "consistencia_planta",
                                            palavras=("auditoria", "erros", "avisos")),
                                         _g("modelo.processar_pavimento", "Processar o pavimento", "processar"),
                                         _p("modelagem.verificar", "Verificar", "verificar"),
                                         _p("modelagem.marcadores", "Marcadores na planta e no 3D", "marcadores",
                                            palavras=("marcador", "ocorrências", "consistência", "erros")),
                                         _p("modelagem.central", "Central de avisos", "aviso",
                                            palavras=("central", "avisos", "erros", "pendências")),
                                         _p("modelagem.conectividade", "Conectividade", "conectividade"))),
            GrupoRibbon("Visualização", (_g("modelo.visualizacao_3d", "Visualização do modelo 3D", "vista3d",
                                            palavras=("3D", "modelo 3D")),)),
            # D.2L: eixos (antes na aba Referências) e edição (antes na aba Editar) entram aqui para
            # caber as abas Pilares, Vigas, Lajes e Fundações (limite de 7 abas por etapa, ADR-0003)
            GrupoRibbon("Eixos", (_p("modelagem.eixos", "Eixos", "eixos"),
                                  _p("modelagem.inserir_eixo", "Inserir eixo", "inserir_eixo"),
                                  _p("modelagem.editar_eixos", "Editar eixos", "editar_eixos"))),
            GrupoRibbon("Modificar", (_p("editar.mover", "Mover", "mover"), _p("editar.copiar", "Copiar", "copiar"),
                                      _p("editar.rodar", "Rodar", "rodar"), _p("editar.espelhar", "Espelhar", "espelhar"),
                                      _p("editar.escalar", "Escalar", "escalar",
                                         palavras=("scale", "redimensionar", "ampliar", "reduzir", "tamanho")),
                                      _p("editar.estender", "Estender", "estender",
                                         palavras=("stretch", "esticar", "alongar")),
                                      _p("editar.converter", "Converter elementos", "converter",
                                         palavras=("matriz", "array", "matriz polar", "girar", "cópias")),
                                      _p("editar.semelhantes", "Selecionar semelhantes", "semelhantes"))),
        )),
        # Abas de lançamento (D.2L, pedidos MOD-11 a MOD-13 de 07/11/2026), como no modelador do TQS (Pilares, Vigas,
        # Lajes, Fundações); "pilares nos cruzamentos de eixos" e "renumerar pilares" vêm do mesmo menu do TQS
        AbaRibbon("Pilares", (
            GrupoRibbon("Criar", (_g("modelagem.pilar", "Pilar", "pilar"),
                                  _p("pilares.inclinado", "Pilar inclinado", "pilar_inclinado",      # D-576 (27/11/2026)
                                     palavras=("inclinado", "oblíquo", "pavimento inicial", "pavimento final")),
                                  _p("pilares.inserir_em_eixos", "Pilares nos cruzamentos de eixos", "pilares_em_eixos"))),
            GrupoRibbon("Dados", (_g("pilares.dados", "Dados do pilar", "dados_pilar", palavras=("propriedades", "seção")),
                                  _p("pilares.secoes_por_planta", "Seções por planta", "secoes_por_planta",
                                     palavras=("nasce", "morre", "lances")),
                                  _p("pilares.vinculos", "Vínculos e molas", "vinculos_molas", palavras=("articulado", "elástico")))),
            GrupoRibbon("Modificar", (_p("pilares.rotacionar", "Ângulo de inserção", "angulo_insercao"),
                                      _p("pilares.ponto_insercao", "Ponto de inserção", "ponto_insercao"),
                                      _p("pilares.renumerar", "Renumerar pilares", "renumerar_pilares"))),
            GrupoRibbon("Verificar", (_p("pilares.interferencias", "Interferências", "interferencia"),)),
            _grupo_editar_elementos(),
        )),
        AbaRibbon("Vigas", (
            GrupoRibbon("Criar", (_g("modelagem.viga", "Viga", "viga"),
                                  _p("vigas.inserir_face_inferior", "Alinhada pela face inferior", "viga_face_inferior"),
                                  _p("vigas.inserir_face_superior", "Alinhada pela face superior", "viga_face_superior"))),
            GrupoRibbon("Dados", (_g("vigas.dados", "Dados da viga", "dados_viga",
                                     palavras=("propriedades", "mesa colaborante", "DFS", "transição")),
                                  _p("vigas.furos", "Furos em viga", "furo_viga", palavras=("passagem", "tubulação")))),
            GrupoRibbon("Geometria", (_p("vigas.dividir", "Dividir", "dividir"), _p("vigas.unir", "Unir", "unir"),
                                      _p("vigas.retificar", "Retificar pelos eixos", "retificar"),
                                      _p("vigas.inverter", "Inverter o sentido", "inverter"),
                                      _p("vigas.mover_face", "Mover face", "mover_face"),
                                      _p("vigas.ajustar_face", "Ajustar face", "ajustar_face"))),
            GrupoRibbon("Ligações", (_p("vigas.viga_viga", "Viga × viga", "viga_viga"),
                                     _p("vigas.articular", "Articular extremos", "articular",
                                        palavras=("rótula", "articulação em trecho")),
                                     _p("vigas.ligacao_pilar", "Ligação forçada com pilar", "ligacao_pilar"),
                                     _p("vigas.cruzamentos", "Definir cruzamentos", "cruzamentos"))),
            _grupo_editar_elementos(),
        )),
        AbaRibbon("Lajes", (
            GrupoRibbon("Criar", (_g("modelagem.laje", "Laje", "laje"),
                                  _p("modelagem.abertura", "Abertura", "abertura_laje", palavras=("furo", "shaft", "recorte")),
                                  _p("lajes.furo_capa", "Furo em capa", "furo_capa"),
                                  _p("lajes.bordo", "Fechamento de bordo", "bordo", palavras=("borda livre", "bordo")),
                                  _p("lajes.escada", "Escada", "escada", palavras=("lance", "LANCE", "degraus")),   # K.9b3
                                  _p("lajes.nivel", "Nível da laje", "nivel", palavras=("marca de nível", "cota")))),
            GrupoRibbon("Dados", (_g("lajes.dados", "Dados da laje", "dados_laje", palavras=("espessura", "DFS", "seção")),
                                  _p("lajes.carregamentos", "Carregamentos", "cargas_laje"),
                                  _p("lajes.vinculacoes", "Vinculações", "vinculacoes", palavras=("engaste", "fechamento de bordo")))),
            # P.14 (pedido de 13/11/2026 16h27): catálogo de enchimentos, distribuir na laje e inserir uma cubeta
            GrupoRibbon("Enchimentos", (_g("lajes.enchimentos", "Catálogo de enchimentos", "enchimentos",
                                           palavras=("cubeta", "fôrma", "EPS", "lajota", "nervurada", "treliçada")),
                                        _p("lajes.distribuir_nervuras", "Distribuir enchimentos", "distribuir_nervuras",
                                           palavras=("distribuir formas", "cubetas", "nervurada", "treliçada")),
                                        _p("lajes.inserir_cubeta", "Inserir cubeta", "cubeta",
                                           palavras=("enchimento", "fôrma", "bloco")),
                                        _p("lajes.vigotas_justapostas", "Vigotas justapostas", "vigotas_justapostas",
                                           palavras=("treliçada", "alvenaria", "parede", "vigota dupla", "EPS")),
                                        _p("lajes.apagar_enchimentos", "Apagar enchimentos da laje", "apagar_enchimentos",
                                           palavras=("cubetas", "limpar")))),
            GrupoRibbon("Capitéis e nervuras", (_p("lajes.capiteis", "Capitéis", "capitel"),
                                                _p("lajes.capitel_poligonal", "Capitel poligonal", "capitel_poligonal",
                                                   palavras=("capitel em L", "capitel em cruz", "região maciça")),
                                                _p("lajes.nervuras", "Inserir nervuras", "nervuras"),
                                                _p("lajes.copiar_nervuras", "Copiar formas de nervura", "copiar_nervuras"))),
            GrupoRibbon("Radier", (_p("lajes.radier", "Radier", "radier", palavras=("estacas do radier",)),)),
            _grupo_editar_elementos(),
        )),
        AbaRibbon("Fundações", (
            GrupoRibbon("Criar", (_g("modelagem.fundacao", "Fundação", "fundacoes", palavras=("sapata", "bloco", "tubulão")),
                                  _p("fundacoes.sapata", "Sapata", "sapata",                 # P.6i2
                                     palavras=("sapata isolada", "sapata de divisa", "sapata associada")),
                                  # sapatas especiais, fatia 3 (27/11/2026): corrida sob parede
                                  _p("fundacoes.sapata_corrida", "Sapata corrida", "sapata_corrida",
                                     palavras=("corrida", "sapata sob parede", "parede")),
                                  _p("fundacoes.viga_alavanca", "Viga alavanca", "viga_alavanca",  # P.6i2
                                     palavras=("viga de equilíbrio", "divisa")),
                                  _p("fundacoes.estacas", "Inserir estacas", "estacas"),
                                  # BR.2 (Eng. Rodrigo, 09/12/2026): broca escavada à mão sob a viga baldrame
                                  _p("fundacoes.estaca_broca", "Estaca broca", "estaca_broca",
                                     palavras=("broca", "estaca escavada", "baldrame")),
                                  # 13/11/2026 (Eng. Rodrigo): fundação associada sob vários pilares escolhidos na planta
                                  _p("fundacoes.associar_pilares", "Associar pilares", "pilares_associados",
                                     palavras=("bloco associado", "sapata associada", "pilares associados")))),
            GrupoRibbon("Dados", (_g("fundacoes.dados", "Dados da fundação", "dados_fundacao", palavras=("bloco", "sapata", "tubulão")),
                                  _p("fundacoes.cota", "Fixar cota de topo ou base", "cota_fundacao"),
                                  _p("fundacoes.alterar", "Alterar fundação", "alterar_fundacao"))),
            GrupoRibbon("Calcular", (_g("fundacoes.calcular_bloco", "Calcular bloco", "calcular_bloco",
                                        palavras=("bielas", "reações", "estacas", "bloco selecionado")),
                                     _g("fundacoes.calcular_sapata", "Calcular sapata", "calcular_sapata",
                                        palavras=("sapata selecionada", "pressão no solo", "punção", "flexão")))),
            GrupoRibbon("Pré-dimensionar", (_p("fundacoes.predimensionar_selecao", "Seleção", "predim_selecao"),
                                            _p("fundacoes.predimensionar_todos", "Todos", "predim_todos"),
                                            _p("fundacoes.pilares_associados", "Pilares associados", "predim_associados"))),
            GrupoRibbon("Importar", (_p("fundacoes.importar", "Importar de outros programas", "importar_fundacao"),)),
            _grupo_editar_elementos(),
        )),
        AbaRibbon("Instalações", (
            GrupoRibbon("Instalações", (_g("modelagem.furos", "Furos e shafts", "furos_shafts"),
                                        _p("modelagem.interferencias", "Interferências", "interferencia"))),
        ), "instalacoes"),
        # J.3g (pedidos de 09/11/2026 22h38 e 22h42; aba nova por decisão do Eng. Rodrigo): desenho de construção,
        # temporário como a Linha (dá snap; some no zoom ou no fim do próximo comando)
        AbaRibbon("Desenho", (
            GrupoRibbon("Linhas", (_g("desenho.linha", "Linha", "linha",
                                      palavras=("linha de construção", "auxiliar", "desenho", "L")),
                                   _p("desenho.polilinha", "Polilinha", "polilinha", palavras=("PL", "poligonal")),
                                   _p("desenho.retangulo", "Retângulo", "retangulo", palavras=("REC", "retângulo")),
                                   _p("desenho.poligono", "Polígono", "poligono",
                                      palavras=("POL", "polígono regular", "hexágono")))),
            GrupoRibbon("Curvas", (_p("desenho.circulo", "Círculo", "circulo", palavras=("C", "circunferência", "raio")),
                                   _p("desenho.arco", "Arco", "arco", palavras=("ARC", "três pontos")),
                                   _p("desenho.elipse", "Elipse", "elipse", palavras=("EL", "oval")))),
            # J.3h: gravados no pavimento (decisão de 22h39: o texto fica; também os símbolos e a nota)
            GrupoRibbon("Anotações", (_p("desenho.texto", "Texto", "texto", palavras=("TX", "escrever", "rótulo")),
                                      _p("desenho.nivel", "Nível em planta", "nivel", palavras=("NV", "cota", "símbolo")),
                                      _p("desenho.nivel_vista", "Nível em vista", "nivel_vista",
                                         palavras=("cota", "corte", "elevação")),
                                      _p("desenho.inclinacao", "Inclinação", "inclinacao",
                                         palavras=("IN", "caimento", "rampa", "seta", "i = %")),
                                      _p("desenho.nota", "Nota", "nota",
                                         palavras=("NT", "caixa de texto", "observação", "lembrete")),
                                      _p("desenho.titulo_planta", "Título da planta", "titulo_planta",
                                         palavras=("TP", "título", "escala", "nome da planta")),
                                      # G.16 (05/12/2026): o título de fôrma padrão em todas as plantas
                                      _p("desenho.titulo_automatico", "Título automático", "titulo_automatico",
                                         palavras=("TA", "título", "todos os pavimentos", "fôrmas")))),
            # pedidos de 11/11/2026 00h28 a 00h32: cotas na lista suspensa da Cota linear; paramétrica e estilo
            GrupoRibbon("Cotas", (_g("desenho.cota_linear", "Cota linear", "cota_linear",
                                     palavras=("CL", "dimension", "dim", "horizontal", "vertical", "cotagem")),
                                  _l("desenho.cota_alinhada", "Cota alinhada", "cota_alinhada", "desenho.cota_linear",
                                     palavras=("CA", "inclinada", "aligned", "cotagem")),
                                  _l("desenho.cota_continua", "Cota contínua", "cota_continua", "desenho.cota_linear",
                                     palavras=("CC", "encadeada", "continue", "cotagem")),
                                  _l("desenho.cota_angular", "Cota angular", "cota_angular", "desenho.cota_linear",
                                     palavras=("CAN", "ângulo", "angular", "cotagem")),
                                  _l("desenho.cota_arco", "Comprimento de arco", "cota_arco", "desenho.cota_linear",
                                     palavras=("CAR", "arc length", "cotagem")),
                                  _l("desenho.cota_raio", "Cota de raio", "cota_raio", "desenho.cota_linear",
                                     palavras=("CR", "radius", "cotagem")),
                                  _l("desenho.cota_diametro", "Cota de diâmetro", "cota_diametro", "desenho.cota_linear",
                                     palavras=("CD", "diameter", "cotagem")),
                                  _p("desenho.cota_parametrica", "Cota paramétrica", "cota_parametrica",
                                     palavras=("associativa", "amarrada", "vértice", "cotagem")),
                                  _p("desenho.estilo_cota", "Estilo de cota", "estilo_cota",
                                     palavras=("dimension style", "texto da cota", "seta", "tick", "precisão")),
                                  # G.17 (05/12/2026): cotagem automática da planta de fôrmas
                                  _p("desenho.cotar_automaticamente", "Cotar automaticamente", "cotar_automaticamente",
                                     palavras=("CTA", "cotagem automática", "eixos", "acumulada", "fôrmas")))),
            # pedidos de 10/11/2026 05h00 e 05h01
            GrupoRibbon("Chamadas", (_p("desenho.chamada", "Texto com chamada", "chamada",
                                        palavras=("TC", "leader", "seta", "multilinha", "linha de chamada")),
                                     _p("desenho.tag", "Tag", "tag", palavras=("TG", "etiqueta", "slot", "balão")),
                                     # CD.2 (05/12/2026): reconhece o pilar, a viga ou a laje clicado e põe a descrição
                                     _p("desenho.tag_inteligente", "Tag inteligente", "tag_inteligente",
                                        palavras=("TI", "etiqueta", "descrição", "nome do elemento", "tag")),
                                     _p("desenho.nuvem", "Nuvem de revisão", "nuvem",
                                        palavras=("NV", "revisão", "cloud", "alteração")),
                                     # pedido de 11/11/2026 19h27: só no modo fôrmas (Ctrl+P); 22/11/2026 20h48:
                                     # duas formas, retângulo (canto no cursor) e contorno (vértices)
                                     _p("desenho.hachura_retangulo", "Hachura retangular", "hachura_retangulo",
                                        palavras=("HR", "hatch", "retângulo", "preenchimento", "padrão", "concreto",
                                                  "areia", "madeira")),
                                     _p("desenho.hachura", "Hachura por contorno", "hachura",
                                        palavras=("HC", "hatch", "preenchimento", "padrão", "transparência",
                                                  "polígono", "concreto", "areia", "madeira")),
                                     # pedido de 11/11/2026 09h20
                                     _p("desenho.estilos_anotacao", "Estilos de anotação", "estilos_anotacao",
                                        palavras=("EA", "text style", "estilo de texto", "padrão", "tag", "nota",
                                                  "chamada", "título")))),
            # J.20 (pedido de 11/11/2026 20h22): biblioteca de detalhes típicos, inseridos no modo fôrmas (Ctrl+P)
            GrupoRibbon("Detalhes", (_g("desenho.detalhes_tipicos", "Detalhes típicos", "detalhe_tipico",
                                        palavras=("DT", "detalhe típico", "biblioteca", "bloco", "DXF", "gancho",
                                                  "categorias")),)),
            # J.3i (pedido de 22h42): eixos de locação do edifício
            GrupoRibbon("Eixos", (_p("desenho.malha_eixos", "Malha de eixos", "eixos",
                                     palavras=("ME", "grade", "grid", "locação", "espaçamentos")),
                                  # pedido de 21/11/2026: malha sobre os pilares existentes, com cotagem
                                  _p("desenho.eixos_pilares", "Eixos pelos pilares", "pilares_em_eixos",
                                     palavras=("EP", "eixos automáticos", "locação", "pilares", "cotagem acumulada")),
                                  # pedido de 11/11/2026 09h04: três tipos de eixo
                                  _p("desenho.eixo_horizontal", "Eixo horizontal", "eixo_horizontal",
                                     palavras=("EH", "eixo de locação", "horizontal")),
                                  _p("desenho.eixo_vertical", "Eixo vertical", "eixo_vertical",
                                     palavras=("EV", "eixo de locação", "vertical")),
                                  _p("desenho.eixo", "Eixo inclinado", "eixo_inclinado",
                                     palavras=("EI", "eixo de locação", "inclinado")))),
        )),
    )),
    Etapa(3, "Cargas", "cargas", (
        AbaRibbon("Cargas", (
            GrupoRibbon("Criar", (_g("modelagem.cargas", "Cargas", "cargas", palavras=("ações",)),
                                  _p("modelagem.carga_pontual", "Carga pontual", "carga_pontual", palavras=("concentrada",)),
                                  _p("modelagem.carga_distribuida", "Carga distribuída", "carga_distribuida",
                                     palavras=("linear", "área")),
                                  _p("cargas.parede_laje", "Parede sobre laje", "parede_laje",       # D-467
                                     palavras=("alvenaria", "linear", "parede")),
                                  _p("cargas.linear_viga", "Carga em trecho de viga", "carga_trecho_viga",   # D-467
                                     palavras=("linear", "parcial", "trecho")),
                                  _p("cargas.adicional_laje", "Adicional em laje", "carga_adicional_laje",
                                     palavras=("área", "clique")),                                       # D-468
                                  _p("cargas.area_regiao", "Carga em região da laje", "carga_regiao_laje",  # D-468
                                     palavras=("área", "polígono", "região")),
                                  _p("cargas.reservatorio", "Reservatório", "carga_reservatorio",               # D-470
                                     palavras=("caixa d'água", "água", "tanque", "Fortlev", "circular")),
                                  _p("cargas.area_viga_faixa", "Por área sobre viga-faixa", "carga_area_viga_faixa"))),
            # D.2L, pedidos MOD-14 a MOD-16 de 07/11/2026
            GrupoRibbon("Elementos", (_g("cargas.ler", "Ler cargas", "ler_cargas", palavras=("cargas do modelo", "listar")),
                                      _p("cargas.pilares", "Cargas em pilares", "cargas_pilares"),
                                      _p("cargas.impacto", "Impacto em pilares", "impacto_pilar",       # D-465
                                         palavras=("estacionamento", "veículo", "garagem", "choque")),
                                      _p("cargas.peitoris", "Peitoris", "peitoril", palavras=("parapeito", "platibanda")),
                                      _p("cargas.empuxo", "Empuxo", "empuxo", palavras=("solo", "água")),
                                      _p("cargas.movel", "Carga móvel", "carga_movel", palavras=("trem-tipo",)),
                                      _p("cargas.importar", "Importar concentradas", "importar_cargas"))),
            GrupoRibbon("Cobertura e reservatórios", (
                _g("cargas.plano_cobertura", "Plano de cobertura", "plano_cobertura",
                   palavras=("telhado", "duas águas", "quatro águas", "telha", "trama", "estrutura metálica")),
                _g("cargas.reservatorios", "Reservatórios", "reservatorio",
                   palavras=("caixa d'água", "boiler", "catálogo")))),
        )),
        AbaRibbon("Casos e combinações", (
            GrupoRibbon("Combinações", (_g("cargas.casos", "Casos de carga", "casos_carga",      # D-460
                                           palavras=("caso", "permanente", "acidental", "variável")),
                                        _g("modelagem.combinacoes", "Combinações", "combinacoes",
                                           palavras=("casos", "ELU", "ELS"))), ("gama_f",)),
        )),
        AbaRibbon("Ações horizontais", (
            GrupoRibbon("Ações", (_g("analise.acoes", "Ações", "acoes_horizontais"),
                                  _p("cargas.vento", "Vento", "vento", palavras=("NBR 6123",)),
                                  _p("cargas.desaprumo", "Desaprumo", "desaprumo", palavras=("imperfeições",)))),
        )),
    )),
    Etapa(4, "Análise", "resultados", (
        AbaRibbon("Modelos", (
            GrupoRibbon("Processar", (_g("analise.processar", "Processamento global", "processar_global",
                                         palavras=("processar", "calcular", "F5")),
                                      _p("analise.modelo_analitico", "Modelo analítico", "modelo_analitico",
                                         palavras=("pórtico", "grelha"))),
                        RIGIDEZ),
        )),
        AbaRibbon("Resultados", (
            GrupoRibbon("Resultados", (_g("analise.visualizador_esforcos", "Visualizador de esforços",
                                          "visualizador_esforcos",
                                          palavras=("pórtico", "grelha", "3D", "diagramas", "deformada", "TQS")),
                                       _g("analise.diagramas", "Diagramas", "diagramas", palavras=("esforços",)),
                                       _p("analise.deformada", "Deformada", "deformada"),
                                       _p("analise.reacoes", "Reações", "reacoes"),
                                       _p("analise.diagramas_viga", "Diagramas da viga", "diagramas_viga",
                                          palavras=("viga isolada", "esforços da viga", "combinação")))),
            # R.1 (28/11/2026): janela única de relatórios (validação por grupo, resumo estrutural e de materiais)
            GrupoRibbon("Relatório", (_g("analise.relatorios", "Relatórios", "relatorios",
                                         palavras=("validar", "conferir", "aproveitamento", "taxa de armadura",
                                                   "resumo estrutural", "RESDES", "relatório de pilares")),)),
        )),
        AbaRibbon("Estabilidade", (
            GrupoRibbon("Estabilidade", (_g("analise.estabilidade", "Estabilidade global", "estabilidade",
                                            palavras=("gama z", "γz", "alfa")),), ("gama_z_nos_fixos",) + RIGIDEZ),
        )),
    )),
    Etapa(5, "Dimensionamento", "dimensionar_vigas", (
        _dimensionamento("vigas", "Vigas", "viga", COEFICIENTES + ("flecha_denominador",)),
        _dimensionamento("pilares", "Pilares", "pilar", COEFICIENTES),
        _dimensionamento("lajes", "Lajes", "laje", COEFICIENTES + ("flecha_denominador",)),
        _dimensionamento("fundacoes", "Fundações", "fundacoes", COEFICIENTES),
        _dimensionamento("outros", "Outros", "pavimentos", COEFICIENTES),
        _dimensionamento("protensao", "Protensão", "viga", COEFICIENTES, (
            GrupoRibbon("Dados", (_g("protensao.cabos", "Cabos", "cabos", palavras=("cordoalha",)),
                                  # LP.1b (05/12/2026): editor de lajes protendidas do pavimento atual (RPU/RTE)
                                  _g("protensao.lajes", "Lajes protendidas", "laje_protendida",
                                     palavras=("RPU", "RTE", "EAGLPRO", "editor de lajes protendidas",
                                               "região de protensão uniforme")))),),
            "protensao"),
    )),
    Etapa(6, "Armaduras", "armaduras", (
        AbaRibbon("Editor", (
            GrupoRibbon("Editor", (_g("detalhamento.armaduras", "Armaduras", "armaduras", palavras=("barras", "ferros")),
                                   # P.15a: os detalhes de todos os elementos do edifício pelas aplicações
                                   _g("armaduras.detalhar", "Detalhar elementos", "detalhar",
                                      palavras=("gerar detalhes", "detalhamento", "pilares", "blocos", "sapatas",
                                                "escadas")))),
            # P.6a3b: aplicações da família no editor gráfico
            GrupoRibbon("Aplicações", (_g("armaduras.sapata", "Sapata", "sapata",
                                          palavras=("SapataCalc", "fundação", "malha", "detalhamento")),
                                       # P.6a4d2c: sapata de divisa com viga alavanca
                                       _g("armaduras.alavanca", "Viga alavanca", "viga_alavanca",
                                          palavras=("SapataCalc", "divisa", "viga de equilíbrio", "fundação")),
                                       # P.6c5a: o muro escolhido na planta, com o arranjo do cálculo
                                       _g("armaduras.muro", "Muro", "muro_arrimo",
                                          palavras=("MuroCalc", "muro de arrimo", "detalhamento", "contenção")),
                                       # P.6g3: a escada escolhida na planta, com o arranjo editável
                                       _p("armaduras.escada", "Escada", "escada",
                                          palavras=("lance", "degraus", "detalhamento")))),
        )),
        AbaRibbon("Colisões", (
            GrupoRibbon("Verificar", (_g("armaduras.colisoes", "Verificar colisões", "colisoes"),)),
        )),
        AbaRibbon("Revisão", (
            GrupoRibbon("Revisão", (_g("armaduras.reconciliar", "Reconciliar", "reconciliar",
                                       palavras=("novo cálculo",)),)),
        )),
    )),
    Etapa(7, "Documentação", "pranchas", (
        AbaRibbon("Vistas", (GrupoRibbon("Criar", (_g("documentacao.vistas", "Vistas", "vistas",
                                                      palavras=("formas", "cortes", "elevações")),)),)),
        AbaRibbon("Folhas", (GrupoRibbon("Folhas", (_g("detalhamento.pranchas", "Pranchas", "pranchas",
                                                       palavras=("folhas",)),
                                                    # D.2O.2 (DOC-13): folha na pasta Desenhos da planta
                                                    _g("documentacao.criar_folha", "Criar folha", "criar_folha",
                                                       palavras=("prancha nova", "folha nova")),
                                                    # D.2O.3 (DOC-05): critérios da distribuição automática
                                                    _p("documentacao.criterios_pranchas", "Critérios de distribuição",
                                                       "criterios_pranchas", palavras=("margens", "selo", "caderno",
                                                                              "relação do aço", "resumo do aço")),
                                                    # 25/11/2026: as folhas só nascem aqui, com escolha livre
                                                    _g("documentacao.gerar_detalhamento", "Gerar detalhamento",
                                                       "detalhar", palavras=("montar folhas", "gerar folhas",
                                                                             "pranchas automáticas")),
                                                    # 25/11/2026: nome padrão e formatos preferidos por conteúdo
                                                    _p("documentacao.nomenclatura_folhas", "Nomenclatura das folhas",
                                                       "nomenclatura_folhas", palavras=("nome da folha", "formato",
                                                                              "A0", "A1", "tamanho da folha")),
                                                    # G.10 (26/11/2026): cores e realismo das perspectivas da folha
                                                    _p("documentacao.estilo_perspectivas", "Estilo das perspectivas",
                                                       "vista_iso", palavras=("perspectiva", "3D", "sombra",
                                                                              "realista", "textura", "sol")))),)),
        AbaRibbon("Anotar", (GrupoRibbon("Anotar", (_g("documentacao.cotas", "Cotas", "cotas"),
                                                   _p("documentacao.textos", "Textos", "textos"))),
                             # D.2O.1 (ANO-01): pendências de revisão do edifício
                             GrupoRibbon("Revisão", (_g("documentacao.anotacoes", "Anotações", "anotacao",
                                                        palavras=("pendências", "dúvidas", "revisão")),)))),
        AbaRibbon("Tabelas", (GrupoRibbon("Tabelas", (_g("documentacao.lista_ferros", "Lista de ferros", "lista_ferros",
                                                         palavras=("quantitativos", "aço")),)),)),
        AbaRibbon("Emitir", (GrupoRibbon("Emitir", (_g("documentacao.exportar", "Emitir folhas", "exportar",   # P.7l
                                                       palavras=("DWG", "DXF", "PDF", "plotar", "exportar", "revisão")),
                                                    # P.7l1: a planta do pavimento como sai nas fôrmas (Ctrl+P)
                                                    _p("documentacao.planta_dxf", "Planta de fôrmas em DXF", "exportar_dxf",
                                                       palavras=("DXF", "fôrmas", "planta", "LAYERST", "layer")),
                                                    # D.2O.2 (DOC-02, MEM-01)
                                                    _g("documentacao.lista_emissao", "Lista de emissão", "lista_emissao",
                                                       palavras=("revisão", "status", "emitida")),
                                                    _g("documentacao.memorial", "Memorial de cálculo", "memorial",
                                                       palavras=("memorial do edifício", "relatório")))),
                             # G14V.2: o 3D e as folhas num HTML para cliente e obra
                             GrupoRibbon("Cliente e obra", (_g("documentacao.gerar_viewer", "Gerar viewer",
                                                               "gerar_viewer",
                                                               palavras=("cliente", "obra", "celular", "navegador",
                                                                         "HTML", "QR")),)))),
    )),
    Etapa(8, "BIM", "vista3d", (
        AbaRibbon("IFC", (GrupoRibbon("IFC", (_g("bim.exportar_ifc", "Exportar IFC", "exportar_ifc"),
                                              _p("bim.importar_ifc", "Importar IFC", "importar_ifc"))),
                          # 28/11/2026 (Eng. Rodrigo): o 3D da estrutura em DXF
                          GrupoRibbon("DXF", (_g("bim.exportar_dxf_3d", "Exportar 3D em DXF", "exportar_dxf_3d",
                                                 palavras=("3DFACE", "AutoCAD", "SketchUp", "Revit")),)))),
        AbaRibbon("Coordenação", (GrupoRibbon("Coordenação", (_g("bim.compatibilizacao", "Compatibilização",
                                                                  "compatibilizacao",
                                                                  palavras=("EST × HID", "EST × ARQ", "interferências")),
                                                               # 28/11/2026: estrutura × IFC das disciplinas
                                                               _p("bim.interferencias", "Interferências", "interferencia",
                                                                  palavras=("clash", "conflitos", "tubos", "furos")),
                                                               _g("bim.bcf", "BCF", "bcf",
                                                                  palavras=("conflitos", "coordenação")),
                                                               # 27/11/2026: capturas e anotações entram sozinhas
                                                               _g("bim.relatorio_compatibilizacao",
                                                                  "Relatório de compatibilização", "relatorio_compat",
                                                                  palavras=("PDF", "capturas", "marcações",
                                                                            "disciplinas")))),)),
        AbaRibbon("TQS", (GrupoRibbon("TQS", (_g("bim.importar_tqs", "Importar do TQS", "importar_tqs",
                                              palavras=("G04T", "baseline")),
                                           # T.5N2c (24/11/2026): armadura do TQS × armação calculada pelo Estructo
                                           _g("bim.conferir_tqs", "Conferir com o Estructo", "conferir_tqs",
                                              palavras=("TQS", "armadura", "peso de aço", "comparar")),
                                           # T.7 (29/11/2026): posições conferidas viram ferros do editor
                                           _p("bim.levar_tqs_editor", "Levar ao editor", "editar_ferro",
                                              palavras=("TQS", "armadura", "editor", "ferros", "posições",
                                                        "tabela de ferros")),
                                           # T.8 (05/12/2026): o desenho lido do DXF (sem DWG nativo) vira ferros
                                           _p("bim.promover_tqs", "Promover a ferros", "linha_em_ferro",
                                              palavras=("TQS", "DXF", "reserva", "desenho", "ferro inteligente",
                                                        "sem DWG")),
                                           # T.12 (26/11/2026): resultados do TQS × do Estructo (vigas, pilares, fundações)
                                           _g("bim.comparar_tqs", "Comparar resultados", "comparar_tqs",
                                              palavras=("TQS", "esforços", "reações", "As", "estribos",
                                                        "envoltória", "VGESFS", "RELGER", "LISPIL", "pilares")))),
                          # T.4d (29/11/2026): a fôrma importada × o FOR<nnnn>.DXF do TQS, em grupo próprio
                          # (no máximo 3 botões grandes por grupo, test_etapas)
                          GrupoRibbon("Fôrma", (_g("bim.conferir_forma_tqs", "Conferir a fôrma", "conferir_forma_tqs",
                                                   palavras=("TQS", "fôrma", "forma", "FOR", "DXF", "cotas", "lajes",
                                                             "sapatas", "eixos", "conferir")),)),
                          # T.11c (27/11/2026, D-657): ida à V22 pelo DWG de fôrmas e roteiro de lançamento
                          GrupoRibbon("Para o TQS", (_g("bim.enviar_tqs", "Enviar ao TQS", "enviar_tqs",
                                                        palavras=("TQS", "exportar", "roteiro", "lançamento",
                                                                  "ida")),
                                              # T.11f (27/11/2026): volta automática (conferência + resultados)
                                              _g("bim.trazer_tqs", "Trazer do TQS", "trazer_tqs",
                                                 palavras=("TQS", "volta", "comparar", "resultados", "montagem",
                                                           "ciclo")),
                                              # T.11d (27/11/2026): o lançado no TQS × o edifício de origem
                                              _g("bim.conferir_montagem_tqs", "Conferir a montagem",
                                                 "conferir_montagem_tqs",
                                                 palavras=("TQS", "conferir", "geometria", "lançamento",
                                                           "ida", "LDF")))),
                          # PB.4 (06/12/2026): a volta do TQS atualiza o edifício de origem (no máximo 3 por grupo)
                          GrupoRibbon("Volta do TQS", (_g("bim.atualizar_original_tqs", "Atualizar o original",
                                                          "atualizar_original_tqs",
                                                          palavras=("TQS", "volta", "atualizar", "sincronizar",
                                                                    "sem perda", "ponte")),)),)),
        # N.2 (PLANEJAMENTO 15.4, pedido de 10/11/2026): sólidos sem caráter estrutural, só para o IFC e a
        # compatibilização; criados na planta; Mover, Copiar, Rodar, Espelhar e Escalar são os da aba Modelo
        AbaRibbon("Volumetria", (
            GrupoRibbon("Sólidos", (_g("volumetria.caixa", "Caixa", "vol_caixa",
                                       palavras=("volumetria", "sólido", "bloco", "paralelepípedo")),
                                    _g("volumetria.cilindro", "Cilindro", "vol_cilindro",
                                       palavras=("volumetria", "sólido", "tubo", "reservatório")),
                                    _g("volumetria.cone", "Cone", "vol_cone",
                                       palavras=("volumetria", "sólido", "tronco de cone", "funil")))),
            GrupoRibbon("Perfis", (_g("volumetria.extrusao", "Extrusão", "vol_extrusao",
                                      palavras=("volumetria", "sólido", "prisma", "contorno")),
                                   _g("volumetria.revolucao", "Revolução", "vol_revolucao",
                                      palavras=("volumetria", "sólido", "perfil", "girar perfil")),
                                   _g("volumetria.varredura", "Caminho", "vol_varredura",          # N.4c1
                                      palavras=("volumetria", "sólido", "extrusão ao longo de caminho", "varredura",
                                                "corrimão", "rodapé")))),
            GrupoRibbon("Objetos", (_g("volumetria.parametrico", "Paramétrico", "vol_parametrico",     # N.4c2
                                       palavras=("volumetria", "objeto paramétrico", "biblioteca", "mesa",
                                                 "reservatório", "guarda-corpo", "perfil metálico")),
                                    _p("volumetria.selecionar_grupo", "Selecionar grupo", "semelhantes",   # N.4c3
                                       palavras=("grupo", "objeto paramétrico", "selecionar")),
                                    _p("volumetria.desagrupar", "Desagrupar", "dividir",
                                       palavras=("grupo", "desagrupar", "explodir")))),
            _grupo_editar_elementos())),
    )),
    # Etapas 9 e 10 (TIP-02, TIP-03; decisão do Eng. Rodrigo em 07/11/2026: sempre visíveis, ADR-0003 rev. 3).
    # Casca: os comandos avisam "em construção" até os motores do G13 (MuroCalc, FNSvigas/VigaCalc).
    Etapa(9, "Geotecnia", "fundacoes", (
        AbaRibbon("Sondagens", (GrupoRibbon("Criar", (_g("geotecnia.sondagem", "Sondagem", "sondagem",
                                                         palavras=("SPT", "perfil do solo", "NSPT")),
                                                      _p("geotecnia.perfil_solo", "Perfil do solo", "perfil_solo"))),
                                _grupo_editar_elementos())),
        AbaRibbon("Contenções", (
            GrupoRibbon("Criar", (_g("geotecnia.muro_arrimo", "Muro de arrimo", "muro_arrimo",
                                     palavras=("MuroCalc", "muro em L", "empuxo")),
                                  _g("geotecnia.cortina_estacas", "Cortina de estacas", "cortina_estacas",
                                     palavras=("contenção", "estacas justapostas")))),
            GrupoRibbon("Processar", (_g("geotecnia.verificar", "Calcular muro", "verificar_contencao",   # P.6c8d1
                                         palavras=("tombamento", "deslizamento", "estabilidade", "muro selecionado",
                                                   "armadura do muro")),)),
            GrupoRibbon("Relatório", (_g("geotecnia.memorial", "Memorial da contenção", "memorial"),)),
            _grupo_editar_elementos(),
        )),
        AbaRibbon("Piscinas", (       # PS.3b (pedido do Eng. Rodrigo, 28/11/2026): paredes e lajes com desnível
            GrupoRibbon("Criar", (_g("piscinas.parede", "Parede de concreto", "parede_piscina",
                                     palavras=("piscina", "reservatório enterrado", "parede")),
                                  _g("piscinas.criar", "Criar piscina", "piscina",
                                     palavras=("piscina", "agrupar paredes e lajes", "enchimento", "banco")),
                                  _g("piscinas.corte", "Corte da piscina", "corte_piscina",
                                     palavras=("piscina", "corte", "seção", "posição do corte")))),
            GrupoRibbon("Processar", (_g("piscinas.calcular", "Calcular piscina", "calcular_piscina",
                                         palavras=("tensões no solo", "laje elástica", "flutuação", "estanqueidade",
                                                   "armadura da piscina")),)),
            _grupo_editar_elementos(),
        )),
    )),
    Etapa(10, "Protensão", "cabos", (
        AbaRibbon("Vigas protendidas", (
            # ids próprios: a protensão dentro do edifício segue em Dimensionamento › Protensão
            GrupoRibbon("Criar", (_g("protensao_isolada.viga", "Viga isolada", "viga_isolada",
                                     palavras=("VigaCalc", "FNSvigas", "protendida", "traçado dos cabos")),)),
            GrupoRibbon("Processar", (_g("protensao_isolada.perdas", "Perdas", "perdas",
                                         palavras=("atrito", "encunhamento", "fluência")),
                                      _g("protensao_isolada.dimensionar", "Dimensionar", "dimensionar_viga_isolada"))),
            GrupoRibbon("Relatório", (_g("protensao_isolada.detalhar", "Detalhar", "detalhar"),
                                      _g("protensao_isolada.memorial", "Memorial da viga isolada", "memorial"))),
        )),
    )),
)

# Ferramentas (FER-01): era um menu na barra superior; virou etapa da ribbon junto das demais (pedido do
# Eng. Rodrigo, 09/11/2026). Sem atalho Ctrl+número (Ctrl+1 a Ctrl+0 ficam com as 10 etapas de projeto).
ETAPAS = ETAPAS + (
    Etapa(11, "Ferramentas", "ferramentas", (
        AbaRibbon("Ferramentas", (
            GRUPO_INTERFACE,
            GrupoRibbon("Modelo", (_g("ferramentas.compactar", "Compactar modelo", "compactar",
                                      palavras=("backup", "zip", "arquivar")),
                                   _g("ferramentas.restaurar", "Restaurar modelo", "restaurar",
                                      palavras=("backup", "descompactar")),
                                   # pedido de 22/11/2026 (D-459): apagar processamento, desenhos e relatórios
                                   _g("ferramentas.limpar_edificio", "Limpar edifício", "limpar_edificio",
                                      palavras=("limpar", "apagar resultados", "processamento", "desenhos",
                                                "relatórios", "listagens", "limpeza")))),
            # estabilidade (28/11/2026): versões guardadas pelo salvamento automático. Grupo próprio porque o grupo
            # Modelo já tem 3 botões grandes (limite da ribbon) com o «Limpar edifício».
            GrupoRibbon("Versões", (_g("ferramentas.versoes", "Versões anteriores", "versoes",
                                       palavras=("backup", "versão", "histórico", "voltar", "salvamento automático",
                                                 "cópia de segurança")),)),
            GrupoRibbon("Editores", (_g("ferramentas.folhas", "Editor de folhas", "pranchas",
                                        palavras=("pranchas", "formato", "folha")),
                                     _g("ferramentas.listagens", "Editor de listagens", "listagem",
                                        palavras=("relatório", "tabela")))),
            # pedido de 10/11/2026 05h01: botão para medir distâncias (na planta de trabalho; sem planta, no 3D)
            GrupoRibbon("Medir", (_g("ferramentas.medir", "Medir distância", "distancia",
                                     palavras=("distância", "medida", "régua", "cota")),)),
            # 10/11/2026 05h11: primeira página da Central de estilos do modelador
            GrupoRibbon("Estilos", (_g("ferramentas.estilos_planta", "Estilos da planta", "estilos_planta",
                                       palavras=("eixo", "bolha", "tipo de linha", "cor", "letra",
                                                 "central de estilos")),)),
            GrupoRibbon("Modelos de desenho", (_g("ferramentas.carimbos", "Carimbos", "carimbo",
                                                  palavras=("selo", "legenda", "prancha")),
                                               _g("ferramentas.notas", "Notas", "notas",
                                                  palavras=("observações", "texto padrão")),
                                               _g("ferramentas.blocos", "Blocos de detalhes", "blocos",
                                                  palavras=("biblioteca", "catálogo", "detalhe típico")))),
        )),
        # P.12 (pedido do Eng. Rodrigo, 13/11/2026): calculadoras de dimensionamento isolado de elementos, fora do fluxo
        # do modelo, como os apps da família. Cada frente liga a sua com `definir_acao`; até lá o botão fica bloqueado
        # (P.10).
        AbaRibbon("Calculadora", (
            GrupoRibbon("Concreto armado", (_g("calculadora.viga", "Viga", "viga", palavras=("VigaCalc", "isolada")),
                                            _g("calculadora.pilar", "Pilar", "pilar", palavras=("isolado", "flexão")),
                                            _p("calculadora.secao_obliqua", "Seção oblíqua", "verificar_secao",
                                               palavras=("flexão composta oblíqua", "interação", "seção avulsa")),
                                            _g("calculadora.laje", "Laje", "laje", palavras=("isolada",)))),
            # FR.8 (procedimento França 9406, D-1243): grupo próprio (o Concreto armado já tem 3 botões grandes)
            GrupoRibbon("Ligações", (_g("calculadora.chumbamento", "Chumbamento", "chumbamento",
                                        palavras=("concreto existente", "resina", "barra colada", "França")),)),
            GrupoRibbon("Lajes", (_g("calculadora.puncao", "Punção", "laje_ponto_interno",
                                     palavras=("CalcPunc", "pilar", "laje lisa")),)),
            GrupoRibbon("Fundações", (_g("calculadora.sapata", "Sapata", "sapata", palavras=("SapataCalc",)),
                                      _g("calculadora.alavanca", "Viga alavanca", "viga_alavanca",
                                         palavras=("divisa", "SapataCalc")),
                                      _g("calculadora.bloco", "Bloco sobre estacas", "bloco_estacas",
                                         palavras=("FundaCalc", "Nokkentved", "estacas")),
                                      _p("calculadora.estaca", "Estaca", "estacas",
                                         palavras=("FundaCalc", "SPT", "Aoki", "Décourt", "capacidade de carga")))),
            GrupoRibbon("Contenções", (_g("calculadora.muro", "Muro de arrimo", "muro_arrimo",
                                          palavras=("MuroCalc", "empuxo")),)),
            GrupoRibbon("Escadas", (_g("calculadora.escada", "Escada", "escada", palavras=("lance",)),)),
            GrupoRibbon("Protensão", (_g("calculadora.viga_protendida", "Viga protendida", "cabos",
                                         palavras=("FNSvigas", "cabos")),
                                      _g("calculadora.laje_protendida", "Laje protendida", "laje_protendida",
                                         palavras=("cordoalhas", "cabos")))),
        )),
    )),
)

COMANDO_MODIFICAR = "comando.modificar"   # comum às abas "Colocar": encerra o comando ativo

# IU.1 (28/11/2026): seleção destes tipos na árvore mostra a aba contextual sem trazê-la à frente; a aba da etapa,
# com os comandos de trabalho, continua ativa (o edifício fica selecionado quase sempre depois de abrir o projeto)
CONTEXTO_SEM_FRENTE = frozenset({"edificio", "pavimento", "material", "secao"})

# Comandos de elemento: só na aba contextual (3.5); o mecanismo entra na D.2B.3.
CONTEXTUAIS: tuple[AbaContextual, ...] = (
    AbaContextual("edificio", "Edifício", (GrupoRibbon("Edifício", (_g("edificio.editar", "Editar edifício",
                                                                         "editar_edificio"),)),)),
    AbaContextual("pavimento", "Pavimento", (
        GrupoRibbon("Pavimento", (_g("pavimento.editar", "Editar pavimentos", "editar_pavimentos"),)),
        GrupoRibbon("Trabalho", (_g("pavimento.tornar_atual", "Pavimento de trabalho", "pavimento",
                                    palavras=("atual", "ativar")),)),
    )),
    AbaContextual("material", "Material", (GrupoRibbon("Material", (_g("material.editar", "Editar materiais",
                                                                       "materiais"),)),)),
    AbaContextual("secao", "Seção", (GrupoRibbon("Seção", (_g("secao.editar", "Editar seções", "editar_secoes"),)),)),
    AbaContextual("viga", "Viga", (GrupoRibbon("Tipo", (_g("vigas.editar", "Editar viga", "editar_viga"),)),
                                   GrupoRibbon("Apoios", (_g("vigas.apoios", "Apoios", "apoios_viga"),)))),
    AbaContextual("pilar", "Pilar", (GrupoRibbon("Tipo", (_g("pilares.editar", "Editar pilar", "editar_pilar"),)),
                                     GrupoRibbon("Pavimentos", (_g("pilares.nascer_morrer", "Nasce / morre",
                                                                   "nasce_morre"),)))),
    AbaContextual("laje", "Laje", (GrupoRibbon("Tipo", (_g("lajes.editar", "Editar laje", "editar_laje"),)),
                                   GrupoRibbon("Aberturas", (_g("lajes.aberturas", "Aberturas", "abertura"),)))),
    # Comando de criação ativo (D.2R, pedido de 07/11/2026, como o "Modificar | Colocar" do Revit): ao clicar em
    # Pilar, Viga ou Laje o ribbon mostra só as ferramentas daquele comando; Modificar (ou Esc) encerra e volta.
    # Os modos de desenho são lançamento gráfico (G05A): por ora "em construção".
    *(AbaContextual(f"colocar_{tipo}", f"Colocar {tipo}", (
        GrupoRibbon("Selecionar", (_g(COMANDO_MODIFICAR, "Modificar", "selecionar", palavras=("encerrar", "esc")),)),
        GrupoRibbon("Desenhar", modos),
    )) for tipo, modos in (
        ("pilar", (_g("colocar.pilar.ponto", "Ponto", "pilar_ponto"),
                   # o mesmo comando da aba Pilares › Criar (caminho derivado, regra 3.1.1)
                   _p("pilares.inserir_em_eixos", "Pilares nos cruzamentos de eixos", "pilares_em_eixos"),
                   _p("colocar.pilar.janela", "Vários em janela", "pilares_janela"))),
        ("viga", (_g("colocar.viga.linha", "Linha", "viga_linha"),
                  _p("colocar.viga.cadeia", "Em cadeia", "viga_cadeia"),
                  _p("colocar.viga.entre_pilares", "Entre pilares", "viga_entre_pilares"))),
        ("laje", (_g("colocar.laje.contorno", "Contorno", "laje_contorno"),
                  _p("colocar.laje.ponto_interno", "Ponto interno", "laje_ponto_interno"),
                  _p("colocar.laje.retangulo", "Retângulo", "laje_retangulo"))),
    )),
)
# Comando de criação → aba "Modificar | Colocar <tipo>"
CONTEXTO_DO_COMANDO = {"modelagem.pilar": "colocar_pilar", "modelagem.viga": "colocar_viga",
                       "modelagem.laje": "colocar_laje"}

# Todas as abas fixas, sem repetição: as das etapas e a Ver no fim.
ABAS: tuple[AbaRibbon, ...] = tuple(aba for etapa in ETAPAS for aba in etapa.abas) + (ABA_VER,)


def etapa(numero: int) -> Etapa:
    for e in ETAPAS:
        if e.numero == numero:
            return e
    raise KeyError(f"etapa inexistente: {numero}")


def quebrar_rotulo(rotulo: str, limite: int = 10) -> str:
    """Rótulo de botão grande em até duas linhas (D.2R): quebra no espaço mais perto do meio, para o
    ribbon caber sem cortar o texto ("Pavi…tual"). Rótulos curtos ficam numa linha."""
    if len(rotulo) <= limite or " " not in rotulo:
        return rotulo
    meio = len(rotulo) / 2
    espacos = [i for i, ch in enumerate(rotulo) if ch == " "]
    i = min(espacos, key=lambda k: abs(k - meio))
    return rotulo[:i] + "\n" + rotulo[i + 1:]


def _capacidades_pequenos(tamanhos: list[str]) -> list[int]:
    """AB.1 (06/12/2026): quantos botões pequenos cabem na coluna de cada botão. Uma sequência de n pequenos ocupa
    ceil(n/3) colunas com as alturas repartidas por igual (4 → 2 + 2, 5 → 3 + 2, 7 → 3 + 2 + 2), em vez de 3 + 1,
    que deixava um botão sozinho no alto da última coluna."""
    capacidade = [0] * len(tamanhos)
    i = 0
    while i < len(tamanhos):
        if tamanhos[i] == GRANDE:
            i += 1
            continue
        j = i
        while j < len(tamanhos) and tamanhos[j] != GRANDE:
            j += 1
        n = j - i
        colunas = -(-n // 3)
        alturas = [n // colunas + (1 if c < n % colunas else 0) for c in range(colunas)]
        k = i
        for altura in alturas:
            for _ in range(altura):
                capacidade[k] = altura
                k += 1
        i = j
    return capacidade


class _Grupo(QWidget):
    def __init__(self, grupo: GrupoRibbon, ao_acionar, ao_pedir_criterios=None, tamanhos=None) -> None:
        super().__init__()
        tamanhos = tamanhos or [i.tamanho for i in grupo.itens]
        self.lancador: QToolButton | None = None
        self.setObjectName(f"grupoRibbon_{grupo.nome}")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)   # o grupo não é espremido
        externo = QHBoxLayout(self)
        externo.setContentsMargins(0, 0, 0, 0)
        externo.setSpacing(0)
        # Grupo recolhido (como no Revit e no Office): sem largura para todos os grupos, os da direita viram um botão
        # com o nome do grupo e um menu com os comandos; assim nenhum rótulo é cortado ("Pav…to atual").
        self.recolhido_botao = QToolButton()
        self.recolhido_botao.setObjectName(f"grupoRecolhido_{grupo.nome}")
        self.recolhido_botao.setText(quebrar_rotulo(grupo.nome))
        self.recolhido_botao.setIcon(icone(grupo.itens[0].icone))
        self.recolhido_botao.setIconSize(QSize(ESPACOS.icone_grande_px, ESPACOS.icone_grande_px))
        self.recolhido_botao.setProperty("grande", True)
        self.recolhido_botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.recolhido_botao.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.recolhido_botao.setAutoRaise(True)
        self.recolhido_botao.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.recolhido_botao.setToolTip(f"{grupo.nome}: comandos do grupo")
        self.menu_recolhido = QMenu(self.recolhido_botao)
        self.menu_recolhido.aboutToShow.connect(self._montar_menu)
        self.recolhido_botao.setMenu(self.menu_recolhido)
        expandir_ao_passar.ligar(self.recolhido_botao)  # J.25: o grupo recolhido também abre ao parar o mouse
        self.recolhido_botao.hide()
        externo.addWidget(self.recolhido_botao, 0, Qt.AlignmentFlag.AlignTop)
        self.conteudo = QWidget()
        externo.addWidget(self.conteudo)
        coluna = QVBoxLayout(self.conteudo)
        coluna.setContentsMargins(4, 2, 4, 2)
        coluna.setSpacing(2)
        linha = QHBoxLayout()
        linha.setSpacing(2)
        pequenos: QGridLayout | None = None
        n_pequenos = 0
        self.botoes: dict[str, QToolButton] = {}
        self.listas: dict[str, QMenu] = {}
        self.rotulos = {item.id: item.rotulo for item in grupo.itens}
        self.dica_original: dict[str, str] = {}
        self.ocultos: set[str] = set()       # cópias escondidas das opções de lista (só para busca e atalhos)
        self.separador: QFrame | None = None  # linha à esquerda do grupo na página (some com o grupo)
        capacidade = _capacidades_pequenos([t for i, t in zip(grupo.itens, tamanhos) if not i.lista_de])
        k_item = -1
        cap_coluna = 3
        for item, tamanho in zip(grupo.itens, tamanhos):
            if item.lista_de:                  # entra no menu do botão dono (montado abaixo)
                continue
            k_item += 1
            botao = QToolButton()
            botao.setObjectName(item.id)
            botao.setText(item.rotulo)
            botao.setIcon(icone(item.icone))
            botao.setToolTip("Modificar: encerra o comando (Esc)" if item.id == COMANDO_MODIFICAR else item.rotulo)
            botao.setAutoRaise(True)
            botao.clicked.connect(lambda _=False, i=item.id: ao_acionar(i))
            botao.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)   # nunca encolhe nem corta o rótulo
            if tamanho == GRANDE:
                botao.setText(quebrar_rotulo(item.rotulo))   # D.2R: duas linhas, como no Revit
                botao.setIconSize(QSize(ESPACOS.icone_grande_px, ESPACOS.icone_grande_px))
                botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                botao.setProperty("grande", True)     # AB.1: a seta da lista fica embaixo, centrada (QSS)
                botao.setMinimumWidth(60)
                linha.addWidget(botao, 0, Qt.AlignmentFlag.AlignTop)
                pequenos = None
            else:
                botao.setIconSize(QSize(ESPACOS.icone_pequeno_px, ESPACOS.icone_pequeno_px))
                botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                if pequenos is None or n_pequenos == cap_coluna:
                    cap_coluna = capacidade[k_item]
                    container = QWidget()
                    pequenos = QGridLayout(container)
                    pequenos.setContentsMargins(0, 0, 0, 0)
                    pequenos.setSpacing(0)
                    linha.addWidget(container, 0, Qt.AlignmentFlag.AlignTop)
                    n_pequenos = 0
                pequenos.addWidget(botao, n_pequenos, 0, Qt.AlignmentFlag.AlignLeft)
                n_pequenos += 1
            self.botoes[item.id] = botao
        for item in grupo.itens:
            if not item.lista_de or item.lista_de not in self.botoes:
                continue
            dono = self.botoes[item.lista_de]
            menu = self.listas.get(item.lista_de)
            if menu is None:                   # o próprio dono é a primeira opção da lista
                menu = self.listas[item.lista_de] = QMenu(dono)
                menu.setObjectName(f"lista_{item.lista_de}")
                acao = menu.addAction(dono.icon(), dono.text().replace("\n", " "))
                acao.setData(item.lista_de)
                acao.triggered.connect(lambda _=False, i=item.lista_de: ao_acionar(i))
                dono.setMenu(menu)
                dono.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
                expandir_ao_passar.ligar(dono)          # J.25: a lista abre ao parar o mouse no botão
            acao = menu.addAction(icone(item.icone), item.rotulo)
            acao.setData(item.id)
            acao.triggered.connect(lambda _=False, i=item.id: ao_acionar(i))
            oculto = QToolButton(self)         # para a busca, os atalhos e o recolhimento acharem o comando
            oculto.setObjectName(item.id)
            oculto.setText(item.rotulo)
            oculto.setIcon(icone(item.icone))
            oculto.clicked.connect(lambda _=False, i=item.id: ao_acionar(i))
            oculto.hide()
            self.ocultos.add(item.id)
            self.botoes[item.id] = oculto
        coluna.addLayout(linha, 1)
        rodape = QHBoxLayout()
        rodape.setSpacing(0)
        rotulo = QLabel(grupo.nome)
        rotulo.setProperty("class", "rotuloGrupoRibbon")
        rotulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rodape.addWidget(rotulo, 1)
        if grupo.criterios and ao_pedir_criterios is not None:
            # ⚙ no canto do grupo (3.1.2): abre a Central filtrada nos critérios deste grupo
            self.lancador = QToolButton()
            self.lancador.setObjectName("lancadorCriterios")
            self.lancador.setIcon(icone("lancador"))     # canto com seta, como o lançador de caixa do Office
            self.lancador.setIconSize(QSize(10, 10))
            self.lancador.setAutoRaise(True)
            self.lancador.setToolTip(f"Critérios de {grupo.nome}")
            self.lancador.clicked.connect(lambda _=False: ao_pedir_criterios(grupo.nome, grupo.criterios))
            rodape.addWidget(self.lancador, 0, Qt.AlignmentFlag.AlignRight)
        coluna.addLayout(rodape)

    @property
    def recolhido(self) -> bool:
        return self.conteudo.isHidden()

    def recolher(self, sim: bool) -> None:
        self.conteudo.setVisible(not sim)
        self.recolhido_botao.setVisible(sim)

    def _da_lista(self, botao) -> bool:
        return any(a.data() == botao.objectName() for m in self.listas.values() for a in m.actions())

    def _montar_menu(self) -> None:
        self.menu_recolhido.clear()
        for botao in self.botoes.values():
            if botao.isHidden() and not self._da_lista(botao):   # comando de funcionalidade desligada
                continue
            acao = self.menu_recolhido.addAction(botao.icon(), botao.text().replace("\n", " "))
            acao.setEnabled(botao.isEnabled())
            acao.setCheckable(botao.isCheckable())
            acao.setChecked(botao.isChecked())
            acao.setToolTip(botao.toolTip())
            acao.triggered.connect(botao.click)

    def marcar_em_construcao(self, implementado: Callable[[str], bool], ocultar: bool = False,
                             disponivel: Callable[[str], bool] = lambda _i: True) -> None:
        """P.10: bloqueia os botões e as opções de lista cujo comando ainda não tem ação. Com `ocultar` (preferência
        «Ocultar comandos em construção», D-640 lote 4), eles somem do ribbon e o grupo sem nenhum some junto."""
        for id_, botao in self.botoes.items():
            dica = self.dica_original.setdefault(id_, botao.toolTip())
            pronto = implementado(id_)
            menu = self.listas.get(id_)
            if menu is not None:
                for acao in menu.actions():
                    ok = implementado(acao.data())
                    acao.setEnabled(ok)
                    texto = acao.text().removesuffix(" (em construção)")
                    acao.setText(texto if ok else f"{texto} (em construção)")
                pronto = pronto or any(implementado(a.data()) for a in menu.actions())
            botao.setEnabled(pronto)
            rotulo = self.rotulos.get(id_, dica)
            botao.setToolTip(dica if pronto else f"<b>{rotulo}</b><br>Comando ainda em construção")
            if id_ not in self.ocultos:
                botao.setVisible(disponivel(id_) and (pronto or not ocultar))
            if menu is not None and ocultar:
                for acao in menu.actions():
                    acao.setVisible(implementado(acao.data()))
            elif menu is not None:
                for acao in menu.actions():
                    acao.setVisible(True)
        algum = any(not b.isHidden() for i, b in self.botoes.items() if i not in self.ocultos)
        self.setVisible(algum)


class _LinhaSemAperto(QHBoxLayout):
    """Linha da página do ribbon que nunca espreme os grupos abaixo do mínimo: em tela estreita demais até para os
    grupos recolhidos, o que sobra fica além da borda direita, sem cortar rótulos."""

    def setGeometry(self, retangulo) -> None:  # noqa: N802 (nome do Qt)
        retangulo = QRect(retangulo)
        retangulo.setWidth(max(retangulo.width(), self.minimumSize().width()))
        super().setGeometry(retangulo)


ALTURA_RIBBON = 140   # D.2R: rótulos grandes em duas linhas (texto de 9 pt); AB.1: 130 → 140 com ícones de 32 px


def altura_ribbon() -> int:
    """IU.3: a altura cresce com o tamanho do texto das Configurações (rótulo em duas linhas, três botões pequenos
    empilhados e o nome do grupo); 9 pt é a altura de antes."""
    return ALTURA_RIBBON + 9 * max(TIPOGRAFIA.tamanho_base_pt - 9, 0)


class Ribbon(QTabWidget):
    """Abas da etapa atual mais a Ver (3.4). As páginas são montadas uma vez; trocar de etapa
    só troca quais estão à vista, de modo que `botoes` tem todos os comandos do ribbon."""
    comandoAcionado = Signal(str)
    criteriosPedidos = Signal(str, tuple)   # assunto (nome do grupo), chaves de critério

    def __init__(self, etapas: tuple[Etapa, ...] = ETAPAS, ver: AbaRibbon = ABA_VER,
                 contextuais: tuple[AbaContextual, ...] = CONTEXTUAIS) -> None:
        super().__init__()
        self.setObjectName("ribbon")
        self.setDocumentMode(True)
        self.botoes: dict[str, QToolButton] = {}
        self._grupos: list[_Grupo] = []      # todos os grupos montados, com as cópias das abas contextuais
        self.implementado: Callable[[str], bool] = lambda _i: True   # P.10: troca a janela pelo registro
        self.ocultar_em_construcao = False      # D-640, lote 4: preferência do usuário
        self.lancadores: dict[tuple[str, str], QToolButton] = {}   # (aba, grupo) → ⚙
        self._etapas = {e.numero: e for e in etapas}
        # chave pela própria aba: nomes podem repetir em etapas diferentes (Pilares no Modelo e no
        # Dimensionamento, D.2L)
        self._paginas: dict[AbaRibbon, QWidget] = {}
        for aba in [a for e in etapas for a in e.abas] + [ver]:
            self._paginas[aba] = self._pagina(aba)
        self._contextuais = {c.tipo: (c, self._pagina(AbaRibbon(c.nome, c.grupos))) for c in contextuais}
        self._ver = ver
        self.etapa_atual = 0
        self.contexto_atual: str | None = None
        self._aba_antes_do_contexto = 0
        self.ligadas: set[str] | None = None   # None: sem projeto, tudo à vista
        self._funcionalidade_do_botao = {i.id: i.funcionalidade for e in etapas for a in e.abas
                                         for g in a.grupos for i in g.itens if i.funcionalidade}
        self.setFixedHeight(altura_ribbon())
        # Ribbon minimizado (D.2R): só a linha de abas; duplo clique numa aba (ou Ctrl+F1) alterna.
        # Uma aba contextual abre o painel enquanto estiver à vista, como no Revit.
        self.minimizado = False
        self.tabBarDoubleClicked.connect(lambda _i: self.minimizar(not self.minimizado))
        self.currentChanged.connect(lambda _i: self.ajustar_grupos())
        self.mostrar_etapa(etapas[0].numero)

    def ancora(self, chave: str) -> QToolButton:
        """Botão à vista para posicionar o menu de um comando: o próprio botão ou, com o grupo recolhido, o botão do
        grupo."""
        botao = self.botoes[chave]
        grupo = botao.parent()
        while grupo is not None and not isinstance(grupo, _Grupo):
            grupo = grupo.parent()
        return grupo.recolhido_botao if grupo is not None and grupo.recolhido else botao

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        # só a largura decide o recolhimento (a altura é fixa); um resize sem mudança de largura, vindo do próprio
        # recolhimento, não pode disparar outro ajuste (evita ciclo de layout)
        if evento.size().width() != evento.oldSize().width():
            self.ajustar_grupos()

    def showEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().showEvent(evento)
        # IU.6 (28/11/2026): o ajuste feito antes de a janela aparecer mede o layout ainda sem tamanho e recolhia
        # todos os grupos na tela inicial; ao aparecer, mede de novo com a largura real
        QTimer.singleShot(0, self.ajustar_grupos)

    def ajustar_grupos(self, largura: int | None = None) -> None:
        """Recolhe grupos da direita para a esquerda até a aba atual caber na largura (nenhum rótulo cortado)."""
        pagina = self.currentWidget()
        if pagina is None or getattr(self, "_ajustando", False):
            return
        self._ajustando = True
        try:
            self._ajustar_grupos(pagina, self.width() if largura is None else largura)
        finally:
            self._ajustando = False

    def _ajustar_grupos(self, pagina: QWidget, largura: int) -> None:
        grupos = pagina.findChildren(_Grupo)
        # largura somada à mão: o sizeHint da página só se atualiza depois do próximo ciclo de layout
        for g in grupos:   # botão recolhido nunca mostrado ainda não tem a fonte da folha de estilo
            g.recolhido_botao.ensurePolished()
            for w in g.findChildren(QWidget):
                w.ensurePolished()
        larguras = {g: [g.conteudo.sizeHint().width(), g.recolhido_botao.sizeHint().width()] for g in grupos}
        layout = pagina.layout()
        margens = layout.contentsMargins()
        itens = [layout.itemAt(k) for k in range(layout.count())]
        widgets = [i.widget() for i in itens if i.widget() is not None]
        fixo = (margens.left() + margens.right() + layout.spacing() * max(len(widgets) - 1, 0)
                + sum(w.sizeHint().width() for w in widgets if not isinstance(w, _Grupo)))
        recolher = set()
        total = fixo + sum(w for w, _ in larguras.values())
        for g in reversed(grupos):
            if total <= largura:
                break
            recolher.add(g)
            total += larguras[g][1] - larguras[g][0]
        for g in grupos:
            g.recolher(g in recolher)
        # conferência com o layout de verdade (fontes e estilos da plataforma): se ainda não cabe, recolhe mais um
        for g in reversed(grupos):
            layout.invalidate()
            layout.activate()
            if pagina.sizeHint().width() <= largura:
                break
            g.recolher(True)

    def minimizar(self, sim: bool) -> None:
        self.minimizado = bool(sim)
        self._ajustar_altura()

    def _ajustar_altura(self) -> None:
        recolhido = self.minimizado and self.contexto_atual is None
        self.setFixedHeight(self.tabBar().sizeHint().height() if recolhido else altura_ribbon())

    def _pagina(self, aba: AbaRibbon) -> QWidget:
        pagina = QWidget()
        pagina.setObjectName("paginaRibbon")
        # a página não impõe largura mínima à janela: os grupos é que recolhem quando falta espaço
        pagina.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        pagina.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        linha = _LinhaSemAperto(pagina)
        linha.setContentsMargins(4, 4, 4, 2)
        linha.setSpacing(4)
        tamanhos = tamanhos_na_tela(aba)
        for i, grupo in enumerate(aba.grupos):
            if i:
                separador = QFrame()
                separador.setFrameShape(QFrame.Shape.VLine)
                separador.setObjectName("separadorGrupoRibbon")    # cor pelo tema (QSS), também no escuro
                separador.setProperty("grupo_seguinte", grupo.nome)
                linha.addWidget(separador)
            widget = _Grupo(grupo, self.comandoAcionado.emit, self.criteriosPedidos.emit, tamanhos[i])
            widget.separador = separador if i else None
            self._grupos.append(widget)
            for id_, botao in widget.botoes.items():
                # o botão da aba fixa vale como "o" botão do comando; as cópias das abas contextuais são caminhos
                self.botoes.setdefault(id_, botao)
            if widget.lancador is not None:
                self.lancadores[(aba.nome, grupo.nome)] = widget.lancador
            linha.addWidget(widget)
        linha.addStretch(1)
        return pagina

    def disponivel(self, funcionalidade: str) -> bool:
        return not funcionalidade or self.ligadas is None or funcionalidade in self.ligadas

    def marcar_em_construcao(self, implementado: Callable[[str], bool] | None = None) -> None:
        """P.10 (pedido do Eng. Rodrigo, 13/11/2026): botão de comando ainda em construção fica bloqueado para clique,
        com a dica «em construção». Vale para os botões, as opções das listas e as cópias das abas contextuais. Um
        botão dono de lista fica clicável se alguma opção da lista já funciona; a opção dele, no menu, é que bloqueia."""
        if implementado is not None:
            self.implementado = implementado
        disponivel = lambda id_: self.disponivel(self._funcionalidade_do_botao.get(id_, ""))  # noqa: E731
        for grupo in self._grupos:
            grupo.marcar_em_construcao(self.implementado, self.ocultar_em_construcao, disponivel)
            if grupo.separador is not None:
                grupo.separador.setVisible(not grupo.isHidden())

    def definir_ocultar_em_construcao(self, sim: bool) -> None:
        self.ocultar_em_construcao = bool(sim)
        self.marcar_em_construcao()
        self.ajustar_grupos()

    def definir_dicas(self, dicas: dict[str, str]) -> None:
        """Dicas ricas dos botões e das opções das listas (nome, atalho, o que faz, onde mora), por id de comando."""
        for grupo in self._grupos:
            for id_ in grupo.botoes:
                if id_ in dicas:
                    grupo.dica_original[id_] = dicas[id_]
            for menu in grupo.listas.values():
                menu.setToolTipsVisible(True)
                for acao in menu.actions():
                    if acao.data() in dicas:
                        acao.setToolTip(dicas[acao.data()])
        self.marcar_em_construcao()

    def aplicar_funcionalidades(self, ligadas: set[str] | None) -> None:
        """Esconde abas e botões de funcionalidades desligadas (3.12); None mostra tudo."""
        self.ligadas = None if ligadas is None else set(ligadas)
        for id_, funcionalidade in self._funcionalidade_do_botao.items():
            self.botoes[id_].setVisible(self.disponivel(funcionalidade))
        self.marcar_em_construcao()             # grupos sem botão à vista somem; em construção segue a preferência
        if self.etapa_atual:
            aba = self.tabText(self.currentIndex())
            numero, self.etapa_atual = self.etapa_atual, 0
            self.mostrar_etapa(numero)
            nomes = self.nomes_das_abas()
            if aba in nomes:
                self.setCurrentIndex(nomes.index(aba))

    def mostrar_etapa(self, numero: int) -> None:
        if numero == self.etapa_atual:
            return
        etapa_ = self._etapas[numero]
        self.blockSignals(True)
        while self.count():
            self.removeTab(0)   # a página continua viva; só sai de vista
        for aba in etapa_.abas + (self._ver,):
            if self.disponivel(aba.funcionalidade):
                self.addTab(self._paginas[aba], aba.nome)
        self.setCurrentIndex(0)
        self.etapa_atual = numero
        contexto, self.contexto_atual = self.contexto_atual, None
        self._aba_antes_do_contexto = 0
        # a seleção continua e a aba contextual também, mas a etapa abre na primeira aba dela (IU.1, 28/11/2026):
        # antes, com o edifício selecionado, toda etapa abria em «Modificar | Edifício», escondendo os comandos
        self.mostrar_contexto(contexto, ativar=False)
        self.blockSignals(False)
        self.currentChanged.emit(self.currentIndex())

    # --- aba contextual (3.5) --------------------------------------------------------------
    @staticmethod
    def rotulo_contextual(nome: str) -> str:
        return f"Modificar | {nome}"

    def mostrar_contexto(self, tipo: str | None, ativar: bool | None = None) -> None:
        """Mostra a aba `Modificar | <tipo>` à direita; `None` tira a aba e volta à aba em que o usuário estava.

        A aba vai à frente só com `ativar` (padrão: os tipos fora de `CONTEXTO_SEM_FRENTE`: elementos e comandos de
        colocar). Edifício, pavimento, material e seção aparecem à direita sem tirar a aba da etapa (IU.1)."""
        if tipo is not None and tipo not in self._contextuais:
            tipo = None
        if tipo == self.contexto_atual:
            return
        if self.contexto_atual is not None:
            self.removeTab(self.count() - 1)
            self.setCurrentIndex(min(self._aba_antes_do_contexto, self.count() - 1))
        self.contexto_atual = tipo
        self._ajustar_altura()
        if tipo is None:
            return
        contextual, pagina = self._contextuais[tipo]
        self._aba_antes_do_contexto = self.currentIndex()
        indice = self.addTab(pagina, self.rotulo_contextual(contextual.nome))
        # IU.6: petroleo_aba (o tom do sublinhado da aba ativa), que no tema escuro é claro o bastante para ler
        self.tabBar().setTabTextColor(indice, QColor(CORES.petroleo_aba))
        if ativar is None:
            ativar = tipo not in CONTEXTO_SEM_FRENTE
        if ativar:
            self.setCurrentIndex(indice)

    def nomes_das_abas(self) -> list[str]:
        return [self.tabText(i) for i in range(self.count())]
