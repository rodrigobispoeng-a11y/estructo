"""Critérios do catálogo: Escadas.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio, _B_ESC, _ESCADAS

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    # K.10j (pedido do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá): conforto da escada. O lançamento escolhe o número de
    # degraus que atende a estas faixas; fora delas, aviso. Blondel 2e + p de 63 a 65 cm (decisão da D-116); espelho e
    # piso pela NBR 9050:2020, item 6.8.2 (faixas como padrão; o código de obras local pode pedir outras).
    DefinicaoCriterio("escadas_blondel_min", "Escadas: conforto 2e + p mínimo", "Escadas", 0.63, 0.55, 0.70,
                      "comprimento", "Blondel; D-116 (decisão de 12/11/2026)", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_blondel_max", "Escadas: conforto 2e + p máximo", "Escadas", 0.65, 0.55, 0.70,
                      "comprimento", "Blondel; D-116 (decisão de 12/11/2026)", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_espelho_min", "Escadas: espelho mínimo", "Escadas", 0.16, 0.10, 0.25,
                      "dimensao_secao", "NBR 9050:2020, 6.8.2", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_espelho_max", "Escadas: espelho máximo", "Escadas", 0.18, 0.10, 0.25,
                      "dimensao_secao", "NBR 9050:2020, 6.8.2", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_piso_min", "Escadas: piso mínimo", "Escadas", 0.28, 0.20, 0.40,
                      "dimensao_secao", "NBR 9050:2020, 6.8.2", _B_ESC, _ESCADAS),
    DefinicaoCriterio("escadas_piso_max", "Escadas: piso máximo", "Escadas", 0.32, 0.20, 0.40,
                      "dimensao_secao", "NBR 9050:2020, 6.8.2", _B_ESC, _ESCADAS),
    # K.10l (pedido de 13/11/2026 14h32 Cuiabá): a pisada do lançamento é sempre múltipla deste módulo; a sobra da
    # linha de subida vai para a primeira ou a última pisada
    DefinicaoCriterio("escadas_modulo_piso", "Escadas: módulo da pisada", "Escadas", 0.05, 0.005, 0.10,
                      "dimensao_secao", "decisão do Eng. Rodrigo de 13/11/2026 (K.10l)", _B_ESC, _ESCADAS),
    # K.9d4 (D-2801): escadas em L, em U e helicoidais lançadas no modelo
    DefinicaoCriterio("escadas_empuxo_no_portico", "Escadas em L, em U, helicoidais e com patamar solto: empuxo no pórtico",
                      "Escadas", "Sim", 0.0, 0.0, "adimensional",
                      "Equilíbrio da escada com os apoios indeslocáveis (D-2801, D-3006); não: só a reação vertical e os momentos",
                      ("escritório", "edifício"), ("análise global (esforços)", "dimensionamento de vigas",
                                                   "dimensionamento de pilares", "dimensionamento de sapatas"),
                      tipo="escolha", opcoes=("Sim", "Não")),
    # VI.10e3 (D-2912): a ponta da rampa sobre viga fictícia
    DefinicaoCriterio("rampa_carga_do_pe", "Rampa de escada: levar a carga do pé ao pavimento de baixo",
                      "Escadas", "Sim", 0.0, 0.0, "adimensional",
                      "Equilíbrio, como os lances de escada (D-2912, D-114); não: a carga do pé fica fora do modelo, como o TQS",
                      ("escritório", "edifício"), ("análise global (esforços)", "dimensionamento de vigas",
                                                   "dimensionamento de lajes", "dimensionamento de pilares",
                                                   "dimensionamento de sapatas"),
                      tipo="escolha", opcoes=("Sim", "Não")),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    **{c: ("Escadas",) for c in ("escadas_blondel_min", "escadas_blondel_max", "escadas_espelho_min",
                                 "escadas_espelho_max", "escadas_piso_min", "escadas_piso_max",
                                 "escadas_modulo_piso", "escadas_empuxo_no_portico", "rampa_carga_do_pe")},   # K.10j, K.10l, K.9d4, VI.10e3
}
