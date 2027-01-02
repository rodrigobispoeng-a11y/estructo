"""Critérios do catálogo: Análise: análise global, pórtico espacial e modelo de grelha.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import _B_ESC, _GLOBAL, _GRELHA, DefinicaoCriterio

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("analise_divisoes_barra", "Estações por barra nos esforços e envoltórias", "Análise global",
                      10.0, 1.0, 100.0, "adimensional", "opção de modelo (S.4a; vigas pediram 10)", ("escritório", "edifício"),
                      _GLOBAL),
    DefinicaoCriterio("analise_deslocamento_absurdo", "Aviso na Central: laje ou viga que desce mais que isto só com o peso "
                      "próprio, em relação ao ponto dela que menos desce (0 = sem aviso)", "Análise global", 0.05, 0.0, 1.0,
                      "comprimento", "opção de modelo (D-2911)", ("escritório", "edifício"), _GLOBAL),
    # S.4c: grelha com a rigidez fissurada (Branson); armadura sem detalhamento (hipótese conservadora, D-189)
    DefinicaoCriterio("grelha_nl_taxa_minima", "Grelha não linear: taxa de armadura das vigas sem detalhamento (face tracionada)",
                      "Análise global", 0.0015, 0.0005, 0.05, "adimensional", "17.3.5.2.1 (mínimo absoluto); D-189",
                      ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("grelha_nl_taxa_minima_lajes", "Grelha não linear: taxa de armadura das lajes sem detalhamento",
                      "Análise global", 0.001, 0.0005, 0.05, "adimensional", "19.3.3.2 (0,67·0,15 %); D-189",
                      ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("grelha_nl_distancia_armadura", "Grelha não linear: CG da armadura à face, sem detalhamento",
                      "Análise global", 0.04, 0.01, 0.20, "comprimento", "D-189", ("escritório", "edifício"), _GRELHA),
    # L.6c (D-821): método da grelha não linear das flechas e etapas do carregamento incremental
    DefinicaoCriterio("grelha_nl_metodo", "Grelha não linear: método da iteração da rigidez de Branson", "Análise global",
                      "Incrementos como o TQS", 0.0, 0.0, "adimensional",
                      "D-2605 (incrementos do TQS, seção homogeneizada); D-821 (incremental com relaxação de Aitken); D-404 "
                      "(secante com fissuração irreversível no ciclo)",
                      ("escritório", "edifício"), _GRELHA, tipo="escolha",
                      opcoes=("Incrementos como o TQS", "Incremental com relaxação", "Secante (D-404)")),
    DefinicaoCriterio("grelha_nl_incrementos", "Grelha não linear como o TQS: número total de incrementos de carga",
                      "Análise global", 12.0, 1.0, 100.0, "adimensional", "D-2605 (GRELHANL, NINC)", ("escritório", "edifício"),
                      _GRELHA),
    DefinicaoCriterio("grelha_nl_incrementos_imediata", "Grelha não linear como o TQS: incrementos da permanente imediata",
                      "Análise global", 5.0, 0.0, 100.0, "adimensional", "D-2605 (GRELHANL, NINC1)",
                      ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("grelha_nl_incrementos_permanentes", "Grelha não linear como o TQS: incrementos das demais permanentes",
                      "Análise global", 5.0, 0.0, 100.0, "adimensional", "D-2605 (GRELHANL, NINC2)",
                      ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("grelha_nl_distancia_armadura_lajes", "Grelha não linear como o TQS: CG da armadura à face nas lajes",
                      "Análise global", 0.025, 0.01, 0.20, "comprimento", "D-2605 (GRELHANL, DLLAJE)",
                      ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("grelha_nl_laje_protendida", "Grelha não linear como o TQS: laje com protensão (RPU)", "Análise global",
                      "Sem fissurar, como o TQS", 0.0, 0.0, "adimensional",
                      "D-2630 (o TQS usa a inércia bruta também acima do momento de fissuração)",
                      ("escritório", "edifício"), _GRELHA, tipo="escolha",
                      opcoes=("Sem fissurar, como o TQS", "Fissurar com a armadura passiva")),
    DefinicaoCriterio("grelha_nl_etapas", "Grelha não linear: etapas do carregamento incremental", "Análise global",
                      1.0, 1.0, 20.0, "adimensional", "D-821 (com carga proporcional a flecha não muda com as etapas)",
                      ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("grelha_nl_escopo", "Grelha não linear: flechas das vigas numa grelha só por pavimento",
                      "Análise global", "Uma grelha por pavimento", 0.0, 0.0, "adimensional",
                      "D-825 (como o TQS: aço real de todas as vigas); D-287 (uma por viga, taxa mínima nas outras)",
                      ("escritório", "edifício"), _GRELHA, tipo="escolha",
                      opcoes=("Uma grelha por pavimento", "Uma grelha por viga (D-287)")),
    # PG.12 (pedido do Eng. Rodrigo, 29/11/2026: «algumas coisas poderiam ser opcionais, por exemplo: grelha não
    # linear»): desligar as flechas das vigas no processamento global para um cálculo mais rápido de estudo
    DefinicaoCriterio("grelha_nl_flechas", "Grelha não linear: flechas das vigas no processamento global",
                      "Análise global", "Calcular", 0.0, 0.0, "adimensional",
                      "PG.12 (desligada, a viga fica sem a verificação de flecha, 17.3.2, e com aviso)",
                      ("escritório", "edifício"), _GRELHA, tipo="escolha",
                      opcoes=("Calcular", "Não calcular (estudo rápido)")),
    DefinicaoCriterio("inercia_pilares", "Redução de rigidez: pilares", "Análise global",
                      0.8, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL),
    DefinicaoCriterio("inercia_vigas", "Redução de rigidez: vigas", "Análise global",
                      0.4, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL),
    DefinicaoCriterio("inercia_lajes", "Redução de rigidez: lajes", "Análise global",
                      0.3, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL),
    DefinicaoCriterio("gama_z_nos_fixos", "Limite de γz para nós fixos", "Análise global",
                      1.1, 1.0, 1.3, "adimensional", "15.5.3", ("escritório", "edifício"),
                      ("estabilidade global (γz)", "efeitos de 2ª ordem")),
    # S.6 (D-191): redução do desaprumo pelas prumadas, θa = θ1·√((1 + 1/n)/2) (11.3.3.4.1). Desligada no padrão
    # (θa = θ1): conservador e o exigido com lajes lisas ou cogumelo predominantes
    DefinicaoCriterio("analise_desaprumo_reducao_prumadas", "Desaprumo: reduzir θ1 pelo número de prumadas (1 sim, 0 não)",
                      "Análise global", 0.0, 0.0, 1.0, "adimensional", "11.3.3.4.1 (D-191)", ("escritório", "edifício"),
                      ("estabilidade global (γz)", "efeitos de 2ª ordem")),
    # S.11e3 (D-376): vento × desaprumo pela regra de 30 % de 11.3.3.4.1 (só o vento, só o desaprumo com θ1,mín ou os
    # dois sem o mínimo), como o TQS V26 no edifício de validação; 0 volta às quatro direções com θ1,mín (D-215)
    # AT.3 (D-2242, decisão do Eng. Rodrigo 13/12/2026, «Como o TQS: sem desaprumo»): o TQS (fábrica e obras do
    # escritório, CARRPOR.DAT caso DESA com 0 casos) não aplica o desaprumo no pórtico; só mostra o Mig no PORALF
    DefinicaoCriterio("desaprumo_no_portico", "Desaprumo: aplicar no pórtico (1 sim, pela norma; 0 não, só informa o momento)",
                      "Análise global", 0.0, 0.0, 1.0, "adimensional", "11.3.3.4.1; D-2242 (padrão 0, como o TQS)",
                      ("escritório", "edifício"), ("estabilidade global (γz)", "efeitos de 2ª ordem")),
    # VI.11c (D-2236, 14/12/2026): o TQS (PORFOR.LST da obra-padrão, critérios de fábrica) não gera combinação com a
    # variável principal sem as outras variáveis: PP+PERM, PP+PERM+ACID, PP+PERM+ACID+0,6VENT, PP+PERM+0,8ACID+VENT;
    # nunca PP+PERM+VENT sem a acidental. A NBR 8681 (5.1.3.1) tira a variável favorável: fica como opção
    DefinicaoCriterio("combinacoes_variaveis_sempre", "Combinações: com uma ação variável principal, as outras sempre "
                      "com ψ0 (sim, como o TQS; não, também sem as variáveis favoráveis, NBR 8681 5.1.3.1)",
                      "Análise global", True, 0.0, 0.0, "adimensional", "NBR 8681:2003 5.1.3.1; D-2236 (padrão como o TQS)",
                      ("escritório", "edifício"), ("combinações de ações", "estabilidade global (γz)"), tipo="sim/não"),
    # VI.11z19 (D-2351): no FOR0001.POR do TQS V26 (obra-padrão, casos 5 a 8) a meia faixa de vento abaixo do 1º piso
    # entra no nó do 1º piso (z = 3: 38,49 = 25,67 + 12,84 kN no 90°) e nada no pé dos pilares; o S.11e3c (D-366) a punha
    # no pé dos lances, onde passa direto à reação
    DefinicaoCriterio("vento_base_no_primeiro_piso", "Vento: a meia faixa abaixo do 1º piso entra no 1º piso (sim, como "
                      "o TQS; não, no pé dos pilares, direto à reação)",
                      "Análise global", True, 0.0, 0.0, "adimensional", "NBR 6123:2023; D-2351 (padrão como o TQS)",
                      ("escritório", "edifício"), ("análise global (esforços)", "estabilidade global (γz)"), tipo="sim/não"),
    # VI.11d2s10 (D-2627): no FOR0001.POR do TQS a meia faixa acima de cada piso entra nos nós dos pilares do lance de cima
    # (Cobertura sob um Ático recuado: a parte do Ático só nos 4 pilares dele), com o centro na fachada da planta de cima
    DefinicaoCriterio("vento_faixa_de_cima_no_pe", "Vento: a meia faixa acima do piso entra no pé dos pilares que nascem "
                      "nele, no centro da fachada de cima (sim, como o TQS; não, nos pilares que chegam ao piso)",
                      "Análise global", True, 0.0, 0.0, "adimensional", "NBR 6123:2023; D-2627 (padrão como o TQS)",
                      ("escritório", "edifício"), ("análise global (esforços)", "estabilidade global (γz)"), tipo="sim/não"),
    # D-3091 (OBRA-4, V26, e uma obra de subsolo e térreo, FOR0001.POR do TQS): com «Definir cota» desligado o vento começa no
    # piso Térreo: ele só leva a meia faixa de cima, e o S2 das outras tem z medido dele (expoente 0,128 pelas forças)
    DefinicaoCriterio("vento_cota_inicial_no_terreo", "Vento: com a cota inicial vazia, o vento começa no Térreo (sim, como o "
                      "TQS; não, no piso mais baixo)",
                      "Análise global", True, 0.0, 0.0, "adimensional", "NBR 6123:2023; D-3091 (padrão como o TQS)",
                      ("escritório", "edifício"), ("análise global (esforços)", "estabilidade global (γz)"), tipo="sim/não"),
    # DIN.1 a DIN.3 (24/12/2026, NBR 6123:2023, seção 9): desligado como o TQS («Análise dinâmica modal e de vento»)
    DefinicaoCriterio("vento_analise_dinamica", "Vento: análise dinâmica (modos do edifício, acelerações de conforto e "
                      "resposta dinâmica nas forças)", "Análise global", "não", 0.0, 0.0, "adimensional",
                      "NBR 6123:2023, seção 9 (D-2761)", ("escritório", "edifício"),
                      ("análise global (esforços)", "estabilidade global (γz)"), tipo="escolha",
                      opcoes=("não", "modos e acelerações", "modos, acelerações e forças")),
    DefinicaoCriterio("vento_dinamica_modos", "Vento dinâmico: número de modos de vibração do pórtico", "Análise global",
                      10.0, 1.0, 100.0, "adimensional", "critério de modelo (D-2761)", ("escritório", "edifício"),
                      ("análise global (esforços)",)),
    DefinicaoCriterio("vento_dinamica_amortecimento", "Vento dinâmico: taxa de amortecimento crítico (%)", "Análise global",
                      2.0, 0.3, 10.0, "adimensional", "NBR 6123:2023, Tabela 31 (D-2761)", ("escritório", "edifício"),
                      ("análise global (esforços)",)),
    DefinicaoCriterio("vento_dinamica_massa_pp", "Vento dinâmico: fração do peso próprio na massa dos modos",
                      "Análise global", 1.0, 0.0, 2.0, "adimensional", "critério de modelo (D-2761)",
                      ("escritório", "edifício"), ("análise global (esforços)",)),
    DefinicaoCriterio("vento_dinamica_massa_permanente", "Vento dinâmico: fração das cargas permanentes na massa dos modos",
                      "Análise global", 1.0, 0.0, 2.0, "adimensional", "critério de modelo (D-2761)",
                      ("escritório", "edifício"), ("análise global (esforços)",)),
    DefinicaoCriterio("vento_dinamica_massa_variavel", "Vento dinâmico: fração das cargas variáveis na massa dos modos",
                      "Análise global", 1.0, 0.0, 2.0, "adimensional", "critério de modelo (D-2761)",
                      ("escritório", "edifício"), ("análise global (esforços)",)),
    DefinicaoCriterio("vento_dinamica_s3_conforto", "Vento dinâmico: fator S3 das acelerações de conforto (vento de um ano)",
                      "Análise global", 0.54, 0.3, 1.2, "adimensional", "NBR 6123:2023, 9.6.2",
                      ("escritório", "edifício"), ("análise global (esforços)",)),
    # DIN.5: «linha» como o TQS (rodada EST-OP-DIN-16): ξ maior, a favor da segurança em planta larga
    DefinicaoCriterio("vento_dinamica_xi_largura", "Vento dinâmico: fator ξ com o edifício como linha (largura zero e altura "
                      "total) ou com a largura da fachada e a altura acima do terreno", "Análise global", "linha", 0.0, 0.0,
                      "adimensional", "NBR 6123:2023, 9.4.3 (D-2761)", ("escritório", "edifício"),
                      ("análise global (esforços)",), tipo="escolha", opcoes=("linha", "fachada")),
    # DIN.6: «força estática» como o TQS (rodada EST-OP-DIN-16F): forças por piso a 0,1 %; «fachada» segue 9.4.3 à risca
    DefinicaoCriterio("vento_dinamica_area", "Vento dinâmico: nas forças, área de influência de cada piso tirada da força estática dele, "
                      "com a altura desde o piso mais baixo, ou da fachada acima do terreno", "Análise global",
                      "força estática", 0.0, 0.0, "adimensional", "NBR 6123:2023, 9.4.3 (D-2761)", ("escritório", "edifício"),
                      ("análise global (esforços)",), tipo="escolha", opcoes=("força estática", "fachada")),
    # DIN.4: ferramenta de estudo do conforto, ao lado da seção 9; precisa da análise dinâmica ligada
    DefinicaoCriterio("vento_sintetico", "Vento dinâmico: vento sintético no tempo (11 harmônicos), pela correlação das "
                      "rajadas na altura", "Análise global", "não", 0.0, 0.0, "adimensional", "Franco, 1993 (D-2762)",
                      ("escritório", "edifício"), ("análise global (esforços)",), tipo="escolha",
                      opcoes=("não", "linear", "exponencial")),
    DefinicaoCriterio("desaprumo_regra_30", "Desaprumo: regra de 30 % entre o vento e o desaprumo por direção (1 sim, 0 não)",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "11.3.3.4.1 (D-376)", ("escritório", "edifício"),
                      ("estabilidade global (γz)", "efeitos de 2ª ordem")),
    # Fatia 1 de vento e estabilidade (27/11/2026): vento (NBR 6123:2023) e desaprumo (11.3.3.4.1) como casos do
    # pórtico no processamento global. Desligado até a comparação com o TQS (D-368, decisão do Eng. Rodrigo)
    DefinicaoCriterio("analise_acoes_horizontais", "Ações horizontais (vento e desaprumo) no processamento (1 sim, 0 não)",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "11.3.3.4.1; NBR 6123:2023 (D-368)",
                      ("escritório", "edifício"), ("estabilidade global (γz)", "efeitos de 2ª ordem")),
    # D-366 (Eng. Rodrigo, 27/11/2026): S2 no meio de cada faixa entre pisos, como o TQS; o roteiro do IBRACON toma a
    # cota do piso
    DefinicaoCriterio("vento_cota_s2", "Vento: altura em que se toma o S2 de cada faixa entre pisos", "Análise global",
                      "meio da faixa (TQS)", 0.0, 0.0, "adimensional", "NBR 6123:2023, 5.3.3 (D-366)",
                      ("escritório", "edifício"), ("estabilidade global (γz)", "efeitos de 2ª ordem"),
                      tipo="escolha", opcoes=("meio da faixa (TQS)", "cota do piso (IBRACON)")),
    # S.11c: α1 do parâmetro de instabilidade para n ≥ 4 pelo tipo de contraventamento (15.5.2)
    DefinicaoCriterio("alfa1_contraventamento", "Estabilidade: contraventamento para o α1 do parâmetro α (n ≥ 4)",
                      "Análise global", "usual (0,6)", 0.0, 0.0, "adimensional", "15.5.2",
                      ("escritório", "edifício"), ("estabilidade global (γz)",),
                      tipo="escolha", opcoes=("usual (0,6)", "só pórticos (0,5)", "só pilares-parede (0,7)")),
    # D-2602 (EST-OP-CARGAS-16B): o α do PORALF do TQS sai do deslocamento com a rigidez de ELU, o mesmo do γz; só informa
    DefinicaoCriterio("alfa_rigidez_reduzida", "Estabilidade: parâmetro α com a rigidez reduzida de ELU, a do γz (1 sim, como o TQS; 0 "
                      "inércia bruta, 15.5.2)", "Análise global", 1.0, 0.0, 1.0, "adimensional", "critério de modelo (D-2602)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # S.11c2: FAVt do relatório de estabilidade (indicador como o do TQS, D-370): fração dos deslocamentos horizontais
    # das cargas verticais que entra no M2 de cada combinação (padrões do TQS para PP e permanentes; variável 1)
    DefinicaoCriterio("favt_deslocamento_pp", "Estabilidade (FAVt): fração do deslocamento horizontal pelo peso próprio",
                      "Análise global", 0.5, 0.0, 1.0, "adimensional", "critério de modelo (D-370)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    DefinicaoCriterio("favt_deslocamento_permanente",
                      "Estabilidade (FAVt): fração do deslocamento horizontal pelas cargas permanentes",
                      "Análise global", 0.75, 0.0, 1.0, "adimensional", "critério de modelo (D-370)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    DefinicaoCriterio("favt_deslocamento_variavel",
                      "Estabilidade (FAVt): fração do deslocamento horizontal pelas cargas variáveis",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "critério de modelo (D-370, conservador)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # D-2458 (VI.11d3c10): o empuxo de terra inteiro no M2 da combinação, como o PORALF do TQS (medido no CARGAS-16B)
    DefinicaoCriterio("favt_deslocamento_empuxo",
                      "Estabilidade (FAVt): fração do deslocamento horizontal pelo empuxo de terra",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "critério de modelo (D-2458)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # D-1711 (11/12/2026, decisão do Eng. Rodrigo): a 2ª ordem global do dimensionamento nas combinações com um caso de
    # vento pelo FAVt, como o TQS (mínimo = γz do caso simples; deslocamento das verticais pelas frações acima)
    DefinicaoCriterio("gama_z_favt", "Estabilidade: 2ª ordem global das combinações com vento pelo FAVt, como o TQS "
                      "(1 sim, 0 γz da combinação de cálculo)", "Análise global", 1.0, 0.0, 1.0, "adimensional",
                      "15.7.2 (D-1711)", ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # D-2623 (23/12/2026, PORALF e .RSX da EST-OP-TRANS-16): o TQS calcula um FAVt por combinação dos casos principais (vigas
    # de transição × MULETR) e outro por combinação do VTN; com o do pórtico elástico nos três, o vento saía 1,3 % maior
    DefinicaoCriterio("favt_por_portico", "Estabilidade: FAVt de cada pórtico (transição enrijecida e VTN), como o TQS "
                      "(1 sim, 0 o do pórtico principal nos três)", "Análise global", 1.0, 0.0, 1.0, "adimensional",
                      "15.7.2 (D-2623)", ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # S.11e (ADR-0015): quando usar o P-Δ em dois passos, no relatório e no dimensionamento (no lugar do 0,95·γz)
    # D-2537: «0,95·γz sem limite» = o MultH do TQS sem P-Δ, também acima de 1,3 (fora da 15.7.2, com aviso); o importador
    # do TQS o põe na obra importada, e o padrão das obras novas continua o do ADR-0015
    DefinicaoCriterio("p_delta_aplicar", "Estabilidade: P-Δ em dois passos (RM2M1 e 2ª ordem global dos pilares) nas combinações de ELU",
                      "Análise global", "γz > 1,3", 0.0, 0.0, "adimensional", "15.7.2 e 15.7.3 (ADR-0015)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",),
                      tipo="escolha", opcoes=("γz > 1,3", "sempre", "nunca", "0,95·γz sem limite")),
    # S.11e3f (D-1053): matriz geométrica do P-Δ: consistente (como o TQS, R2 da ponte) ou só a «corda» do ADR-0015
    DefinicaoCriterio("p_delta_matriz_consistente",
                      "Estabilidade: matriz geométrica consistente no P-Δ (1 sim, como o TQS; 0 só a «corda» N/L)",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "critério de modelo (D-1053, ADR-0015)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # D-1961 (Eng. Rodrigo, cartão 11/12/2026): 15.3.1, análise não linear com as ações × γf/γf3 e os efeitos × γf3;
    # no P-Δ em dois passos só a rigidez geométrica muda: KG com N/γf3. Padrão 1,1 (γf3 da 15.3.1, como o TQS);
    # 1,0 volta ao N de cálculo cheio (γf = 1,4 na KG)
    DefinicaoCriterio("p_delta_gama_f3",
                      "Estabilidade: γf3 que divide a força normal na rigidez geométrica do P-Δ (1,1 como a 15.3.1 e o TQS; 1,0 N cheio)",
                      "Análise global", 1.1, 1.0, 1.2, "adimensional", "15.3.1 (D-1961)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # NLFG.1 (VI.12, D-2744): Pórtico com não linearidade física e geométrica, padrões do CRITPOR do TQS V25
    DefinicaoCriterio("nlfg_compr_viga",
                      "NLFG: comprimento máximo da barra de viga na subdivisão do pórtico (m)",
                      "Análise global", 1.0, 0.25, 2.0, "comprimento", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_compr_pilar",
                      "NLFG: comprimento máximo da barra de pilar na subdivisão do pórtico (m)",
                      "Análise global", 0.5, 0.1, 1.0, "comprimento", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_curva_obliqua",
                      "NLFG: rigidez pela curvatura da flexão composta oblíqua (1, como o TQS) ou pela secante no momento resistente, uma direção de cada vez (0)",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_momento_por_gama_f3",
                      "NLFG: ponto da relação N-M-1/r dos pilares em Md/γf3 (1) ou em Md (0, como o TQS; rigidez menor)",
                      "Análise global", 0.0, 0.0, 1.0, "adimensional", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_voltas_rigidez",
                      "NLFG: vezes que a rigidez é refeita com os esforços da 2ª ordem (1 pelos esforços iniciais, como o TQS)",
                      "Análise global", 1.0, 1.0, 50.0, "adimensional", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_multiplicador_vigas",
                      "NLFG: multiplicador da rigidez das vigas",
                      "Análise global", 1.0, 0.1, 2.0, "adimensional", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_multiplicador_pilares",
                      "NLFG: multiplicador da rigidez dos pilares",
                      "Análise global", 1.0, 0.1, 2.0, "adimensional", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_fluencia",
                      "NLFG: coeficiente de fluência φ nas deformações do concreto (0 sem fluência, como o TQS)",
                      "Análise global", 0.0, 0.0, 5.0, "adimensional", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_desaprumo_x",
                      "NLFG: desaprumo do edifício em X, em milésimos da altura (0 sem desaprumo, como o TQS)",
                      "Análise global", 0.0, -10.0, 10.0, "adimensional", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_desaprumo_y",
                      "NLFG: desaprumo do edifício em Y, em milésimos da altura (0 sem desaprumo, como o TQS)",
                      "Análise global", 0.0, -10.0, 10.0, "adimensional", "15.3.1 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    DefinicaoCriterio("nlfg_momento_minimo",
                      "NLFG: verificar também a envoltória do momento mínimo de 1ª ordem nos pilares (1 sim, como o TQS; 0 não)",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "11.3.3.4.3 (D-2744)",
                      ("escritório", "edifício"), ("NLFG do pórtico",)),
    # D-2600 (EST-OP-CARGAS-16B, FOR0001.POR/.RSX e PORALF do TQS): o TQS guarda E em tf/m² com 1 tf = 10 kN (C30 com
    # Secante+10%: 29 522 MPa → 2,952E6) e as cargas em tf de 9,80665 kN; os deslocamentos dele são 1,0197 × os do E da 8.2.8
    DefinicaoCriterio("segunda_ordem_modulo_tf_tqs",
                      "Estabilidade: γz, FAVt, P-Δ e NLFG com o módulo do concreto em tf/m² a 10 kN por tf, 1,9 % menor (1 sim, como o TQS; 0 o módulo da 8.2.8)",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "critério de modelo (D-2600; 8.2.8)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # D-3090 (OBRA-4 e outra obra com blocos abaixo da fundação, PORALF.LST do TQS): o M1 é medido da «Cota inicial», a do
    # pavimento mais baixo, e não do apoio mais fundo (DFS dos blocos, poço do elevador)
    DefinicaoCriterio("gama_z_cota_do_pavimento",
                      "Estabilidade: momento de tombamento (M1 do γz e desaprumo) medido do pavimento mais baixo (1 sim, como o TQS; 0 do apoio mais fundo)",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "critério de modelo (D-3090)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # D-2603 (EST-OP-CARGAS-16B, PORTELS.POR, PORALF.LST e GRELHANL.DAT do TQS): o mesmo módulo em tf/m² a 10 kN por tf nos
    # deslocamentos de serviço do vento e nas flechas da grelha (na não linear, também o fct e o Es)
    DefinicaoCriterio("servico_modulo_tf_tqs",
                      "Serviço: deslocamentos do vento e flechas com o módulo do concreto em tf/m² a 10 kN por tf, 1,9 % menor (1 sim, como o TQS; 0 o módulo da 8.2.8)",
                      "Análise global", 1.0, 0.0, 1.0, "adimensional", "critério de modelo (D-2603; 8.2.8)",
                      ("escritório", "edifício"), ("estabilidade global (γz)", "verificação de flechas")),
    # S.11d: deslocamentos horizontais de serviço pelo vento (13.3): E = fator·Ecs no pórtico de inércia bruta;
    # padrão 1,0 = Ecs (14.5.2 e 14.6.4.1; IBRACON 12.7.7), decisão do Eng. Rodrigo em 23/12/2026 (D-2603): os 10 % da 15.5.1
    # são da estabilidade global. O TQS usa 1,1 (PORTELS.POR): a importação e os modelos de validação gravam 1,1 no edifício
    DefinicaoCriterio("els_fator_modulo",
                      "Deslocamentos de serviço (vento): multiplicador do módulo secante Ecs no pórtico (1,0 o Ecs; 1,1 como o TQS)",
                      "Análise global", 1.0, 0.5, 2.0, "adimensional", "13.3; 14.5.2; 14.6.4.1 (D-371 e D-2603)",
                      ("escritório", "edifício"), ("estabilidade global (γz)",)),
    # Espaçamento da malha da grelha nas lajes maciças: 35 cm por padrão, como no TQS (Eng. Rodrigo, 08/11/2026,
    # DUVIDAS D-18; GRE_ESPACHORJP/GRE_ESPACVERJP no mapa de calibração). Cada tipo de laje terá o seu padrão;
    # nervuradas e treliçadas entram com o tipo de laje correspondente (funcionalidade "lajes_nervuradas").
    DefinicaoCriterio("grelha_espacamento_macica", "Grelha: espaçamento da malha (laje maciça)", "Modelo de grelha",
                      0.35, 0.10, 1.00, "comprimento", "critério de modelo (GRE_ESPACVERJP)",
                      ("escritório", "edifício", "pavimento"), ("análise global (esforços)", "dimensionamento de lajes", "verificação de flechas")),
    # K.2: critérios do pórtico espacial (Modelo IV), com os padrões do TQS V22 do mapa de calibração
    # (docs/validacao/parametros-calibracao.md, P1 a P6 e T2). Efeito a conferir nos CT-C1, CT-C2, CT-C3 e CT-C5.
    # Os de ligar e desligar valem 1 (sim) ou 0 (não).
    DefinicaoCriterio("portico_flexibilizar_ligacoes", "Pórtico: flexibilizar as ligações viga–pilar (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (P1)", ("escritório", "edifício"), _GLOBAL),
    # D-1552 (10/12/2026): no .POR do TQS V26 o pilar que nasce na fundação tem o apoio na cota do nascimento, sem descer
    # a altura da fundação (HFUN): OBRA-4 no topo do bloco; OBRA-9 P12 «NAS AP8012», HFUN 40, base engastada em −1,05.
    # 0 = como o TQS; 1 = a base desce a altura da fundação (regra antiga da D-51)
    DefinicaoCriterio("portico_base_na_altura_fundacao", "Pórtico: base do pilar desce a altura da fundação (1 sim, 0 não)",
                      "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1552, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-1555 (10/12/2026): no .POR do TQS V26 as barras de viga ficam na cota da planta com ou sem DFS (OBRA-9, V205 com
    # DFS −10 cm no P12). 0 = como o TQS; 1 = a barra desce o DFS (regra antiga; a D-1521 tira o DFS só da viga que chega
    # ao pilar com o topo na planta)
    DefinicaoCriterio("portico_vigas_com_dfs", "Pórtico: barra da viga desce o DFS (1 sim, 0 não)",
                      "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1555, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-1662 (10/12/2026, VI.10b3b): no .POR do TQS V26 em Modelo IV (OBRA-2, OBRA-3) as vigas ficam com os nós na cota
    # do piso, sem offset vertical, como no Modelo VI (D-1560). 1 = como o TQS; 0 = eixo no centroide da seção (regra
    # antiga). No Modelo VI vale sempre o plano do piso.
    DefinicaoCriterio("portico_viga_no_plano_do_piso", "Pórtico: eixo da viga no plano do piso (1 sim, 0 centroide)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1662, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-1811 (11/12/2026, OBRA-9): viga com o eixo fora da seção do pilar (D-1523/D-1525). No Modelo VI do TQS (V22
    # original, FOR0001.POR/.RSX, caso VTN) a ponta da V211 no P12 gira 2,98 mrad e o pilar 0,10: há mola P1, com o lado
    # do pilar PERPENDICULAR à viga como Capo (o ramo rígido vai do centro ao eixo, de lado). No Modelo IV do TQS V26
    # (reconstrução, D-1528) a ligação é só o trecho rígido. 0 = só o trecho rígido; 1 = P1 de lado; 2 = pelo modelo
    # estrutural do edifício (VI → 1, IV → 0), o padrão.
    DefinicaoCriterio("portico_p1_eixo_fora", "Pórtico: ligação da viga com o eixo fora do pilar (0 rígida, 1 mola P1 "
                      "de lado, 2 pelo modelo)", "Pórtico espacial", 2.0, 0.0, 2.0, "adimensional",
                      "critério de modelo (D-1811, .RSX do TQS V22 em Modelo VI; D-1528, .POR do TQS V26 em Modelo IV)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_p1_de_lado_secao_lancada", "Pórtico: ligação da viga que passa fora da seção do pilar com o B e o H da seção como "
                      "lançada (1 = sim, como o TQS; 0 = o lado perpendicular à viga como altura)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j7, D-4230: FOR*MSE.GRE do TQS V25, OBRA-15)", ("escritório", "edifício"), _GLOBAL),
    # D-1970 (11/12/2026, OBRA-9): duas vigas DIFERENTES alinhadas, uma de cada lado do pilar e no mesmo ponto (V7 e V8
    # no P12 do Térreo). No Modelo VI do TQS V22 (FOR0001.POR/.RSX, caso VTN) há UMA barra P1 (nó próprio da V7 → pilar)
    # e a ponta da V8 gira junto com o nó da V7 (Δθ 0,19 mrad nas duas; momento na P1 = o desbalanceado, 1,4 kN·m):
    # como a viga contínua da D-997. 0 = uma ligação por viga; 1 = vigas alinhadas dividem a ligação; 2 = pelo modelo
    # estrutural do edifício (VI → 1, IV → 0, conferido no .POR da OBRA-1), o padrão. D-4454: até 1 cm de folga ao longo do eixo.
    DefinicaoCriterio("portico_p1_vigas_alinhadas", "Pórtico: vigas alinhadas dos dois lados do pilar dividem a "
                      "ligação P1 (0 não, 1 sim, 2 pelo modelo)", "Pórtico espacial", 2.0, 0.0, 2.0, "adimensional",
                      "critério de modelo (D-1970, .POR/.RSX do TQS V22 em Modelo VI)", ("escritório", "edifício"),
                      _GLOBAL),
    # D-1816 (11/12/2026): no pórtico do TQS V22 em Modelo VI (OBRA-9 e OBRA-10, .RSX) a viga flete no plano com a
    # inércia da alma retangular, h·bw³/12, integral: o «10» do campo da seção no .POR (P16) não vale, o diafragma é a
    # laje no pórtico. No Modelo IV (OBRA-2) o mesmo campo dá 10 m⁴ fixos às vigas com laje. 0 = P16 como
    # multiplicador da inércia da seção (regra antiga); 1 = alma; 2 = pelo modelo (VI → 1, IV → 3), o padrão;
    # 3 = o valor do P16 como inércia fixa em m⁴ das vigas com laje (D-1936, VI.10b3n: OBRA-2 em Modelo IV, FOR0001.POR
    # do TQS V26, 117 barras de viga da Cobertura com Iz = 10 m⁴ e as do Térreo, sem laje, com 0 = a da seção; com o
    # multiplicador, o bloco leste da Cobertura distorcia no plano, resíduo 0,16 × 0,003 mm do corpo rígido do TQS).
    DefinicaoCriterio("portico_inercia_lateral_vigas", "Pórtico: inércia lateral das vigas (0 seção × diafragma P16, "
                      "1 alma retangular h·bw³/12, 2 pelo modelo, 3 P16 em m⁴ fixos)", "Pórtico espacial", 2.0, 0.0,
                      3.0, "adimensional",
                      "critério de modelo (D-1816, .RSX do TQS V22 em Modelo VI; D-1936, .POR do TQS V26 em Modelo IV)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-1935 (VI.10b3n, OBRA-2 em Modelo IV, FOR0001.POR/.RSX do TQS V26 caso VTN): a ligação P1 do TQS é um trecho
    # horizontal PERPENDICULAR à viga (material RIGID, seção do tipo 7) e a rotação vertical da viga passa pela torção
    # dele; o cortante da viga não o flete. Ao longo da viga (D-997) o cortante girava o nó da viga sempre para o lado
    # da barra que cria a ligação e dava momento espúrio nos pilares: deriva da Cobertura sob verticais leste uy 0,06 ×
    # TQS 0,52 mm (perpendicular 0,52). 0 = ao longo da viga (D-997); 1 = perpendicular, o padrão.
    DefinicaoCriterio("portico_p1_perpendicular", "Pórtico: ligação P1 perpendicular à viga, pela torção (0 ao longo da "
                      "viga, 1 perpendicular como o TQS)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1935, .POR/.RSX do TQS V26 em Modelo IV)", ("escritório", "edifício"),
                      _GLOBAL),
    # D-1938 (VI.10b3o2, OBRA-2 em Modelo IV, FOR0001.POR/.RSX do TQS V26 caso VTN): na viga CONTÍNUA pelo pilar, o TQS
    # põe o nó da viga na projeção do centro do pilar e o braço rígido ao longo da viga em cada barra (barra 396 do P9,
    # barras 395/397 com −0,085/+0,085); na viga que termina no pilar, o braço fica do lado do pilar (D-1550). Com o
    # braço do lado do pilar, a ponta do toco da V108 descia com o giro do pilar e o P9 levava My 18,0 × TQS 12,1 kN·m.
    # 1 = como o TQS; 0 = braço inteiro do lado do pilar (D-1550). Só vale com a P1 perpendicular (D-1935).
    DefinicaoCriterio("portico_p1_braco_viga_continua", "Pórtico: na viga contínua pelo pilar, braço rígido ao longo "
                      "da viga do lado da viga (1 como o TQS, 0 do lado do pilar)", "Pórtico espacial", 1.0, 0.0, 1.0,
                      "adimensional", "critério de modelo (D-1938, .POR/.RSX do TQS V26 em Modelo IV)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-1812 (11/12/2026): no FOR0001.POR do TQS V22 da OBRA-9 (P22 34/40 → 34/19) as vigas da planta em que o pilar
    # muda de seção ligam ao topo do lance de BAIXO, com a seção dele (a da fôrma da planta) no trecho rígido e na P1.
    # 1 = como o TQS; 0 = a seção e o nó da base do lance de cima (regra antiga).
    DefinicaoCriterio("portico_secao_do_lance_de_baixo", "Pórtico: na mudança de seção, vigas apoiam na seção do lance "
                      "de baixo (1 sim, 0 lance de cima)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1812, .POR do TQS V22)", ("escritório", "edifício"), _GLOBAL),
    # D-1813 (11/12/2026): no FOR0001.POR do TQS V22 da OBRA-9 o pilar tirante (P201) é barra articulada nas duas
    # pontas (momentos e cortantes nulos no .RSX). 1 = como o TQS; 0 = barra comum (regra antiga).
    DefinicaoCriterio("portico_tirante_articulado", "Pórtico: pilar tirante articulado nas pontas (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1813, .POR do TQS V22)", ("escritório", "edifício"), _GLOBAL),
    # D-4080 (OBRA-9, FOR0001.POR/.RSX do TQS V25): o tirante encurta com a área × 1 nas verticais, enquanto os outros 87
    # lances saem com × 3 (VTN) e × 10 (principal). 1 = como o TQS; 0 = × MULAXI como os outros pilares (regra antiga).
    DefinicaoCriterio("portico_tirante_sem_mulaxi", "Pórtico: pilar tirante sem o multiplicador de área das verticais, "
                      "MULAXI (1 sim, 0 não)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-4080, .POR e .RSX do TQS V25)", ("escritório", "edifício"), _GLOBAL),
    # D-4081 (OBRA-9, caso do empuxo no FOR0001.POR do TQS V25): só recebe a carga da linha de empuxo o pilar cuja projeção
    # encosta no trecho dela. 1 = como o TQS; 0 = todos com a face a até 1,00 m do trecho (regra antiga).
    DefinicaoCriterio("empuxo_pilar_no_trecho", "Pórtico: empuxo só nos pilares de frente para o trecho carregado "
                      "(1 sim, 0 todos a até 1 m)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-4081, .POR do TQS V25)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_lepmol", "Pórtico: multiplicador da largura de apoio da mola (LEPMOL)",
                      "Pórtico espacial", 1.5, 0.1, 10.0, "adimensional",
                      "critério de modelo (P2)", ("escritório", "edifício"), _GLOBAL),
    # D-1967 (OBRA-4, FOR0001.POR do TQS V26): o Σ(1/Lᵢ) da mola P1 com o lance inteiro do pilar entre plantas, também
    # quando um nível auxiliar (patamar da escada) parte o lance. 1 = como o TQS; 0 = a barra partida (regra antiga).
    DefinicaoCriterio("portico_p1_lance_inteiro",
                      "Pórtico: mola P1 com o lance inteiro do pilar entre plantas (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1967, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-1968 (OBRA-4, FOR0001.POR do TQS V26): a viga desenhada até a face do pilar RETANGULAR também começa o trecho
    # deformável na face menos a fração da altura (a regra da D-1554, que era só do poligonal). 1 = como o TQS; 0 = só
    # no pilar poligonal (regra antiga).
    DefinicaoCriterio("portico_trecho_rigido_face_retangular",
                      "Pórtico: trecho deformável a partir da face − 0,3·h também no pilar retangular (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1968, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-3121 (OBRA-8, FOR0001.POR do TQS V26, 64 barras da planta da fundação): a viga que chega ao bloco começa a deformar
    # no contorno dele menos 0,3·h e liga à base do pilar sem a mola P1. 1 = como o TQS; 0 = na seção do pilar.
    DefinicaoCriterio("portico_trecho_rigido_no_bloco",
                      "Pórtico: viga da fundação com o trecho deformável a partir do contorno do bloco ou da sapata (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3121, .POR do TQS V26; D-4237, V25)", ("escritório", "edifício"), _GLOBAL),
    # D-4280 (26/12/2026): com a regra acima, a carga da viga sobre a sapata ou o bloco sumia da verificação da fundação. O TQS também a perde
    # (OBRA-15, FOR0004MSE.GRE: a parede de 1 tf/m da V2 só começa depois da S8); aqui vai ao nó do apoio, a favor da segurança. 0 = como o TQS
    DefinicaoCriterio("cargas_viga_sobre_a_fundacao",
                      "Carga da viga sobre a sapata ou o bloco somada na fundação (sim, a favor da segurança; não, fica fora, como no TQS)",
                      "Pórtico espacial", True, 0.0, 0.0, "adimensional",
                      "equilíbrio (D-4280)", ("escritório", "edifício"), _GLOBAL, tipo="sim/não"),
    # D-4281 (26/12/2026; OBRA-15, FOR0004M.GRE do TQS V25): a linha da malha que acaba no contorno do bloco ou do topo da sapata apoia nele com a G11
    DefinicaoCriterio("grelha_laje_apoia_na_fundacao",
                      "Grelha: laje que acaba no contorno do bloco ou da sapata apoiada na fundação (1 sim, 0 ponta solta)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-4281, .GRE do TQS V25)", ("escritório", "edifício"), _GLOBAL),
    # D-4282 (26/12/2026; OBRA-15, FOR0004MSE.GRE do TQS V25): a viga fora da transição que chega à sapata liga à base do pilar dela
    DefinicaoCriterio("portico_vi_viga_na_base_da_fundacao",
                      "Pórtico (Modelo VI): viga que chega à sapata ligada à base do pilar (1 sim, 0 ao pilar na cota da planta)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-4282, .GRE do TQS V25)", ("escritório", "edifício"), _GLOBAL),
    # D-1969 (OBRA-4, FOR0001.POR do TQS V26): viga inclinada em relação aos lados do pilar retangular: Capo e Lapo
    # da mola P1 pelas cordas do pilar no eixo real da viga (regra D-375). 1 = como o TQS; 0 = cordas pelo centro (D-795).
    DefinicaoCriterio("portico_p1_inclinada_corda_eixo",
                      "Pórtico: mola P1 da viga inclinada pelas cordas no eixo da viga (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1969, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2010 (OBRA-4, FOR0001.POR/.RSX do TQS V26): engaste parcial «ARE/ARD ENG f» do TQS na ponta da viga como mola
    # de giro K = f/(1 − f)·3·E·I/L no pórtico. 1 = como o TQS; 0 = ponta contínua (regra antiga, D-1264).
    DefinicaoCriterio("portico_engaste_parcial",
                      "Pórtico: engaste parcial da ponta da viga como mola de giro (1 sim, 0 ponta contínua)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2010, .POR/.RSX do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # AT.1 (D-2290, «Articular um trecho» do Modelador do TQS, docs.tqs.com.br doc. 3778): a vinculação das pontas dos
    # trechos de viga (flexão, flexão lateral, torção e translação, de 0 articulado a 1 engastado) vai ao pórtico e à
    # grelha. 1 = como o TQS; 0 = pontas contínuas (a vinculação fica só guardada no modelo).
    DefinicaoCriterio("articulacao_trecho_viga",
                      "Vigas: articulação em trecho no pórtico e na grelha (1 sim, 0 pontas contínuas)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2290, Modelador do TQS)", ("escritório", "edifício"), _GLOBAL),
    # D-2011 (OBRA-4, FOR0001.POR do TQS V26): a viga inclinada (rampa, DFS no fim) fica no pórtico na cota real, com
    # nó no pilar que ela cruza. 1 = como o TQS; 0 = na cota da planta como as vigas com DFS (D-1555).
    DefinicaoCriterio("portico_rampa_cota_real",
                      "Pórtico: viga inclinada (rampa) na cota real, com nó nos pilares (1 sim, 0 na cota da planta)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2011, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2019 (OBRA-4, FOR0001.POR do TQS V26): a laje da rampa (contornada por vigas inclinadas) é mesa e diafragma só
    # dessas vigas; a viga plana na borda dela fica sem laje. 1 = como o TQS; 0 = vale para todas (antes da D-2019).
    DefinicaoCriterio("portico_laje_rampa_so_inclinadas",
                      "Pórtico: laje da rampa só nas vigas inclinadas, não na viga plana da borda (1 sim, 0 em todas)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2019, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2012 (OBRA-4, FOR0001.POR/.RSX do TQS V26, Modelo IV): viga sem laje com a inércia lateral da alma h·bw³/12
    # sem redução (I3 = 0 no .POR). 1 = como o TQS; 0 = a da seção com o redutor do ELU (regra antiga, D-1936).
    DefinicaoCriterio("portico_inercia_lateral_sem_laje_alma",
                      "Pórtico (Modelo IV): viga sem laje com a inércia lateral da alma inteira (1 sim, 0 com o redutor)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2012, .POR/.RSX do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2014 (OBRA-4, FOR0001.POR do TQS V26): a segunda faixa de laje do pilar solto espera o pilar solto mais perto
    # (P20 ao P14 e ao P21, como o TQS). 1 = espera; 0 = a regra da D-1050.
    DefinicaoCriterio("portico_faixa_segunda_adiada",
                      "Pórtico: segunda faixa de laje do pilar solto espera o pilar solto mais perto (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2014, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2018 (OBRA-4, FOR0001.POR do TQS V26): faixas de laje do pilar solto na ordem do nome do pilar, com espera do
    # pilar que ainda não tem dois presos, e a segunda faixa a mais perto fora do lado oposto da primeira (substitui a
    # D-2014 e o mínimo de 45° da D-1050). 1 = como o TQS; 0 = regras D-1050/D-2014.
    DefinicaoCriterio("portico_faixa_ordem_tqs",
                      "Pórtico: faixas de laje do pilar solto na ordem do nome, com espera, como o TQS (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2018, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_faixa_angulo_oposto",
                      "Pórtico: ângulo (graus) a partir do qual a segunda faixa de laje fica do lado oposto da primeira",
                      "Pórtico espacial", 165.0, 90.0, 180.0, "adimensional",
                      "critério de modelo (D-2018, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2428 (VI.11c, FOR0001.POR do TQS V25 da EST-OP-GEOMETRIA): empate na distância entre os nós das faixas de laje
    # (malha regular): primeiro o pilar preso por viga, depois o solto já preso por faixa; entre eles, o de face mais
    # perto (P7 girado do Piso 1 ao P11 e ao P8, não ao P3 e ao P6). 1 = como o TQS; 0 = por y e x (D-2018).
    DefinicaoCriterio("portico_faixa_desempate_tqs",
                      "Pórtico: empate na distância das faixas de laje: preso por viga e face mais perto (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2428, .POR do TQS V25)", ("escritório", "edifício"), _GLOBAL),
    # D-2539 (VI.11b2c3, FOR0001.POR do TQS de quatro malhas regulares): o desempate da D-2428 só no pilar de seção girada
    # em planta; nos outros, por y e x (P7 da EST-OP-PROTENDIDAS-19V ao P3 e ao P6). 1 = como o TQS; 0 = em todos.
    DefinicaoCriterio("portico_faixa_desempate_so_girado",
                      "Pórtico: desempate das faixas de laje pela viga e pela face só no pilar girado (1 sim, 0 em todos)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2539, .POR do TQS V25/V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2539: a seção da faixa de laje do pilar solto. 1 = a barra de diafragma do TQS (rígida na força normal, 10 m × 0,01 m,
    # inércia no plano 0,8333 m⁴, igual em toda obra); 0 = o painel da laje (L × espessura, D-1050).
    DefinicaoCriterio("portico_faixa_secao_tqs",
                      "Pórtico: faixa de laje do pilar solto com a seção da barra de diafragma do TQS (1 sim, 0 painel da laje)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2539, .POR do TQS V25/V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2210 (OBRA-4, FOR0001.POR do TQS V26): o pilar solto espera o vizinho ainda solto só na primeira rodada; na
    # seguinte prende-se nos dois mais perto já presos. 1 = como o TQS; 0 = espera enquanto houver vizinho (D-2018).
    DefinicaoCriterio("portico_faixa_espera_uma_rodada",
                      "Pórtico: pilar solto espera o vizinho ainda solto só na primeira rodada (1 sim, 0 sempre)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2210, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2211 (OBRA-4, FOR0001.POR do TQS V26): o pilar de ilha de vigas fora da laje ganha as faixas quando outro pilar
    # da mesma ilha está na laje. 1 = como o TQS; 0 = só o pilar na laje (D-1960).
    DefinicaoCriterio("portico_faixa_ilha_fora_da_laje",
                      "Pórtico: pilar da ilha de vigas fora da laje preso por faixas se a ilha toca a laje (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2211, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2212 (OBRA-4, FOR0001.POR do TQS V26): no caminho pela laje da faixa do pilar solto, o trecho dentro da seção dos
    # dois pilares não conta como vazio. 1 = como o TQS; 0 = os 9 pontos do segmento todos na laje (D-1050).
    DefinicaoCriterio("portico_faixa_caminho_pelos_pilares",
                      "Pórtico: caminho da faixa de laje aceita o trecho dentro dos dois pilares (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2212, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2213 (OBRA-4, FOR0001.POR/.RSX do TQS V26): a viga inclinada da rampa com a área da alma (b·h) na força normal;
    # a mesa só nas inércias. 1 = como o TQS; 0 = área da seção T.
    DefinicaoCriterio("portico_rampa_area_da_alma",
                      "Pórtico: viga inclinada (rampa) com a área da alma na força normal (1 sim, 0 área da seção T)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2213, .POR/.RSX do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2535 (EST-OP-PROTENDIDAS-5VI, -5V e EST-OP-TRANS-5, .RSX do TQS V25): a mesa também fica fora da torção
    DefinicaoCriterio("portico_viga_torcao_da_alma",
                      "Pórtico: inércia à torção da viga em T só com a alma b × h, sem a mesa, como o TQS (1 sim; 0 a "
                      "alma mais as mesas)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2535: J = |T|·L/(G·Δθ) das barras de viga do FOR0001.RSX do TQS)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-2457 (EST-OP-CARGAS-16B, FOR0001.POR/.RSX do TQS V25): a mesma área da alma da D-2213 na viga plana: a mesa só
    # entra nas inércias. Pesa onde o piso leva força no plano (empuxo do subsolo). 1 = como o TQS; 0 = área da seção T
    DefinicaoCriterio("portico_viga_area_da_alma",
                      "Pórtico: viga plana com a área da alma na força normal (1 sim, como o TQS; 0 área da seção T)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2457, .POR/.RSX do TQS V25)", ("escritório", "edifício"), _GLOBAL),
    # D-2015 (OBRA-4, FOR0001.POR do TQS V26): o pilar cujo centro cai na largura da viga (D-1523/D-1525), mas no
    # trecho dela dentro de outro pilar que ela cruza, não liga à viga. 1 = como o TQS; 0 = liga (regra antiga).
    DefinicaoCriterio("portico_largura_fora_de_pilar_cruzado",
                      "Pórtico: pilar na largura da viga, no trecho dela dentro de outro pilar, sem ligação (1 sim, 0 liga)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2015, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    # D-2016 (OBRA-4, FOR0001.POR do TQS V26): a ponta da viga dentro da seção de um pilar não «encosta» também no pilar
    # vizinho (V253 no P964, não no P962 a 3 cm). 1 = como o TQS; 0 = encosta nos dois (regra antiga).
    DefinicaoCriterio("portico_ponta_dentro_nao_encosta",
                      "Pórtico: ponta da viga dentro de um pilar não encosta no pilar vizinho (1 sim, 0 encosta)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2016, .POR do TQS V26)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_redmol", "Pórtico: divisor da mola da ligação (REDMOL)",
                      "Pórtico espacial", 1.0, 0.1, 100.0, "adimensional",
                      "critério de modelo (P3)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_trecho_rigido", "Pórtico: trecho rígido nas ligações viga–pilar (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (P4)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_trecho_rigido_fracao_h", "Pórtico: trecho rígido até a face menos esta fração da altura da viga",
                      "Pórtico espacial", 0.3, 0.0, 1.0, "adimensional",
                      "critério de modelo (T2; método pela altura da viga, T1)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_fator_modulo", "Pórtico: multiplicador do módulo secante Ecs (Secante+10%)",
                      "Pórtico espacial", 1.1, 0.5, 2.0, "adimensional",
                      "critério de modelo (módulo do pórtico \"Secante+10%\", CT-D1 e Mod-Padrão, D-261)",
                      ("escritório", "edifício"), _GLOBAL),
    # 13/11/2026, regra do Eng. Rodrigo: toda opção de modelo vai aos critérios (antes constantes no código)
    DefinicaoCriterio("portico_mola_base_horizontal",
                      "Pórtico: mola horizontal padrão da base dos pilares, UX e UY, em kN/m (0 = restrito)",
                      "Pórtico espacial", 500000.0, 0.0, 1.0e9, "forca_por_comprimento",
                      "critério de modelo (coeficientes padrão de mola, 50 000 tf/m no modelo de E = Ecs/10, "
                      "em que 1 tf = 10 kN nas rigidezes, não 9,80665; P18, D-18, D-260)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_mola_base_torcao",
                      "Pórtico: mola de torção padrão da base dos pilares, RZ, em kN·m/rad (0 = restrito)",
                      "Pórtico espacial", 500000.0, 0.0, 1.0e9, "momento",
                      "critério de modelo (coeficientes padrão de mola, P18, D-18, D-260)",
                      ("escritório", "edifício"), _GLOBAL),
    # S.11h (Eng. Rodrigo, 30/11/2026): mola de giro da base (RX e RY), «Coef. padrão de mola à rotação X/Y» do PORFOR
    # do TQS, em que 0 = restrito (padrão do TQS)
    DefinicaoCriterio("portico_mola_base_rotacao",
                      "Pórtico: mola de giro padrão da base dos pilares, RX e RY, em kN·m/rad (0 = restrito)",
                      "Pórtico espacial", 0.0, 0.0, 1.0e9, "momento",
                      "critério de modelo (coeficientes padrão de mola do pórtico do TQS, S.11h)",
                      ("escritório", "edifício"), _GLOBAL),
    # S.7b3 (D-193, ADR-0012, D-195): muro de arrimo integrado ao pórtico em cascas
    DefinicaoCriterio("muros_malha_tamanho", "Muro integrado: lado máximo das cascas do fuste e da base, em m",
                      "Pórtico espacial", 0.5, 0.05, 2.0, "comprimento",
                      "critério de modelo (ADR-0012: malha de 0,5 m em paredes de 20 a 40 cm)", _B_ESC, _GLOBAL),
    DefinicaoCriterio("muros_kv", "Muro integrado: coeficiente de reação vertical do solo sob a base, em kN/m³ "
                      "(0 = 40·3·σadm do muro, Bowles)", "Pórtico espacial", 0.0, 0.0, 1.0e7, "adimensional",
                      "Bowles, Foundation Analysis and Design, 5.ª ed., 1996, seção 9-6 (ks = 40·FS·qa; D-195)",
                      _B_ESC, _GLOBAL),
    DefinicaoCriterio("muros_kh_relativo", "Muro integrado: coeficiente de reação horizontal sob a base, em fração "
                      "do vertical", "Pórtico espacial", 1.0, 0.0, 10.0, "adimensional",
                      "critério de modelo (hipótese kh = kv, D-195)", _B_ESC, _GLOBAL),
    DefinicaoCriterio("muros_base_engastada", "Muro integrado: base engastada no topo da sapata em vez de sobre o "
                      "solo (1 sim; 0 sobre o solo, o padrão)", "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "D-193, item 3 (engaste só como opção explícita)", _B_ESC, _GLOBAL),
    DefinicaoCriterio("muros_empuxo_repouso_travado", "Muro integrado: empuxo em repouso (K0 = 1 − sen φ', Jaky) "
                      "com o topo travado pela laje (1 sim, o padrão; 0 ativo)", "Pórtico espacial", 1.0, 0.0, 1.0,
                      "adimensional", "Jaky (1944); item 8.50 do MuroCalc (S.7c)", _B_ESC, _GLOBAL),
    DefinicaoCriterio("portico_p1_comprimento", "Pórtico: comprimento do trecho flexível na ponta da viga (P1), em m",
                      "Pórtico espacial", 0.10, 0.01, 1.0, "comprimento",
                      "critério de modelo (medido no CT-D1, D-188)", ("escritório", "edifício"), _GLOBAL),
    # D-1972 (OBRA-9, superelemento do TQS V22 em Modelo VI): o apoio G11 da laje no pilar entra no pórtico como a
    # ligação P1 perpendicular de 0,10 m do TQS (torção = mola G11, flexão vertical fraca), não como elo rígido
    # D-1973 (OBRA-9, V201 no P1 do Superior, .POR do TQS V22): no pilar em que a viga contínua muda de altura, o
    # trecho rígido dos dois lados sai da maior altura
    DefinicaoCriterio("portico_trecho_rigido_h_maior",
                      "Pórtico: trecho rígido no pilar em que a viga muda de altura pela maior altura dos dois lados, como "
                      "o TQS (1 sim; 0 a do próprio trecho)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (medido no .POR do TQS V22, D-1973)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_laje_pilar_p1",
                      "Pórtico (Modelo VI): apoio G11 da laje no pilar pela ligação P1 de 0,10 m do TQS (1 sim; 0 elo "
                      "rígido)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (medido no superelemento do TQS V22, D-1972; ligado por padrão pelo Eng. "
                      "Rodrigo em 11/12/2026, D-1975)", ("escritório", "edifício"),
                      _GLOBAL),
    # D-2406 (VI.11d2d, 20/12/2026): no Modelo VI a viga tem nó próprio no centro do pilar, como o superelemento do TQS
    DefinicaoCriterio("portico_vi_no_central_da_viga",
                      "Pórtico (Modelo VI): a face da laje que segue do eixo da viga até o pilar girado liga ao nó da "
                      "viga no centro do pilar, que vai ao pilar pela ligação P1 (1 sim; 0 à viga além da P1)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2406: FOR0006MSE.GRE do TQS V26, Cobertura do EST-OP-TRANS-5, nó 1503 "
                      "da V5 no P8, RIGID 33/34/2991 e ligação 5728)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_face_no_apoio_da_viga",
                      "Pórtico (Modelo VI): a linha da laje que chega ao lado comprido do pilar, junto do apoio de uma viga, liga por "
                      "elo rígido ao nó central da viga (1 = sim, como o TQS; 0 = ao centro do pilar)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11b2c11, D-3018: FOR0011MSE.GRE da OBRA-7, P1, RIGID ao nó 30)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_laje_no_apoio_junto_do_centro",
                      "Pórtico (Modelo VI): a laje que chega ao centro do pilar vai ao nó da viga que acaba nele a até 5 mm do centro "
                      "(1 = sim, como o TQS; 0 = direto ao centro do pilar)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j7, D-4232: FOR0006MSE.GRE do TQS V25, OBRA-15)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_no_do_apoio_fora_do_centro",
                      "Pórtico (Modelo VI): o apoio de viga fora do centro do pilar a que chegam faces da laje tem nó próprio, "
                      "com a ligação P1 da viga (1 = sim, como o TQS; 0 = essas faces vão ao centro do pilar)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j4, D-3893: FOR0004MSE.GRE do TQS V25 de uma obra real, pilares girados P7 e P10, "
                      "nós 461 e 553 com as ligações 3553 e 3555)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_atravessa_no_central",
                      "Pórtico (Modelo VI): a vigota ou transversal que atravessa o pilar com viga liga por elo rígido ao nó "
                      "central da viga (1 = sim, como o TQS; 0 = a um nó no vão dela, 1 cm além da ligação P1)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4c, D-2983: FOR0007MSE.GRE da OBRA-10, P34, RIGID 2330 e 2331 ao nó 769)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-2561 (VI.11d2p, 22/12/2026): a linha da laje que corta o pilar por uma corda curta vai ao nó central da viga
    DefinicaoCriterio("portico_vi_corda_curta_no_central",
                      "Pórtico (Modelo VI): no pilar com nó central da viga, a linha da laje que corta o pilar por uma "
                      "corda em que não cabem os dois trechos da G11 liga por elo rígido a esse nó (1 sim; 0 ao pilar)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2561: FOR0006MSE.GRE do TQS V26, Cobertura do EST-OP-TRANS-5, P8, RIGID "
                      "1971, 1972 e 2990 ao nó 1503)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_p1_central_pela_face",
                      "Pórtico (Modelo VI): a ligação P1 do nó central da viga sai perpendicular ao elo da face da laje "
                      "(1 sim; 0 perpendicular à viga)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2561: FOR0006MSE.GRE do TQS V26, Cobertura do EST-OP-TRANS-5, ligação "
                      "5728 perpendicular ao RIGID 2991)", ("escritório", "edifício"), _GLOBAL),
    # D-2593 (VI.11b2c5, 23/12/2026): laje lisa no pilar sem viga, pelo nó da laje no centro, como o superelemento do TQS
    DefinicaoCriterio("portico_vi_laje_lisa_no_central",
                      "Pórtico (Modelo VI): no pilar sem viga, a laje sem mola G11 liga a um nó próprio no centro, que vai "
                      "ao pilar por uma ligação com a rigidez dele (1 sim; 0 elo rígido de cada face ao pilar)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2593: FOR0003MSE.GRE do TQS V26, Tipos do EST-OP-PROTENDIDAS-5VI, P6 e P7, "
                      "nós 1255 e 2357 e ligações 6751 e 6752)", ("escritório", "edifício"), _GLOBAL),
    # D-3516 (VI.11g6, 26/12/2026): I3 das barras de laje nos FOR<n>MSE.GRE do TQS V26 = h·b³/12, em todas as seções
    DefinicaoCriterio("portico_vi_laje_inercia_no_plano",
                      "Pórtico (Modelo VI): barras de laje com a inércia inteira no plano do piso, sem a redução da flexão "
                      "(1 sim, como o TQS; 0 a mesma redução da flexão)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3516: seções dos FOR000xMSE.GRE do EST-OP-NUCLEO, TQS V26)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_nervura_plano_da_alma",
                      "Pórtico (Modelo VI): inércia da nervura no plano do piso só com a alma, h·bw³/12 (1 = sim, como o TQS; 0 = com a mesa)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j5, D-3915: FOR*MSE.GRE do TQS V25 das obras 6, 9 e 15)", ("escritório", "edifício"), _GLOBAL),
    # D-2930 (VI.11f2, 24/12/2026): no Modelo VI o TQS troca a barra única do pilar «DSC 1» pelas faixas dele
    DefinicaoCriterio("portico_vi_pilar_em_faixas",
                      "Pórtico (Modelo VI): pilar-parede com inércia à torção aproximada dividido nas faixas dele, com a viga e "
                      "a laje na faixa mais perto, como o TQS (1 sim; 0 uma barra no centro)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2930: P9L0007SE.por e FOR0014MSE.GRE do TQS V22, OBRA-7, P9)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-2597 (VI.11b2c7, 23/12/2026): a ligação P1 do superelemento do TQS é mais rígida que a do pórtico
    DefinicaoCriterio("portico_vi_p1_modulo_tangente",
                      "Pórtico (Modelo VI): ligação viga–pilar e laje lisa–pilar com o módulo tangente do pilar, Eci, como no "
                      "superelemento do TQS (1 sim; 0 o módulo do pórtico, como no Modelo IV)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2597: FOR000nMSE.GRE do TQS, EST-OP-PROTENDIDAS-5VI e EST-OP-TRANS-5 no V26 e "
                      "OBRA-9 no V22)", ("escritório", "edifício"), _GLOBAL),
    # D-2407 (VI.11d2d, 20/12/2026): pé do pilar que nasce em laje sem malha pela seção, como o superelemento do TQS
    DefinicaoCriterio("portico_vi_nasce_laje_no_mais_perto",
                      "Pórtico (Modelo VI): o pé do pilar que nasce em laje sem linha da malha pela seção liga só ao nó "
                      "de laje mais perto (1 sim; 0 aos nós do anel até 5 cm além, D-1411)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2407: FOR0006MSE.GRE do TQS V26, Cobertura do EST-OP-TRANS-5, P18 do "
                      "Ático, RIGID 5766 ao nó 746)", ("escritório", "edifício"), _GLOBAL),
    # D-3012 (VI.11b2c11, 25/12/2026): linha da laje que cruza a viga junto do pilar, como o superelemento do TQS
    DefinicaoCriterio("portico_vi_laje_na_viga_junto_da_p1",
                      "Pórtico (Modelo VI): a linha da laje que cruza a viga a menos de 0,10 m do nó do pilar (dentro do "
                      "trecho da ligação P1) liga à viga, que segue contínua sobre o pilar (1 sim; 0 ao nó do pilar)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3012: FOR0006MSE.GRE do TQS, LAZER da OBRA-7, P518, nós 2994 e 2996)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-2936 (VI.11f6, 25/12/2026): os lances e os patamares da escada dentro do pórtico, como o superelemento do TQS
    DefinicaoCriterio("portico_vi_escadas",
                      "Pórtico (Modelo VI): lances lisos e patamares sem outro apoio como lajes inclinadas no pórtico (1 sim, "
                      "como o TQS; 0 só como carga nas pontas, D-114 e D-3006)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2936: FOR0014MSE.GRE da OBRA-7 e os da OBRA-8, TQS V22)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_escadas_divisor_axial",
                      "Pórtico (Modelo VI): divisor da área das barras dos lances e patamares de escada",
                      "Pórtico espacial", 10.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (D-2936: área das barras de 0,35 × 0,12 e 0,35 × 0,14 no FOR0014MSE.GRE do TQS "
                      "V22, OBRA-7, e 0,35 × 0,15 no FOR0008MSE.GRE da OBRA-8, também V22)", ("escritório", "edifício"), _GLOBAL),
    # D-3873 (VI.11k, 26/12/2026): o lance chega à viga articulado, como o superelemento do TQS
    DefinicaoCriterio("portico_vi_escadas_articuladas_na_viga",
                      "Pórtico (Modelo VI): ponta do lance de escada sobre uma viga articulada na flexão (1 sim, como o TQS; 0 contínua)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3873: código 000010 das barras do lance nos FOR<n>MSE.GRE do EST-OP-ESCADA, TQS V26, e da OBRA-4)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-3874 (VI.11k, 26/12/2026): a linha da escada que entra num pilar apoia nele, como a da laje
    DefinicaoCriterio("portico_vi_escadas_no_pilar",
                      "Pórtico (Modelo VI): a linha da malha do lance ou do patamar que acaba num pilar apoia nele pela mola das lajes (1 sim, como o "
                      "TQS; 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3874: barras RIGID 2200 e 2881 do FOR0004MSE.GRE do EST-OP-ESCADA, TQS V26)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-3943 (VI.11l, 26/12/2026): o canto do lance sobre a viga e dentro do pilar é o nó do pilar, como no contorno do TQS
    DefinicaoCriterio("portico_vi_escadas_canto_no_pilar",
                      "Pórtico (Modelo VI): o canto do lance que cai na viga dentro de um pilar vai ao nó do pilar, e a linha da malha que "
                      "chega ali apoia nele (1 sim, como o TQS; 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3943: contorno e barras do lance E21 no FOR0004MSE.GRE da EST-SONDA-ESCADA-R2, TQS V26)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-3879 (VI.11l, 26/12/2026): no plano do lance a inércia é a inteira, com as transversais nos eixos dele, e o patamar tem a área do lance
    DefinicaoCriterio("portico_vi_escadas_inercia_no_plano",
                      "Pórtico (Modelo VI): lance de escada com a inércia no plano dele inteira, as barras transversais inclinadas com ele e "
                      "o patamar com a área dividida, como o lance (1 sim, como o TQS; 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3879: seções 6 a 8 do FOR0004MSE.GRE da EST-SONDA-ESCADA-R2, TQS V26)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-3877 (VI.11k, 26/12/2026): a faixa na borda livre da escada, só na planta com laje nervurada ou treliçada
    DefinicaoCriterio("portico_vi_escadas_faixa_da_borda",
                      "Pórtico (Modelo VI): faixa de 1/20 da malha na borda livre dos lances e patamares (1 só na planta com laje nervurada ou "
                      "treliçada, como o TQS; 0 nunca; 2 sempre)",
                      "Pórtico espacial", 1.0, 0.0, 2.0, "adimensional",
                      "critério de modelo (D-3877: as faixas estão nos FOR<n>MSE.GRE da OBRA-4, com treliçadas, e não no do EST-OP-ESCADA, só com "
                      "maciças, TQS V26)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-3878 (VI.11k, 26/12/2026): o lance que chega à viga pela ponta é mesa dela na rigidez, como o TQS
    DefinicaoCriterio("portico_vi_mesa_do_lance",
                      "Pórtico (Modelo VI): o lance de escada que chega à viga pela ponta conta na mesa colaborante dela, só na rigidez (1 sim, "
                      "como o TQS; 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3878: largura da mesa da V5 no FOR0004MSE.GRE do EST-OP-ESCADA e da viga da escada no FOR0008MSE.GRE "
                      "da OBRA-4, TQS V26)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-2440 (VI.11d2f, 21/12/2026): vigas de transição no Modelo VI ligadas ao nó do superelemento, como o TQS
    DefinicaoCriterio("portico_vi_transicao_no_do_superelemento",
                      "Pórtico (Modelo VI): a viga de transição (pilar nascendo no vão ou na ponta) chega ao pilar pelo "
                      "nó central de outra viga e pela P1 dela; sem outra viga ou no canto em L, a P1 própria em dobro "
                      "(1 sim; 0 a P1 própria só)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2440: FOR0001.POR e FOR0003MSEE5p01.RSX do TQS V25, Transição do "
                      "EST-OP-TRANS-5; ligações 5211/5203/5220 em flexão, 5200/5217/5219/5223 sem esforço)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_transicao_por_vao", "Modelo VI: na viga de transição, só o vão em que o pilar nasce fica no pórtico, e no "
                      "pilar cada lado chega pela sua P1 (1 = sim, como o TQS; 0 = a viga inteira)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j7, D-4087: FOR0001.POR e FOR0007MSE.GRE do TQS, OBRA-15)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_laje_lisa_lados_do_pilar", "Modelo VI: a ligação da laje sem viga no pilar usa os lados da seção, antes do giro "
                      "do pilar na planta (1 = sim, como o TQS; 0 = os lados em x e y da planta, só nos pilares alinhados aos eixos)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j5, D-3991: FOR0004MSE.GRE do TQS V25, OBRA-6)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_face_no_pilar_da_grelha", "Modelo VI: a face da laje vai ao pilar em que ela apoia na grelha, também com outro "
                      "pilar nascendo sobre ele (1 = sim, como o TQS; 0 = o nó de pilar mais perto da face)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j5, D-3990: FOR0004MSE.GRE do TQS V25, OBRA-6)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_no_da_viga_no_apoio", "Modelo VI: o nó da viga que termina no pilar fica no apoio dela, com o braço rígido "
                      "do lado do pilar (1 = sim, como o TQS; 0 = nó no centro do pilar)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j5, D-3918: FOR0006MSE.GRE e FOR0001.POR do TQS V25, OBRA-6)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_central_so_no_centro_do_pilar",
                      "Pórtico (Modelo VI): as faces da laje que vão ao centro do pilar só se ligam ao nó da viga quando o eixo dela passa por ele; "
                      "ao lado dele, têm ligação própria ao pilar (1 = sim, como o TQS; 0 = vão ao nó da viga)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j5, D-3911: FOR0005MSE.GRE do TQS V25 da OBRA-9)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vi_laje_lisa_viga_ao_lado",
                      "Pórtico (Modelo VI): a laje presa no centro do pilar tem a ligação da laje lisa também com viga passando ao lado do "
                      "centro (1 = sim, como o TQS; 0 = elo rígido)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j6, D-4084: FOR0005MSE.GRE do TQS V25 da OBRA-9)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_p1_fator_inercia", "Pórtico: fator da inércia do trecho flexível P1",
                      "Pórtico espacial", 0.75, 0.01, 10.0, "adimensional",
                      "critério de modelo (medido no CT-D1, D-188)", ("escritório", "edifício"), _GLOBAL),
    # D-188 (Eng. Rodrigo, cartão de 29/11/2026, «mudar a D-188»): no .POR do TQS a ligação flexível de 0,10 m fica
    # perpendicular à viga (do nó da viga ao do pilar), e a rotação da viga no plano vertical passa pela TORÇÃO dela,
    # GJ/L, com J ≈ 1,4·I (ajuste no Mod-Padrão, conferido no edifício de validação; sem regra escrita do TQS). No
    # Estructo a ligação fica ao longo da viga, então a mesma rigidez entra na flexão vertical: I_ef = fator·I·G/E.
    # 0 desliga (hipótese 2 antiga: I_ef = I).
    DefinicaoCriterio("portico_p1_fator_torcao", "Pórtico: J/I da ligação P1 do TQS (rotação da viga pela torção da ligação; 0 = só a flexão)",
                      "Pórtico espacial", 1.4, 0.0, 10.0, "adimensional",
                      "critério de modelo (ajuste nos .POR do TQS V22/V26, D-188)", ("escritório", "edifício"), _GLOBAL),
    # D-2040 (OBRA-9, .POR/.RSX do TQS V22 em Modelo VI): o trecho de viga com inércia própria («INE» do LDF, D-1622)
    # entra no pórtico com os divisores dele (à torção com «e» = 1, à flexão se «c» > 0), como o TQS. 0 = a viga inteira.
    DefinicaoCriterio("portico_inercia_do_trecho", "Pórtico: divisores de inércia próprios do trecho de viga (INE do TQS)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.POR do TQS V22, OBRA-9, D-2040)", ("escritório", "edifício"), _GLOBAL),
    # D-2052 (VI.10f4, OBRA-7, FOR0001.POR do TQS V26): o trecho de viga com «EXC» próprio fica com o eixo deslocado e um
    # elo rígido no degrau, como na grelha (`grelha_excentricidade_trechos`). 0 = o eixo da viga inteira.
    DefinicaoCriterio("portico_excentricidade_trechos",
                      "Pórtico: eixo deslocado no trecho da viga com excentricidade própria, com elo rígido no degrau",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR0001.POR do TQS V26, V614 da OBRA-7, D-2052)", ("escritório", "edifício"),
                      _GLOBAL),
    # D-2041 (OBRA-9, .POR do TQS V22): a viga que TERMINA dentro do pilar (trecho reto) apoia na projeção do centro do
    # pilar, como a que o atravessa (D-1932); 0 = no vértice desenhado (antes da D-2041).
    DefinicaoCriterio("portico_apoio_ponta_no_centro", "Pórtico: ponta de viga dentro do pilar apoiada na projeção do centro",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.POR do TQS V22, OBRA-9, D-2041)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_eixo_fora_no_cruzamento", "Pórtico: viga de eixo fora do pilar ligada no cruzamento com a outra viga do pilar",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.POR do TQS V22, OBRA-9, D-2042)", ("escritório", "edifício"), _GLOBAL),
    # D-2352 (VI.11z20, 16/12/2026): no pórtico o TQS V26 liga a ponta da viga apoiada noutra viga (a torção da que
    # recebe, com J/divisor, segura o giro), como na grelha (D-2302). 0 = rótula do giro na ponta (D-51/D-1930).
    DefinicaoCriterio("portico_viga_apoiada_continua", "Pórtico: ponta da viga apoiada em outra viga ligada, sem rótula (1 = sim, como o TQS)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VGESFS do TQS V26, obra-padrão, D-2352)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_trecho_rigido_ponta_dentro_retangular", "Pórtico: viga que termina dentro do pilar retangular, antes da face menos a fração da altura, com trecho deformável até ela",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.POR do TQS V22, OBRA-9, D-2043)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_p1_braco_excentrico_no_pilar", "Pórtico: na viga contínua pelo pilar ligada fora da projeção do centro (cruzamento), braço ao longo da viga do lado do pilar",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.RSX do TQS V22, OBRA-9, D-2045)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_p1_corda_circular", "Pórtico: P1 de viga fora do centro do pilar circular com Capo = Lapo = corda no eixo da viga",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.RSX do TQS V22, OBRA-9, D-2044)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_p1_circular_poligono", "Pórtico: P1 no pilar circular pelas cordas do polígono de 16 lados (Capo na direção da viga, "
                      "Lapo na perpendicular); viga que passa ao lado, pela inércia do pilar (1 = sim, como o TQS; 0 = Capo = Lapo = corda)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j5, D-3912: GREFOR.LST e FOR*MSE.GRE do TQS V25, OBRA-9)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("vigas_canto_desenhado_liga", "Pórtico e grelha: pontas de vigas desenhadas face a face, sem se tocar, formam canto em L "
                      "(1 = sim; 0 = só ligam as que têm o mesmo ponto, como o edifício lido do TQS)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (K.2c; VI.11j5, D-3919: LDF e FOR0001.POR do TQS V25, OBRA-6)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vigas_sem_contato_soltas", "Pórtico: vigas que se cruzam em planta com folga entre as alturas (DFS) não se "
                      "ligam (1 = sim, como o TQS; 0 = elo rígido entre elas)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j5, D-3917: FOR*.POR do TQS V25, OBRA-6)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_vigas_sem_contato_folga", "Pórtico: distância livre na altura a partir da qual as vigas que se cruzam em planta não se ligam",
                      "Pórtico espacial", 0.0, 0.0, 5.0, "comprimento",
                      "critério de modelo (VI.11j6, D-3917: EST-NIVEIS-SONDA2 no TQS V26.8, liga com 0 e não liga com 0,10 m ou mais)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_j_pilar_poligonal", "Pórtico: constante de torção dos pilares poligonais (L, U, polígono), em m⁴",
                      "Pórtico espacial", 1.0e-5, 1.0e-12, 1.0, "inercia",
                      "critério de modelo (torção do pilar poligonal desprezada, CT-D1-0, D-180)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_mulaxi", "Pórtico: multiplicador da rigidez axial dos pilares nos casos verticais (MULAXI; com `portico_vtn`, o do VTN; 1 desliga)",
                      "Pórtico espacial", 3.0, 1.0, 10.0, "adimensional",
                      "critério de modelo (P5)", ("escritório", "edifício"), _GLOBAL),
    # D-2996 (VI.11h2, 25/12/2026): «Multipl de área p/pilares de compatibilização» do CRITPOR.DAT do TQS (0,1); o .POR
    # da OBRA-3 (V22) e o da OBRA-8 (V26) dão área explícita b·h/10 a esses pilares, com as inércias inteiras
    DefinicaoCriterio("portico_area_pilar_compatibilizacao", "Pórtico: multiplicador da área dos pilares de "
                      "compatibilização (0,1 como o TQS; 1 usa a área inteira)",
                      "Pórtico espacial", 0.1, 0.001, 1.0, "adimensional",
                      "critério de modelo (D-2996; CRITPOR do TQS)", ("escritório", "edifício"), _GLOBAL),
    # D-2023 (VI.10b4k, 12/12/2026): o hiperestático de protensão no pórtico sem o MULAXI, como o TQS (CASSIM.DAT do
    # TQSW, caso HIPER «(0) não afetada por MULAXI»; FOR0001.RSX da OBRA-3 R02, caso 5 com a área dos pilares × 1)
    DefinicaoCriterio("portico_hiperestatico_sem_mulaxi", "Pórtico: hiperestático de protensão com a área dos pilares "
                      "sem o MULAXI (1, como o TQS) ou com o MULAXI das verticais (0)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2023; caso HIPER do CASSIM.DAT do TQS)", ("escritório", "edifício"), _GLOBAL),
    # D-2079 (OBRA-7, 13/12/2026): a carga variável reduzida por piso nos pilares e fundações, como o caso ACID_R do
    # grupo ELU2 do TQS (FLCARRPO.LST); NBR 6120:2019, 6.12 (redução das cargas variáveis)
    DefinicaoCriterio("cargas_reducao_sobrecarga", "Pilares e fundações: carga variável reduzida por piso (NBR 6120, "
                      "6.12; o redutor informado em cada pavimento; 1 sim, 0 ignora os redutores)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "NBR 6120:2019, 6.12 (D-2079; caso ACID_R do TQS)", ("escritório", "edifício"), _GLOBAL),
    # D-996 (29/11/2026, rodada FRONTEIRA): envoltória do pórtico normal e do com as vigas de transição enrijecidas,
    # como o TQS («Multiplicador da inércia das vigas de transição», MULETR, docs.tqs.com.br id 3150)
    # S.11e3g (D-1054, Eng. Rodrigo 30/11/2026): as verticais em dois pórticos como o TQS (casos principais e VTN)
    DefinicaoCriterio("portico_vtn", "Pórtico: verticais como o TQS: área dos pilares × max(MULAXI, MULETR) no pórtico "
                      "principal e × MULAXI no VTN, com envoltória (1 sim, 0 só × MULAXI)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1054; casos VTN do pórtico do TQS)", ("escritório", "edifício"), _GLOBAL),
    # S.13c (D-1055, 30/11/2026): carga do pilar que nasce em viga na grelha da planta dele pela normal do pórtico
    # enrijecido, como a «carga estimada nas vigas de transição» do TQS (FRONTEIRA: 7,97 tf); 0 = descida (D-995)
    DefinicaoCriterio("grelha_transicao_normal_portico", "Grelha: carga do pilar que nasce em viga pela normal do "
                      "pórtico com a transição enrijecida (1, como o TQS) ou pela descida das grelhas de cima (0, a "
                      "favor da segurança)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (S.13c, D-1055; D-995 com 0)", ("escritório", "edifício"), _GRELHA),
    # VI.10b3l (D-1934, 11/12/2026): a grelha que vai ao pórtico leva a carga do pilar que nasce em viga (pela
    # descida), como a «carga estimada nas vigas de transição» do TQS (FOR0004M.GRE da Cobertura da OBRA-2, P107)
    DefinicaoCriterio("grelha_transferencia_pilar_nascendo_viga", "Grelha da transferência ao pórtico: carregar a viga "
                      "com o pilar que nasce nela (1, como o TQS; a carga do pilar não sobe ao pórtico pela laje, só "
                      "muda o quanto a laje leva a cada viga) ou não (0)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.10b3l, D-1934)", ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("grelha_transferencia_normal_portico", "Grelha da transferência ao pórtico: a carga do pilar que "
                      "nasce em viga pela normal do pórtico enrijecido, com o pórtico resolvido duas vezes (1, como o "
                      "TQS) ou pela descida das grelhas de cima (0)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11z11, D-2335)", ("escritório", "edifício"), _GRELHA),
    DefinicaoCriterio("portico_transicao_multiplicador", "Pórtico: multiplicador da inércia à flexão das vigas de "
                      "transição no segundo pórtico das cargas verticais (envoltória; 1 desliga); com `portico_vtn`, também a área "
                      "dos pilares nas verticais do pórtico principal (max com o MULAXI)",
                      "Pórtico espacial", 10.0, 1.0, 100.0, "adimensional",
                      "MULETR = 10 do TQS V26 (FRONTEIRA, D-996)", ("escritório", "edifício"), _GLOBAL),
    # D-2994 (VI.11h2, 25/12/2026): «(0) Toda a viga (1) Somente tramos» do CRITPOR do TQS V26 (1 de fábrica)
    DefinicaoCriterio("portico_transicao_extensao", "Pórtico: trecho da viga de transição com a inércia multiplicada (só o "
                      "vão em que o pilar nasce, como o TQS V26, ou a viga inteira, como o V22; a viga marcada «Sempre» "
                      "vai inteira)", "Pórtico espacial", "Só o vão em que o pilar nasce", 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2994)", ("escritório", "edifício"), _GLOBAL, tipo="escolha",
                      opcoes=("Só o vão em que o pilar nasce", "Viga inteira")),
    DefinicaoCriterio("portico_divisor_torcao_vigas", "Pórtico: divisor da inércia à torção das vigas",
                      "Pórtico espacial", 100.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (P6)", ("escritório", "edifício", "pavimento"), _GLOBAL),
    # K.2b: seção T (P11, POR_INERVG = 0, considera) e diafragma pelas vigas (P16, "inércia lateral fixa = 10", lido como
    # multiplicador até o CT-C; DUVIDAS D-18 e D-53)
    # S.3c3 (D-1056, 30/11/2026): mesa da viga ao lado de nervurada ou treliçada com a espessura da capa, como o TQS V26
    # D-1557 (11/12/2026): no pórtico do TQS V26 em Modelo IV (OBRA-9) a viga ao lado de nervurada ou treliçada fica
    # retangular, dos dois lados; 1 volta à mesa com a espessura da capa (S.3c3, D-1056)
    DefinicaoCriterio("portico_mesa_capa_nervurada", "Pórtico: mesa colaborante da viga ao lado de laje "
                      "nervurada ou treliçada, com a espessura da capa (1 sim; 0 sem mesa dos dois lados, como o TQS)",
                      "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (S.3c3, D-1056, D-1557)", ("escritório", "edifício"), _GLOBAL),
    # D-1962 (11/12/2026): o TQS V26 decide pela espessura da capa (Esp.LS), não pelo tipo: capa 0,04 (treliçada da
    # OBRA-9) retangular, capa 0,10 (nervurada PavPlus da OBRA-4) em T. Entre 0,04 e 0,10 sem medida: 0,08 (a menor
    # maciça vista em T), hipótese conservadora (retangular = pórtico mais flexível)
    # D-2307 (14/12/2026, FOR0001.POR do TQS V26 da obra-padrão, Piso 2): a nervurada L9 de capa 0,05 dá mesa (seções
    # 24 e 28, hf 0,05, I2 = 0,4·I(T)) e a treliçada de capa 0,04 não (seção 22, retangular): o limite fica em 0,05
    DefinicaoCriterio("portico_mesa_capa_minima", "Pórtico: capa mínima da nervurada ou treliçada para a viga ao lado "
                      "ter mesa colaborante (abaixo dela a viga fica retangular dos dois lados, como o TQS)",
                      "Pórtico espacial", 0.05, 0.0, 0.5, "dimensao_secao",
                      "critério de modelo (D-1557, D-1962)", ("escritório", "edifício"), _GLOBAL),
    # D-2046 (12/12/2026): no FOR0001.POR do TQS V26 em Modelo VI (OBRA-9) a viga entre maciça e treliçada de capa
    # 0,04 sai retangular (82 de 82 barras), como no IV (D-1557); 0 mantém a mesa do lado da maciça (L)
    DefinicaoCriterio("portico_mesa_capa_fina_vi_retangular", "Pórtico (Modelo VI): viga ao lado de nervurada ou "
                      "treliçada de capa abaixo da mínima sem mesa dos dois lados (1 sim, como o TQS; 0 mesa em L do "
                      "lado da maciça)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (hipótese D-2046, como o Modelo VI do TQS)", ("escritório", "edifício"),
                      _GLOBAL),
    # D-2935 (25/12/2026, FOR*MSE.GRE do TQS V22 na OBRA-7): ao lado da nervurada bidirecional de capa 0,07 as vigas do superelemento
    # são T com a capa e meio vazio de aba (0,23), como no Modelo IV (D-1965); 0 = retangulares, a regra da D-1415 para toda nervurada
    DefinicaoCriterio("portico_mesa_nervurada_vi", "Pórtico (Modelo VI): mesa colaborante da viga ao lado de nervurada com a capa "
                      "mínima (1 sim, como o TQS; 0 viga retangular)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (superelementos do TQS V22, D-2935)", ("escritório", "edifício"), _GLOBAL),
    # D-1558 (11/12/2026): o TQS V26 não limita a mesa pela geometria da laje (b1 ≤ 0,5·b2 pela viga vizinha e b3 ≤ b4
    # pelo bordo livre, NBR 6118, item 14.6.2.2): no FOR0001.POR de 4 obras a mesa é 0,1·a com a vizinha ou o bordo
    # perto. 0 faz como ele; vale também para a grelha, que usa a mesa do pórtico (K.3d7a)
    DefinicaoCriterio("portico_mesa_meia_distancia", "Pórtico e grelha: mesa colaborante limitada pela laje (metade "
                      "da distância livre à viga vizinha e bordo livre; 1 sim, NBR 6118 14.6.2.2; 0 só 0,1·a, como o TQS)",
                      "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (P11, D-53, D-1558; padrão 0 como o TQS desde a D-2240, Eng. Rodrigo "
                      "13/12/2026)", ("escritório", "edifício"), _GLOBAL),
    # VI.11u (15/12/2026, D-2315): o TQS V26 mede o ℓ da mesa (a = ℓ, 0,75·ℓ ou 0,60·ℓ, 14.6.2.2) entre os EIXOS EFETIVOS
    # dos apoios (14.6.2.4: a = mín(t/2; 0,3·h) da face), o «L» do RELGER: obra-padrão, 59 vãos, BCs = bw + 0,1·a com
    # esse ℓ (Tipo, V1 vão 2: L = 4,90, BCs = 0,44; entre os centros dos pilares, 5,00 e 0,45) e as seções do .GRE
    DefinicaoCriterio("portico_mesa_vao_eixo_efetivo", "Pórtico e grelha: vão ℓ da mesa colaborante entre os eixos "
                      "efetivos dos apoios (1 sim, como o TQS; 0 entre os centros dos apoios)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "NBR 6118 14.6.2.2 e 14.6.2.4; RELGER e .GRE do TQS V26 na obra-padrão (D-2315)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-2988 (VI.11f4e, 25/12/2026): a viga que passa do pilar da ponta só até o eixo da viga do canto. RELGER da OBRA-10
    # limpa: V211, V218, V309 e V320 (4 e 6 cm além da face) com 0,75·ℓ; V319 (71 cm) com o balanço contado
    DefinicaoCriterio("portico_mesa_ponta_curta", "Mesa colaborante: pedaço da viga além do pilar da ponta que não "
                      "conta como balanço (até este comprimento livre, como o TQS; 0 conta sempre)", "Pórtico espacial", 0.50, 0.0, 2.0,
                      "comprimento", "NBR 6118 14.6.2.2; RELGER do TQS V26 na OBRA-10 (D-2988)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-3151 (VI.11f4k, 25/12/2026): viga invertida, laje encostada embaixo; bf e hf inferiores da SECOES do .POR em 12 vigas
    DefinicaoCriterio("portico_mesa_inferior", "Mesa colaborante: a laje maciça encostada no fundo da viga (viga invertida) é mesa "
                      "inferior no trecho de momento negativo (1 sim, como o TQS; 0 a viga fica sem ela)", "Pórtico espacial",
                      1.0, 0.0, 1.0, "adimensional", "NBR 6118 14.6.2.2; FOR0001.POR do TQS da OBRA-3, OBRA-11, OBRA-12 e "
                      "OBRA-13 (D-3151)", ("escritório", "edifício"), _GLOBAL),
    # D-2442 (VI.11d2g, EST-OP-TRANS-5): a viga que termina na viga de transição no ponto em que um pilar nasce nela se
    # apoia na de baixo (o vão não vira balanço); FOR0001.POR do TQS V25, seção 16 da V8, bf 1,067
    DefinicaoCriterio("portico_apoio_em_viga_sob_pilar_nascendo", "Pórtico: a viga que termina sobre outra viga no "
                      "ponto em que um pilar nasce se apoia nela para o vão da mesa colaborante e das pontas (1 sim, "
                      "como o TQS; 0 o ponto é só a base do pilar)", "Pórtico espacial", 1.0, 0.0, 1.0,
                      "adimensional", "NBR 6118 14.6.2.2; FOR0001.POR do TQS V25 na EST-OP-TRANS-5 (D-2442)",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_mesa_laje_com_desnivel", "Pórtico: mesa colaborante da laje que encosta na viga com o "
                      "topo fora do topo dela (desnível menor que a espessura; 1 sim, no topo da viga; 0 sem mesa desse "
                      "lado, como o TQS)", "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.10b3h, D-1856; RELGER.LST do TQS, BCs = 0)", ("escritório", "edifício"),
                      _GLOBAL),
    DefinicaoCriterio("portico_secao_t", "Pórtico: mesa colaborante das lajes na inércia das vigas (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (P11); largura pelo item 14.6.2.2",
                      ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_diafragma_fator_iz",
                      "Pórtico: diafragma rígido, multiplicador da inércia lateral das vigas com laje (1 desliga)",
                      "Pórtico espacial", 10.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (P16)", ("escritório", "edifício"), _GLOBAL),
    # K.2d: diafragma por restrição cinemática (Q3 (a), MODELO-ANALITICO 6.2), alternativa declarada ao P16; D-61
    DefinicaoCriterio("portico_diafragma_mestre_escravo",
                      "Pórtico: diafragma rígido por nó mestre e escravos em UX, UY e RZ (1 sim, 0 não: inércia lateral)",
                      "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (alternativa Q3 (a) da especificação do modelo analítico; a outra opção é o P16)",
                      ("escritório", "edifício"), _GLOBAL),
    # S.11e3e (D-1052, Eng. Rodrigo 30/11/2026): torção dos pilares dividida como no pórtico do TQS (campo da seção dos
    # pilares no .POR do TQS V26, ELU e ELS)
    DefinicaoCriterio("portico_divisor_torcao_pilares", "Pórtico: divisor da inércia à torção dos pilares (1 = J cheio)",
                      "Pórtico espacial", 100.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (como o TQS, D-1052)", ("escritório", "edifício"), _GLOBAL),
    # D-1553 (rodadas EST-NUCLEO-1/2/3 no TQS V26, 10/12/2026): «Inércia à torção aproximada» do pilar-parede, U e L,
    # pelo modelo isolado de faixas do TQS (`pilares.torcao_laminar`); critérios L106, L103 e L117 do CRITPOR
    DefinicaoCriterio("portico_torcao_laminar_divisor",
                      "Pórtico: divisor da inércia à torção laminar dos pilares com torção aproximada (L106)",
                      "Pórtico espacial", 2.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (padrão do escritório no TQS, D-1553)", ("escritório", "edifício"), _GLOBAL),
    # D-2080 (11/12/2026, .POR/.RSX do TQS V26 de uma obra real em Modelo VI): nas verticais, o pilar-parede com
    # torção aproximada tem a rigidez à flexão do feixe de faixas com a área × MULAXI (`pilares.inercia_faixas`)
    DefinicaoCriterio("portico_parede_inercia_faixas",
                      "Pórtico: pilar-parede com torção aproximada com a inércia das faixas (área × MULAXI) nas "
                      "cargas verticais, no Modelo VI (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (como o TQS, D-2080 e D-2991)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_faixa_comprimento_max",
                      "Pórtico: comprimento máximo da faixa do pilar-parede na torção laminar (L103), em m",
                      "Pórtico espacial", 1.0, 0.05, 10.0, "comprimento",
                      "critério de modelo (como o TQS, D-1553)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("portico_faixa_larguras_max",
                      "Pórtico: comprimento máximo da faixa em espessuras do pilar-parede (L117)",
                      "Pórtico espacial", 5.0, 1.0, 100.0, "adimensional",
                      "critério de modelo (como o TQS, D-1553)", ("escritório", "edifício"), _GLOBAL),
    # S.11e3d (D-1050): pilar sem viga no piso preso no plano pela laje, como o pórtico do Modelo IV do TQS (R2 da ponte)
    DefinicaoCriterio("portico_faixa_laje_pilar_solto",
                      "Pórtico: pilar sem viga no piso preso no plano por faixas da laje (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (hipótese D-1050, como o Modelo IV do TQS)", ("escritório", "edifício"),
                      _GLOBAL),
    # D-1960 (11/12/2026): no FOR0001.POR do TQS V26 da OBRA-4 os pilares de uma ilha de vigas (grupo de 1 a 3 pilares
    # ligados só entre si, fora do grupo maior do piso) também ganham as barras de diafragma; 0 volta à regra antiga
    DefinicaoCriterio("portico_faixa_ilha_max_pilares",
                      "Pórtico: ilha de vigas com até este número de pilares também ganha faixas da laje (0 desliga)",
                      "Pórtico espacial", 3.0, 0.0, 50.0, "adimensional",
                      "critério de modelo (hipótese D-1960, como o Modelo IV do TQS)", ("escritório", "edifício"),
                      _GLOBAL),
    # D-1966 (11/12/2026): no FOR0001.POR do TQS V26 da OBRA-4 a viga com a mesma laje dos dois lados (viga dentro da
    # laje) sai retangular em todos os pisos; 0 dá mesa a ela como às outras
    DefinicaoCriterio("portico_mesa_mesma_laje_retangular",
                      "Pórtico: viga com a mesma laje dos dois lados sem mesa colaborante (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (hipótese D-1966, como o Modelo IV do TQS)", ("escritório", "edifício"),
                      _GLOBAL),
    # D-1965 (11/12/2026): no FOR0001.POR do TQS V26 da OBRA-4 a mesa da viga ao lado da nervurada é limitada a metade do
    # vão livre entre as nervuras paralelas a ela (NBR 6118, 14.6.2.2, b1 ≤ 0,5·b2); 0 volta a só 0,1·a e a vizinha
    DefinicaoCriterio("portico_mesa_nervura_meio_vazio",
                      "Pórtico: mesa da viga ao lado de nervurada até metade do vão livre entre as nervuras (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (hipótese D-1965, NBR 6118 14.6.2.2 como o TQS)", ("escritório", "edifício"),
                      _GLOBAL),
    # D-3910 (26/12/2026, FOR0001.POR e FOR000xM.GRE do TQS V25 da OBRA-6): a mesa ao lado da nervurada é o meio vazio também nas
    # vigas curtas (vãos de 1,2 a 2,2 m, 0,1·a de 12 a 17 cm, meio vazio de 23,5)
    DefinicaoCriterio("portico_mesa_nervurada_sem_vao",
                      "Pórtico e grelha: mesa da viga ao lado de nervurada com a metade do vão livre entre as nervuras em qualquer vão "
                      "(1 = como o TQS; 0 = também até 0,1·a)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3910)", ("escritório", "edifício"),
                      _GLOBAL),
    # VI.11z36 (20/12/2026, D-2363): o meio vazio da D-1965 limita a mesa só na rigidez (.GRE/.POR); a flexão da viga
    # usa a mesa até 0,1·a, como o «BCs» do RELGER do TQS V26 (obra-padrão e OBRA-4); 0 = o limite também na flexão
    DefinicaoCriterio("portico_mesa_flexao_sem_meio_vazio",
                      "Pórtico: flexão da viga ao lado de nervurada com a mesa até 0,1·a, sem o limite de meio vazio da "
                      "rigidez (1 sim, 0 não)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "RELGER do TQS V26 na obra-padrão e na OBRA-4 (D-2363)", ("escritório", "edifício"), _GLOBAL),
    # VI.11x (15/12/2026, D-2318): o meio vazio da D-1965 não vale ao lado da treliçada (RELGER/VGESFS do TQS V26 na
    # obra-padrão: mesas do Piso 2 até 0,1·a do lado das vigotas); 0 = o limite também na treliçada
    DefinicaoCriterio("portico_mesa_trelicada_sem_vazio",
                      "Pórtico: mesa da viga ao lado de treliçada sem o limite de meio vazio entre as vigotas (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (RELGER do TQS V26 na obra-padrão, D-2318)", ("escritório", "edifício"),
                      _GLOBAL),
    # VI.11z5 (15/12/2026, D-2327): o TQS V26 dá à viga uma aba só por vão, a menor dos lados com laje (como a Esp.LS da
    # D-1557): obra-padrão, Piso 2, V8 vão 1 entre maciça (0,1·a = 0,364) e nervurada (meio vazio 0,2245), bf = 0,599 =
    # 0,15 + 2·0,2245 no FOR0004M.GRE e no FOR0001.POR; 0 = cada lado com a sua aba
    DefinicaoCriterio("portico_mesa_menor_aba",
                      "Pórtico e grelha: mesa da viga com uma aba só por vão, a menor dos lados com laje (1 sim, como o "
                      "TQS; 0 cada lado com a sua)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR*M.GRE e FOR0001.POR do TQS V26 na obra-padrão, D-2327)",
                      ("escritório", "edifício"), _GLOBAL),
    # VI.11e3t3 (24/12/2026, D-2734): no .GRE do TQS V26 da EST-OP-LAJES-FBO a mesa vai da face da viga até o furo da laje
    # (0,20 com o furo a 20 cm, nenhuma com ele encostado), no vão inteiro e nos dois lados; 0 = só o furo no meio da barra
    DefinicaoCriterio("portico_mesa_ate_o_furo",
                      "Pórtico e grelha: mesa da viga limitada pelo furo da laje no vão (1 sim, como o TQS; 0 só o furo "
                      "no meio da barra)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR*M.GRE e RELGER do TQS V26 na obra-padrão, D-2734)",
                      ("escritório", "edifício"), _GLOBAL),
    # D-1964 (11/12/2026): no FOR0001.POR do TQS V26 da OBRA-4 o bloco com dois ou mais pilares é UM apoio, no centro do
    # bloco, com um jogo só de molas; os pilares ligam a ele por trechos rígidos. 0 volta a um apoio por pilar
    DefinicaoCriterio("portico_bloco_no_unico",
                      "Pórtico: bloco com vários pilares com um apoio só no centro, ligado aos pilares por trechos "
                      "rígidos (1 sim, 0 um apoio por pilar); não vale no bloco flexível da fundação discretizada, sempre com um por pilar",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (hipóteses D-1964, como o Modelo IV do TQS, e D-2881)", ("escritório", "edifício"),
                      _GLOBAL),
    # P.12e6 (decisão do Eng. Rodrigo de 13/12/2026): interação solo-estrutura simplificada nos blocos sobre estacas, pelo
    # motor da calculadora de molas; desligado por padrão, como no TQS (a mola só entra quando o engenheiro a dá)
    DefinicaoCriterio("portico_molas_dos_blocos",
                      "Pórtico: base nas molas dos blocos sobre estacas pela sondagem mais próxima (0 não; 1 estacas no "
                      "meio elástico, Mindlin; 2 estacas com a ponta presa, E·A/L; 3 fundação discretizada: estacas com molas a "
                      "cada metro e sapatas em malha)",
                      "Pórtico espacial", 0.0, 0.0, 3.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, hipóteses D-2740 e D-2795)", ("escritório", "edifício"),
                      _GLOBAL),
    # SE.3d: as cinco opções do TQS, menos o furo escolhido, que pede tela
    DefinicaoCriterio("portico_molas_sondagens",
                      "Pórtico: sondagens da fundação discretizada (0 média ponderada das duas mais próximas; 1 média ponderada de "
                      "todas; 2 média simples de todas; 3 a mais próxima)",
                      "Pórtico espacial", 0.0, 0.0, 3.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, hipóteses D-2790 e D-2795)", ("escritório", "edifício"),
                      _GLOBAL),
    # SE.3e: o SISEs calcula as molas com as reações do pórtico (uma vez; outra volta é um novo processamento)
    DefinicaoCriterio("portico_molas_iteracoes",
                      "Pórtico: vezes que as molas da fundação discretizada e das estacas do radier pela sondagem são refeitas com as reações "
                      "verticais (0: molas com a carga admissível de cada estaca)",
                      "Pórtico espacial", 1.0, 0.0, 10.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, hipóteses D-2797 e D-2850)", ("escritório", "edifício"),
                      _GLOBAL),
    # SE.3c: as duas escolhas do SISEs para o bloco e, à parte, a da D-211
    DefinicaoCriterio("portico_bloco_das_estacas",
                      "Fundação discretizada: bloco sobre estacas rígido ou flexível, em malha de barras (só no contorno retangular)",
                      "Pórtico espacial", "rígido", 0.0, 0.0, "adimensional",
                      "NBR 6118:2023, 22.7.1 e 22.7.2.2 (o bloco flexível pede a análise da distribuição dos esforços); hipótese D-2880",
                      ("escritório", "edifício", "elemento"), _GLOBAL, tipo="escolha",
                      opcoes=("rígido", "flexível", "flexível se a altura for menor que a do bloco rígido (D-211)")),
    # SE.3f: no SISEs a sapata entra em malha, com o pilar preso a todos os nós dela
    DefinicaoCriterio("portico_sapatas_no_solo",
                      "Fundação discretizada: sapata com as molas do solo, em malha de barras (só no contorno retangular e sem viga alavanca)",
                      "Pórtico espacial", "rígida", 0.0, 0.0, "adimensional",
                      "NBR 6118:2023, 22.6.1 (sapata rígida ou flexível); hipótese D-2882",
                      ("escritório", "edifício", "elemento"), _GLOBAL, tipo="escolha",
                      opcoes=("rígida", "flexível", "flexível se a altura for menor que a da sapata rígida (22.6.1)", "base dos critérios")),
    # SE.5f (D-2851): a placa do SISEs tem a inércia bruta; as outras lajes sobre base elástica, a redução `inercia_lajes`
    DefinicaoCriterio("portico_radier_estacas_inercia",
                      "Radier com estacas pela sondagem: redução da inércia à flexão no pórtico (1: inércia bruta, como o SISEs do TQS)",
                      "Pórtico espacial", 1.0, 0.1, 1.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, D-2851)", ("escritório", "edifício"),
                      _GLOBAL),
    DefinicaoCriterio("portico_molas_vertical_minimo",
                      "Fundação discretizada: fator sobre o CRV no modelo de molas mínimas das estacas",
                      "Pórtico espacial", 1.0, 0.1, 10.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, hipótese D-2797)", ("escritório", "edifício"),
                      _GLOBAL),
    DefinicaoCriterio("portico_molas_vertical_maximo",
                      "Fundação discretizada: fator sobre o CRV no modelo de molas máximas das estacas",
                      "Pórtico espacial", 1.0, 0.1, 10.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, hipótese D-2797)", ("escritório", "edifício"),
                      _GLOBAL),
    DefinicaoCriterio("portico_molas_vertical_portico",
                      "Fundação discretizada: fator sobre o CRV no pórtico do edifício",
                      "Pórtico espacial", 1.0, 0.1, 10.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, hipótese D-2797)", ("escritório", "edifício"),
                      _GLOBAL),
    DefinicaoCriterio("portico_molas_horizontal_minimo",
                      "Fundação discretizada: fator sobre o CRH no modelo de molas mínimas das estacas",
                      "Pórtico espacial", 1.0, 0.1, 10.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, hipótese D-2797)", ("escritório", "edifício"),
                      _GLOBAL),
    DefinicaoCriterio("portico_molas_horizontal_maximo",
                      "Fundação discretizada: fator sobre o CRH no modelo de molas máximas das estacas",
                      "Pórtico espacial", 1.0, 0.1, 10.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, hipótese D-2797)", ("escritório", "edifício"),
                      _GLOBAL),
    DefinicaoCriterio("portico_molas_horizontal_portico",
                      "Fundação discretizada: fator sobre o CRH no pórtico do edifício",
                      "Pórtico espacial", 1.0, 0.1, 10.0, "adimensional",
                      "critério de modelo (interação solo-estrutura, hipótese D-2797)", ("escritório", "edifício"),
                      _GLOBAL),
    # IP.2c (D-1372): a laje como mola no pórtico do Modelo IV, na base do pilar que nasce nela e no apoio elástico na
    # planta (fundação fictícia do TQS), com a rigidez tirada da grelha da planta (o Modelo VI do TQS a tem no pórtico)
    DefinicaoCriterio("portico_mola_da_laje",
                      "Pórtico: base do pilar que nasce em laje com a rigidez da laje (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (hipótese D-1372, como a laje do Modelo VI do TQS)", ("escritório", "edifício"),
                      _GLOBAL),
    DefinicaoCriterio("portico_apoio_na_planta_com_laje",
                      "Pórtico: o apoio elástico na planta (fundação fictícia) soma a rigidez da laje às molas digitadas, no Modelo IV "
                      "(0 = só as molas digitadas, como o TQS; 1 = com a laje)",
                      "Pórtico espacial", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4j, D-3137: FOR0001.POR da OBRA-12)", ("escritório", "edifício"),
                      _GLOBAL),
    # IP.2e (D-1373): o giro que a laje carregada impõe à base do pilar que nasce nela (equivalente de Thévenin)
    DefinicaoCriterio("portico_giro_da_laje",
                      "Pórtico: base do pilar que nasce em laje recebe o giro da laje carregada (1 sim, 0 não)",
                      "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (hipótese D-1373, como a laje do Modelo VI do TQS)", ("escritório", "edifício"),
                      _GLOBAL),
    # IP.2i (D-1377): a rigidez da laje na base com os termos cruzados entre Z e os giros (matriz 3 × 3)
    DefinicaoCriterio("portico_mola_da_laje_acoplada",
                      "Pórtico: rigidez da laje na base do pilar que nasce em laje com os termos cruzados (1 sim, 0 só "
                      "a diagonal)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (hipótese D-1377, como a laje do Modelo VI do TQS)", ("escritório", "edifício"),
                      _GLOBAL),
    # IP.2k (D-1410): o recalque da laje carregada na base do pilar que nasce nela (a base desce com a laje)
    DefinicaoCriterio("portico_recalque_da_laje",
                      "Pórtico: base do pilar que nasce em laje recebe o recalque da laje carregada (1 sim, 0 só os "
                      "giros)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (hipótese D-1410, como a laje do Modelo VI do TQS)", ("escritório", "edifício"),
                      _GLOBAL),
    # K.3: critérios da grelha do pavimento (Modelo IV), com os padrões do TQS V22 do mapa de calibração
    # (docs/validacao/parametros-calibracao.md, G1, G2 e G7 a G9). Efeito a conferir nos CT-C1 e CT-C3.
    DefinicaoCriterio("grelha_divisor_torcao_lajes", "Grelha: divisor da inércia à torção das barras de laje",
                      "Modelo de grelha", 6.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (G1)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_divisor_torcao_vigas", "Grelha: divisor da inércia à torção das vigas",
                      "Modelo de grelha", 100.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (G2)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_apoio_elastico_independente",
                      "Grelha: cada viga apoia no pilar numa mola própria (1 sim; 0 apoio simples comum)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (G7)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_redmol", "Grelha: divisor da mola das vigas no pilar (REDMOL)",
                      "Modelo de grelha", 4.0, 0.1, 100.0, "adimensional",
                      "critério de modelo (G8)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # AT.2c (D-2295, rodada AT.2b no TQS V26): engastamento parcial das vigas nos pilares por momento imposto,
    # M = f·M_el nas pontas da viga apoiada (`grelha.engaste_parcial_nos_pilares`); ENGVIG do CRITGRE, 1 no de fábrica
    DefinicaoCriterio("grelha_engaste_parcial_vigas",
                      "Grelha: engastamento parcial das vigas nos apoios (1 = elástico; 0 = articulado)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2295)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_lepmol", "Grelha: multiplicador da largura do pilar fictício (LEPMOL)",
                      "Modelo de grelha", 1.0, 0.1, 10.0, "adimensional",
                      "critério de modelo (G9)", ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_g11_fator_espessura",
                      "Grelha: comprimento máximo do pilar fictício do G11, em espessuras da barra de laje",
                      "Modelo de grelha", 1.5, 0.1, 10.0, "adimensional",
                      "critério de modelo (medido no CT-D1 e no Mod-Padrão, D-186)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2308 (14/12/2026, FOR0005M.GRE do TQS V26 da obra-padrão, Tipo): a linha y = 4,90 que chega à face do P8 (com a
    # V5 passando) não tem nó no cruzamento com a x = 9,80, 5 cm antes da face, como na laje lisa da D-1071
    DefinicaoCriterio("grelha_cruzamento_junto_face_todo_pilar",
                      "Grelha: sem nó no cruzamento de linhas de laje a até 5 cm da face de qualquer pilar (1, como o "
                      "TQS; 0 só no pilar sem viga no meio da laje, D-1071)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1071, D-2308)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2309 (14/12/2026, FOR0004M.GRE do TQS V26 da obra-padrão, Piso 2): a linha y = 9,90 que só chega à face do
    # P11 de canto tem a ponta própria de 1 cm (0,15 → 0,16) e a vigota x = 0,155, dentro dessa ponta, passa sem nó
    DefinicaoCriterio("grelha_cruzamento_na_ponta_do_pilar",
                      "Grelha: sem nó no cruzamento de linhas de laje dentro da ponta plastificada (1 cm) da linha que "
                      "só chega à face do pilar (1, como o TQS; 0 cria o nó)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2309)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2536 (22/12/2026, FOR*M.GRE do EST-OP-PROTENDIDAS-19V, TQS V25): na planta maciça a y = 15,75, 5 cm antes da face
    # dos pilares de borda P10 (Tipo 1) e P11 (Cobertura), não tem nó com as linhas que só chegam a eles
    DefinicaoCriterio("grelha_cruzamento_junto_face_linha_que_chega",
                      "Grelha: na planta maciça, sem nó no cruzamento de linhas de laje a até 5 cm da face também na linha "
                      "que só chega à face do pilar (1, como o TQS; 0 só dentro da ponta plastificada de 1 cm, D-2309)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2536)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2339 (16/12/2026, FOR0004M.GRE do TQS V26 da obra-padrão, Piso 2): na planta nervurada (grelha do NERVURA.DAT,
    # D-2300) junto da face do pilar com viga só o cruzamento entre faixas da treliçada fica sem nó (P2: y = 0,155 pela
    # x = 4,90, 3 cm); a maciça (P16: x = 7,35 pela y = 4,90, 2,5 cm) e a vigota guardam o nó
    DefinicaoCriterio("grelha_cruzamento_face_planta_nervurada",
                      "Grelha: na planta com laje nervurada ou treliçada, junto da face do pilar com viga (até 5 cm) só "
                      "o cruzamento com faixa da treliçada (borda, transversal de borda, travamento) fica sem nó (1, como "
                      "o TQS; 0 = a regra da planta maciça, D-2308/D-2309)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2339)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2413 (20/12/2026, FOR0003M.GRE do TQS V25 do modelo de geometria, Piso 1): na laje nervurada a linha que
    # atravessa o pilar com a ponta de 1 cm não cria nó no cruzamento a até 5 cm do início da ponta (P3: a nervura
    # x = 11,743 passa direto pela faixa maciça y = 0,182, 4,7 cm antes da ponta 11,79 → 11,80)
    DefinicaoCriterio("grelha_cruzamento_ponta_nervurada",
                      "Grelha: na laje nervurada, sem nó no cruzamento a até 5 cm do início da ponta plastificada (1 cm) "
                      "da linha que atravessa o pilar (1, como o TQS; 0 cria o nó)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2413)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2560 (22/12/2026, FOR0006M.GRE da Cobertura do EST-OP-TRANS-5, TQS V26): o pilar que nasce na laje maciça tira
    # o cruzamento da malha a até 5 cm da face dele, como o pilar que apoia a laje (D-1071)
    DefinicaoCriterio("grelha_cruzamento_junto_pilar_nasce_laje",
                      "Grelha: na laje maciça, sem nó no cruzamento da malha a até 5 cm da face do pilar que nasce nela "
                      "(1, como o TQS; 0 cria o nó)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2560)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2414 (20/12/2026, FOR0004M.GRE do TQS da obra-padrão, Piso 2, L9 Atex): com as células da D-1941, a célula da
    # fileira de ponta sem fôrma (faixa maciça de borda) com o centro dentro da viga de borda não dá linha que atravesse
    # a faixa
    DefinicaoCriterio("grelha_nervurada_celula_borda_sem_linha",
                      "Grelha: com as células sem fôrma como o TQS, a célula da faixa maciça de borda (fileira de ponta "
                      "sem fôrma) com o centro dentro da viga de borda não começa linha que atravesse a faixa (1, como "
                      "o TQS; 0 cria a linha)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2414)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2415 (21/12/2026, FOR0003M.GRE do TQS V25 do modelo de geometria, Piso 1): a nervura da nervurada com largura
    # tributária menor que o intereixo (junto do pilar girado P11 e das bordas) tem a T do intereixo inteira no TQS
    DefinicaoCriterio("grelha_nervura_mesa_minima_intereixo",
                      "Grelha: na laje nervurada, a nervura com largura tributária menor que o intereixo segue com a "
                      "seção T do intereixo inteira (1, como o TQS; 0 escala a T pela largura tributária)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2415)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2418 (21/12/2026, .GRE do TQS V25 do modelo de geometria, Piso 1, e da obra-padrão, Piso 2): a nervura com
    # largura tributária maior que o intereixo (junto da faixa de borda ou do pilar) também tem a T do intereixo no TQS
    DefinicaoCriterio("grelha_nervura_mesa_maxima_intereixo",
                      "Grelha: na laje nervurada, a nervura com largura tributária maior que o intereixo (junto da "
                      "faixa de borda ou do pilar) fica com a seção T do intereixo (1, como o TQS; 0 alarga a mesa)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2418)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2419 (21/12/2026, .GRE do TQS V25): as barras RIGID que ligam a laje e a viga ao pilar são elásticas (10·E,
    # seção 1 × 1 m); o elo de corpo rígido muda a parte da carga que passa pela viga junto do pilar
    DefinicaoCriterio("grelha_elo_elastico_tqs",
                      "Grelha: os elos rígidos (laje e viga até o pilar, encontros) como as barras RIGID do TQS, "
                      "elásticas com 10 vezes o E do concreto e seção 1 × 1 m (1, como o TQS; 0 corpo rígido)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2419)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-3784 (26/12/2026, FOR0004M.GRE do TQS V26 do EST-OP-OBLIQUA, Tipo): na maciça os 5 cm contam do início da ponta de 1 cm
    DefinicaoCriterio("grelha_cruzamento_ponta_macica",
                      "Grelha: na laje maciça, o cruzamento junto do pilar fica sem nó até a distância mínima contada do início da "
                      "ponta plastificada (1, como o TQS; 0 contada da face do pilar)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3784)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-3785 (26/12/2026, FOR0004M.GRE do TQS V26 do EST-OP-OBLIQUA, Tipo): cruzamentos entre a face e o eixo da viga a 45° (V9)
    DefinicaoCriterio("grelha_cruzamento_faixa_viga_obliqua",
                      "Grelha: na laje maciça, as linhas da malha se cruzam com nó também entre a face e o eixo da viga oblíqua, e vão "
                      "de eixo a eixo no canto de duas vigas (1, como o TQS; 0 só fora das faixas das vigas)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3785)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2420 (21/12/2026, FOR0003M.GRE do TQS V25 do modelo de geometria, Piso 1): no capitel, junto do pilar sem viga,
    # só o cruzamento na ponta de 1 cm fica sem nó (P6, 0,5 cm da face); além dela o nó fica (P7 girado, 4,5 cm da face)
    DefinicaoCriterio("grelha_cruzamento_ponta_capitel",
                      "Grelha: no capitel da laje nervurada, junto do pilar sem viga, só o cruzamento na ponta plastificada "
                      "(1 cm) fica sem nó; além dela, até 5 cm da face, o nó fica (1, como o TQS; 0 sem nó até 5 cm)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2420)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2416 (21/12/2026, FOR0003M.GRE do TQS V25 do modelo de geometria, Piso 1, capitéis do P6 e do P7): a fileira de
    # células antes da primeira nervura da caixa do capitel segue como célula sem fôrma nas linhas dos centros; nós nas
    # faces da caixa; a linha do centro que acaba numa célula do capitel para na face da caixa
    DefinicaoCriterio("grelha_capitel_celula_de_entrada",
                      "Grelha: no capitel da nervurada, a fileira de células antes da primeira nervura da caixa segue "
                      "como célula sem fôrma, com nós nas faces da caixa (1, como o TQS; 0 como antes)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2416)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2460 (VI.11e2, FOR0005M.GRE do Tipo do EST-OP-LAJES, TQS V25, e LAJEPLAN.DAT de fábrica): no capitel da laje
    # MACIÇA a malha ganha linhas a mais (divisões adicionais, 1: 35 → 17,5 cm) só dentro do capitel e as barras dele têm
    # a altura do capitel, a largura da malha dividida e a inércia à flexão dividida por 2 (torção como a laje)
    DefinicaoCriterio("grelha_capitel_macica_divisor_flexao",
                      "Grelha: divisor da inércia à flexão das barras do capitel da laje maciça (1 não divide)",
                      "Modelo de grelha", 2.0, 1.0, 100.0, "adimensional",
                      "critério de modelo (D-2460; «Divisor de inercia a flexao dos capiteis» do TQS)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_capitel_macica_divisoes",
                      "Grelha: divisões adicionais da malha dentro do capitel da laje maciça (0 = a malha da laje)",
                      "Modelo de grelha", 1.0, 0.0, 4.0, "adimensional",
                      "critério de modelo (D-2460; «Divisoes adicionais p/discret capiteis» do TQS)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2461 (VI.11e3, FOR0005M.GRE do Tipo do EST-OP-LAJES, TQS V25): na laje MACIÇA, a linha da malha que corre
    # sobre a borda de um furo (shaft de 1,00 × 1,50 com as bordas x = 7,00 e y = 7,00 nas linhas da malha de 35 cm)
    # não tem barra ao longo do furo; só os trechos fora dele. Antes ficava como linha de bordo (K.3c, D-56). Desligado:
    # no placar mexe só 0,006 tf·m no P7 e muda os reforços dos furos do CT-25d (picos na borda do furo maiores)
    DefinicaoCriterio("grelha_furo_sem_linha_na_borda",
                      "Grelha: laje maciça sem barra da malha ao longo da borda de um furo (1, como o TQS; 0 com a "
                      "linha de bordo no furo)",
                      "Modelo de grelha", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2461)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11g4 (25/12/2026; D-3513): poço rente à V5 no FOR0004M.GRE do EST-OP-NUCLEO (TQS V26.8)
    DefinicaoCriterio("grelha_laje_ate_o_furo_encostado",
                      "Grelha: trecho da laje maciça do eixo da viga ao furo encostado nela (1, como o TQS; 0 = sem barra)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR0004M.GRE do EST-OP-NUCLEO; D-3513)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11e6c (24/12/2026; D-192, D-1070 e D-2337): laje lisa maciça com bordo livre no .GRE do TQS V25 (EST-OP-LAJES-PUN)
    DefinicaoCriterio("grelha_bordo_livre_tqs",
                      "Grelha: malha da maciça junto do bordo livre como o TQS (1, padrão): sem barra sobre o próprio bordo, "
                      "seção inteira na linha junto dele e sem linha extra no pilar que já recebe uma; 0 = como antes",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR000xM.GRE dos três pisos do EST-OP-LAJES-PUN; D-192, D-1070, D-2337)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_g11_divisor_rotacao", "Grelha: divisor da mola de rotação do G11 (apoio da laje no pilar)",
                      "Modelo de grelha", 4.0, 0.1, 100.0, "adimensional",
                      "critério de modelo (apoio elástico independente da laje, G11, D-186; a conferir no CT-C4)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_g11_divisor_z", "Grelha: divisor da mola vertical do G11 (apoio da laje no pilar)",
                      "Modelo de grelha", 4.0, 0.1, 100.0, "adimensional",
                      "critério de modelo (apoio elástico independente da laje, G11, D-186; a conferir no CT-C4)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_lance_fundacao",
                      "Grelha: lance fictício abaixo da planta em que o pilar nasce (molas G7), em m",
                      "Modelo de grelha", 1.0, 0.1, 20.0, "comprimento",
                      "critério de modelo (medido no .GRE do Mod-Padrão, S.3c-3, D-183)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_plastifica_lajes_vigas", "Grelha: plastificar as barras de laje sobre as vigas (1 = sim)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (G12; por viga desde a P.12c-laje5, D-892)",
                      ("escritório", "edifício", "pavimento", "elemento"), _GRELHA),
    # D-2300 (VI.11g, 14/12/2026): na planta com laje nervurada ou treliçada o TQS gera a grelha com o NERVURA.DAT, que
    # de fábrica não plastifica os extremos das barras sobre as vigas (linha 15 = 0); a vigota da treliçada segue com o
    # divisor especial dela. 1 = plastificar como na planta de lajes maciças (comportamento anterior à D-2300).
    DefinicaoCriterio("grelha_nervurada_plastifica_extremos",
                      "Grelha: na planta com nervurada ou treliçada, plastificar as barras de laje sobre as vigas (1 = sim)",
                      "Modelo de grelha", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (NERVURA.DAT do TQS, linha 15, D-2300)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2302 (VI.11i, 14/12/2026): o TQS liga a ponta da viga apoiada noutra viga (o giro passa; a torção da que
    # recebe fica com J/100) e não põe rótula: FOR0005M.GRE da obra-padrão, V10 sobre a V5 com M = −0,55 kN·m na ponta.
    # 0 = rótula do giro na ponta apoiada (D-51, comportamento anterior à D-2302).
    DefinicaoCriterio("grelha_viga_apoiada_continua",
                      "Grelha: ponta da viga apoiada em outra viga ligada, sem rótula (1 = sim, como o TQS)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.GRE do TQS, D-2302)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2303 (VI.11i, 14/12/2026): o TQS grava a ponta plastificada da laje sobre a viga como barra própria de
    # cpsljp (0,01 m, I/40) junto ao eixo; 0 = um trecho só da face ao eixo com a inércia equivalente (D-377).
    DefinicaoCriterio("grelha_ponta_plastificada_barra_propria",
                      "Grelha: ponta plastificada da laje sobre a viga como barra própria junto ao eixo (1 = sim)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.GRE do TQS, D-2303)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2304 (VI.11j, 14/12/2026): o TQS não gera a linha da malha que cai exatamente sobre a face de uma viga
    # (FOR0003M.GRE da obra-padrão, vigas de 20 cm, malha de 35 cm); 0 = a linha fica (comportamento anterior).
    DefinicaoCriterio("grelha_linha_na_face_viga_sai",
                      "Grelha: a linha da malha exatamente sobre a face de uma viga sai (1 = sim, como o TQS)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.GRE do TQS, D-2304)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_divisor_plastificacao", "Grelha: divisor da inércia à flexão do trecho plastificado",
                      "Modelo de grelha", 40.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (divisor 40, G12)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # FR.4a (D-1065, D-1164): engastamento da laje na viga de desnível. O TQS mantém a laje contínua sobre a viga
    # (o rebaixo não muda a ligação; engaste parcial só pelo «Vincular» do bordo); o procedimento França 9504 articula
    # o bordo com desnível até 20 cm e usa δ = 0,70 acima disso. Padrão = o do TQS (D-1065), França como opção.
    DefinicaoCriterio("grelha_desnivel_engaste",
                      "Grelha: engastamento das lajes pelo desnível sobre a viga (0 = contínuo, como o TQS; 1 = pelo "
                      "desnível, procedimento França 9504)",
                      "Modelo de grelha", 0.0, 0.0, 1.0, "adimensional",
                      "D-1065 (padrão igual ao TQS); procedimento França 9504 como opção; D-1164",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_desnivel_limite_articulado",
                      "Grelha: desnível entre lajes até o qual o bordo sobre a viga fica articulado (com o "
                      "engastamento pelo desnível)",
                      "Modelo de grelha", 0.20, 0.0, 2.0, "comprimento",
                      "procedimento França 9504 (20 cm, D-1065); D-1164",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_desnivel_fator_engaste",
                      "Grelha: fator de engastamento δ do bordo com desnível acima do limite (0 = articulado; 1 = "
                      "contínuo)",
                      "Modelo de grelha", 0.70, 0.0, 1.0, "adimensional",
                      "procedimento França 9504 (δ = 0,70, D-1065); mola pelo fator de fixação de Monforton e Wu "
                      "(1963); D-1164",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-377 (rodada R2 da ponte, 29/11/2026): o TQS plastifica só uma ponta da barra de laje no eixo da viga
    # (LAJEPLAN.DAT, cpsljp, igual no padrão da V26), não o trecho todo da face ao eixo.
    # D-2239 (VI.11f, 14/12/2026): a ponta é de 1 cm, não 0,01 cm: no FOR*M.GRE da obra-padrão (TQS V26, fábrica) a
    # barra de seção plastificada (I/40) vai de 12,49 a 12,50 m (coordenadas em m); o 0,01 do cpsljp está em metros
    DefinicaoCriterio("grelha_comprimento_plastificado",
                      "Grelha: comprimento da ponta plastificada das barras de laje sobre as vigas (cpsljp; maior que "
                      "meia viga = da face ao eixo)",
                      "Modelo de grelha", 0.01, 0.00001, 1.0, "comprimento",
                      "critério de modelo (G12, LAJEPLAN.DAT do TQS V26: 0,01 m, D-377, D-2239)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d2 (D-94): laje sobre pilar sem viga (G11, G13 e G14 do mapa de calibração, padrões do TQS V22)
    DefinicaoCriterio("grelha_apoio_laje_pilar_independente",
                      "Grelha: cada barra de laje que chega ao pilar apoia numa mola própria (1 sim; 0 nó comum no "
                      "centroide do pilar)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (G11)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-1070 (R4 da ponte, 30/11/2026): no .GRE do Piso 1 do EST-TESTE-VALIDACAO (TQS V26) o pilar no meio da laje lisa,
    # sem viga, tem um nó só no centroide (Z preso, giros do pilar inteiro) e as linhas de laje chegam a ele por barras
    # rígidas; não há apoio G11 por face
    DefinicaoCriterio("grelha_pilar_sem_viga_no_centroide",
                      "Grelha: pilar sem viga na planta (no meio da laje) recebe a laje num nó comum no centroide, "
                      "como com o G11 desligado (1 sim; 0 segue o G11)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (medido no .GRE do TQS V26, D-1070)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-1931 (VI.10b3j, 11/12/2026): no .GRE do TQS V26 a linha de laje que ATRAVESSA o pilar (entra numa face e sai na
    # oposta para laje) vai ao nó do centroide por barras rígidas também no pilar com viga (OBRA-2 P29, OBRA-11 P7);
    # o G11 por face fica para a linha que termina no pilar
    DefinicaoCriterio("grelha_linha_atravessa_pilar_no_centroide",
                      "Grelha: linha de laje que atravessa o pilar (com ou sem viga) apoia num nó comum no centroide, "
                      "como o TQS (1 sim; 0 segue o G11 por face)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (medido no .GRE do TQS V26, D-1931)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-1972 (OBRA-9, P101 do Superior, .GRE do TQS V22): a linha de laje que chega à face do pilar e só cruzaria o eixo
    # da viga dentro do pilar apoia no pilar (G11), não na viga. D-1937 (VI.10b3o): ligado por padrão, conferido no .GRE
    # do TQS V26 da OBRA-2 (Cobertura, 34 de 37 apoios com a mola de laje do TQS) e da OBRA-1 (Superior, 13 de 15)
    DefinicaoCriterio("grelha_laje_no_pilar_antes_da_viga",
                      "Grelha: linha de laje que chega à face do pilar e só cruza o eixo da viga dentro dele apoia no "
                      "pilar (G11), como o TQS (1 sim; 0 vai à viga, hipótese da D-91)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (medido no .GRE do TQS V22 da OBRA-9, D-1972, e do TQS V26 das OBRA-1 e "
                      "OBRA-2, D-1937)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-1976 (OBRA-9, P13 do Superior e P10 da Cobertura, .GRE do TQS V22): a vigota da treliçada que chega à face do
    # pilar e do outro lado corre dentro da faixa de uma viga paralela atravessa o pilar e segue até o próximo apoio
    DefinicaoCriterio("grelha_vigota_atravessa_pilar",
                      "Grelha: vigota da treliçada que chega à face do pilar e, do outro lado, corre dentro da viga "
                      "paralela atravessa o pilar e segue até a viga ou o pilar seguinte, como o TQS (1 sim; 0 apoia "
                      "na face pelo G11)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (medido no .GRE do TQS V22 da OBRA-9, D-1976)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2101 (OBRA-9, L206 junto do P14, .GRE do TQS V22): a nervura de travamento da treliçada que chega ao pilar do
    # canto reentrante acaba solta na face, sem o apoio G11 da laje no pilar. D-3855: no TQS V25 (a mesma obra remontada) ela
    # vai por barra rígida ao apoio do centro do pilar
    DefinicaoCriterio("grelha_travamento_solto_no_pilar",
                      "Grelha: nervura de travamento da treliçada que chega à face do pilar do canto reentrante (do "
                      "outro lado, dentro da viga paralela, aquém do eixo; nenhuma viga cortando dentro do pilar) "
                      "vai por barra rígida ao centro do pilar, como o TQS V25 (2); acaba solta, como o V22 (1); apoia na "
                      "face pelo G11 (0)",
                      "Modelo de grelha", 2.0, 0.0, 2.0, "adimensional",
                      "critério de modelo (medido nos .GRE do TQS V22 e V25 da OBRA-9, D-2101 e D-3855)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_laje_na_viga_do_contorno",
                      "Grelha: com duas vigas quase no mesmo eixo, em níveis diferentes, a laje apoia na viga que está no "
                      "contorno dela (1 = sim, como o TQS; 0 = na primeira que a linha encontra)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4c, D-2980: FOR0006MSE.GRE da OBRA-10)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_vigas_no_mesmo_eixo_nos_comuns",
                      "Grelha e pórtico: o nó da laje numa viga é também da outra viga cujo eixo passa a menos da "
                      "precisão de igualar nós (1 = sim, como o TQS; 0 = cada viga com os seus nós)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4c, D-2981: FOR0006MSE.GRE e FOR0001.POR da OBRA-10)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_rampa_separada_da_viga",
                      "Grelha: a viga inclinada (rampa) no mesmo eixo de uma viga plana tem nós próprios e leva só a laje da "
                      "rampa; as duas se ligam só onde as alturas se encontram (1 = sim, como o TQS; 0 = nós comuns no eixo)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11h5, D-2998: FOR0005M.GRE da OBRA-8)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_base_elastica_volta_as_vigas",
                      "Pórtico (Modelo IV): a reação do solo sob a laje em base elástica cercada de vigas volta às vigas, na mais perto de "
                      "cada nó da malha (1 = sim, como o TQS; 0 = fica no solo)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11h6, D-3124: FOR0003M.GRE e FOR0001.POR da OBRA-8)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_cruzamento_junto_viga_sem_no",
                      "Grelha: a linha da laje que termina numa viga passa sem nó pelas linhas a até 5 cm do eixo dela (a distância mínima "
                      "do contorno; 1 = sim, como o TQS; 0 = com nó)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11h6, D-3126: CRITGRE.DAT e .GRE das OBRA-7 e OBRA-8)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_cruzamento_dentro_da_viga",
                      "Grelha: na laje com nervuras, nó onde duas linhas se cruzam entre a face e o eixo de uma viga inclinada "
                      "(1 = sim, como o TQS; 0 = as linhas passam sem se ligar)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j4, D-3899: FOR0004M, FOR0005M e FOR0006M.GRE da OBRA-6)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_cruzamento_toco_pilar_viga",
                      "Grelha: nó no cruzamento com o toco da laje entre a face do pilar e a viga, até 10 cm mais a ponta plastificada "
                      "(1 = sim, como o TQS; 0 = vale a distância mínima à ponta)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j6, D-4082: FOR0005M e FOR0006M.GRE da OBRA-6)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_pilar_circular_poligono",
                      "Grelha: pilar circular como polígono de 16 lados (1 = sim, como o TQS; 0 = círculo)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j6, D-4083: FOR0003M a FOR0005M.GRE da OBRA-9)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_transversal_ate_a_vigota",
                      "Grelha: transversal da treliçada limitada de vigota a vigota chega à vigota mesmo quando a faixa de uma viga "
                      "a corta logo antes dela (1 = sim, como o TQS; 0 = para na faixa da viga)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4c, D-2982: FOR0007M.GRE da OBRA-10)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_vigota_solta_na_faixa_da_viga",
                      "Grelha: a vigota da treliçada que entra sem apoio na faixa de uma viga paralela segue dentro dela até o "
                      "próximo apoio (1 = sim, como o TQS; 0 = para na faixa, solta)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4i, D-3138: FOR0006M.GRE da OBRA-10)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_faixa_curta_sem_barra",
                      "Grelha: faixa maciça de borda da treliçada mais curta que um bloco não tem barra; a carga dela vai às "
                      "vigotas (1 = sim, como o TQS; 0 = com barra)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4c, D-2984, hipótese: FOR0005M.GRE da OBRA-10, L102)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_faixa_larga_transversais",
                      "Grelha: na faixa maciça de borda da treliçada em que cabe uma fileira de blocos, as barras transversais seguem a "
                      "divisão dos blocos (1 = sim, como o TQS; 0 = só os travamentos)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4j, D-3136: FOR*M.GRE das OBRA-9 e OBRA-12)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2102 (OBRA-3, Cobertura, P19, e OBRA-13, Superior, P11, .GRE do TQS V22): a linha da treliçada também
    # atravessa o pilar saindo no sentido decrescente da coordenada
    DefinicaoCriterio("grelha_vigota_atravessa_pilar_decrescente",
                      "Grelha: a linha da treliçada atravessa o pilar também quando sai dele no sentido decrescente "
                      "da coordenada, como o TQS (1 sim; 0 só no crescente, como a D-1976)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (medido no .GRE do TQS V22 da OBRA-3 e da OBRA-13, D-2102)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_comprimento_plastificado_pilar",
                      "Grelha: comprimento da ponta plastificada (G13) das barras de laje na face do pilar sem viga, "
                      "com barras rígidas dentro do pilar (0 = sem ponta)",
                      "Modelo de grelha", 0.01, 0.0, 1.0, "comprimento",
                      "critério de modelo (CRITGRE.DAT do TQS V26, barras de comprimento pequeno 0,01 m; .GRE, D-1070)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-1083 (06/12/2026, achado A2 do CT-D4): o TQS V26 põe a mesma ponta (0,01 m, I/40) na barra maciça que apoia na
    # face do pilar de borda pelo G11 (.GRE do Piso 1 do EST-CT-D4-P2)
    DefinicaoCriterio("grelha_ponta_plastificada_pilar_g11",
                      "Grelha: ponta plastificada (G13) também na barra de laje maciça que apoia na face do pilar pelo "
                      "apoio independente G11 (1, como o TQS; 0, só no pilar sem viga)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.GRE e .RSX do TQS V26, D-1083)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11z (15/12/2026, D-2322): na planta com laje nervurada o TQS V26 não põe essa ponta na laje maciça (.GRE da
    # obra-padrão: Piso 2 com nervurada, 0 de 23 barras maciças no G11 com ponta; Transição, Tipo e Cobertura só com
    # maciças, todas com ponta; Piso 2 do EST-CT-D4-P2, nervurada, também sem)
    DefinicaoCriterio("grelha_ponta_g11_com_nervurada",
                      "Grelha: ponta plastificada (G13) da laje maciça no G11 também na planta que tem laje nervurada "
                      "(0, como o TQS: sem a ponta nessa planta; 1, com a ponta)",
                      "Modelo de grelha", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.GRE do TQS V26 na obra-padrão, D-2322)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_plastifica_lajes_pilar",
                      "Grelha: plastificar as barras de laje dentro do pilar sem barras rígidas (1 = sim)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (pilar no meio da laje, G13)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_barras_rigidas_pilar", "Grelha: barras rígidas da laje dentro do pilar (1 = cria)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (G14)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d4: a folga fixa de 2 cm (D-56/K.3) vira critério; vale também para a vizinha da mesa da seção T no pórtico
    DefinicaoCriterio("grelha_folga_laje_viga",
                      "Grelha: folga além da meia largura da viga em que a ponta da barra de laje ainda liga nela",
                      "Modelo de grelha", 0.02, 0.0, 0.20, "comprimento",
                      "critério de modelo (hipótese do K.3, a conferir no CT-C4)", ("escritório", "edifício", "pavimento"),
                      _GRELHA),
    # K.3d7a: inércia T das vigas na grelha (TQS: a seção da barra de viga do .GRE tem a inércia da seção T e a torção
    # da alma); mesa pela regra do pórtico, item 14.6.2.2 (D-53), com o critério próprio da grelha
    DefinicaoCriterio("grelha_mesa_capa_nervurada", "Grelha: mesa colaborante da viga ao lado de laje nervurada ou "
                      "treliçada, com a espessura da capa (1 sim, como o TQS; 0 sem mesa)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (S.3c3, D-1056, D-1557)", ("escritório", "edifício"), _GLOBAL),
    # VI.11z5 (15/12/2026, D-2326): na grelha do TQS V26 a viga ao lado de laje treliçada fica retangular (obra-padrão,
    # Piso 2, FOR0004M.GRE: V1, V2, V3, V5, V6 com a treliçada de capa 0,04, seção sem mesa); a nervurada segue com a
    # mesa da capa (D-1056). D-2326b (16/12/2026): só na rigidez (a mesa da capa segue na flexão,
    # como o BCs do RELGER); padrão 1 com a D-2339 (o nó a mais no P2 era a compensação que faltava; placar 48)
    DefinicaoCriterio("grelha_mesa_trelicada_retangular", "Grelha: viga ao lado de laje treliçada sem mesa colaborante "
                      "dos dois lados na rigidez (1 sim, como o .GRE do TQS; 0 com a mesa da capa)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR0004M.GRE do TQS V26 na obra-padrão, D-2326)", ("escritório", "edifício"),
                      _GLOBAL),
    # VI.11f4d (25/12/2026, D-2985): no Modelo VI a laje nervurada ou treliçada não dá mesa à viga na rigidez (D-1415), mas a
    # flexão usa a mesa da capa (VIGAS/RELGER.LST da OBRA-10: Esp.LS 0,04 e BCs 0,36 a 1,61 nas vigas da Cobertura)
    DefinicaoCriterio("grelha_mesa_vi_na_flexao", "Modelo VI: a flexão da viga ao lado de laje nervurada ou treliçada "
                      "usa a mesa da capa (1 sim, como o TQS; 0 seção retangular)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (RELGER do TQS V26, D-2985); largura pelo item 14.6.2.2 da NBR 6118",
                      ("escritório", "edifício"), _GLOBAL),
    # VI.11e3e5 (22/12/2026, D-2551): ao lado de nervurada UNIDIRECIONAL a viga fica retangular na grelha e no pórtico do
    # TQS V26 (EST-OP-LAJES-UNI2, Piso 1: 142 barras 15 × 50 sem mesa no FOR0003M.GRE; I2 = 0,4·b·h³/12 no FOR0001.POR),
    # mesmo com a capa de 5 cm, que na bidirecional dá mesa (D-2307); a flexão segue com a mesa da capa (BCs do RELGER)
    DefinicaoCriterio("portico_mesa_nervurada_uni_retangular", "Grelha e pórtico: viga ao lado de laje nervurada "
                      "unidirecional sem mesa colaborante dos dois lados na rigidez (1 sim, como o TQS; 0 com a mesa "
                      "da capa)", "Pórtico espacial", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.GRE e .POR do TQS V26, D-2551)", ("escritório", "edifício"), _GLOBAL),
    DefinicaoCriterio("grelha_secao_t", "Grelha: mesa colaborante das lajes na inércia das vigas (1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (inércia T das vigas na grelha); largura pelo item 14.6.2.2",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d8b: torção das barras de nervura (o .GRE de nervurada do TQS traz 100 nas seções T das nervuras; o NERVURA.DAT
    # não tem o critério; D-99)
    DefinicaoCriterio("grelha_divisor_torcao_nervuras", "Grelha: divisor da inércia à torção das barras de nervura",
                      "Modelo de grelha", 100.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (padrão usual da grelha de nervurada, D-99)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # S.5a (D-190): laje treliçada na grelha. Divisor de torção das vigotas: o especial da treliçada do NERVURA.DAT do
    # TQS (D-97/D-99); espaçamento das linhas transversais (só a capa): o mesmo padrão da malha da maciça, até o CT-D4
    DefinicaoCriterio("grelha_divisor_torcao_trelicadas", "Grelha: divisor da inércia à torção das vigotas da treliçada",
                      "Modelo de grelha", 100.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (D-190; 100 no .GRE do TQS V26, S.5d3; o 200 é o da plastificação)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_alma_retangular", "Grelha: vigota da treliçada com a alma retangular de largura "
                      "intereixo − largura do bloco (1 = sim, como o TQS; 0 = trapézio da fôrma)", "Modelo de grelha",
                      1.0, 0.0, 1.0, "adimensional", "critério de modelo (S.5d3, D-190)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_divisor_plastificacao_trelicada", "Grelha: divisor da inércia à flexão da ponta da vigota "
                      "sobre a viga e na face do pilar (divisor especial da treliçada)", "Modelo de grelha", 200.0, 1.0, 1000.0,
                      "adimensional", "critério de modelo (S.5d3, D-190; NERVURA.DAT do TQS)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_comprimento_plastificado_trelicada", "Grelha: comprimento da ponta plastificada da vigota "
                      "sobre a viga e na face do pilar (0 = regra geral do G12)", "Modelo de grelha", 0.01, 0.0, 1.0, "comprimento",
                      "critério de modelo (S.5d3, D-190: barra de 0,01 m no .GRE do TQS V26)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_transversais", "Grelha: barras transversais da capa na treliçada sem nervura de "
                      "travamento (0 = só as vigotas, como o TQS; 1 = capa a cada `grelha_espacamento_trelicada`)",
                      "Modelo de grelha", 0.0, 0.0, 1.0, "adimensional", "critério de modelo (S.5d3, D-190)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # S.5d4 (D-1057): faixa maciça de borda da treliçada com blocos, como no .GRE do TQS V26
    DefinicaoCriterio("grelha_trelicada_faixa_borda", "Grelha: faixa maciça de borda na treliçada com blocos, da face da "
                      "viga à primeira fileira (1 = sim, como o TQS; 0 = vigota encostada por fora da fileira)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional", "critério de modelo (S.5d4, D-1057)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_largura_faixa_borda", "Grelha: largura máxima de cada linha da faixa maciça de "
                      "borda da treliçada, em fração do intereixo (0: dividida como as vigotas de um vão maciço)",
                      "Modelo de grelha", 0.0, 0.0, 5.0, "adimensional",
                      "critério de modelo (D-2632, antes D-1057: 12 larguras de borda do .GRE do TQS V26)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11z32 (D-2360, 19/12/2026): o .GRE do TQS V26 dá à ponta da faixa I/200, o divisor especial da treliçada do
    # NERVURA.DAT (obra-padrão, Piso 2: seção 13, 2,731e-7 = 0,16 · 0,16³/12/200, nas 8 pontas; as duas rodadas da
    # D-1057 também: seção 12 do EST-CT-D4-P3-TREL e seção 5 da sonda); os 20 da D-1057 eram leitura errada. Com I/20
    # a faixa no canto do P1 levava 0,117 tf ao pilar com My 0,060 tf·m (TQS 0,139 e 0,041)
    DefinicaoCriterio("grelha_divisor_plastificacao_borda_trelicada", "Grelha: divisor da inércia à flexão da ponta da "
                      "faixa maciça de borda da treliçada (sobre a viga e na face do pilar)", "Modelo de grelha", 200.0,
                      1.0, 1000.0, "adimensional", "critério de modelo (D-2360, antes D-1057: I/200 no .GRE do TQS V26)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # S.5d5 (D-1058): faixa de borda da nervurada e transversal de borda da treliçada, como as sondas do TQS V26
    DefinicaoCriterio("grelha_nervurada_faixa_borda", "Grelha: faixa maciça de borda na nervurada, da face ao primeiro "
                      "vazio, numa linha só (1 = como o TQS, padrão; 0 = linhas no intereixo até a face; o "
                      "detalhamento põe as barras nas nervuras das fôrmas, D-1058 e D-1079)", "Modelo de grelha", 1.0,
                      0.0, 1.0, "adimensional", "critério de modelo (S.5d5, D-1058)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_nervurada_faixa_borda_vazio_medio", "Grelha: largura da faixa maciça de borda da "
                      "nervurada medida até o vazio na largura média, a meia altura (1 = como o TQS, padrão; 0 = até a "
                      "base do vazio, embaixo)", "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2333; FOR*M.GRE do TQS V26)", ("escritório", "edifício", "pavimento"),
                      _GRELHA),
    DefinicaoCriterio("grelha_trelicada_transversal_borda", "Grelha: barra transversal de borda na sobra da treliçada "
                      "ao longo da vigota (1 = sim, como o TQS)", "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (S.5d5, D-1058)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.10b9 (D-1280): nervuras de travamento da treliçada nas faixas sem bloco, como o .GRE do TQS das obras reais
    DefinicaoCriterio("grelha_trelicada_travamentos", "Grelha: nervura de travamento da treliçada em cada faixa sem "
                      "bloco ao longo da vigota (1 = sim, como o TQS; 0 = só as vigotas)", "Modelo de grelha", 1.0, 0.0,
                      1.0, "adimensional", "critério de modelo (VI.10b9, D-1280: .GRE do TQS V22 das obras reais)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.3d (D-1413): bloco que falta no meio da coluna de blocos = região maciça discretizada como o .GRE do TQS
    # BE.4 (D-2092): faixa de leituras do NSPT abaixo da laje sobre base elástica para o kv (Teixeira + Bowles)
    DefinicaoCriterio("grelha_base_elastica_prof_nspt", "Grelha: profundidade abaixo da laje sobre base elástica em que "
                      "o NSPT é tomado para o kv da sondagem", "Modelo de grelha", 2.0, 0.5, 20.0, "comprimento",
                      "critério de modelo (BE.4, D-2092: hipótese; Teixeira 1996 e Bowles 1996, seção 9-6)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_base_elastica_tensao_nspt", "Grelha: tensão admissível pelo NSPT médio da laje sobre base "
                      "elástica", "Modelo de grelha", "N/5 (kgf/cm²)", 0.0, 0.0, "adimensional",
                      "critério de modelo (BE.4, D-2092: N/5 do escritório; Teixeira 1996 apud Cintra et al. 2011)",
                      ("escritório", "edifício", "pavimento"), _GRELHA, tipo="escolha",
                      opcoes=("N/5 (kgf/cm²)", "Teixeira (50 + 10·N kPa)")),
    DefinicaoCriterio("grelha_base_elastica_faixa_nspt", "Grelha: faixa do NSPT médio abaixo da laje sobre base "
                      "elástica", "Modelo de grelha", "Bulbo de tensões (2 × menor lado)", 0.0, 0.0, "adimensional",
                      "critério de modelo (BE.4, D-2092: bulbo de 2B; «Faixa fixa» usa grelha_base_elastica_prof_nspt)",
                      ("escritório", "edifício", "pavimento"), _GRELHA, tipo="escolha",
                      opcoes=("Bulbo de tensões (2 × menor lado)", "Faixa fixa")),
    DefinicaoCriterio("grelha_base_elastica_correlacao_kv", "Grelha: correlação do kv da laje sobre base elástica pela "
                      "tensão admissível", "Modelo de grelha", "Tabela do escritório", 0.0, 0.0, "adimensional",
                      "critério de modelo (BE.4, D-2092: tabela kv × σadm do escritório, Morrison 1993; Bowles 1996 9-6)",
                      ("escritório", "edifício", "pavimento"), _GRELHA, tipo="escolha",
                      opcoes=("Tabela do escritório", "Bowles (120·σadm)")),
    DefinicaoCriterio("grelha_trelicada_macico_do_buraco", "Grelha: bloco que falta no meio da treliçada vira região "
                      "maciça com barras longitudinais e transversais (1 = sim, como o TQS; 0 = só o travamento)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.3d, D-1413: FOR0007M.GRE da OBRA-10, junto dos P305–P307)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_borda_estreita_tqs", "Grelha: a sobra da treliçada até a viga com menos de meia "
                      "nervura não tem barra, a da largura da nervura é uma vigota corrente, e a mesa das vigotas é o "
                      "intereixo (1 = sim, como o TQS; 0 = faixa maciça da largura da sobra)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4b, D-2947: FOR*M.GRE de sete obras)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_toco_viga_vigota", "Grelha: o pedaço de nervura de travamento entre a viga e a "
                      "primeira vigota não tem barra quando é mais curto que esta fração da largura do bloco (0,5 = como o "
                      "TQS; 0 = sempre com barra)",
                      "Modelo de grelha", 0.5, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4d, D-2986: FOR*M.GRE da OBRA-2, da OBRA-10 e da OBRA-12)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_macico_cortes_dos_blocos", "Grelha: o buraco de bloco da treliçada se divide nas "
                      "pontas dos blocos das outras fileiras; sem nenhuma dentro dele, é só o travamento (1 = sim, como o "
                      "TQS; 0 = nas faces do pilar e perto das pontas do buraco)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11f4b, D-2949: FOR0007M.GRE da OBRA-10, L302 e L305)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_tira_do_shaft", "Grelha: tira maciça ao lado do shaft da treliçada com barras "
                      "próprias, de ponta a ponta do maciço (1 = sim, como o TQS; 0 = o maciço para no shaft)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (CT.9, D-2545: FOR0003M.GRE do EST-OP-TRE-SHAFT)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_nervura_do_shaft", "Grelha: nervura transversal do shaft da treliçada ligada ao eixo "
                      "das vigotas que a recebem e ao lado da nervura dos blocos com calha (1 = sim, como o TQS; 0 = de "
                      "bloco a bloco, solta nas pontas)", "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (CT.10, D-2546: FOR0003M.GRE do EST-OP-TRE-SHAFT)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_furo_no_bloco", "Grelha: vigota cortada por furo termina no meio do último "
                      "bloco quando os blocos vão até a borda do furo, sem barra transversal ali (1 = sim, como o TQS; "
                      "0 = a vigota vai até a borda do furo)", "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11e3f, D-2553: FOR0004M.GRE do Piso 2 do modelo de lajes especiais)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_sobra_no_furo", "Grelha: vigota com a borda lateral do furo dentro dela partida em "
                      "duas barras, a que o furo corta e a sobra que passa ao lado dele, e a vigota do outro lado com a mesa "
                      "inteira (1 = sim, como o TQS; 0 = só a vigota cortada e a mesa até o furo)", "Modelo de grelha", 1.0,
                      0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11e4b, D-2631: FOR0004M.GRE do Piso 2 do EST-OP-LAJES-UNF)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_travamento_degraus", "Grelha: nervura de travamento da treliçada partida nos "
                      "degraus do início e do fim dos blocos das outras colunas, cada degrau seguindo onde está livre "
                      "(1 = como o TQS, padrão; 0 = uma faixa por grupo de colunas, D-1280)", "Modelo de grelha", 1.0,
                      0.0, 1.0, "adimensional", "critério de modelo (D-2334; FOR*M.GRE do TQS V26)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11z31 (D-2359, 19/12/2026): FOR0004M.GRE da obra-padrão, Piso 2, L1: a fileira de blocos y = 4,60 termina na
    # face do P7 (x = 4,85), as outras em 4,875; o TQS põe a nervura x = 4,8625 (b = 0,025) da vigota à face do pilar
    DefinicaoCriterio("grelha_trelicada_travamento_degrau_ponta", "Grelha: o degrau da ponta da coluna de blocos mais "
                      "curta que as outras (bloco cortado por pilar) vira nervura de travamento mesmo mais estreito que "
                      "a folga mínima (1 = como o TQS, padrão; 0 = só com a folga mínima)", "Modelo de grelha", 1.0,
                      0.0, 1.0, "adimensional", "critério de modelo (D-2359; FOR*M.GRE do TQS V26)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2359: no canto do P1 (mesma L1) as transversais x = 0,0875 e 0,2125 da primeira coluna começam na face da V1
    # (y = 0,075), não na face dos blocos; ligada, a topologia fica a do .GRE. O placar 60 tirava 3 momentos pequenos
    # do P1 da meta: a ponta da faixa com I/20 compensava (D-2360); com I/200, LIGADA (VI.11z32)
    DefinicaoCriterio("grelha_trelicada_travamento_ate_a_viga", "Grelha: o degrau da nervura de travamento da "
                      "primeira (última) coluna de blocos, sem vigota antes (depois), segue pela faixa de borda até a "
                      "viga (1 = como o TQS, padrão; 0 = para na face dos blocos)", "Modelo de grelha", 1.0,
                      0.0, 1.0, "adimensional", "critério de modelo (D-2359, D-2360; FOR*M.GRE do TQS V26)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_travamento_folga_min", "Grelha: largura mínima da faixa sem bloco que vira "
                      "nervura de travamento da treliçada", "Modelo de grelha", 0.05, 0.01, 1.0, "comprimento",
                      "critério de modelo (VI.10b9, D-1280: as faixas do TQS têm 10 cm ou mais; blocos encostados, 0)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trelicada_reducao_transversal_borda", "Grelha: redução da altura da transversal de borda "
                      "da treliçada em relação à espessura da laje", "Modelo de grelha", 0.03, 0.0, 0.5, "comprimento",
                      "critério de modelo (S.5d5, D-1058: hipótese, a seção do TQS V26 é mais baixa que a laje)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11e3e4 (D-2550): a nervurada unidirecional com as peças, como o FOR0003M.GRE do TQS V26
    DefinicaoCriterio("grelha_nervurada_uni_faixas_tqs", "Grelha: na nervurada unidirecional com as peças, só as faixas "
                      "maciças nas pontas das nervuras, sem transversais no vão, com a nervura no retângulo bw × h e a "
                      "carga pela largura da seção (1 = como o TQS, padrão; 0 = linhas da capa a cada "
                      "`grelha_espacamento_trelicada`)", "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11e3e4, D-2550)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11e3h (D-2556 e D-2557): as regiões maciças do furo e do capitel de canto, como o FOR0003M.GRE do TQS V26
    DefinicaoCriterio("grelha_nervurada_uni_macicos_tqs", "Grelha: na nervurada unidirecional com furo ou com capitel no "
                      "canto de duas vigas, as peças que faltam viram região maciça de altura inteira, com barras nas "
                      "duas direções, e a nervura cortada para na primeira transversal (1 = como o TQS, padrão; 0 = "
                      "linhas da capa a cada `grelha_espacamento_trelicada`)", "Modelo de grelha", 1.0, 0.0, 1.0,
                      "adimensional", "critério de modelo (VI.11e3h, D-2556 e D-2557)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11e3n (D-2616): a moldura maciça do furo da bidirecional, como o FOR0003M.GRE do TQS V25
    DefinicaoCriterio("grelha_nervurada_bi_furo_tqs", "Grelha: na nervurada bidirecional com furo, uma barra maciça em cada "
                      "lado dele, da nervura inteira à borda do furo, e a nervura cortada para nela (1 = como o TQS, "
                      "padrão; 0 = linhas no centro das células sem cubeta)", "Modelo de grelha", 1.0, 0.0, 1.0,
                      "adimensional", "critério de modelo (VI.11e3n, D-2616)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_nervurada_bi_particao_furos", "Grelha: na nervurada bidirecional com furo fora do caso da moldura, "
                      "linhas nas tiras entre as faces das cubetas e as bordas dos furos (1 = só no Modelo VI, como o TQS, padrão; "
                      "2 = também no Modelo IV; 0 = linhas no centro das células sem cubeta)", "Modelo de grelha", 1.0, 0.0, 2.0,
                      "adimensional", "critério de modelo (VI.11f3, D-2934 e D-3123)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_nervurada_linha_na_viga_de_borda", "Grelha: na nervurada bidirecional, a linha da laje que cai dentro da "
                      "largura de uma viga paralela sem laje do outro lado corre por dentro dela (1 = só no Modelo IV, como o TQS, "
                      "padrão; 2 = também no Modelo VI; 0 = só a viga)", "Modelo de grelha", 1.0, 0.0, 2.0,
                      "adimensional", "critério de modelo (VI.11f6, D-2937; D-2121)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_espacamento_trelicada", "Grelha: espaçamento das linhas transversais da treliçada (capa)",
                      "Modelo de grelha", 0.35, 0.10, 1.00, "comprimento",
                      "critério de modelo (hipótese: o da malha da maciça, a conferir no CT-D4; D-190)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d8c: capitéis da nervurada (divisor de flexão das barras do capitel 1,6 e de torção das
    # barras internas e de bordo 6; D-97)
    DefinicaoCriterio("grelha_capitel_divisor_flexao", "Grelha: divisor da inércia à flexão das barras do capitel",
                      "Modelo de grelha", 1.6, 1.0, 100.0, "adimensional",
                      "critério de modelo (divisor de flexão das barras do capitel)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_capitel_divisor_torcao", "Grelha: divisor da inércia à torção das barras do capitel",
                      "Modelo de grelha", 6.0, 1.0, 1000.0, "adimensional",
                      "critério de modelo (divisor de torção das barras internas e de bordo do "
                      "capitel)", ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-1076 (K.3d5h): cargas de área em volta do capitel da nervurada como o .GRE do TQS V26 (pela largura das seções,
    # que passa a área); só para as rodadas de validação, decisão do Eng. Rodrigo em 30/11/2026
    # VI.11e (D-2238, 14/12/2026): o FOR*.GRE do TQS só carrega (FUZLL) as barras de concreto da viga; o trecho rígido
    # dentro do pilar fica sem a carga distribuída dela (obra-padrão, Tipo: 0,5 tf/m × 57,1 m deformáveis = 28,55 tf
    # da GREFOR.LST, de 59,5 m de eixo)
    DefinicaoCriterio("cargas_viga_sem_carga_no_rigido",
                      "Cargas distribuídas da viga só no trecho deformável, sem o trecho rígido dentro do pilar (sim, "
                      "como o TQS; não, o total da viga inteiro no trecho deformável)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2238; FOR*.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    # VI.11c2r (D-2426, 21/12/2026): a carga em trecho da viga (DIP do TQS) que cai na seção do pilar fica na barra da
    # viga onde ela existe (trecho deformável), como a FUZLL do TQS (FOR0001.POR e .GRE da geometria especial, V1)
    DefinicaoCriterio("cargas_trecho_viga_no_pilar_na_viga",
                      "Carga em trecho da viga sobre o pilar: fica na própria viga onde há barra deformável dela (sim, "
                      "como o TQS; não, a parcela sobre o pilar vai direto ao pilar)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2426; FOR0001.POR e FOR0004M.GRE do TQS V25)", ("escritório", "edifício"),
                      _GRELHA, tipo="sim/não"),
    # VI.11z3 (D-2324, 15/12/2026): o FOR*.GRE do TQS carrega cada barra da laje maciça com p·b/2 pela largura b da
    # seção dela (o espaçamento da malha, também na linha junto da face da viga, D-1085) e um fator único por laje que
    # fecha a área (obra-padrão, Tipo: L7 0,15·0,35/2·23,48/24,38 = 0,0253 → «0,025»; L8 23,50/23,58 → «0,026»); a
    # largura tributária cortada na face da viga punha até 40 % a mais nas linhas junto da V8
    DefinicaoCriterio("cargas_viga_pp_pela_secao",
                      "Peso próprio da viga na grelha por metro pela seção de cada barra (γ·bw·h; sim, como o TQS; não, o "
                      "volume sem os encontros espalhado pelas barras)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2329; FOR*M.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA, tipo="sim/não"),
    # VI.11z8 (D-2331, 15/12/2026): na grelha do TQS V26 cada barra da laje treliçada pesa a própria seção (FOR0004M.GRE
    # da obra-padrão, Piso 2, PP: faixa maciça de borda 0,16 × 0,16 → 0,064 tf/m; nervura de borda 0,05 × 0,13 →
    # 0,016; vigota T 0,09 × 0,12 + 0,42 × 0,04 com o enchimento → 0,071); o Estructo espalhava o somatório da laje
    # pela área tributária (0,053, 0,008 e 0,073)
    DefinicaoCriterio("grelha_pp_trelicada_pela_secao",
                      "Peso próprio da laje treliçada na grelha por metro pela seção de cada barra (γ·A da vigota, da "
                      "faixa maciça e da nervura de borda, mais o enchimento entre as vigotas; sim, como o TQS; não, o "
                      "somatório da laje espalhado pela área tributária)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2331; FOR*M.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    DefinicaoCriterio("grelha_pp_trelicada_total_tqs",
                      "Peso próprio da laje treliçada na grelha com o total do volume da laje (blocos e furos "
                      "descontados) vezes o fator do total da nervurada (sim, como o TQS; não, só a soma das seções das "
                      "barras)", "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2554; GREFOR.LST do TQS V25)",
                      ("escritório", "edifício", "elemento"), _GRELHA, tipo="sim/não"),
    # VI.11z26 (D-2355, 16/12/2026): na grelha do TQS V26 o PP da nervurada bidirecional é fixo por seção: a nervura
    # leva γ·(eₓ·e_y·h − V)/(eₓ·e_y)·b/2 com V o volume do vazio da tabela (FABNER.DAT) e a faixa maciça de borda o
    # resto de um total 1,01 × γ·(A·h − n·V) (10 sondas e a L9 do Piso 2 da obra-padrão: 0,126 e 0,206 tf/m). O
    # Estructo reparte pelo volume real de cada barra (D-1072). Ligado no padrão pelo Eng. Rodrigo em 19/12/2026
    # (cartão; placar 58 da obra-padrão com ele: esforços 1596/1596, reações 268/268)
    DefinicaoCriterio("grelha_pp_nervurada_tqs",
                      "Peso próprio da laje nervurada bidirecional na grelha fixo por seção, como o TQS (nervura pelo "
                      "volume do vazio da tabela do fabricante, faixa maciça de borda com o resto do total; sim, como o "
                      "TQS; não, o volume real de cada barra)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2355; FOR*M.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    # VI.11z30 (D-2358, 19/12/2026): no FOR0004M.GRE do TQS V26 (obra-padrão, Piso 2, L9) as cargas por área da
    # nervurada bidirecional também são fixas por seção: nervura p·e/2 (0,030 e 0,046 tf/m com p = 0,10 e 0,15 tf/m²) e
    # faixa maciça de borda o resto de 1,01·p·A (0,028 e 0,042); o Estructo espalhava pela área tributária (D-59)
    DefinicaoCriterio("grelha_cargas_nervurada_tqs",
                      "Cargas por área da laje nervurada bidirecional na grelha fixas por seção, como o TQS (nervura com "
                      "a carga de meio intereixo, faixa maciça de borda com o resto do total × o fator da nervurada; "
                      "sim, como o TQS; não, pela área tributária de cada barra)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2358; FOR*M.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    # D-2417 (FOR0003M.GRE do TQS V26, geometria especial, Piso 1): na nervurada com capitéis as cargas também são fixas
    # por seção; a barra do maciço do capitel leva a carga da metade da largura das barras internas da direção dela
    DefinicaoCriterio("grelha_cargas_nervurada_capitel_tqs",
                      "Cargas da laje nervurada com capitéis na grelha fixas por seção, como o TQS (nervura com meio "
                      "intereixo, barra do capitel com a metade da largura das barras internas dele, o resto nas faixas "
                      "e células; sim, como o TQS; não, pela área tributária de cada barra)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2417; FOR*M.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    # D-2421 (FOR0003M.GRE do TQS V26, geometria especial, Piso 1): o resto das cargas da nervurada vai às faixas e
    # células proporcional à largura de carga (o b da seção; em cada cruzamento, metade para cada: D-2498)
    DefinicaoCriterio("grelha_resto_nervurada_pela_largura_tqs",
                      "Resto das cargas da laje nervurada (o que não vai às nervuras e ao capitel) nas faixas e células "
                      "sem fôrma proporcional à largura de carga de cada barra, como o TQS (o b da seção, com a "
                      "metade da área em cada cruzamento de barras maciças); sim, como o TQS; não, uniforme",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2421; FOR*M.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    # D-2995 (sonda EST-SONDA-NERV, nervuradas em L, U e T): cada barra maciça leva ao menos p·b/2
    DefinicaoCriterio("grelha_resto_nervurada_minimo_tqs",
                      "Resto das cargas da laje nervurada: cada faixa e célula sem fôrma leva ao menos a metade da carga da "
                      "largura dela, mesmo que o total passe da carga da laje (contorno recortado); sim, como o TQS; não, só "
                      "o resto. Só vale com o critério «resto pela largura» ligado", "Modelo de grelha", True, 0.0, 0.0,
                      "adimensional", "critério de modelo (D-2995; FOR*M.GRE do TQS)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    DefinicaoCriterio("grelha_nervurada_faixa_larga_tqs",
                      "Nervurada bidirecional: faixa maciça de borda com mais de 4,5 larguras médias da nervura cortada em "
                      "barras de quatro larguras a partir da face da viga, sem linhas de nervura dentro dela; sim, como o "
                      "TQS; não, linhas de nervura no intereixo", "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2995; FOR*M.GRE do TQS)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    DefinicaoCriterio("grelha_nervurada_linha_pilar_tqs",
                      "Nervurada bidirecional: o pilar já cruzado por uma linha da malha numa das direções não ganha outra "
                      "linha pelo centro; sim, como o TQS; não, uma linha em cada direção", "Modelo de grelha", True, 0.0,
                      0.0, "adimensional", "critério de modelo (D-2995; FOR*M.GRE do TQS)", ("escritório", "edifício"),
                      _GRELHA, tipo="sim/não"),
    DefinicaoCriterio("grelha_pp_nervurada_fator_total_tqs",
                      "Fator sobre o peso próprio total da laje nervurada com o critério «PP da nervurada como o TQS» "
                      "(o TQS V26 lança 1,01 × γ·volume; origem não achada)",
                      "Modelo de grelha", 1.01, 1.0, 1.1, "adimensional",
                      "critério de comparação (D-2355: GREFOR.LST × listagem do pavimento em 4 sondas, 1,0099 a 1,0109)",
                      ("escritório", "edifício"), _GRELHA),
    # VI.11z7 (D-2330, 15/12/2026): o FOR*.POR do TQS V26 carrega o peso próprio no pórtico pela seção: γ·bw·h nas
    # barras de viga (trecho deformável) e γ·A nas barras de pilar, de nó a nó (obra-padrão: P2 0,936 tf = 2,5·0,125·3,0
    # no 1.º lance; vigas 191,2 tf no total × 178,0 pelo volume sem os encontros)
    DefinicaoCriterio("portico_pp_pela_secao",
                      "Peso próprio das vigas e dos pilares no pórtico por metro pela seção de cada barra (γ·bw·h e γ·A; "
                      "sim, como o TQS; não, o volume sem os encontros espalhado pelas barras)",
                      "Pórtico espacial", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2330; FOR*.POR do TQS V26)", ("escritório", "edifício"), _GLOBAL,
                      tipo="sim/não"),
    DefinicaoCriterio("cargas_laje_pela_malha",
                      "Carga da laje maciça na grelha pela largura da malha de cada barra, com um fator único por laje "
                      "(sim, como o TQS; não, pela largura tributária com o fator linear da D-59)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2324; FOR*.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    DefinicaoCriterio("grelha_carga_laje_area_sem_pilares",
                      "Carga distribuída da laje na grelha, peso próprio inclusive, espalhada na área entre as faces "
                      "das vigas, sem descontar os pilares (sim, como o TQS; não, na área de carga da laje, sem vigas e "
                      "pilares)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2357, D-2455; FOR*M.GRE e «Área onde foi distribuída carga» do "
                      "<planta>.LST do TQS V25/V26)", ("escritório", "edifício"), _GRELHA, tipo="sim/não"),
    DefinicaoCriterio("cargas_trelicada_pela_malha",
                      "Carga da laje treliçada na grelha pela largura da seção de cada barra (vigota: a mesa; faixa e "
                      "nervura de borda: o b delas), com um fator único por laje (sim, como o TQS; não, pela largura "
                      "tributária com o fator linear da D-59)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2332; FOR*M.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    # VI.11c2f (D-2412, 20/12/2026): com o fator único da D-2332 as vigotas da L1/L2 do Piso 2 da obra-padrão levam 1,2 %
    # menos que a sonda do TQS V25 (D-2361: vigota 1,0411 e 1,0422 · p·b); bordas a 1,01·p·b e vigotas com o resto de
    # 1,01·p·A dão 1,0419 e 1,0443
    DefinicaoCriterio("cargas_trelicada_bordas_tqs",
                      "Carga da laje treliçada na grelha: faixas, nervuras de borda e travamentos com 1,01 × p × b e as "
                      "vigotas com o resto de 1,01 × p × área da laje (sim, como a sonda do TQS; não, o fator único "
                      "da laje em todas as barras)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2412; sonda da D-2361 no TQS V25)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    # VI.11f4b (D-2947, 24/12/2026): a malha que cobre mais que a laje; medido em cinco obras do TQS
    DefinicaoCriterio("cargas_trelicada_vigotas_sem_reduzir_tqs",
                      "Carga da laje treliçada na grelha quando a malha cobre mais que a laje e há barras retangulares: "
                      "vigotas com p × b, sem reduzir, e retangulares reduzidas até a metade (sim, como o TQS; não, "
                      "todas reduzidas até fechar 1,01 × p × área)",
                      "Modelo de grelha", True, 0.0, 0.0, "adimensional",
                      "critério de modelo (D-2947; FOR*M.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    # VI.11z21 (D-2353, 16/12/2026): o TQS V26 grava as cargas distribuídas da grelha no FOR*M.GRE com 3 casas em tf/m,
    # por barra e por caso, e resolve com esses números (obra-padrão, Tipo: Σ do caso 1 153,185 tf × soma dos casos 2 a 4
    # 152,756 tf). Desligado: na obra-padrão (placar 53) fecha reações e esforços das vigas, mas os momentos de pilar
    # no eixo menor, comparados com o caso 1 do TQS (cargas arredondadas uma vez), pioram (29 → 87 fora)
    DefinicaoCriterio("grelha_cargas_tres_casas_tqs",
                      "Cargas distribuídas da grelha com 3 casas em tf/m por barra e por caso, como o TQS grava no "
                      "FOR*M.GRE (sim só para isolar o efeito numa comparação com o TQS; não, os valores exatos)",
                      "Modelo de grelha", False, 0.0, 0.0, "adimensional",
                      "critério de comparação (D-2353; FOR*M.GRE do TQS V26)", ("escritório", "edifício"), _GRELHA,
                      tipo="sim/não"),
    DefinicaoCriterio("grelha_trecho_rigido_vigas",
                      "Grelha: trecho rígido da viga dentro do pilar, até a face menos 0,3·h (1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (K.3d5k, D-1078: barras rígidas da viga sobre o pilar-parede no .GRE do TQS; "
                      "NBR 6118, 14.6.2.1, nós de dimensões finitas); ligado por padrão desde a K.3d5k2",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2052 (VI.10f4, 12/12/2026): o trecho da viga com excentricidade própria («EXC» do trecho no TQS) tem o eixo
    # deslocado na grelha, com barra rígida no degrau, como o .GRE do TQS V26 (OBRA-7 08-TIPO-03, V614)
    DefinicaoCriterio("grelha_excentricidade_trechos",
                      "Grelha: eixo deslocado no trecho da viga com excentricidade própria, com barra rígida no degrau "
                      "(1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2052: FOR0014M.GRE do TQS V26, V614 da OBRA-7 com o trecho de 35 cm no eixo "
                      "do P6 e barras RIGID no degrau; sem o degrau a carga trocava entre o P1 e o P6)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2124 (VI.10b3h7, 12/12/2026): a linha que atravessa o pilar cruza lá dentro a viga que entra nele (D-2031)
    DefinicaoCriterio("grelha_laje_cruza_viga_no_pilar",
                      "Grelha: a linha da laje que atravessa o pilar cruza lá dentro a viga que entra nele, e a face vai "
                      "ao apoio mais perto da linha (viga ou centroide), como o TQS (1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2124: FOR0006M.GRE do TQS V26 da OBRA-8, linha y = 47,654 no P13 até o nó "
                      "2073 da V333 e RIGID das faces ao apoio dela)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2534 (VI.11b2b, 22/12/2026): a linha da malha exatamente sobre a face do pilar também o atravessa
    DefinicaoCriterio("grelha_linha_na_face_atravessa_pilar",
                      "Grelha: a linha da laje que corre exatamente sobre a face do pilar também o atravessa (os dois "
                      "cantos por barra rígida ao apoio do pilar), como o TQS (1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2534: FOR0003M.GRE do TQS V25, Tipo 1 do EST-OP-PROTENDIDAS-19, linha "
                      "x = 23,80 na face do P8: RIGID 6527 e 6528 dos cantos ao apoio da V4 no centroide)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2369 (VI.11c2b, 20/12/2026): a linha que corta o canto do pilar no trecho da face ao eixo da viga apoia nele
    DefinicaoCriterio("grelha_laje_corta_canto_pilar",
                      "Grelha: a linha da laje que, entre a face e o eixo da viga, corta o canto de um pilar apoia nele "
                      "(nó na face, barra rígida ao centroide e ponta plastificada), como o TQS (1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2369: FOR0003M.GRE do TQS V25, Piso 1 do modelo-padrão de geometria "
                      "especial, nervura x = 6,257 no canto do P2 girado: RIGID 1015 e 1016 ao centro, ponta 1029)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2405 (VI.11d2c, 20/12/2026): a linha da laje passa do eixo da viga até a face do pilar girado em que a face
    # oposta da viga está
    DefinicaoCriterio("grelha_laje_alem_do_eixo_ate_pilar",
                      "Grelha: a linha da laje que chega ao eixo da viga segue, do outro lado do eixo, até a face do "
                      "pilar em que a face oposta da viga está (pilar girado), e dali por barra rígida ao apoio do "
                      "pilar, como o TQS (1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2405: FOR0006M.GRE do TQS V26.8.42, Cobertura do EST-OP-TRANS-5, linha "
                      "x = 12,25 da V5 à face do P8 a 45°, barras 2995, 2993, 2994 e RIGID 2991)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_alem_do_eixo_sem_circular",
                      "Grelha: a linha da laje que chega ao eixo da viga com um pilar circular do outro lado acaba no eixo (1 = sim, como o TQS; "
                      "0 = segue até a face do pilar, como no pilar girado)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (VI.11j5, D-3913: FOR0005MSE.GRE do TQS V25 da OBRA-9)", ("escritório", "edifício"), _GLOBAL),
    # D-3890 (VI.11j4, 26/12/2026): o RIGID da face da laje vai ao apoio do pilar mais perto da linha, também o da viga
    # que a linha não cruza
    DefinicaoCriterio("grelha_face_no_apoio_mais_perto",
                      "Grelha: a barra rígida da face da laje no pilar vai ao apoio mais perto da linha entre todas as "
                      "vigas que se apoiam nele e o centroide, como o TQS (1 sim, 0 só a viga que a linha cruza)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3890: FOR*M.GRE do TQS V25 e V26 de cinco obras reais, 62 de 64 faces; as outras duas, "
                      "empate de 4 mm)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-3894 (VI.11j4): inércia da nervura do cadastro da fôrma (INER da NERV)
    DefinicaoCriterio("grelha_inercia_nervura_tabela",
                      "Grelha: a nervura da laje nervurada bidirecional usa a inércia à flexão do cadastro da fôrma "
                      "importada do TQS, como o TQS (1 sim, 0 a das medidas da nervura)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3894: INER da NERV no LDF × seção da nervura do FOR*M.GRE do TQS V25)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-3896 (VI.11j4): a cubeta que não cabe inteira na faixa maciça de borda não dá linha
    DefinicaoCriterio("grelha_nervurada_celula_inteira_na_borda",
                      "Nervurada bidirecional: na faixa maciça de borda, só há linha da malha entre as nervuras quando a cubeta "
                      "caberia inteira até a face da viga, como o TQS (1 sim, 0 basta o centro dela fora da viga)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3896: FOR*M.GRE do TQS V25, faixas de 0,593 e 0,643 m com intereixo de 0,61)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-3891 (VI.11j4): a linha da laje passa sem nó pelo eixo da viga a até 5 cm da face do pilar
    DefinicaoCriterio("grelha_linha_passa_viga_junto_do_pilar",
                      "Grelha: a linha da laje que cruza o eixo de uma viga junto da face do pilar (até a distância "
                      "mínima do contorno) passa sem nó e apoia nas faces do pilar, como o TQS (1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-3891: FOR*M.GRE do TQS V25, pilar girado de uma obra real, cruzamento a "
                      "3,4 cm da face em dois pavimentos)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2125 (VI.10b3h8, 12/12/2026): a malha da laje continua dentro do pilar, como o .GRE do TQS V26 da OBRA-8;
    # ligado por padrão com a D-2124 desde a D-2367 (Eng. Rodrigo, 20/12/2026: também no TQS V25, modelo de geometria)
    DefinicaoCriterio("grelha_malha_dentro_do_pilar",
                      "Grelha: a linha da laje que atravessa o pilar (também na nervurada) segue dentro dele, com nós nos "
                      "cruzamentos, e as faces vão por trechos rígidos ao centroide ou ao apoio da viga mais perto "
                      "(1 sim, 0 não)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2125: FOR0006M.GRE do TQS V26 da OBRA-8, 04-TIPO_02: nos 20 pilares a "
                      "linha que atravessa vai ao centroide ou ao apoio da viga, a que chega por um lado só fica no G11)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_trecho_rigido_fracao_h",
                      "Grelha: o trecho rígido da viga vai até a face do pilar menos esta fração da altura da viga",
                      "Modelo de grelha", 0.3, 0.0, 1.0, "adimensional",
                      "critério de modelo (NBR 6118, 14.6.2.1; 0,15 m = 0,3 × 0,50 no .GRE do Piso 2 do EST-CT-D4-P2)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11c2q (21/12/2026, D-2425): no pilar em que a viga contínua muda de altura, o trecho rígido da grelha dos dois
    # lados sai da maior altura, como o .GRE do TQS V26 (geometria especial, Tipo, V1 no P2) e o pórtico (D-1973)
    DefinicaoCriterio("grelha_trecho_rigido_h_maior",
                      "Grelha: trecho rígido no pilar em que a viga muda de altura pela maior altura dos dois lados, como "
                      "o TQS (1 sim; 0 a do próprio trecho)", "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR0004M.GRE e DEPEV do RELGER do TQS V26 na geometria especial, D-2425)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11c2r (21/12/2026, D-2426): na ponta da viga dentro do pilar, a mola G7 fica no fim do trecho rígido (sem barra
    # rígida até o centro), como o .GRE do TQS V25 (geometria especial, Tipo, V1 no P1, nó 25 em x = 0,03)
    DefinicaoCriterio("grelha_apoio_fim_trecho_rigido",
                      "Grelha: na ponta da viga dentro do pilar, o apoio fica no fim do trecho rígido (face menos 0,3·h "
                      "do trecho que chega), sem barra rígida até o centro, como o TQS (1 sim; 0 apoio no centro com "
                      "trecho rígido)", "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR0004M.GRE do TQS V25 na geometria especial, D-2426; NBR 6118, 14.6.2.1)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2031 (VI.10b3o4, FOR0004M.GRE da Cobertura da OBRA-2, TQS V26): a ponta da viga na face do pilar ou pouco dentro
    # dele apoia na face menos a fração da altura (sem passar do centro), além do ponto desenhado (V135 no P1)
    DefinicaoCriterio("grelha_apoio_alem_do_desenho",
                      "Grelha: ponta da viga na face do pilar ou pouco dentro apoia na face menos 0,3·h, sem passar do "
                      "centro (1 como o TQS, 0 apoia no ponto desenhado)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2031, .GRE do TQS V26; NBR 6118, 14.6.2.1)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-2100 (12/12/2026): a parede sobre a treliçada vai à vigota mais próxima, como o TQS (OBRA-9 Superior, .GRE V22)
    DefinicaoCriterio("grelha_parede_trelicada_mais_proxima",
                      "Grelha: carga de parede na treliçada na barra mais próxima de cada pedaço, como o TQS (1 = sim; "
                      "0 = espalhada nas barras num raio de um passo da malha, D-111)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-2100: FCZLL do .GRE do TQS V22 na vigota sob a parede; espalhar deixava "
                      "a vigota sob a parede com menos carga e menos aço)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_carga_capitel_tqs",
                      "Grelha: cargas da nervurada repartidas como o TQS, com mais carga em volta do capitel (1 = sim, padrão; "
                      "0 = carga pela área real)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1076, D-1077): repartição do TQS, com mais carga em volta do capitel e "
                      "menos nas nervuras que ele parte na borda dos furos; padrão 1 desde a D-2240 (Eng. Rodrigo, "
                      "13/12/2026: padrões de análise = TQS)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d5n (D-1082): malha do capitel da nervurada como o .GRE do TQS V26 (linhas a cada meio intereixo no maciço)
    # D-1085 (06/12/2026, A2 do CT-D4, P2): no .GRE do TQS V26 toda barra de laje maciça tem a largura do espaçamento da
    # malha (b = 12·I/h³ = 0,35), também a linha a 0,025 m da face de uma viga, e a mola G11 sai com esse b; a carga
    # não segue a largura (é um q só por laje). Aqui a largura vale só para a rigidez; a carga segue a tributária.
    DefinicaoCriterio("grelha_largura_faixa_malha",
                      "Grelha: rigidez das barras de laje maciça e mola G11 com meio espaçamento da malha do lado da "
                      "viga, como o TQS (1, padrão); 0 = largura tributária, cortada na face das vigas",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.GRE do TQS V26, Pisos 1 e 3 e Tipo do EST-CT-D4-P2, D-1085; padrão 1 desde "
                      "a D-2240)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11z13 (D-2337, 15/12/2026): o TQS V26 dá a TODA barra de laje maciça a seção b = espaçamento da malha do
    # LAJEPLAN.DAT, também junto de pilar, de bordo e da paralela mais próxima (obra-padrão Tipo, Transição, Piso 2 e
    # Cobertura; EST-CT-D4-P2 Pisos 1 e 3; EST-TESTE-VALIDACAO: todas 0,35). A largura de carga da D-2324 segue a seção
    DefinicaoCriterio("grelha_largura_secao_malha",
                      "Grelha: seção de toda barra de laje maciça com b = espaçamento da malha, como o TQS (1, padrão); "
                      "0 = meio espaçamento só do lado da viga (D-1085)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR*M.GRE do TQS V26 da obra-padrão e do EST-CT-D4-P2, D-2337; o Eng. "
                      "Rodrigo confirmou em 15/12/2026 que vem do critério de malha do TQS)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.11z14 (D-2338, 16/12/2026): o G11 da faixa maciça da nervurada (D-2333) com o b da própria seção, como o TQS V26
    DefinicaoCriterio("grelha_g11_faixa_nervurada_secao",
                      "Grelha: mola G11 da faixa maciça da nervurada com o b da própria seção, como o TQS (1, padrão); "
                      "0 = b limitado ao espaçamento da maciça (D-1974)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (FOR0004M.GRE do TQS V26 da obra-padrão, Piso 2, P5 e P9; D-2338)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-1086 (06/12/2026, A2 do CT-D4): pilar que muda de seção acima da planta; o .GRE do TQS V26 (Piso 3 do
    # EST-CT-D4-P2) usa Σ = 2/L com a seção de baixo, como no pilar de seção constante (D-183); 0 = D-473 (só o de baixo)
    DefinicaoCriterio("grelha_mola_secao_varia_tqs",
                      "Grelha: mola do pilar que muda de seção acima da planta com os dois lances e a seção de baixo, "
                      "como o TQS (1, padrão); 0 = só o lance de baixo (D-473)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.GRE do TQS V26, Piso 3 do EST-CT-D4-P2, D-1086; padrão 1 desde a D-2240)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # D-1087 (06/12/2026, A2 do CT-D4): .GRE do Piso 2 do EST-CT-D4-P2 (TQS V26): a nervura chega à face da viga ou do
    # pilar com a seção T dela, atravessando a faixa maciça de borda, e a faixa de borda vai da face da VIGA ao 1.º vazio
    DefinicaoCriterio("grelha_nervura_ate_a_face",
                      "Grelha: nervura com a seção T até a face da viga ou do pilar, atravessando a faixa maciça de "
                      "borda (1, como o TQS, padrão); 0 = retângulo maciço na faixa",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (.GRE do TQS V26, Piso 2 do EST-CT-D4-P2, D-1087; padrão 1 desde a D-2240)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_capitel_malha_tqs",
                      "Grelha: malha do capitel da nervurada como o TQS, linhas também nos centros das fôrmas do maciço "
                      "(1 = sim, padrão; 0 = só as nervuras)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (K.3d5n, D-1082: regra medida no .GRE do TQS V26; padrão 1 desde a D-2240)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_nervurada_celulas_tqs",
                      "Grelha: na nervurada bidirecional, linha no centro de toda célula sem fôrma (retângulo "
                      "intereixo − nervura, sem torção) e as nervuras com a T, e a linha que cai dentro da largura de "
                      "uma viga paralela corre por dentro dela, como o TQS (1 = sim, padrão; 0 = retângulo maciço nas "
                      "nervuras)",
                      "Modelo de grelha", 1.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (D-1941, D-2121: .GRE do TQS V26 de obra real, seções TG23/TG25; padrão 1 "
                      "desde a D-2414, com a célula e a faixa de borda como o TQS da obra-padrão)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_laje_no_g7_da_viga",
                      "Grelha: a linha de laje que chega ao pilar a até a distância mínima ao contorno do eixo paralelo "
                      "de uma viga apoiada nele vai por barra rígida ao apoio G7 da viga, sem G11 próprio (1 = só na "
                      "nervurada, como o TQS; 2 = também na maciça; 0 = G11 próprio)",
                      "Modelo de grelha", 1.0, 0.0, 2.0, "adimensional",
                      "critério de modelo (D-1940, D-2032: .GRE do TQS V26 de obra real; nervurada vai ao nó da viga, "
                      "maciça fica com a mola própria)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d6a: comprimento máximo das barras da grelha (1 m para vigas e lajes; D-97); a barra mais longa
    # é dividida em partes iguais (FOR0003M.GRE do Mod-Padrão); 0 desliga
    DefinicaoCriterio("grelha_barra_maxima", "Grelha: comprimento máximo das barras de viga e de laje (0 = sem limite)",
                      "Modelo de grelha", 1.0, 0.0, 10.0, "comprimento",
                      "critério de modelo (comprimento máximo de barra 1 m, D-97)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # K.3d6b (D-97, D-192): origem da malha (G5), distância mínima de barra de laje ao contorno e à face paralela de
    # viga (CRITGRE, 5 cm) e precisão para igualar nós (CRITGRE, 2 mm)
    DefinicaoCriterio("grelha_origem_x", "Grelha: origem da malha das lajes, x (G5)", "Modelo de grelha", 0.0,
                      -1000.0, 1000.0, "comprimento", "critério de modelo (G5, origem da malha; D-192)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_origem_y", "Grelha: origem da malha das lajes, y (G5)", "Modelo de grelha", 0.0,
                      -1000.0, 1000.0, "comprimento", "critério de modelo (G5, origem da malha; D-192)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_distancia_contorno", "Grelha: distância mínima da barra de laje ao contorno e à face "
                      "paralela de viga (0 = sem limite)", "Modelo de grelha", 0.05, 0.0, 0.30, "comprimento",
                      "critério de modelo (distância mínima ao contorno 5 cm, D-97)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_distancia_face_viga", "Grelha: a distância mínima da barra de laje vale também na face "
                      "paralela de viga (0 = não, como o TQS; 1 = sim)", "Modelo de grelha", 0.0, 0.0, 1.0, "adimensional",
                      "critério de modelo (S.5d, D-192: no TQS V26 a linha a 2,5 cm da face da viga fica)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    # VI.10b4l (D-2024; rodada EST-D2024-TOCO no TQS V26, 71 ilhas): o trecho da malha até a face de um pilar atrás do
    # qual a linha segue dentro da faixa de uma viga paralela some quando, do contorno da laje (eixo da viga), max(centro
    # do pilar; face oposta − folga) < limite
    DefinicaoCriterio("grelha_toco_junto_ao_pilar", "Grelha: trecho de laje que chega ao pilar e continua dentro de uma "
                      "viga some abaixo desta distância, do contorno ao pilar (0 = não some)", "Modelo de grelha", 1.0,
                      0.0, 5.0, "comprimento", "critério de modelo (VI.10b4l, D-2024: medido no TQS V26, 1,00 m)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_toco_folga_face_oposta", "Grelha: folga tirada da face oposta do pilar na medida do trecho "
                      "que chega ao pilar e continua dentro de uma viga", "Modelo de grelha", 0.15, 0.0, 1.0,
                      "comprimento", "critério de modelo (VI.10b4l, D-2024: medido no TQS V26, 0,15 m)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_precisao_nos", "Grelha: precisão para igualar nós (0 = só coincidentes)",
                      "Modelo de grelha", 0.002, 0.0, 0.02, "comprimento",
                      "critério de modelo (precisão 2 mm, D-97)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
    DefinicaoCriterio("grelha_distancia_estacoes_viga", "Grelha: linha de laje que chega a uma viga a menos desta "
                      "distância de um nó já existente nela usa esse nó", "Modelo de grelha", 0.004, 0.0, 0.02,
                      "comprimento",
                      "critério de modelo (VI.11z17, D-2350: o TQS V26 guarda nós da viga a 5 mm, cada laje no seu; "
                      "D-1224/D-1434 usavam 1 cm)",
                      ("escritório", "edifício", "pavimento"), _GRELHA),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    "analise_divisoes_barra": ("Análise",),
    "analise_deslocamento_absurdo": ("Análise", "Lajes", "Vigas"),
    "grelha_nl_taxa_minima": ("Análise",),
    "grelha_nl_taxa_minima_lajes": ("Análise",),
    "grelha_nl_distancia_armadura": ("Análise",),
    "grelha_nl_metodo": ("Análise",),
    "grelha_nl_incrementos": ("Análise",),
    "grelha_nl_incrementos_imediata": ("Análise",),
    "grelha_nl_incrementos_permanentes": ("Análise",),
    "grelha_nl_distancia_armadura_lajes": ("Análise",),
    "grelha_nl_laje_protendida": ("Análise",),
    "grelha_nl_etapas": ("Análise",),
    "grelha_nl_escopo": ("Análise",),
    "grelha_nl_flechas": ("Análise",),
    "inercia_pilares": ("Análise", "Pilares"),
    "inercia_vigas": ("Análise", "Vigas"),
    "inercia_lajes": ("Análise", "Lajes"),
    "gama_z_nos_fixos": ("Análise",),
    "analise_desaprumo_reducao_prumadas": ("Análise",),
    "desaprumo_no_portico": ("Análise",),
    "vento_base_no_primeiro_piso": ("Análise",),
    "vento_faixa_de_cima_no_pe": ("Análise",),
    "vento_cota_inicial_no_terreo": ("Análise",),
    "vento_analise_dinamica": ("Análise",),
    "vento_dinamica_modos": ("Análise",),
    "vento_dinamica_amortecimento": ("Análise",),
    "vento_dinamica_massa_pp": ("Análise",),
    "vento_dinamica_massa_permanente": ("Análise",),
    "vento_dinamica_massa_variavel": ("Análise",),
    "vento_dinamica_s3_conforto": ("Análise",),
    "vento_dinamica_xi_largura": ("Análise",),
    "vento_dinamica_area": ("Análise",),
    "vento_sintetico": ("Análise",),
    "desaprumo_regra_30": ("Análise",),
    "cargas_viga_sem_carga_no_rigido": ("Análise", "Vigas"),
    "cargas_viga_sobre_a_fundacao": ("Análise",),
    "cargas_trecho_viga_no_pilar_na_viga": ("Análise", "Vigas"),
    "cargas_laje_pela_malha": ("Análise", "Lajes"),
    "cargas_trelicada_pela_malha": ("Análise", "Lajes"),
    "cargas_trelicada_bordas_tqs": ("Análise", "Lajes"),
    "cargas_trelicada_vigotas_sem_reduzir_tqs": ("Análise", "Lajes"),
    "grelha_carga_laje_area_sem_pilares": ("Análise", "Lajes"),
    "grelha_cargas_tres_casas_tqs": ("Análise", "Lajes"),
    "cargas_viga_pp_pela_secao": ("Análise", "Vigas"),
    "grelha_pp_trelicada_pela_secao": ("Análise", "Lajes"),
    "grelha_pp_trelicada_total_tqs": ("Análise", "Lajes"),
    "grelha_pp_nervurada_tqs": ("Análise", "Lajes"),
    "grelha_cargas_nervurada_tqs": ("Análise", "Lajes"),
    "grelha_cargas_nervurada_capitel_tqs": ("Análise", "Lajes"),
    "grelha_resto_nervurada_pela_largura_tqs": ("Análise", "Lajes"),
    "grelha_resto_nervurada_minimo_tqs": ("Análise", "Lajes"),
    "grelha_nervurada_faixa_larga_tqs": ("Análise", "Lajes"),
    "grelha_nervurada_linha_pilar_tqs": ("Análise", "Lajes"),
    "grelha_pp_nervurada_fator_total_tqs": ("Análise", "Lajes"),
    "combinacoes_variaveis_sempre": ("Gerais", "Análise"),
    "analise_acoes_horizontais": ("Análise",),
    "vento_cota_s2": ("Análise",),
    "alfa1_contraventamento": ("Análise",),
    "alfa_rigidez_reduzida": ("Análise",),                                           # D-2602
    "favt_deslocamento_pp": ("Análise",),
    "favt_deslocamento_permanente": ("Análise",),
    "favt_deslocamento_variavel": ("Análise",),
    "favt_deslocamento_empuxo": ("Análise",),
    "gama_z_favt": ("Análise",),
    "favt_por_portico": ("Análise",),                                               # D-2623
    "els_fator_modulo": ("Análise",),
    "servico_modulo_tf_tqs": ("Análise", "Vigas", "Lajes"),                         # D-2603
    "p_delta_aplicar": ("Análise",),
    "p_delta_matriz_consistente": ("Análise",),
    "p_delta_gama_f3": ("Análise",),
    "nlfg_compr_viga": ("Análise",),
    "nlfg_compr_pilar": ("Análise",),
    "nlfg_curva_obliqua": ("Análise",),
    "nlfg_momento_por_gama_f3": ("Análise",),
    "nlfg_voltas_rigidez": ("Análise",),
    "nlfg_multiplicador_vigas": ("Análise",),
    "nlfg_multiplicador_pilares": ("Análise",),
    "nlfg_fluencia": ("Análise",),
    "nlfg_desaprumo_x": ("Análise",),
    "nlfg_desaprumo_y": ("Análise",),
    "nlfg_momento_minimo": ("Análise",),
    "gama_z_cota_do_pavimento": ("Análise",),                                        # D-3090
    "segunda_ordem_modulo_tf_tqs": ("Análise",),                                     # D-2600
    "grelha_espacamento_macica": ("Análise", "Lajes"),
    "portico_flexibilizar_ligacoes": ("Análise", "Vigas", "Pilares"),
    "portico_base_na_altura_fundacao": ("Análise", "Pilares"),
    "portico_vigas_com_dfs": ("Análise", "Vigas"),
    "portico_viga_no_plano_do_piso": ("Análise", "Vigas", "Pilares"),
    "portico_p1_de_lado_secao_lancada": ("Análise", "Vigas", "Pilares"),
    "portico_p1_eixo_fora": ("Análise", "Vigas", "Pilares"),
    "portico_p1_vigas_alinhadas": ("Análise", "Vigas", "Pilares"),
    "portico_inercia_lateral_vigas": ("Análise", "Vigas"),
    "portico_p1_perpendicular": ("Análise", "Vigas", "Pilares"),
    "portico_p1_braco_viga_continua": ("Análise", "Vigas", "Pilares"),
    "portico_secao_do_lance_de_baixo": ("Análise", "Vigas", "Pilares"),
    "portico_tirante_articulado": ("Análise", "Pilares"),
    "portico_tirante_sem_mulaxi": ("Análise", "Pilares"),
    "empuxo_pilar_no_trecho": ("Análise", "Pilares"),
    "portico_lepmol": ("Análise",),
    "portico_p1_lance_inteiro": ("Análise",),
    "portico_trecho_rigido_face_retangular": ("Análise",),
    "portico_trecho_rigido_no_bloco": ("Análise",),
    "portico_vi_viga_na_base_da_fundacao": ("Análise",),
    "grelha_laje_apoia_na_fundacao": ("Análise", "Lajes"),
    "portico_p1_inclinada_corda_eixo": ("Análise",),
    "portico_engaste_parcial": ("Análise", "Vigas"),
    "articulacao_trecho_viga": ("Análise", "Vigas"),
    "portico_rampa_cota_real": ("Análise", "Vigas"),
    "portico_rampa_area_da_alma": ("Análise", "Vigas"),
    "portico_viga_area_da_alma": ("Análise", "Vigas"),
    "portico_viga_torcao_da_alma": ("Análise", "Vigas"),
    "portico_laje_rampa_so_inclinadas": ("Análise", "Vigas"),
    "portico_inercia_lateral_sem_laje_alma": ("Análise", "Vigas"),
    "portico_faixa_segunda_adiada": ("Análise", "Lajes"),
    "portico_faixa_ordem_tqs": ("Análise", "Lajes"),
    "portico_faixa_angulo_oposto": ("Análise", "Lajes"),
    "portico_faixa_espera_uma_rodada": ("Análise", "Lajes"),
    "portico_faixa_desempate_tqs": ("Análise", "Lajes"),
    "portico_faixa_desempate_so_girado": ("Análise", "Lajes"),
    "portico_faixa_secao_tqs": ("Análise", "Lajes"),
    "portico_faixa_ilha_fora_da_laje": ("Análise", "Lajes"),
    "portico_faixa_caminho_pelos_pilares": ("Análise", "Lajes"),
    "portico_largura_fora_de_pilar_cruzado": ("Análise", "Vigas", "Pilares"),
    "portico_ponta_dentro_nao_encosta": ("Análise", "Vigas", "Pilares"),
    "portico_redmol": ("Análise",),
    "portico_trecho_rigido": ("Análise", "Vigas"),
    "portico_trecho_rigido_fracao_h": ("Análise", "Vigas"),
    "portico_mulaxi": ("Análise", "Pilares"),
    "portico_area_pilar_compatibilizacao": ("Análise", "Pilares"),
    "portico_vtn": ("Análise", "Pilares", "Vigas"),
    "portico_hiperestatico_sem_mulaxi": ("Análise", "Pilares", "Lajes"),
    "cargas_reducao_sobrecarga": ("Análise", "Pilares", "Fundações"),
    "portico_transicao_multiplicador": ("Análise", "Vigas", "Pilares"),
    "portico_transicao_extensao": ("Análise", "Vigas", "Pilares"),
    "grelha_transicao_normal_portico": ("Análise", "Vigas", "Pilares"),
    "grelha_transferencia_pilar_nascendo_viga": ("Análise", "Vigas", "Pilares"),
    "grelha_transferencia_normal_portico": ("Análise", "Vigas", "Pilares"),
    "portico_fator_modulo": ("Análise",),
    "muros_malha_tamanho": ("Análise", "Muros"),
    "muros_kv": ("Análise", "Muros", "Fundações"),
    "muros_kh_relativo": ("Análise", "Muros", "Fundações"),
    "muros_base_engastada": ("Análise", "Muros"),
    "muros_empuxo_repouso_travado": ("Análise", "Muros"),
    "portico_mola_base_horizontal": ("Análise", "Pilares", "Fundações"),
    "portico_mola_base_torcao": ("Análise", "Pilares", "Fundações"),
    "portico_mola_base_rotacao": ("Análise", "Pilares", "Fundações"),
    "portico_p1_comprimento": ("Análise", "Vigas", "Pilares"),
    "portico_trecho_rigido_h_maior": ("Análise", "Vigas", "Pilares"),
    "portico_vi_laje_pilar_p1": ("Análise", "Lajes", "Pilares"),
    "portico_vi_no_central_da_viga": ("Análise", "Lajes", "Pilares"),
    "portico_vi_face_no_apoio_da_viga": ("Análise", "Lajes", "Pilares"),
    "portico_vi_laje_no_apoio_junto_do_centro": ("Análise", "Lajes", "Pilares"),
    "portico_vi_no_do_apoio_fora_do_centro": ("Análise", "Lajes", "Pilares"),
    "portico_vi_atravessa_no_central": ("Análise", "Lajes", "Pilares"),
    "portico_vi_corda_curta_no_central": ("Análise", "Lajes", "Pilares"),
    "portico_vi_p1_central_pela_face": ("Análise", "Lajes", "Pilares"),
    "portico_vi_transicao_no_do_superelemento": ("Análise", "Lajes", "Pilares"),
    "portico_vi_transicao_por_vao": ("Análise", "Vigas", "Pilares"),
    "portico_vi_laje_lisa_lados_do_pilar": ("Análise", "Lajes", "Pilares"),
    "portico_vi_face_no_pilar_da_grelha": ("Análise", "Lajes", "Pilares"),
    "portico_vi_no_da_viga_no_apoio": ("Análise", "Vigas", "Lajes"),
    "portico_vi_central_so_no_centro_do_pilar": ("Análise", "Lajes", "Pilares"),
    "portico_vi_laje_lisa_viga_ao_lado": ("Análise", "Lajes", "Pilares"),
    "portico_vi_pilar_em_faixas": ("Análise", "Vigas", "Lajes", "Pilares"),
    "portico_vi_laje_inercia_no_plano": ("Análise", "Lajes", "Pilares"),
    "portico_vi_nervura_plano_da_alma": ("Análise", "Lajes", "Pilares"),
    "portico_vi_laje_lisa_no_central": ("Análise", "Lajes", "Pilares"),
    "portico_vi_p1_modulo_tangente": ("Análise", "Vigas", "Lajes", "Pilares"),
    "portico_vi_laje_na_viga_junto_da_p1": ("Análise", "Lajes", "Vigas", "Pilares"),
    "portico_vi_escadas": ("Análise", "Lajes"),
    "portico_vi_escadas_divisor_axial": ("Análise", "Lajes"),
    "portico_vi_escadas_articuladas_na_viga": ("Análise", "Lajes"),
    "portico_vi_escadas_no_pilar": ("Análise", "Lajes"),
    "portico_vi_escadas_canto_no_pilar": ("Análise", "Lajes"),
    "portico_vi_escadas_inercia_no_plano": ("Análise", "Lajes"),
    "portico_vi_escadas_faixa_da_borda": ("Análise", "Lajes"),
    "portico_vi_mesa_do_lance": ("Análise", "Lajes", "Vigas"),
    "portico_vi_nasce_laje_no_mais_perto": ("Análise", "Lajes", "Pilares"),
    "portico_p1_fator_inercia": ("Análise", "Vigas", "Pilares"),
    "portico_p1_fator_torcao": ("Análise", "Vigas", "Pilares"),
    "portico_inercia_do_trecho": ("Análise", "Vigas"),
    "portico_excentricidade_trechos": ("Análise", "Vigas"),
    "portico_apoio_ponta_no_centro": ("Análise", "Vigas", "Pilares"),
    "portico_eixo_fora_no_cruzamento": ("Análise", "Vigas", "Pilares"),
    "portico_viga_apoiada_continua": ("Análise", "Vigas", "Pilares"),
    "portico_trecho_rigido_ponta_dentro_retangular": ("Análise", "Vigas", "Pilares"),
    "portico_p1_corda_circular": ("Análise", "Vigas", "Pilares"),
    "portico_p1_circular_poligono": ("Análise", "Vigas", "Pilares"),
    "portico_p1_braco_excentrico_no_pilar": ("Análise", "Vigas", "Pilares"),
    "vigas_canto_desenhado_liga": ("Análise", "Vigas"),
    "portico_vigas_sem_contato_soltas": ("Análise", "Vigas"),
    "portico_vigas_sem_contato_folga": ("Análise", "Vigas"),
    "portico_j_pilar_poligonal": ("Análise", "Pilares"),
    "portico_divisor_torcao_vigas": ("Análise", "Vigas"),
    "portico_secao_t": ("Análise", "Vigas"),
    "portico_mesa_capa_nervurada": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_capa_minima": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_laje_com_desnivel": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_vao_eixo_efetivo": ("Análise", "Vigas"),
    "portico_mesa_inferior": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_ponta_curta": ("Análise", "Vigas"),
    "portico_apoio_em_viga_sob_pilar_nascendo": ("Análise", "Vigas"),
    "portico_mesa_capa_fina_vi_retangular": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_nervurada_vi": ("Análise", "Vigas", "Lajes"),
    "portico_diafragma_fator_iz": ("Análise", "Vigas", "Lajes"),
    "portico_diafragma_mestre_escravo": ("Análise", "Lajes"),
    "portico_faixa_laje_pilar_solto": ("Análise", "Pilares", "Lajes"),
    "portico_faixa_ilha_max_pilares": ("Análise", "Pilares", "Lajes"),
    "portico_bloco_no_unico": ("Análise", "Pilares", "Fundações"),
    "portico_molas_dos_blocos": ("Análise", "Pilares", "Fundações"),
    "portico_molas_sondagens": ("Análise", "Pilares", "Fundações"),
    "portico_molas_iteracoes": ("Análise", "Pilares", "Fundações"),
    "portico_bloco_das_estacas": ("Análise", "Pilares", "Fundações"),
    "portico_sapatas_no_solo": ("Análise", "Pilares", "Fundações"),
    "portico_radier_estacas_inercia": ("Análise", "Pilares", "Fundações"),
    "portico_molas_vertical_minimo": ("Análise", "Pilares", "Fundações"),
    "portico_molas_vertical_maximo": ("Análise", "Pilares", "Fundações"),
    "portico_molas_vertical_portico": ("Análise", "Pilares", "Fundações"),
    "portico_molas_horizontal_minimo": ("Análise", "Pilares", "Fundações"),
    "portico_molas_horizontal_maximo": ("Análise", "Pilares", "Fundações"),
    "portico_molas_horizontal_portico": ("Análise", "Pilares", "Fundações"),
    "portico_mesa_nervura_meio_vazio": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_nervurada_sem_vao": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_flexao_sem_meio_vazio": ("Análise", "Vigas"),
    "portico_mesa_trelicada_sem_vazio": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_menor_aba": ("Análise", "Vigas"),
    "portico_mesa_ate_o_furo": ("Análise", "Vigas"),
    "portico_pp_pela_secao": ("Análise", "Vigas"),
    "grelha_mesa_trelicada_retangular": ("Análise", "Vigas", "Lajes"),
    "grelha_mesa_vi_na_flexao": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_mesma_laje_retangular": ("Análise", "Vigas", "Lajes"),
    "portico_mesa_nervurada_uni_retangular": ("Análise", "Vigas", "Lajes"),
    "portico_mola_da_laje": ("Análise", "Pilares", "Lajes"),
    "portico_apoio_na_planta_com_laje": ("Análise", "Pilares", "Lajes"),
    "portico_mola_da_laje_acoplada": ("Análise", "Pilares", "Lajes"),
    "portico_giro_da_laje": ("Análise", "Pilares", "Lajes"),
    "portico_recalque_da_laje": ("Análise", "Pilares", "Lajes"),
    "portico_divisor_torcao_pilares": ("Análise", "Pilares"),
    "portico_torcao_laminar_divisor": ("Análise", "Pilares"),
    "portico_parede_inercia_faixas": ("Análise", "Pilares"),
    "portico_faixa_comprimento_max": ("Análise", "Pilares"),
    "portico_faixa_larguras_max": ("Análise", "Pilares"),
    "grelha_divisor_torcao_lajes": ("Análise", "Lajes"),
    "grelha_divisor_torcao_vigas": ("Análise", "Vigas"),
    "grelha_apoio_elastico_independente": ("Análise", "Vigas", "Pilares"),
    "grelha_redmol": ("Análise",),
    "grelha_lepmol": ("Análise",),
    "grelha_g11_fator_espessura": ("Análise", "Lajes", "Pilares"),
    "grelha_g11_divisor_rotacao": ("Análise", "Lajes", "Pilares"),
    "grelha_g11_divisor_z": ("Análise", "Lajes", "Pilares"),
    "grelha_lance_fundacao": ("Análise", "Pilares", "Fundações"),
    "grelha_plastifica_lajes_vigas": ("Análise", "Lajes"),
    "grelha_divisor_plastificacao": ("Análise", "Lajes"),
    "grelha_engaste_parcial_vigas": ("Análise", "Vigas", "Pilares"),
    "grelha_nervurada_plastifica_extremos": ("Análise", "Lajes"),
    "grelha_viga_apoiada_continua": ("Análise", "Vigas"),
    "grelha_ponta_plastificada_barra_propria": ("Análise", "Lajes"),
    "grelha_linha_na_face_viga_sai": ("Análise", "Lajes"),
    "grelha_desnivel_engaste": ("Análise", "Lajes"),
    "grelha_desnivel_limite_articulado": ("Análise", "Lajes"),
    "grelha_desnivel_fator_engaste": ("Análise", "Lajes"),
    "grelha_apoio_laje_pilar_independente": ("Análise", "Lajes"),
    "grelha_plastifica_lajes_pilar": ("Análise", "Lajes"),
    "grelha_pilar_sem_viga_no_centroide": ("Análise", "Lajes", "Pilares"),
    "grelha_linha_atravessa_pilar_no_centroide": ("Análise", "Lajes", "Pilares"),
    "grelha_laje_no_pilar_antes_da_viga": ("Análise", "Lajes", "Pilares"),
    "grelha_vigota_atravessa_pilar": ("Análise", "Lajes", "Pilares"),
    "grelha_travamento_solto_no_pilar": ("Análise", "Lajes", "Pilares"),
    "grelha_laje_na_viga_do_contorno": ("Análise", "Vigas", "Lajes"),
    "grelha_vigas_no_mesmo_eixo_nos_comuns": ("Análise", "Vigas", "Lajes"),
    "grelha_rampa_separada_da_viga": ("Análise", "Vigas", "Lajes"),
    "grelha_base_elastica_volta_as_vigas": ("Análise", "Vigas", "Lajes"),
    "grelha_cruzamento_junto_viga_sem_no": ("Análise", "Vigas", "Lajes"),
    "grelha_cruzamento_dentro_da_viga": ("Análise", "Vigas", "Lajes"),
    "grelha_cruzamento_toco_pilar_viga": ("Análise", "Lajes", "Pilares"),
    "grelha_pilar_circular_poligono": ("Análise", "Lajes", "Pilares"),
    "grelha_transversal_ate_a_vigota": ("Análise", "Lajes"),
    "grelha_vigota_solta_na_faixa_da_viga": ("Análise", "Lajes"),
    "grelha_trelicada_faixa_curta_sem_barra": ("Análise", "Lajes"),
    "grelha_trelicada_faixa_larga_transversais": ("Análise", "Lajes"),
    "grelha_vigota_atravessa_pilar_decrescente": ("Análise", "Lajes", "Pilares"),
    "grelha_comprimento_plastificado_pilar": ("Análise", "Lajes", "Pilares"),
    "grelha_ponta_plastificada_pilar_g11": ("Análise", "Lajes", "Pilares"),
    "grelha_ponta_g11_com_nervurada": ("Análise", "Lajes", "Pilares"),
    "grelha_secao_t": ("Análise", "Vigas"),
    "grelha_mesa_capa_nervurada": ("Análise", "Vigas", "Lajes"),
    "grelha_divisor_torcao_nervuras": ("Análise", "Lajes"),
    "grelha_divisor_torcao_trelicadas": ("Análise", "Lajes"),
    "grelha_espacamento_trelicada": ("Análise", "Lajes"),
    "grelha_trelicada_alma_retangular": ("Análise", "Lajes"),
    "grelha_divisor_plastificacao_trelicada": ("Análise", "Lajes"),
    "grelha_comprimento_plastificado_trelicada": ("Análise", "Lajes"),
    "grelha_trelicada_faixa_borda": ("Análise", "Lajes"),
    "grelha_trelicada_largura_faixa_borda": ("Análise", "Lajes"),
    "grelha_divisor_plastificacao_borda_trelicada": ("Análise", "Lajes"),
    "grelha_nervurada_faixa_borda": ("Análise", "Lajes"),
    "grelha_nervurada_faixa_borda_vazio_medio": ("Análise", "Lajes"),
    "grelha_trelicada_transversal_borda": ("Análise", "Lajes"),
    "grelha_nervurada_uni_faixas_tqs": ("Análise", "Lajes"),
    "grelha_nervurada_uni_macicos_tqs": ("Análise", "Lajes"),
    "grelha_nervurada_bi_furo_tqs": ("Análise", "Lajes"),
    "grelha_nervurada_bi_particao_furos": ("Análise", "Lajes"),
    "grelha_nervurada_linha_na_viga_de_borda": ("Análise", "Lajes"),
    "grelha_trelicada_reducao_transversal_borda": ("Análise", "Lajes"),
    "grelha_trelicada_travamentos": ("Análise", "Lajes"),
    "grelha_trelicada_macico_do_buraco": ("Análise", "Lajes"),
    "grelha_trelicada_macico_cortes_dos_blocos": ("Análise", "Lajes"),
    "grelha_trelicada_borda_estreita_tqs": ("Análise", "Lajes"),
    "grelha_trelicada_toco_viga_vigota": ("Análise", "Lajes"),
    "grelha_trelicada_furo_no_bloco": ("Análise", "Lajes"),
    "grelha_trelicada_sobra_no_furo": ("Análise", "Lajes"),
    "grelha_base_elastica_prof_nspt": ("Análise", "Lajes"),
    "grelha_base_elastica_correlacao_kv": ("Análise", "Lajes"),
    "grelha_base_elastica_faixa_nspt": ("Análise", "Lajes"),
    "grelha_base_elastica_tensao_nspt": ("Análise", "Lajes"),
    "grelha_trelicada_travamento_folga_min": ("Análise", "Lajes"),
    "grelha_trelicada_travamento_degraus": ("Análise", "Lajes"),
    "grelha_trelicada_travamento_degrau_ponta": ("Análise", "Lajes"),
    "grelha_trelicada_travamento_ate_a_viga": ("Análise", "Lajes"),
    "grelha_trelicada_transversais": ("Análise", "Lajes"),
    "grelha_capitel_divisor_flexao": ("Análise", "Lajes"),
    "grelha_capitel_divisor_torcao": ("Análise", "Lajes"),
    "grelha_carga_capitel_tqs": ("Análise", "Lajes"),
    "grelha_parede_trelicada_mais_proxima": ("Análise", "Lajes"),
    "grelha_capitel_malha_tqs": ("Análise", "Lajes"),
    "grelha_laje_no_g7_da_viga": ("Análise", "Lajes"),
    "grelha_nervurada_celulas_tqs": ("Análise", "Lajes"),
    "grelha_largura_faixa_malha": ("Análise", "Lajes"),
    "grelha_largura_secao_malha": ("Análise", "Lajes"),
    "grelha_g11_faixa_nervurada_secao": ("Análise", "Lajes"),
    "grelha_mola_secao_varia_tqs": ("Análise", "Lajes", "Vigas", "Pilares"),
    "grelha_nervura_ate_a_face": ("Análise", "Lajes"),
    "grelha_laje_corta_canto_pilar": ("Análise", "Lajes"),
    "grelha_linha_na_face_atravessa_pilar": ("Análise", "Lajes"),
    "grelha_laje_alem_do_eixo_ate_pilar": ("Análise", "Lajes"),
    "grelha_alem_do_eixo_sem_circular": ("Análise", "Lajes"),
    "grelha_nervurada_celula_inteira_na_borda": ("Análise", "Lajes"),
    "grelha_inercia_nervura_tabela": ("Análise", "Lajes"),
    "grelha_face_no_apoio_mais_perto": ("Análise", "Lajes", "Pilares"),
    "grelha_linha_passa_viga_junto_do_pilar": ("Análise", "Lajes", "Pilares"),
    "grelha_trecho_rigido_vigas": ("Análise", "Vigas"),
    "grelha_excentricidade_trechos": ("Análise", "Vigas"),
    "grelha_trecho_rigido_fracao_h": ("Análise", "Vigas"),
    "grelha_trecho_rigido_h_maior": ("Análise", "Vigas"),
    "grelha_apoio_alem_do_desenho": ("Análise", "Vigas", "Pilares"),
    "grelha_apoio_fim_trecho_rigido": ("Análise", "Vigas", "Pilares"),
    "grelha_barra_maxima": ("Análise", "Vigas", "Lajes"),
    "grelha_origem_x": ("Análise", "Lajes"),
    "grelha_origem_y": ("Análise", "Lajes"),
    "grelha_distancia_contorno": ("Análise", "Lajes"),
    "grelha_cruzamento_junto_face_todo_pilar": ("Análise", "Lajes", "Pilares"),
    "grelha_cruzamento_na_ponta_do_pilar": ("Análise", "Lajes", "Pilares"),
    "grelha_cruzamento_junto_face_linha_que_chega": ("Análise", "Lajes", "Pilares"),
    "grelha_cruzamento_face_planta_nervurada": ("Análise", "Lajes", "Pilares"),
    "grelha_cruzamento_ponta_nervurada": ("Análise", "Lajes", "Pilares"),
    "grelha_cruzamento_junto_pilar_nasce_laje": ("Análise", "Lajes", "Pilares"),
    "grelha_cruzamento_ponta_capitel": ("Análise", "Lajes", "Pilares"),
    "grelha_nervurada_celula_borda_sem_linha": ("Análise", "Lajes"),
    "grelha_nervura_mesa_minima_intereixo": ("Análise", "Lajes"),
    "grelha_nervura_mesa_maxima_intereixo": ("Análise", "Lajes"),
    "grelha_elo_elastico_tqs": ("Análise", "Lajes"),
    "grelha_capitel_celula_de_entrada": ("Análise", "Lajes"),
    "grelha_capitel_macica_divisor_flexao": ("Análise", "Lajes"),
    "grelha_capitel_macica_divisoes": ("Análise", "Lajes"),
    "grelha_furo_sem_linha_na_borda": ("Análise", "Lajes"),
    "grelha_bordo_livre_tqs": ("Análise", "Lajes"),
    "grelha_laje_ate_o_furo_encostado": ("Análise", "Lajes"),
    "grelha_distancia_face_viga": ("Análise", "Lajes"),
    "grelha_toco_junto_ao_pilar": ("Análise", "Lajes"),
    "grelha_toco_folga_face_oposta": ("Análise", "Lajes"),
    "grelha_precisao_nos": ("Análise", "Vigas", "Lajes"),
    "grelha_distancia_estacoes_viga": ("Análise", "Vigas", "Lajes"),
    "grelha_barras_rigidas_pilar": ("Análise", "Lajes"),
    "grelha_folga_laje_viga": ("Análise", "Lajes"),
}
