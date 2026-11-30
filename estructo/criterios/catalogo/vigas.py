"""Critérios do catálogo: Vigas: detalhamento e protensão.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio, _TODOS

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    # D-379 (rodada R1 da ponte TQS × Estructo, 29/11/2026): origem dos esforços de dimensionamento das vigas, como o TQS
    # («transferir esforços do pórtico para as vigas»); a flecha continua pela grelha (D-287)
    DefinicaoCriterio("vigas_esforcos", "Vigas: esforços de dimensionamento (ELU)", "Vigas: dimensionamento",
                      "Pórtico espacial", 0.0, 0.0, "adimensional",
                      "TQS: esforços do pórtico espacial transferidos às vigas (frameBeamsTrnsf = 1); R1 da ponte, V5 do "
                      "Tipo: VGESFS = pórtico, grelha só nas flechas (D-379, D-373 «manter como o TQS»)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="escolha",
                      opcoes=("Pórtico espacial", "Envoltória da grelha e do pórtico", "Grelha do pavimento")),
    # pedido do Eng. Rodrigo (18/11/2026): as linhas dos estribos também dentro da viga (gabarito), em cinza claro; cor
    # e estilo de linha nos critérios de pranchas (saída da folha)
    DefinicaoCriterio("vigas_estribos_no_gabarito",
                      "Vigas: mostrar as linhas dos estribos dentro da viga (gabarito)", "Vigas: detalhamento", False,
                      0.0, 0.0, "adimensional", "critério de desenho (Eng. Rodrigo, 18/11/2026)", _TODOS,
                      ("detalhamento de armaduras",), tipo="sim/não"),
    # D-932 (28/11/2026): furo de passagem sugerido pela interferência tubo × viga = tubo + esta folga
    DefinicaoCriterio("vigas_folga_furo_passagem", "Vigas: folga do furo de passagem sobre o diâmetro do tubo",
                      "Vigas: detalhamento", 0.05, 0.0, 0.30, "comprimento",
                      "critério do escritório (hipótese D-932, 28/11/2026: bainha e montagem)",
                      ("escritório", "edifício"), ("detalhamento de armaduras",)),
    # W.6 (Eng. Rodrigo, 23/11/2026): a tabela de protensão da prancha (D-533)
    DefinicaoCriterio("protensao_ponta_protensao", "Protensão: ponta para protensão em cada ponta ativa",
                      "Vigas: protensão", 0.90, 0.0, 3.0, "comprimento",
                      "critério do escritório (Eng. Rodrigo, 23/11/2026; D-533)", ("escritório", "edifício"),
                      ("detalhamento de armaduras",)),
    DefinicaoCriterio("protensao_massa_cordoalha", "Protensão: massa linear da monocordoalha Ø12,7 (kgf/m)",
                      "Vigas: protensão", 0.890, 0.5, 2.0, "adimensional",
                      "critério do escritório (Eng. Rodrigo, 23/11/2026; D-533): engraxada e plastificada",
                      ("escritório", "edifício"), ("detalhamento de armaduras",)),
    # W (Eng. Rodrigo, 23/11/2026): parâmetros do cálculo da viga protendida (os campos do VigaCalc) na Central;
    # padrões = os do app (`protensao.processamento.parametros_da_viga`)
    *(DefinicaoCriterio(f"protensao_{k}", f"Protensão: {rot}", "Vigas: protensão", pad, lo, hi, g, item, _TODOS,
                        ("dimensionamento de vigas", "detalhamento de armaduras"))
      for k, rot, pad, lo, hi, g, item in (
          ("beta", "fração da carga permanente balanceada (β)", 0.80, 0.3, 1.2, "adimensional",
           "carga balanceada (Lin & Burns); padrão do VigaCalc"),
          ("a_inf", "distância mínima do cabo médio ao fundo (cm)", 4.0, 2.0, 20.0, "adimensional",
           "7.4.7.6; padrão do VigaCalc"),
          ("a_sup", "distância mínima do cabo médio ao topo (cm)", 4.0, 2.0, 20.0, "adimensional",
           "7.4.7.6; padrão do VigaCalc"),
          ("inflexao", "contracurva sobre os apoios internos (fração do vão)", 0.10, 0.0, 0.3, "adimensional",
           "traçado parabólico (Naaman); padrão do VigaCalc"),
          ("fckj", "fckj no ato da protensão (MPa)", 25.0, 15.0, 90.0, "adimensional", "17.2.4.3.2"),
          ("t0", "idade do concreto na protensão (dias)", 7.0, 1.0, 60.0, "adimensional", "8.2.11, 9.6.3.4"),
          ("umidade", "umidade relativa do ambiente (%)", 75.0, 40.0, 90.0, "adimensional", "8.2.11, tabela 8.2"),
          ("encunhamento", "acomodação das cunhas (mm)", 6.0, 0.0, 15.0, "adimensional", "9.6.3.3.2.3"),
          ("mu", "coeficiente de atrito μ (cordoalha engraxada)", 0.05, 0.0, 0.5, "adimensional",
           "9.6.3.3.2.2"),
          ("frac_g_ato", "fração da carga permanente no ato", 0.70, 0.0, 1.0, "adimensional",
           "17.2.4.3.2 (hipótese do VigaCalc; mínimo = peso próprio)"),
          ("comp_servico", "limite de compressão em serviço (fração de fck)", 0.60, 0.3, 0.7, "adimensional",
           "17.2.4.3 (hipótese do VigaCalc)"),
          ("reto_face", "trecho reto do cabo junto às ancoragens, da face", 0.50, 0.0, 2.0, "comprimento",
           "D69 do VigaCalc"),
          ("frac_fptk", "tensão na saída do macaco σpi (fração de fptk; limitada ao máximo da norma)", 0.70, 0.5,
           0.8, "adimensional", "9.6.1.2.1 (escritório: 0,70·fptk, alongamento de 6,5 a 6,7 mm/m; 23/11/2026)"),
      )),
    DefinicaoCriterio("protensao_ativa", "Protensão: ponta de protensão (ativa)", "Vigas: protensão", "Inicial",
                      0.0, 0.0, "adimensional", "padrão do VigaCalc", _TODOS,
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Inicial", "Final", "Ambas")),
    DefinicaoCriterio("protensao_nivel", "Protensão: nível de protensão", "Vigas: protensão", "Pela CAA",
                      0.0, 0.0, "adimensional", "tabela 13.4", _TODOS, ("dimensionamento de vigas",), tipo="escolha",
                      opcoes=("Pela CAA", "1", "2", "3")),
    # fretagem atrás das placas de ancoragem (Eng. Rodrigo, 27/11/2026; `protensao.fretagem`, D-536)
    *(DefinicaoCriterio(f"protensao_fretagem_{k}", f"Protensão: fretagem, {rot}", "Vigas: protensão", pad, lo, hi,
                        "adimensional", item, _TODOS, ("dimensionamento de vigas", "detalhamento de armaduras"))
      for k, rot, pad, lo, hi, item in (
          ("phi", "bitola do grampo U e das transversais (mm)", 10.0, 5.0, 16.0,
           "21.2.3; detalhe genérico das ancoragens do escritório: Ø10 (Eng. Rodrigo, 27/11/2026; D-536)"),
          ("gama_p", "coeficiente γp sobre a força no macaco", 1.2, 1.0, 1.5,
           "21.2.3 e tabela 11.1 (protensão desfavorável); hipótese conservadora (D-536)"),
          ("min", "mínimo de grampos U por direção em cada placa", 2.0, 1.0, 6.0, "construtivo (D-536)"),
      )),
    # D-522 (Eng. Rodrigo, 23/11/2026): abertura para a agulha do vibrador no arranjo da seção, só na face de cima
    DefinicaoCriterio("vigas_diametro_vibrador",
                      "Vigas: diâmetro da agulha do vibrador (abertura livre entre as barras da face de cima)",
                      "Vigas: detalhamento", 45.0, 0.0, 100.0, "comprimento_armadura",
                      "18.3.2.2 (vibração); valor do escritório (Eng. Rodrigo, 23/11/2026, D-540); 0 = sem abertura",
                      _TODOS, ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_vibrador_todas_as_faces",
                      "Vigas: abertura do vibrador também na face de baixo", "Vigas: detalhamento", False,
                      0.0, 0.0, "adimensional", "D-540 (padrão: só a face de cima, por onde a agulha entra)", _TODOS,
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="sim/não"),
    # D-1030 (comparação de aço com o TQS, 29/11/2026): a bitola das barras de flexão escolhida em cada vão e apoio
    DefinicaoCriterio("vigas_bitolas_flexao",
                      "Vigas: bitolas das barras de flexão (cada vão e apoio usa a de menor área que resiste)",
                      "Vigas: detalhamento", (10.0, 12.5, 16.0, 20.0, 25.0), 0.0, 0.0, "adimensional",
                      "TQS (docs.tqs.com.br id 3761; RELGER do edifício de teste: ø10 a ø16 pela As do trecho, "
                      "mínimo de 2 barras); D-1030", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="lista",
                      opcoes=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0)),
    DefinicaoCriterio("vigas_bitola_flexao_modo",
                      "Vigas: escolha da bitola das barras de flexão", "Vigas: detalhamento",
                      "Menor área por seção (TQS)", 0.0, 0.0, "adimensional",
                      "D-1030: «Ø16 em todas» era o comportamento até 29/11/2026", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Menor área por seção (TQS)", "Ø16 em todas")),
    DefinicaoCriterio("vigas_flexao_folga_menos_barras",
                      "Vigas: área a mais aceita para usar menos barras de bitola maior (fração da menor área)",
                      "Vigas: detalhamento", 0.10, 0.0, 0.50, "adimensional",
                      "HIPÓTESE da D-1030 (RELGER do edifício de teste: 2 ø12,5 no lugar de 3 ø10, 2 ø16 no de 3 ø12,5)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_flexao_max_barras",
                      "Vigas: barras de flexão por face, no máximo, antes de subir a bitola (0 = sem limite)",
                      "Vigas: detalhamento", 4.0, 0.0, 20.0, "adimensional",
                      "HIPÓTESE da D-1030 (critérios do TQS do edifício de teste: 4 barras nas vigas de 15 cm)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras")),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    "vigas_estribos_no_gabarito": ("Vigas",),
    "protensao_ponta_protensao": ("Vigas", "Armações"),
    **{f"protensao_{k}": ("Vigas",) for k in ("beta", "a_inf", "a_sup", "inflexao", "fckj", "t0", "umidade",
                                               "encunhamento", "mu", "frac_g_ato", "comp_servico", "reto_face",
                                               "ativa", "nivel", "frac_fptk",
                                               "fretagem_phi", "fretagem_gama_p", "fretagem_min")},
    "protensao_massa_cordoalha": ("Vigas", "Armações"),
    "vigas_diametro_vibrador": ("Vigas",),
    "vigas_vibrador_todas_as_faces": ("Vigas",),
    "vigas_bitolas_flexao": ("Vigas", "Armações"),
    "vigas_bitola_flexao_modo": ("Vigas", "Armações"),
    "vigas_flexao_max_barras": ("Vigas", "Armações"),
    "vigas_flexao_folga_menos_barras": ("Vigas", "Armações"),
}
