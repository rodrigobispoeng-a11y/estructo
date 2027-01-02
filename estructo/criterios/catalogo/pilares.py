"""Critérios do catálogo: Pilares.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio, _TODOS

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    # U.10e: opções do dimensionamento de pilares (regra do Eng. Rodrigo, 13/11/2026: toda opção configurável vai
    # para os critérios). Coeficientes do M1d,mín só podem subir (abaixo do valor da 11.3.3.4.3 não é permitido).
    DefinicaoCriterio("pilares_alfa_b_caso_d",
                      "Pilares: αb no caso d) com momentos abaixo do mínimo", "Pilares: 2ª ordem local",
                      "maior_extremo", 0.0, 0.0, "adimensional", "15.8.2 d) (D-227)", _TODOS,
                      ("dimensionamento de pilares",), tipo="escolha",
                      opcoes=("maior_extremo", "qualquer_extremo")),   # maior extremo (como o TQS) ou qualquer um
    DefinicaoCriterio("pilares_m1d_min_altera_mb",
                      "Pilares: M1d,mín altera o M_B no cálculo do αb",
                      "Pilares: 2ª ordem local", False, 0.0, 0.0, "adimensional", "15.8.2 e 11.3.3.4.3 (D-227)",
                      _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    DefinicaoCriterio("pilares_m1d_min_parcela_fixa",
                      "Pilares: M1d,mín = Nd·(a + b·h): parcela fixa a (m)", "Pilares: 2ª ordem local",
                      0.015, 0.015, 0.10, "comprimento", "11.3.3.4.3", _TODOS, ("dimensionamento de pilares",)),
    DefinicaoCriterio("pilares_m1d_min_parcela_h",
                      "Pilares: M1d,mín = Nd·(a + b·h): coeficiente b da altura", "Pilares: 2ª ordem local",
                      0.03, 0.03, 0.20, "adimensional", "11.3.3.4.3", _TODOS, ("dimensionamento de pilares",)),
    DefinicaoCriterio("pilares_gama_f_max_m0",
                      "Pilares: γf usado para tirar o N com γf = 1,0 do M0 da cortante quando ele não vem da "
                      "combinação", "Pilares: cortante", 1.5, 1.5, 2.0, "adimensional",
                      "17.4.2.2 e NBR 8681 (D-238)", _TODOS, ("dimensionamento de pilares",)),
    # IP.2f (D-1374): dispensa do estribo mínimo de cortante (17.4.1.1.2 c) só por N de compressão e VSd ≤ Vc, como o
    # TQS; 0 = também sem tração acima de fctk,inf na seção (leitura conservadora da D-238)
    DefinicaoCriterio("pilares_dispensa_minimo_cortante_tqs",
                      "Pilares: dispensa do estribo mínimo de cortante só por VSd ≤ Vc com compressão, como o TQS "
                      "(1 sim; 0 exige também a seção sem tração acima de fctk,inf)", "Pilares: cortante", 1.0, 0.0,
                      1.0, "adimensional", "17.4.1.1.2 c) (hipótese D-1374, como o TQS)", _TODOS,
                      ("dimensionamento de pilares",)),
    DefinicaoCriterio("pilares_emenda_traspasse",
                      "Pilares: As,máx de 8 % conferido na emenda por traspasse, com 2·As",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional", "17.3.5.3.2",
                      _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    # D-2065 (Eng. Rodrigo, 13/12/2026): taxa máxima como critério; padrão 8 % da norma (o TQS do escritório usa 9 %)
    DefinicaoCriterio("pilares_taxa_maxima",
                      "Pilares: As,máx em porcentagem de Ac (na emenda, com 2·As, se o critério acima estiver ligado)",
                      "Pilares: armadura longitudinal", 8.0, 4.0, 10.0, "adimensional", "17.3.5.3.2 (D-2065)",
                      _TODOS, ("dimensionamento de pilares",)),
    # D-4539 (Eng. Rodrigo, 02/01/2027): 30 cm de fábrica, como o TQS; o limite da norma (mín(2b; 40 cm)) vale sempre
    DefinicaoCriterio("pilares_espacamento_maximo",
                      "Pilares: espaçamento máximo entre eixos das barras longitudinais (além do limite da norma, 2b e 40 cm)",
                      "Pilares: armadura longitudinal", 0.30, 0.05, 0.40, "comprimento", "18.4.2.2 (D-4539)",
                      _TODOS, ("dimensionamento de pilares",)),
    DefinicaoCriterio("pilares_tolerancia_vertice",
                      "Pilares: barra no vértice até k·√2·(c + φt + φℓ/2) do vértice: fator k",
                      "Pilares: armadura longitudinal", 1.25, 1.0, 3.0, "adimensional", "18.4.2.2 (D-237)",
                      _TODOS, ("dimensionamento de pilares",)),
    # φℓ ≥ 10 mm (18.4.2.1); vale a interseção com as `bitolas_disponiveis` do escritório (P.8a)
    DefinicaoCriterio("pilares_bitolas_longitudinais",
                      "Pilares: bitolas longitudinais para a busca do arranjo (mm)", "Pilares: armadura longitudinal",
                      (10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0), 0.0, 0.0, "adimensional",
                      "18.4.2.1 e NBR 7480 (D-228)", ("escritório", "edifício"), ("dimensionamento de pilares",),
                      tipo="lista", opcoes=(10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0)),
    # D-2060 (11/12/2026, OBRA-7 × TQS): a maior bitola com área até esta porcentagem acima do arranjo de menor peso,
    # como o TQS Pilar (LISPIL); menos barras e montagem mais simples, com no máximo essa folga de aço
    DefinicaoCriterio("pilares_folga_bitola_maior",
                      "Pilares: bitola maior aceita com até esta porcentagem de área acima do arranjo de menor peso "
                      "(%; 0 = só o menor peso)", "Pilares: armadura longitudinal", 10.0, 0.0, 50.0, "adimensional",
                      "critério de detalhamento (D-2060, como o TQS Pilar)", _TODOS, ("dimensionamento de pilares",)),
    # U.10b2b: cantos com bitola maior que as intermediárias (0 = todas as barras com a mesma bitola)
    DefinicaoCriterio("pilares_bitolas_mistas_saltos",
                      "Pilares: bitolas mistas no arranjo: cantos até n bitolas da lista acima das intermediárias "
                      "(0 = bitola única)", "Pilares: armadura longitudinal", 0, 0, 3, "adimensional",
                      "18.4.2.2 e critério de detalhamento (U.10b2b, D-228)", _TODOS, ("dimensionamento de pilares",)),
    # U.10b2n (D-228): uniformização da armadura longitudinal entre lances (`pilares.uniformizacao`)
    DefinicaoCriterio("pilares_lance_superior_nao_excede",
                      "Pilares: lance de cima nunca com bitola maior nem mais barras que o lance de baixo",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério de detalhamento (Eng. Rodrigo, 15/11/2026; D-228)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # D-2063 (11/12/2026, OBRA-7): a regra acima compara o lance com o lance DIMENSIONADO mais próximo acima, pulando
    # o lance recusado (sem arranjo, impossível); desligado, o lance recusado interrompe a regra na prumada
    DefinicaoCriterio("pilares_regra_atravessa_recusado",
                      "Pilares: a regra do lance de cima pula o lance recusado e compara com o dimensionado logo acima",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério de detalhamento (D-2063)", _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    # D-2064 (Eng. Rodrigo, 11/12/2026): aço crescente de cima para baixo na prumada, como as pranchas do escritório;
    # desligado por padrão (detalhe mais enxuto), para ligar por obra
    DefinicaoCriterio("pilares_aco_crescente_prumada",
                      "Pilares: aço crescente de cima para baixo na prumada (área, barras e bitola do lance de baixo "
                      "nunca menores que as do lance de cima)", "Pilares: armadura longitudinal", False, 0.0, 0.0,
                      "adimensional", "critério de detalhamento (D-2064)", _TODOS, ("dimensionamento de pilares",),
                      tipo="sim/não"),
    # fatia 2 de pilares (19/11/2026, D-419): mesma distribuição das barras nas faces entre lances seguidos
    DefinicaoCriterio("pilares_mesma_distribuicao_lances",
                      "Pilares: lances seguidos com as mesmas barras ficam com a mesma distribuição nas faces",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério de detalhamento (D-419)", _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    # PG.13 (Eng. Rodrigo, 29/11/2026: «veja tudo que é possível desligar no processamento global»): sem a
    # uniformização, cada lance fica com o arranjo do lance a lance (estudo rápido)
    DefinicaoCriterio("pilares_uniformizar_lances",
                      "Pilares: uniformizar a armadura longitudinal entre lances (desligado = estudo rápido, cada "
                      "lance com o seu arranjo)", "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério de detalhamento (D-228; PG.13)", ("escritório", "edifício"),
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # D-1080 (Eng. Rodrigo, cartão de 05/12/2026, «Sim, κ padrão como o TQS»): método do pilar-padrão na 2ª ordem
    # local dos pilares retangulares (15.8.3.3.2 ou 15.8.3.3.3; a 15.8.3.3.5 aplica o escolhido nas duas direções). O
    # TQS Pilar V26 usa a rigidez κ aproximada («ELOL KAPA» em todos os lances do SELEC.LST da CT-D4 e da CT-D6).
    DefinicaoCriterio("pilares_minimo_so_envoltoria",
                      "Pilares: momento mínimo só pela envoltória mínima (fora da seção intermediária)",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional", "11.3.3.4.3 e 15.3.2 (D-1081)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # D-1760 (11/12/2026, P3 da OBRA-3): na seção intermediária da flexão oblíqua, cada direção com αb·M1d,A + M2,
    # sem o «≥ M1d,A» (que fica coberto pelo topo e pela base com os momentos reais), como o TQS Pilar (LISPESP, seção M
    # com 0,4·M_A nas duas direções). Não = o anterior: Md,tot com o piso nas duas direções juntas (junta o maior Mx de
    # um extremo com o maior My do outro, mais conservador).
    DefinicaoCriterio("pilares_intermediaria_alfa_b",
                      "Pilares: seção intermediária com αb·M1d,A + M2 em cada direção (o «≥ M1d,A» fica no topo e na "
                      "base)", "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional",
                      "15.8.2, 15.8.3.3.2, 15.8.3.3.3 e 15.8.3.3.5 (D-1760)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # D-2020 (Eng. Rodrigo, cartão de 11/12/2026, «Sim, como o TQS-Pilar»; P10 da OBRA-3): com a viga de transição enrijecida na envoltória (D-996/D-1846), o TQS-Pilar
    # dimensiona pelos casos principais (transição × MULETR) e pelos do VTN (sem enrijecer), sem um terceiro pórtico
    # elástico. Sim = o elástico também entra (anterior); não = só as combinações que o enrijecido não monta (P-Δ).
    DefinicaoCriterio("pilares_envoltoria_elastico_com_transicao",
                      "Pilares: com transição enrijecida, o pórtico elástico também entra na envoltória (o VTN já "
                      "cobre a transição sem enrijecer)", "Pilares: esforços", False, 0.0, 0.0, "adimensional",
                      "critério de modelo (TQS-Pilar, PARTEPL.LST; D-996, D-1846, D-2020)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    DefinicaoCriterio("pilares_segunda_ordem_metodo",
                      "Pilares: 2ª ordem local pelo pilar-padrão (λ ≤ 90)", "Pilares: 2ª ordem local",
                      "Rigidez κ aproximada (15.8.3.3.3)", 0.0, 0.0, "adimensional",
                      "15.8.3.3.2 e 15.8.3.3.3 (D-1080)", _TODOS, ("dimensionamento de pilares",), tipo="escolha",
                      opcoes=("Rigidez κ aproximada (15.8.3.3.3)", "Curvatura aproximada (15.8.3.3.2)")),
    # PG.14 (29/11/2026, opção do estudo rápido): a 2ª ordem do pilar circular pelo pilar-padrão com curvatura
    # aproximada (como os retangulares) em vez do método geral; λ > 90 segue pelo método geral (15.8.3.2)
    DefinicaoCriterio("pilares_circular_segunda_ordem",
                      "Pilares circulares: 2ª ordem local", "Pilares: armadura longitudinal", "Método geral",
                      0.0, 0.0, "adimensional",
                      "15.8.3.2 (método geral); 15.8.3.3.2 (curvatura aproximada, λ ≤ 90, mais rápido); D-981",
                      ("escritório", "edifício"), ("dimensionamento de pilares",), tipo="escolha",
                      opcoes=("Método geral", "Curvatura aproximada (λ ≤ 90)")),
    # PG.19 (29/11/2026, opção do estudo rápido): a envoltória mínima de 1ª ordem (11.3.3.4.3) do pilar retangular
    # verificada nos 8 vértices do octógono circunscrito à elipse, em vez de 24 pontos sobre ela (D-982). D-2448
    # (22/12/2026): o padrão são os 8 pontos SOBRE a elipse, a cada 45°, como o TQS Pilar (PARTEPL.LST)
    DefinicaoCriterio("pilares_envoltoria_minima_pontos",
                      "Pilares retangulares: pontos da envoltória mínima", "Pilares: armadura longitudinal",
                      "Elipse com 8 pontos", 0.0, 0.0, "adimensional",
                      "11.3.3.4.3; 8 pontos sobre a elipse, a cada 45°: D-2448; octógono circunscrito (8 pontos, momentos "
                      "até 8,2 % maiores, a favor da segurança): D-982",
                      ("escritório", "edifício"), ("dimensionamento de pilares",), tipo="escolha",
                      opcoes=("Elipse com 24 pontos", "Elipse com 8 pontos", "Octógono circunscrito (8 pontos)")),
    DefinicaoCriterio("pilares_selecao_bitolas_lances",
                      "Pilares: seleção das bitolas entre lances",
                      "Pilares: armadura longitudinal", "Por lance", 0.0, 0.0, "adimensional",
                      "critério de detalhamento (D-228)", _TODOS, ("dimensionamento de pilares",), tipo="escolha",
                      opcoes=("Por lance", "Intervalos de suavização", "Intervalo único")),
    DefinicaoCriterio("pilares_porcentagem_admissivel_lances",
                      "Pilares: porcentagem admissível de área a mais para uniformizar a bitola entre lances (%)",
                      "Pilares: armadura longitudinal", 10.0, 0.0, 100.0, "adimensional",
                      "critério de detalhamento (D-228)", _TODOS, ("dimensionamento de pilares",)),
    # U.13e3b (D-312): engarrafamento na seção que diminui; 0 = esperas sempre (padrão, CONSERVADOR)
    DefinicaoCriterio("pilares_engarrafamento_inclinacao",
                      "Pilares: engarrafamento na seção que diminui: inclinação máxima da dobra, horizontal/vertical "
                      "(0 = sem engarrafamento, esperas)", "Pilares: armadura longitudinal", 0.0, 0.0, 1.0 / 6.0,
                      "adimensional", "ACI 318-19 10.7.4 por analogia (D-312)", _TODOS,
                      ("dimensionamento de pilares",)),
    # padrão (Eng. Rodrigo, 19/11/2026 17h48-17h49 Cuiabá): arranque separado (barra curta saindo da fundação, traspasse
    # a partir do nível dela) e junto só a partir de um limite configurável: pé-direito do primeiro lance até 2,00 m
    # (P26 do modelo, 1,10 m, junto; fatia 2, 3,00 m, separado) e qualquer bitola (D-421)
    # U.13e3f (D-317): arranque junto com as barras do primeiro lance (escritório, prancha-modelo D-311) ou separado,
    # como o critério "Juntar armadura do arranque e primeiro lance" do TQS-Pilar (bitola mínima e pé-direito máximo)
    DefinicaoCriterio("pilares_juntar_arranque",
                      "Pilares: arranque junto com as barras do primeiro lance",
                      "Pilares: armadura longitudinal", "Pela bitola e pelo pé-direito", 0.0, 0.0, "adimensional",
                      "critério de detalhamento (D-311, D-317; padrão separado: Eng. Rodrigo, 19/11/2026)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Sempre junto ao primeiro lance", "Sempre separado", "Pela bitola e pelo pé-direito")),
    DefinicaoCriterio("pilares_juntar_arranque_bitola_min",
                      "Pilares: bitola mínima para juntar o arranque ao primeiro lance (mm)",
                      "Pilares: armadura longitudinal", 5.0, 5.0, 40.0, "adimensional",
                      "critério de detalhamento (D-317, D-421)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    DefinicaoCriterio("pilares_juntar_arranque_pe_direito_max",
                      "Pilares: arranque junto ao primeiro lance até este pé-direito",
                      "Pilares: armadura longitudinal", 2.0, 0.5, 12.0, "comprimento",
                      "critério de detalhamento (D-317, D-421)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    # pedido do Eng. Rodrigo de 15/11/2026 13h10 Cuiabá (D-356): faixa de estribos constante no lance, sem trecho
    # adensado no traspasse; o espaçamento do lance já sai o menor entre o do lance e o da emenda (9.5.2.4)
    # tabela «Transpasse (para fck ≥ 30 MPa)» do escritório (Eng. Rodrigo, 19/11/2026, D-422): 40φ em todo traspasse
    # pedido do Eng. Rodrigo de 26/11/2026 23h07 Cuiabá (D-581): arranque também no pilar sem fundação lançada, com
    # o comprimento de ancoragem pela bitola (ℓb,nec da 9.4.2.5, barra reta) ou um valor fixo
    DefinicaoCriterio("pilares_arranque_sem_fundacao",
                      "Pilares: comprimento do arranque do pilar sem fundação lançada",
                      "Pilares: armadura longitudinal", "Pela bitola (ℓb,nec)", 0.0, 0.0, "adimensional",
                      "9.4.2.5; critério de detalhamento (D-581)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Pela bitola (ℓb,nec)", "Valor fixo")),
    DefinicaoCriterio("pilares_arranque_sem_fundacao_comprimento",
                      "Pilares: comprimento fixo do arranque do pilar sem fundação lançada",
                      "Pilares: armadura longitudinal", 0.60, 0.20, 3.0, "comprimento",
                      "critério de detalhamento (D-581)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    # FR.2a (procedimento França 9300, D-1060): pilar que nasce em sapata, acréscimo nas barras do 1º lance e no ℓe
    # dele (a cota da sapata pode descer na obra); padrão 0 = desligado (D-1063)
    DefinicaoCriterio("pilares_acrescimo_sapata",
                      "Pilares: acréscimo nas barras e no ℓe do 1º lance sobre sapata (cota da sapata não confirmada)",
                      "Pilares: armadura longitudinal", 0.0, 0.0, 1.0, "comprimento",
                      "procedimento França 9300 (D-1063); 15.6 (ℓe)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    # FR.2a (procedimento França 9300): pilar que morre no fundo do reservatório, barras acima do nível para dentro
    # das paredes da caixa e estribos só até o nível; 0 = desliga (fica o fim no topo, D-309). D-1069
    DefinicaoCriterio("pilares_traspasse_reservatorio",
                      "Pilares: barras do pilar que morre no fundo do reservatório sobem acima do nível",
                      "Pilares: armadura longitudinal", 1.0, 0.0, 3.0, "comprimento",
                      "procedimento França 9300 (D-1069); 9.4.2.5", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    # FR.2b (procedimento França 9300, D-1160): emenda alternada, metade das barras emenda ℓ0 + máx(20 cm; 0,2·ℓ0)
    # acima da outra metade, no lance de pé-direito grande ou com folga pequena entre as barras emendadas
    DefinicaoCriterio("pilares_emenda_alternada",
                      "Pilares: emenda alternada (pé-direito grande, folga pequena ou taxa alta na emenda)",
                      "Pilares: armadura longitudinal", "Pelo procedimento França", 0.0, 0.0, "adimensional",
                      "procedimento França 9300 (D-1160); 9.5.2.1", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Nunca", "Pelo procedimento França")),
    # FR.2c1 (procedimento França 9300, D-1161): traspasse de 2·ℓb (o da 9.5.2.2 com α0t = 2, nunca os 40φ do
    # escritório) no pilar em balanço ou travado numa só direção (β ≥ 2 em alguma direção), de tração e compressão ou
    # de compatibilização; e arranque do pilar que nasce em viga = mín(40φ; altura da viga menos o cobrimento)
    DefinicaoCriterio("pilares_traspasse_balanco",
                      "Pilares: traspasse de 2·ℓb no pilar em balanço, travado numa só direção, tracionado ou de "
                      "compatibilização",
                      "Pilares: armadura longitudinal", "Pelo procedimento França", 0.0, 0.0, "adimensional",
                      "procedimento França 9300 (D-1161); 9.5.2.2", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Nunca", "Pelo procedimento França")),
    DefinicaoCriterio("pilares_arranque_viga",
                      "Pilares: arranque do pilar que nasce em viga",
                      "Pilares: armadura longitudinal", "Pelo procedimento França", 0.0, 0.0, "adimensional",
                      "procedimento França 9300 (D-1161); 9.4.2.5", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Como sem fundação (D-581)", "Pelo procedimento França")),
    # FR.2c2 (D-1162): fundação (bloco ou sapata) mais alta que o limite: parte das barras do arranque até o fundo e
    # parte só máx(40φ; ℓb,nec)
    DefinicaoCriterio("pilares_arranque_bloco_alto",
                      "Pilares: arranque em bloco ou sapata alta (parte das barras até o fundo, parte 40φ)",
                      "Pilares: armadura longitudinal", "Pelo procedimento França", 0.0, 0.0, "adimensional",
                      "procedimento França 9300 (D-1162); 9.4.2.5", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Todas até o fundo", "Pelo procedimento França")),
    DefinicaoCriterio("pilares_arranque_bloco_alto_altura",
                      "Pilares: altura da fundação acima da qual parte do arranque entra só 40φ",
                      "Pilares: armadura longitudinal", 2.00, 1.0, 10.0, "comprimento",
                      "procedimento França 9300 (D-1162)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    DefinicaoCriterio("pilares_emenda_alternada_pe_direito",
                      "Pilares: pé-direito a partir do qual a emenda alterna",
                      "Pilares: armadura longitudinal", 6.50, 2.0, 20.0, "comprimento",
                      "procedimento França 9300 (D-1160)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    DefinicaoCriterio("pilares_emenda_alternada_folga",
                      "Pilares: folga livre mínima entre as barras emendadas (abaixo dela, a emenda alterna)",
                      "Pilares: armadura longitudinal", 0.05, 0.02, 0.20, "comprimento",
                      "procedimento França 9300 (D-1160); 18.4.2.2", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    DefinicaoCriterio("pilares_traspasse_escritorio",
                      "Pilares: traspasse pela tabela do escritório (40φ com fck ≥ 30 MPa) em vez do da norma",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério do escritório (D-422); a norma: 9.5.2.2 e 9.5.2.3", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="sim/não"),
    # EO.5 (Eng. Rodrigo, 07/12/2026, D-1360): o pilar que atravessa um nível sem viga nem laje que o trave vira um
    # lance só (comprimento de flambagem e detalhe), como o TQS (`modelo.travamento_pilar`)
    # D-1841 (C5, 11/12/2026): ℓe por direção da seção, como o TQS Pilar (INICIA.LST: viga de travamento HVx/HVy por
    # lance); Não = o lance de piso a piso nas duas direções (D-304)
    DefinicaoCriterio("pilares_le_por_direcao",
                      "Pilares: ℓe por direção (o nível só trava a direção em que tem viga ou laje)",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional",
                      "15.6 (ℓ entre os eixos dos elementos que vinculam o pilar); D-1841", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # VI.11c2x (21/12/2026, D-2432): no ℓ por direção, com viga na direção a laje do nível não entra (o TQS grava uma
    # viga de travamento por direção, HVx/HVy; a espessura da laje só sem viga); não = o mais alto entre viga e laje
    DefinicaoCriterio("pilares_le_viga_antes_da_laje",
                      "Pilares: ℓe por direção pelo eixo da viga (a laje só trava a direção sem viga)",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional",
                      "15.6 (ℓ entre os eixos dos elementos que vinculam o pilar); INICIA.LST do TQS (D-2432)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # VI.11d2n (22/12/2026, D-2449): o ℓ por direção é a distância entre os eixos mesmo quando é menor que o lance (1º
    # lance: da fundação ao eixo da viga de cima); não = nunca menor que o piso a piso (D-1841)
    DefinicaoCriterio("pilares_le_entre_eixos",
                      "Pilares: ℓe entre os eixos dos travamentos, mesmo menor que o lance (não: no mínimo o piso a piso)",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional",
                      "15.6 (ℓ entre os eixos dos elementos que vinculam o pilar); INICIA.LST do TQS (D-2449)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # VI.11c2x (21/12/2026, D-2433): um Nd por combinação no lance inteiro, o da base (o TQS Pilar: «FICt» do PARTEPL =
    # FZ da base × γf no topo, no meio e na base); não = o N de cada seção (topo com o do topo)
    DefinicaoCriterio("pilares_n_da_base_no_lance",
                      "Pilares: um só Nd por combinação no lance, o da base (sim, como o TQS; não, o N de cada seção)",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional",
                      "PARTEPL.LST do TQS Pilar (D-2433); a norma pede o N de cada seção", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # VI.11b2c11 (25/12/2026, D-3019): a envoltória mínima com a 2ª ordem do próprio M1d,mín em todos os lances (carregamentos
    # «COMB (0)» do PARTEPL); não = só quando a combinação não dispensa a 2ª ordem
    DefinicaoCriterio("pilares_envoltoria_minima_2a_ordem",
                      "Pilares: envoltória mínima com a 2ª ordem do momento mínimo, mesmo na combinação que a dispensa",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional",
                      "15.3.2 e 15.8.2; PARTEPL.LST do TQS Pilar (D-3019)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # D-3131 (VI.11f4h, 25/12/2026): na combinação de tração o TQS Pilar arma o lance com 2 vezes o As do equilíbrio da seção
    DefinicaoCriterio("pilares_fator_as_tracao",
                      "Pilares: multiplicador do As do pilar tracionado (2, como o TQS; 1, só o equilíbrio da seção)",
                      "Pilares: 2ª ordem local", 2.0, 1.0, 3.0, "adimensional",
                      "LISPIL.LST do TQS Pilar (D-3131); a norma pede o equilíbrio da 17.2.2 e a fissuração da 17.3.3", _TODOS,
                      ("dimensionamento de pilares",)),
    # D-1842: φ(t∞, t0) da 15.8.4 (Tabela 8.1) para os lances com λ > 90; 2,5 = C20 a C45, umidade 55 %, 2Ac/u = 20 cm,
    # t0 = 30 dias (HIPÓTESE CONSERVADORA para ambiente interno)
    DefinicaoCriterio("pilares_coeficiente_fluencia",
                      "Pilares: coeficiente de fluência φ para λ > 90", "Pilares: 2ª ordem local", 2.5, 0.0, 6.0,
                      "adimensional", "15.8.4 e Tabela 8.1 (D-1842)", _TODOS, ("dimensionamento de pilares",)),
    # D-2021 (C5, P16 da OBRA-3): no método geral do lance esbelto, a direção com λ ≤ 35 dispensa a 2ª ordem (15.8.2) e
    # a barra fica com o ℓe da outra direção, como o TQS Pilar; desligado, o ℓe = máx(ℓe,x; ℓe,y) da D-302
    DefinicaoCriterio("pilares_le_direcao_esbelta",
                      "Pilares: método geral com o ℓe da direção esbelta quando a outra dispensa a 2ª ordem",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional", "15.8.2 e 15.8.3.2 (D-2021)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    # D-2021/D-223: pico do diagrama da 2ª ordem do método geral = 1,10·ηc·fcd (Figura 15.1, como o TQS Pilar);
    # desligado, 1,10·0,85·ηc·fcd (hipótese conservadora antiga da D-223)
    DefinicaoCriterio("pilares_segunda_ordem_1_10_fcd",
                      "Pilares: diagrama da 2ª ordem do método geral com pico 1,10·fcd (Figura 15.1)",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional", "15.3.1 e Figura 15.1 (D-223, D-2021)",
                      _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    # D-3510 (VI.11g4): 90 < λ ≤ 140 como o TQS Pilar («N,M,1/r» do SELEC.LST); desligado, o método geral da D-1842/D-2021
    DefinicaoCriterio("pilares_esbeltos_nm1r",
                      "Pilares: λ entre 90 e 140 pelo pilar-padrão N-M-1/r com rigidez secante (como o TQS)",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional", "15.8.3.3.4, 15.3.1 e 15.8.4 (D-3510)",
                      _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    # U.11d2 (D-4530): no pilar «Discretizado» em L, U ou T e, no Modelo VI, nas faixas da «Inércia à torção aproximada»
    # (U.11d3, D-4532); no Modelo IV, leva N, Mx, My e T da barra única às faixas dela
    # (U.11d4, D-4635); não = a repartição da seção inteira pelas tensões (D-307)
    DefinicaoCriterio("pilares_faixas_do_portico",
                      "Pilares: faixas do pilar-parede com os esforços das lâminas ou faixas do pórtico",
                      "Pilares: 2ª ordem local", True, 0.0, 0.0, "adimensional", "15.9.3 (D-4530)", _TODOS,
                      ("dimensionamento de pilares",), tipo="sim/não"),
    DefinicaoCriterio("pilares_unir_lances_sem_travamento",
                      "Pilares: um lance só onde o pilar atravessa um nível sem viga nem laje que o trave",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "15.6 (ℓe entre os elementos que vinculam o pilar); D-1360", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="sim/não"),
    # D-309 (Eng. Rodrigo, 19/11/2026): sem lance acima, a barra morre no nível de cima menos o cobrimento
    DefinicaoCriterio("pilares_fim_no_topo",
                      "Pilares: barras do último lance terminam no nível de cima menos o cobrimento",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "critério do escritório (D-309); 7.4.7", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="sim/não"),
    # fatia 5 de pilares (20/11/2026), seção que muda entre lances (redução, rotação, deslocamento), três opções do
    # Eng. Rodrigo: (1) todas morrem e as de cima descem como esperas (D-312); (2) as de baixo dentro do estribo de
    # cima seguem e emendam, as outras morrem, engarrafamento até 5 cm (P45, prancha 011; padrão); (3) chumbadores se
    # a redução passa de 5 cm. Com rotação da seção, todas morrem e entram chumbadores em qualquer opção (PE44).
    DefinicaoCriterio("pilares_variacao_secao",
                      "Pilares: seção que muda entre lances (redução, rotação, deslocamento)",
                      "Pilares: armadura longitudinal", "Seguem as que cabem; as demais morrem", 0.0, 0.0,
                      "adimensional", "critério do escritório (P45 da prancha 011, PE44; D-312, D-424)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Todas morrem; as de cima descem como esperas", "Seguem as que cabem; as demais morrem",
                              "Chumbadores")),
    # fatia 6 de pilares (Eng. Rodrigo, 20/11/2026, exemplo «2x8 N3 ø 8 C/20 C=231» e «12x8 N4»): no pilar-parede
    # retangular (14.4.2.4), 2 estribos abertos em U por camada e grampo em toda barra que não é de canto (D-425)
    DefinicaoCriterio("pilares_estribo_parede",
                      "Pilares: estribo do pilar-parede (alongado)",
                      "Pilares: armadura transversal", "Aberto: 2 estribos em U", 0.0, 0.0,
                      "adimensional", "critério do escritório (exemplo de 20/11/2026; D-425)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Aberto: 2 estribos em U", "Fechado")),
    # grampos (Eng. Rodrigo, 20/11/2026, D-425): o que envolve o estribo segue a 18.2.4 (contenção até 20φt de uma
    # barra travada); o que não envolve vai em toda barra que não é de canto
    DefinicaoCriterio("pilares_grampos",
                      "Pilares: grampos das barras longitudinais",
                      "Pilares: armadura transversal", "Envolvendo o estribo: pela 18.2.4 (20φt)", 0.0, 0.0,
                      "adimensional", "NBR 6118, 18.2.4; critério do escritório (D-425)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Envolvendo o estribo: pela 18.2.4 (20φt)", "Sem envolver o estribo: em toda barra")),
    # fatia 7 de pilares (Eng. Rodrigo, 20/11/2026, D-426): tirante. Sem a combinação frequente, Nk = Nd / γf na
    # fissuração (17.3.3.3); traspasse de tração «majorado» pelo α0t (9.5.2.2, Tabela 9.4: 2,0 com mais de 50 %)
    DefinicaoCriterio("pilares_tirante_gama_f",
                      "Pilares: tirante sem combinação frequente: Nk = Nd / γf (fissuração)",
                      "Pilares: armadura longitudinal", 1.4, 1.0, 2.0, "adimensional",
                      "17.3.3.3; critério do escritório (D-426)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    DefinicaoCriterio("pilares_tirante_alfa_0t",
                      "Pilares: tirante: coeficiente α0t do traspasse (majoração)",
                      "Pilares: armadura longitudinal", 2.0, 2.0, 4.0, "adimensional",
                      "9.5.2.2, Tabela 9.4; critério do escritório (D-426)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras")),
    DefinicaoCriterio("pilares_estribos_traspasse",
                      "Pilares: estribos na região do traspasse",
                      "Pilares: armadura transversal", "Faixa constante no lance", 0.0, 0.0, "adimensional",
                      "9.5.2.4 e critério de detalhamento (D-356)", _TODOS,
                      ("dimensionamento de pilares", "detalhamento de armaduras"), tipo="escolha",
                      opcoes=("Faixa constante no lance", "Mais estribos no traspasse")),
    # modelo de detalhamento de pilares do escritório (DXF «DET-PILARES», pedidos do Eng. Rodrigo de 15/11/2026 14h41
    # a 14h56 Cuiabá): lance isolado ou prumada inteira; estribo rebatido embaixo ou ao lado da seção; escalas da seção
    # (1:25) e da vertical, entre níveis (1:35)
    # pedido do Eng. Rodrigo (19/11/2026, fatia de pilares): igualar no mesmo detalhe («P1=P2») os pilares com a mesma
    # seção, o mesmo pé-direito e a mesma armadura é uma opção, desligada por padrão (um detalhe por pilar)
    DefinicaoCriterio("pilares_igualar_iguais",
                      "Pilares: igualar no mesmo detalhe os pilares de mesma seção, pé-direito e armadura",
                      "Pilares: detalhamento", False, 0.0, 0.0, "adimensional",
                      "critério de detalhamento (Eng. Rodrigo, 19/11/2026)", _TODOS, ("detalhamento de armaduras",),
                      tipo="sim/não"),
    DefinicaoCriterio("pilares_modelo_detalhamento",
                      "Pilares: modelo do detalhamento", "Pilares: detalhamento", "Prumada inteira", 0.0, 0.0,
                      "adimensional", "modelo do escritório (DET-PILARES, 15/11/2026)", _TODOS,
                      ("detalhamento de armaduras",), tipo="escolha", opcoes=("Prumada inteira", "Lance isolado")),
    DefinicaoCriterio("pilares_posicao_estribo",
                      "Pilares: estribo rebatido em relação à seção (abaixo, vai ao lado no trecho em que não cabe na altura do lance)",
                      "Pilares: detalhamento", "Abaixo da seção",
                      0.0, 0.0, "adimensional", "modelo do escritório (DET-PILARES, 15/11/2026)", _TODOS,
                      ("detalhamento de armaduras",), tipo="escolha", opcoes=("Abaixo da seção", "Ao lado da seção")),
    # T.7l (Eng. Rodrigo, 01/01/2027); o padrão repete a seção em cada lance, como o TQS
    DefinicaoCriterio("pilares_secoes_iguais",
                      "Pilares: seções iguais de lances seguidos, na prumada", "Pilares: detalhamento", "Repetir em todos os lances",
                      0.0, 0.0, "adimensional", "critério do escritório (desenho)", _TODOS,
                      ("detalhamento de armaduras",), tipo="escolha",
                      opcoes=("Repetir em todos os lances", "Agrupar quando não cabem na altura do lance", "Agrupar sempre")),
    DefinicaoCriterio("pilares_escala_secao",
                      "Pilares: escala da seção transversal (1:N)", "Pilares: detalhamento", "1:25", 0.0, 0.0,
                      "adimensional", "modelo do escritório (DET-PILARES, 15/11/2026)", _TODOS,
                      ("detalhamento de armaduras",), tipo="escolha", opcoes=("1:20", "1:25", "1:35", "1:50")),
    # EO.5 (07/12/2026, D-1352): 1:50 como na entrega real da OBRA-3 (12 a 14 pilares por folha A1); o 1:35 do modelo
    # DET-PILARES continua na lista
    DefinicaoCriterio("pilares_escala_elevacao",
                      "Pilares: escala da vertical, entre níveis (1:N)", "Pilares: detalhamento", "1:50", 0.0, 0.0,
                      "adimensional", "entrega real do escritório (OBRA-3, EO.5); modelo DET-PILARES: 1:35", _TODOS,
                      ("detalhamento de armaduras",), tipo="escolha", opcoes=("1:25", "1:35", "1:50", "1:75")),
    DefinicaoCriterio("pilares_bitolas_estribos",
                      "Pilares: bitolas de estribo para a escolha do estribo do lance (mm)",
                      "Pilares: armadura transversal", (5.0, 6.3, 8.0, 10.0), 0.0, 0.0, "adimensional",
                      "18.4.3 e NBR 7480 (U.10c2)", ("escritório", "edifício"), ("dimensionamento de pilares",),
                      tipo="lista", opcoes=(5.0, 6.3, 8.0, 10.0, 12.5)),
    # D-2062 (Eng. Rodrigo, cartão de 11/12/2026): estribo mínimo pela maior bitola longitudinal, a tabela do critério
    # do TQS Pilar do escritório; a 18.4.3 (φt ≥ φℓ/4) vale por cima
    DefinicaoCriterio("pilares_estribo_por_bitola",
                      "Pilares: estribo mínimo pela bitola longitudinal", "Pilares: armadura transversal",
                      "Tabela do escritório (φ10→5; 12,5 a 20→6,3; 25→8)", 0.0, 0.0, "adimensional",
                      "18.4.3 e critério do escritório (TQS Pilar; D-2062)", _TODOS, ("dimensionamento de pilares",),
                      tipo="escolha", opcoes=("Tabela do escritório (φ10→5; 12,5 a 20→6,3; 25→8)",
                                              "Só a norma (φℓ/4, menor consumo)")),
    # VI.11c2w (21/12/2026, D-2431): fck do lance e fyk das barras e dos estribos de classe lidos em kgf/cm² como o TQS
    # (C30 = 300 kgf/cm² = 29,42 MPa, CA-50 = 490,3 MPa), como vigas (D-2429), lajes e fundações (D-2430)
    DefinicaoCriterio("pilares_materiais_kgf_tqs", "Pilares: fck e fyk do cálculo lidos em kgf/cm² e convertidos com "
                      "g = 9,80665 (sim, como o TQS: 300 kgf/cm² = 29,42 MPa; não, os valores da classe)",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "ASFOCS/LISPIL do TQS (D-2431)", _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    # VI.11d2s9 (23/12/2026, D-2626): o As dos lances retangulares saía 1 a 4 % acima do TQS com os mesmos esforços
    DefinicaoCriterio("pilares_secao_malha_tqs", "Pilares retangulares: encurtamento limite do concreto no centro do "
                      "quadro extremo de uma malha de 20 × 20 e, em todas as formas, Es = 2100 tf/cm² (sim, como o TQS; "
                      "não, na borda da seção, com Es = 210 GPa, até 4 % mais aço)",
                      "Pilares: armadura longitudinal", True, 0.0, 0.0, "adimensional",
                      "17.2.2 e LISPIL do TQS (D-2626)", _TODOS, ("dimensionamento de pilares",), tipo="sim/não"),
    DefinicaoCriterio("pilares_passo_espacamento_estribos",
                      "Pilares: passo de arredondamento do espaçamento dos estribos (para baixo)",
                      "Pilares: armadura transversal", 0.01, 0.005, 0.05, "comprimento",
                      "critério de detalhamento (U.10c2)", _TODOS, ("dimensionamento de pilares",)),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    "pilares_alfa_b_caso_d": ("Pilares",),
    "pilares_m1d_min_altera_mb": ("Pilares",),
    "pilares_m1d_min_parcela_fixa": ("Pilares",),
    "pilares_m1d_min_parcela_h": ("Pilares",),
    "pilares_gama_f_max_m0": ("Pilares",),
    "pilares_dispensa_minimo_cortante_tqs": ("Pilares",),
    "pilares_emenda_traspasse": ("Pilares",),
    "pilares_taxa_maxima": ("Pilares",),
    "pilares_espacamento_maximo": ("Pilares",),
    "pilares_tolerancia_vertice": ("Pilares",),
    "pilares_bitolas_longitudinais": ("Pilares",),
    "pilares_bitolas_mistas_saltos": ("Pilares",),
    "pilares_folga_bitola_maior": ("Pilares",),
    "pilares_estribo_por_bitola": ("Pilares",),
    "pilares_materiais_kgf_tqs": ("Pilares",),                                       # D-2431
    "pilares_secao_malha_tqs": ("Pilares",),                                         # D-2626
    "pilares_lance_superior_nao_excede": ("Pilares",),
    "pilares_regra_atravessa_recusado": ("Pilares",),
    "pilares_aco_crescente_prumada": ("Pilares",),
    "pilares_mesma_distribuicao_lances": ("Pilares",),
    "pilares_uniformizar_lances": ("Pilares",),
    "pilares_circular_segunda_ordem": ("Pilares",),
    "pilares_segunda_ordem_metodo": ("Pilares",),
    "pilares_minimo_so_envoltoria": ("Pilares",),
    "pilares_envoltoria_elastico_com_transicao": ("Pilares",),
    "pilares_intermediaria_alfa_b": ("Pilares",),
    "pilares_envoltoria_minima_pontos": ("Pilares",),
    "pilares_selecao_bitolas_lances": ("Pilares",),
    "pilares_porcentagem_admissivel_lances": ("Pilares",),
    "pilares_engarrafamento_inclinacao": ("Pilares",),
    "pilares_estribos_traspasse": ("Pilares",),
    "pilares_traspasse_escritorio": ("Pilares",),
    "pilares_emenda_alternada": ("Pilares",),
    "pilares_emenda_alternada_pe_direito": ("Pilares",),
    "pilares_traspasse_balanco": ("Pilares",),
    "pilares_arranque_viga": ("Pilares",),
    "pilares_arranque_bloco_alto": ("Pilares",),
    "pilares_arranque_bloco_alto_altura": ("Pilares",),
    "pilares_emenda_alternada_folga": ("Pilares",),
    "pilares_acrescimo_sapata": ("Pilares",),
    "pilares_traspasse_reservatorio": ("Pilares",),
    "pilares_fim_no_topo": ("Pilares",),
    "pilares_unir_lances_sem_travamento": ("Pilares",),
    "pilares_le_por_direcao": ("Pilares",),
    "pilares_le_viga_antes_da_laje": ("Pilares",),                                   # D-2432
    "pilares_le_entre_eixos": ("Pilares",),                                          # D-2449
    "pilares_n_da_base_no_lance": ("Pilares",),                                      # D-2433
    "pilares_envoltoria_minima_2a_ordem": ("Pilares",),                              # D-3019
    "pilares_fator_as_tracao": ("Pilares",),                                         # D-3131
    "pilares_coeficiente_fluencia": ("Pilares",),
    "pilares_le_direcao_esbelta": ("Pilares",),
    "pilares_segunda_ordem_1_10_fcd": ("Pilares",),
    "pilares_esbeltos_nm1r": ("Pilares",),
    "pilares_faixas_do_portico": ("Pilares",),                                       # D-4530
    "pilares_variacao_secao": ("Pilares",),
    "pilares_estribo_parede": ("Pilares",),
    "pilares_grampos": ("Pilares",),
    "pilares_tirante_gama_f": ("Pilares",),
    "pilares_tirante_alfa_0t": ("Pilares",),
    "pilares_juntar_arranque": ("Pilares",),
    "pilares_arranque_sem_fundacao": ("Pilares",),
    "pilares_arranque_sem_fundacao_comprimento": ("Pilares",),
    "pilares_juntar_arranque_bitola_min": ("Pilares",),
    "pilares_juntar_arranque_pe_direito_max": ("Pilares",),
    **{c: ("Pilares",) for c in ("pilares_igualar_iguais", "pilares_modelo_detalhamento", "pilares_posicao_estribo", "pilares_secoes_iguais",
                                 "pilares_escala_secao",
                                 "pilares_escala_elevacao")},
    "pilares_bitolas_estribos": ("Pilares",),
    "pilares_passo_espacamento_estribos": ("Pilares",),
}
