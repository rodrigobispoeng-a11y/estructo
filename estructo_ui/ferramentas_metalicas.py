"""Os comandos que dependem do tipo de estrutura do edifício de trabalho. Sem Qt.

Regra geral do Eng. Rodrigo (01/01/2027, D-4610): ferramenta de estrutura metálica só no edifício metálico (`SO_NO_METALICO`) e
de pré-moldado só no pré-moldado (`SO_NO_PRE_MOLDADO`); no misto, todas (D-4611). Comando novo de uma das duas áreas entra na lista dela.
As calculadoras avulsas das duas áreas ficam livres em qualquer edifício e sem projeto (decisão dele, na mesma data), menos a de vento,
que já era só do metálico (VN.1).

O que sai da ribbon no edifício metálico (MET.20a, pedido de 25/12/2026: «apenas ferramentas de estruturas metálicas ficam
habilitadas»):

Ficam o lançamento de barras, as lajes (que recebem e distribuem a carga), as cargas, a cobertura, as fundações de
concreto e a documentação (D-3070). Comando novo aparece no edifício metálico até ser posto aqui.
"""
from __future__ import annotations

from estructo.modelo.pre_moldado import e_metalico, e_misto, e_pre_moldado

FORA_IDS = frozenset({
    # Modelo: consolos, ligações do concreto, escada, enchimentos e capitéis
    "vigas.furos", "vigas.consolo", "vigas.familias_consolo", "vigas.ligacao_9062",
    "lajes.furo_capa", "lajes.escada", "lajes.rampa", "lajes.enchimentos", "lajes.catalogo_vigotas",
    "lajes.distribuir_nervuras", "lajes.inserir_cubeta", "lajes.vigotas_justapostas", "lajes.apagar_enchimentos",
    "lajes.capiteis", "lajes.capitel_poligonal", "lajes.nervuras", "lajes.copiar_nervuras",
    # Análise e armaduras
    "analise.nlfg", "armaduras.escada",
    # Calculadoras de elementos de concreto (as de fundação e contenção ficam)
    "calculadora.viga", "calculadora.pilar", "calculadora.secao_obliqua", "calculadora.laje", "calculadora.furo_viga",
    "calculadora.consolo", "calculadora.puncao", "calculadora.escada",
    "calculadora.escada_especial", "calculadora.reservatorio", "calculadora.viga_protendida",
    "calculadora.laje_protendida",
    # TQS: a ponte só conhece barra de concreto (MET.21); importar uma obra cria outro edifício e fica
    "bim.conferir_tqs", "bim.levar_tqs_editor", "bim.promover_tqs", "bim.enviar_tqs", "bim.trazer_tqs",
    "bim.atualizar_original_tqs", "bim.conferir_montagem_tqs", "bim.comparar_tqs",
})
FORA_PREFIXOS = ("dimensionamento.vigas.", "dimensionamento.pilares.", "dimensionamento.lajes.",
                 "dimensionamento.outros.", "dimensionamento.protensao.", "protensao.", "protensao_isolada.", "piscinas.")

SO_NO_METALICO = frozenset({"metalica.biblioteca_ligacoes",
                            "metalica.vista_trabalho", "metalica.nos_e_barras", "metalica.otimizar_perfis", "metalica.tirante", "metalica.tesoura", "metalica.tercas",
                            "metalica.contraventamento_cobertura", "metalica.contraventamento", "metalica.pilar_trelicado", "metalica.correntes",
                            "metalica.fechamento", "metalica.maos_francesas", "metalica.escada", "metalica.escada_lu", "metalica.escada_central", "metalica.guarda_corpo", "metalica.piso",
                            "metalica.escada_marinheiro", "metalica.escada_helicoidal", "metalica.soldar", "metalica.separar", "metalica.ligacoes",
                            "metalica.ligacoes_categoria",
                            "metalica.pecas_conjuntos", "metalica.numerar", "metalica.listas", "metalica.conferir_modelo", "metalica.exportar_cnc", "metalica.selecionar_conjunto",
                            "metalica.isolar_conjunto", "metalica.ocultar_conjunto", "metalica.reexibir_pecas", "metalica.vistas_desenho", "metalica.detalhar_selecao",
                            "metalica.ligacoes_projeto", "metalica.importar_ligacoes",
                            "metalica.posicao", "metalica.curvar", "metalica.carga_no", "metalica.carga_barra", "metalica.carga_plano",
                             "metalica.editar_carga", "metalica.tabela_cargas",
                            "metalica.abertura", "metalica.telhas", "metalica.calha", "metalica.rufo", "metalica.telhas_parede", "metalica.steel_deck",
                            "metalica.lista_chapas", "metalica.laje_mista",      # MET.20h, AS.9a e AS.9s
                            "metalica.agrupar", "metalica.desagrupar", "calculadora.vento",
                            "projeto.perfis_e_materiais"})      # MET.20c, 20d, 20e, 20g, 21b, 21h, 22, 25, 26, 28, 29, 32, 35, AS.1, AS.4c e VN.1

SO_NO_PRE_MOLDADO = frozenset({"premoldado.etapas", "vigas.ligacao_9062",
                               "lajes.alveolar", "lajes.pi", "lajes.painel_no_elemento", "lajes.recortar_painel", "lajes.ajustar_ponta",
                               "lajes.retirar_ajustes"})

# janelas não modais da metálica, pelo `objectName`: fecham se o edifício delas muda de tipo
JANELAS_DA_METALICA = frozenset({"janelaPecasEConjuntos", "janelaListasDoAco", "janelaExportarCNC"})


def fora(ids) -> frozenset[str]:
    """Dos comandos `ids`, os que saem no edifício metálico."""
    return frozenset(i for i in ids if i in FORA_IDS or i.startswith(FORA_PREFIXOS))



def fora_do_edificio(edificio, ids) -> frozenset[str]:
    """Dos comandos `ids`, os que o tipo de estrutura de `edificio` deixa indisponíveis. None: nenhum edifício, e as duas áreas ficam
    indisponíveis."""
    if edificio is not None and e_misto(edificio):                 # «Deixe tudo liberado nesse caso» (02/01/2027)
        return frozenset()
    if edificio is not None and e_metalico(edificio):
        return fora(ids) | SO_NO_PRE_MOLDADO
    if edificio is not None and e_pre_moldado(edificio):
        return SO_NO_METALICO
    return SO_NO_METALICO | SO_NO_PRE_MOLDADO


def motivo(id_comando: str) -> str:
    """Por que o comando não está à vista."""
    if id_comando in SO_NO_PRE_MOLDADO:
        return "só no edifício pré-moldado"
    return "só no edifício metálico" if id_comando in SO_NO_METALICO else "fora do edifício metálico"
