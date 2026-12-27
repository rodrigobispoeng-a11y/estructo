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
    # VI.10b3f (D-1850, 11/12/2026): no ELU das vigas pelo pórtico, as ações horizontais da combinação × 0,95·γz (FAVt nas
    # combinações com um caso de vento), como a transferência do TQS (VGESFS/TEV da OBRA-8: «Carregamentos multiplicados
    # por GAMAZ» = MultH do PORALF = 0,95·FAVt, também acima de 1,3, com aviso)
    DefinicaoCriterio("vigas_segunda_ordem_global", "Vigas: ações horizontais do ELU pelo pórtico × 0,95·γz (2ª ordem "
                      "global, FAVt como o TQS; 1 sim, 0 só 1ª ordem)", "Vigas: dimensionamento", 1.0, 0.0, 1.0,
                      "adimensional", "NBR 6118:2023 15.7.2; TQS: «aplica GAMAZ na transferência» (D-1850)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",)),
    # D-2310 (14/12/2026, obra-padrão, TQS V26): com pilar que nasce em viga, o FOR0001.RSX tem os casos verticais do
    # modelo com MULETR e os do VTN, sem os do elástico; a VGESFS da V5 da Cobertura bate com o VTN
    DefinicaoCriterio("vigas_portico_elastico_com_transicao", "Vigas: com transição, envoltória também com o pórtico "
                      "elástico (1; 0 só o enrijecido e o VTN, como o TQS)", "Vigas: dimensionamento", 0.0, 0.0, 1.0,
                      "adimensional", "TQS: modelo com MULETR e VTN na transferência às vigas (D-2310; antes D-996)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",)),
    # D-2250/D-2251 (13/12/2026, calculadoras × TQS V26; regra do Eng. Rodrigo de 13/12: padrão = escolha do TQS, a da
    # norma fica como opção e volta a ser revista depois da validação)
    DefinicaoCriterio("vigas_wk_maior", "Vigas: abertura de fissuras = a maior das duas expressões (sim, como o TQS; "
                      "não, a menor, NBR 6118 17.3.3.2)", "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "calculadora de fissuras do TQS V26: «abertura característica máxima» (D-2250)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11b (14/12/2026, D-2234): no EDIFÍCIO o CAD/Vigas do TQS usa a área total da T (obra-padrão, Tipo V9: 2,25 cm² =
    # 0,15 % de 1500 cm²); só a calculadora de flexão do TQS usa bw·h, e a calculadora do Estructo continua assim
    # (`vigas.parametros.Criterios`, padrão sim). Este critério vale para o processamento das vigas do edifício.
    DefinicaoCriterio("vigas_as_min_t_pela_alma", "Vigas do edifício: taxa mínima absoluta de flexão da seção T sobre "
                      "bw·h (sim, como a calculadora do TQS; não, sobre a área total da T, como o CAD/Vigas do TQS e a "
                      "NBR 6118 17.3.5.2.1)", "Vigas: dimensionamento", False,
                      0.0, 0.0, "adimensional", "CAD/Vigas do TQS V26 na obra-padrão (D-2234); calculadora: D-2251",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11k (14/12/2026, D-2305): no apoio extremo o CAD/Vigas do TQS V26 calcula a mínima do negativo com a mesa
    # limitada a 0,1·a, a = o dobro da zona de negativos lida nos 13 pontos do vão (RELGER da obra-padrão: BCs 0,23 a
    # 0,82 na ponta, contra a T do vão); não = a T do vão inteira (D-1631)
    DefinicaoCriterio("vigas_mesa_apoio_extremo", "Vigas do edifício: mesa do negativo no apoio extremo pela zona de "
                      "negativos (sim, como o CAD/Vigas do TQS; não, a mesa do vão)", "Vigas: dimensionamento", True,
                      0.0, 0.0, "adimensional", "RELGER do TQS V26 na obra-padrão (D-2305)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11z2 (15/12/2026, D-2323): na regra acima, os 13 pontos entre os eixos efetivos dos apoios (a mín(t/2; 0,3·h)
    # da face), como a VGESFS do TQS; não = entre os eixos dos apoios
    DefinicaoCriterio("vigas_mesa_extremo_eixo_efetivo", "Vigas do edifício: zona de negativos do apoio extremo lida "
                      "entre os eixos efetivos (sim, como o CAD/Vigas do TQS; não, entre os eixos dos apoios)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "VGESFS e RELGER do TQS V26 na obra-padrão (D-2323)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11z36 (20/12/2026, D-2323): o «a» dessa regra pelo vão do eixo efetivo do apoio extremo ao eixo do outro apoio,
    # como o RELGER do TQS V26 na obra-padrão (V1 no P5 de 0,60: 72 de 72 pontas); não = de eixo a eixo
    DefinicaoCriterio("vigas_mesa_extremo_a_eixo_efetivo", "Vigas do edifício: vão do «a» da mesa do apoio extremo a "
                      "partir do eixo efetivo desse apoio (sim, como o CAD/Vigas do TQS; não, de eixo a eixo)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELGER do TQS V26 na obra-padrão (D-2323)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11d2s6 (23/12/2026, D-2620): o CAD/Vigas do TQS toma o vão extremo com momentos nas duas pontas (a = 0,60·ℓ da
    # 14.6.2.2) quando o negativo do apoio extremo passa de b·h²/180 (tf, cm) em todas as combinações; não = 0,75·ℓ sempre
    DefinicaoCriterio("vigas_mesa_extremo_pelo_momento", "Vigas do edifício: mesa colaborante do vão extremo com 0,60·ℓ "
                      "quando o negativo do apoio extremo fica alto em todas as combinações (sim, como o CAD/Vigas do "
                      "TQS; não, 0,75·ℓ sempre)", "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118:2023, 14.6.2.2; RELDTFPS e VGESFS do TQS em sete edifícios de validação (D-2620)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11q (14/12/2026, D-2311): o CAD/Vigas do TQS V26 calcula a As de cada seção com d = h − CG do arranjo das barras
    # (RELGER da obra-padrão: «CG» 4,0 a 6,1 cm; 4 ø16 em 15 cm, 2 + 2, CG 6,1); não = d′ fixo (cobrimento + estribo + φ/2)
    DefinicaoCriterio("vigas_d_pelo_arranjo", "Vigas do edifício: altura útil de cada seção pelo CG do arranjo das barras "
                      "(sim, como o CAD/Vigas do TQS; não, d′ fixo com a bitola estimada)", "Vigas: dimensionamento", True,
                      0.0, 0.0, "adimensional", "RELGER do TQS V26 na obra-padrão (D-2311)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11w (15/12/2026, D-2317): no CG do arranjo da D-2311, a abertura do vibrador na face de cima e a última camada
    # com uma barra só, como o CAD/Vigas do TQS V26 (RELGER da obra-padrão: 284 de 287 CGs iguais, antes 226)
    DefinicaoCriterio("vigas_d_vibrador_negativo", "Vigas do edifício: abertura do vibrador na face de cima no arranjo "
                      "que dá a altura útil do negativo, mm (0 = sem abertura)", "Vigas: dimensionamento", 40.0, 0.0, 100.0,
                      "comprimento_armadura", "RELGER do TQS V26 na obra-padrão: CGs iguais com abertura de 30 a 44 mm "
                      "(D-2317)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",)),
    DefinicaoCriterio("vigas_d_camada_uma_barra", "Vigas do edifício: arranjo da altura útil com a última camada de uma "
                      "barra só (sim, como o CAD/Vigas do TQS; não, como o detalhamento)", "Vigas: dimensionamento", True,
                      0.0, 0.0, "adimensional", "RELGER do TQS V26 na obra-padrão: 4 ø16 em 20 cm, 3 + 1, CG = 5,2 (D-2317)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11c2u (21/12/2026, D-2429): resistências do cálculo como o TQS, que lê fck e fyk em kgf/cm² (C30 = 300,
    # CA-50 = 5000) e os converte com g = 9,80665 (29,42 e 490,3 MPa): As do RELGER sobre o do Estructo, mediana
    # 1,017 → 1,000 (264 seções da geometria especial); VRd2 do RELGER 1,8 % abaixo com fck = 30. Só no cálculo.
    DefinicaoCriterio("vigas_materiais_kgf_tqs", "Vigas do edifício: fck, fyk e fywk do cálculo lidos em kgf/cm² e "
                      "convertidos com g = 9,80665 (sim, como o TQS: 300 kgf/cm² = 29,42 MPa; não, os valores da "
                      "classe)", "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELGER do TQS V25 «fck=300.kgF/cm2» (VRd2 e As da geometria especial, D-2429)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11c2p (21/12/2026, D-2424): camadas do arranjo da altura útil pelos espaçamentos dos critérios do CAD/Vigas do
    # TQS (ah,mín 2 cm sem a brita; 2 cm a mais em cima; folga estrita): CG do RELGER 419 de 419 (obra-padrão e geometria
    # especial), antes 412; Tipo V6 da geometria, 3 ø20 em 15 cm, uma barra por camada, CG 8,5. Substitui a abertura
    # `vigas_d_vibrador_negativo`, que fica para quando este estiver desligado
    DefinicaoCriterio("vigas_d_espacamentos_tqs", "Vigas do edifício: camadas do arranjo da altura útil pelos "
                      "espaçamentos do CAD/Vigas do TQS (ah,mín 2 cm, mais 2 cm em cima para o vibrador; sim, como o "
                      "TQS; não, a abertura do vibrador e a brita)", "Vigas: dimensionamento", True, 0.0, 0.0,
                      "adimensional", "critérios 82–85 do CAD/Vigas (PRJ-0001.INS «2.0 0.0 2.0 2.0»); RELGER do TQS V26 "
                      "na obra-padrão e na geometria especial: 419 de 419 CGs (D-2424)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11c2y (21/12/2026, D-2435): barras do arranjo da altura útil pela tabela de arranjos do CAD/Vigas do TQS, a
    # primeira com área ≥ (1 − tolerância)·As: As a 1 % do RELGER 225 → 250 de 277 negativos
    DefinicaoCriterio("vigas_d_tabela_barras_tqs", "Vigas do edifício: barras do arranjo da altura útil pela tabela de "
                      "arranjos do CAD/Vigas do TQS (sim, como o TQS; não, a bitola de menor área)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "PRJ-0001.INS (tabela de arranjos) e RELGER do TQS V26 da obra-padrão e da geometria especial (D-2435)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    DefinicaoCriterio("vigas_d_tolerancia_barras", "Vigas do edifício: área de aço a menos aceita na escolha das barras "
                      "do arranjo da altura útil (fração da As)", "Vigas: dimensionamento", 0.032, 0.0, 0.10,
                      "adimensional", "RELGER do TQS V26 com a As do CG de cada arranjo (D-2490): a grandeza é a área "
                      "contra a As do próprio CG, com limite entre 3,10 e 3,31 % (Tipo V8 no P9 da obra-padrão aceita "
                      "3 ø16 para 6,23, 3,2 % a menos; a As do RELGER tem 2 casas); 3,2 %: 275 de 277 negativos com as "
                      "barras do TQS (D-2435, D-2490, D-2491)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",)),
    # VI.11c3a (22/12/2026, D-2437): d′ mínimo do cálculo do negativo = cobrimento + máx(φt; 6 mm) + 1,0 cm (o do
    # CAD/Vigas do TQS; o CG do arranjo continua o listado)
    DefinicaoCriterio("vigas_d_cg_minimo", "Vigas do edifício: d′ mínimo no cálculo do momento negativo, além do "
                      "cobrimento e do estribo (mín. 6 mm) (0 = o d′ do arranjo; o CAD/Vigas do TQS usa 1,0 cm)",
                      "Vigas: dimensionamento", 0.010, 0.0, 0.05, "comprimento",
                      "FLEXNG (linha neutra) e RELGER do TQS: d′ = máx(CG; c + máx(φt; 6 mm) + 1,0 cm) em 90 de 90 "
                      "negativos da obra-padrão e da geometria especial (c = 3, ø5: 4,6 cm) e na obra com c = 2 cm "
                      "(3,60 com ø5, 3,63 com ø6,3, 3,80 com ø8) (D-2437)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",)),
    # VI.11c3h (22/12/2026, D-2495): o mesmo d′ mínimo no positivo
    DefinicaoCriterio("vigas_d_cg_minimo_positivo", "Vigas do edifício: d′ mínimo também no cálculo do momento positivo "
                      "(sim, como o CAD/Vigas do TQS; não, o d′ do arranjo)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELDTFPS do TQS V26 (M, As e x de cada vão): d′ = máx(CG; 4,6 cm) em 46 de 46 vãos fora da "
                      "armadura mínima da obra-padrão e da geometria especial (D-2495)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11c3d (22/12/2026, D-2490): no negativo, as barras pela primeira linha da tabela do TQS que cobre a As
    # calculada; D-2563: com o CG do arranjo da passada anterior, só avançando na tabela (não o laço da D-2311)
    DefinicaoCriterio("vigas_d_escolha_direta", "Vigas do edifício: barras do negativo pela primeira linha da tabela "
                      "de arranjos que cobre a As, com o CG do arranjo anterior, só avançando (sim, como o CAD/Vigas do TQS; não, o d′ "
                      "refeito até parar)", "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELGER do TQS V26 da obra-padrão e da geometria especial: Tipo V8 no P9 com 3 ø16 (CG 5,5) para "
                      "6,23, não 2 ø20 (uma barra por camada, CG 6,5) (D-2490, D-2563)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11d2h (22/12/2026, D-2443): na armadura dupla com o d′ do arranjo, a comprimida no d′ fixo da face oposta
    DefinicaoCriterio("vigas_d_comprimida_fixa", "Vigas do edifício: na armadura dupla, a armadura comprimida no d′ "
                      "fixo da face oposta (sim, como o CAD/Vigas do TQS; não, no CG das barras tracionadas)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 17.2.4.1; RELDTFPS do TQS V25 da EST-OP-TRANS-16 (Tipo 1, V6 15 × 50 no P7: As 23,16 e "
                      "Asl 15,24 cm² com CG 14,9 cm) (D-2443)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11d3c18 (23/12/2026, D-2607): a bitola da comprimida nesse d′ fixo
    DefinicaoCriterio("vigas_d_comprimida_bitola", "Vigas do edifício: na armadura dupla, bitola da armadura comprimida "
                      "no d′ da face oposta, cobrimento + máx(estribo; 6 mm) + metade dela (0 = o d′ fixo da seção, com a "
                      "bitola longitudinal dos critérios), mm", "Vigas: dimensionamento", 10.0, 0.0, 40.0,
                      "comprimento_armadura",
                      "NBR 6118 17.2.4.1; RELDTFNG e RELDTFPS do TQS (15 edifícios de teste): d′ da comprimida − c = 1,1 cm "
                      "com estribo ø5 e ø6,3, 1,3 com ø8, 1,5 com ø10 e 1,75 com ø12,5 (D-2607)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",)),
    # VI.11c2z (22/12/2026, D-2436): uma bitola só no negativo do apoio com vão dos dois lados, a maior das duas.
    # Ligado em 22/12 (D-2490): com a escolha direta, a «maior» acerta 176 de 176 lados dos 88 apoios do RELGER
    DefinicaoCriterio("vigas_d_bitola_unica_apoio", "Vigas do edifício: no arranjo da altura útil do negativo de um "
                      "apoio com vão dos dois lados, a mesma bitola nos dois lados, a maior das duas escolhas (sim; não, "
                      "cada lado com a sua)", "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELGER do TQS V26 da obra-padrão e da geometria especial: mesma bitola e mesmo «Esp,bar» nos dois "
                      "lados dos 88 apoios; com a escolha direta (D-2490) e a «maior», barras iguais em 174 dos 176 lados "
                      "(D-2436, D-2490)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11y (15/12/2026, D-2320): no arranjo da altura útil, a bitola do estribo do próprio vão (RELGER da obra-padrão:
    # 287 de 287 CGs iguais com a «Bit» do vão, 284 com ø5 fixo)
    DefinicaoCriterio("vigas_d_estribo_do_vao", "Vigas do edifício: arranjo da altura útil com a bitola do estribo do "
                      "próprio vão (sim, como o CAD/Vigas do TQS; não, a bitola dos critérios)", "Vigas: dimensionamento",
                      True, 0.0, 0.0, "adimensional", "RELGER do TQS V26 na obra-padrão: Transição V5, 4 ø25 com estribo "
                      "ø8, CG = 7,5 (D-2320)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11y (15/12/2026, D-2321): o espaçamento mínimo dos estribos na escolha da bitola que entra na altura útil
    DefinicaoCriterio("vigas_d_estribo_s_minimo", "Vigas do edifício: espaçamento mínimo dos estribos na escolha da "
                      "bitola do estribo que entra no arranjo da altura útil (0 = o do detalhamento)",
                      "Vigas: dimensionamento", 0.10, 0.0, 0.3, "comprimento",
                      "TQS (eepmin, «Espaçamento mínimo de estribos» do CAD/Vigas): 10 cm nos critérios limpos da "
                      "obra-padrão (PRJ-0001.INS, linha 14, lido na importação); ESTRIB.LST: ø6,3 c/9,9 recusado, "
                      "c/10,1 aceito (D-2321)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",)),
    # VI.11r (15/12/2026, D-2312): os 13 pontos da VGESFS do TQS vão de eixo EFETIVO a eixo efetivo dos apoios (depev:
    # a = mín(t/2; 0,3·h) da face, 14.6.2.4); no P6 de 2,0 m da V3 da obra-padrão o eixo efetivo fica 0,15 dentro da face
    DefinicaoCriterio("vigas_cortante_vao_efetivo", "Vigas do edifício: pontos de leitura do cortante entre os eixos "
                      "efetivos dos apoios (sim, como o TQS; não, entre os eixos)", "Vigas: dimensionamento", True,
                      0.0, 0.0, "adimensional", "NBR 6118 14.6.2.4; VGESFS do TQS V26 na obra-padrão (D-2312)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11z12 (15/12/2026, D-2336): na viga de transição (recebe pilar que nasce nela), o TEV e a VGESFS do TQS dão em
    # cada um dos 13 pontos do vão o mínimo/máximo da envoltória na janela de ±Δ/2 em torno do ponto (Δ = L/12, cortada
    # no vão); nas outras vigas, o valor no ponto. Não = o valor no ponto em todas
    DefinicaoCriterio("vigas_envoltoria_janela", "Vigas do edifício: na viga de transição, envoltória dos 13 pontos do "
                      "vão pelo mínimo e máximo na janela de ±L/24 em torno de cada ponto (sim, como o TQS; não, o "
                      "valor no ponto)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "TEV e VGESFS do TQS V26 na obra-padrão (D-2336)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11s (15/12/2026, D-2313, escolha do Eng. Rodrigo): o RELGER do TQS dá o negativo de cada lado do apoio com o
    # momento do eixo efetivo daquele lado (pontos 0 e 12 da VGESFS); não = o maior negativo entre as faces do apoio
    DefinicaoCriterio("vigas_negativo_por_lado", "Vigas do edifício: negativo de cada lado do apoio no eixo efetivo "
                      "(sim, como o CAD/Vigas do TQS; não, o maior entre as faces do apoio)", "Vigas: dimensionamento",
                      True, 0.0, 0.0, "adimensional", "NBR 6118 14.6.2.4; RELGER do TQS V26 na obra-padrão (D-2313)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11c2o (21/12/2026, D-2423): no «Diagrama M[-] não usual» o RELGER do TQS V26 dá o M[-] de cada lado com o maior
    # negativo entre o eixo efetivo e o ponto a L/12 dele (2º dos 13 pontos da VGESFS); geometria especial, Piso 1, V1
    # vão 2 no P2: ponto 0 −13,2 kN·m, ponto 1 −30,8, M[-] = 3,1 tf·m. Não = só o eixo efetivo
    DefinicaoCriterio("vigas_negativo_ponto_l12", "Vigas do edifício: negativo de cada lado do apoio pelo maior entre o "
                      "eixo efetivo e o ponto a L/12 dele (sim, como o CAD/Vigas do TQS; não, só no eixo efetivo)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELGER e VGESFS do TQS V26 na geometria especial da obra-padrão (D-2423)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
    # VI.11z20 (16/12/2026, D-2352): o RELGER do TQS V26 não arma o negativo de «-0.0» tf·m (|Mk| < 0,05 tf·m) no apoio
    # extremo em viga (obra-padrão V9: Mk −0,08 kN·m, As 0; V10: −0,61 kN·m, As mínima); a ponta vem da torção de
    # compatibilidade, que se pode desprezar (17.5.1.2). 0 = dimensiona todo negativo. VI.11f4h (D-3134): o corte medido em
    # sete obras é Mk = 0,02 tf·m (nada até 0,196 kN·m, a mínima desde 0,206), não o arredondamento; Md = 1,4 × 0,2 = 0,28
    DefinicaoCriterio("vigas_negativo_desprezivel_apoio_viga", "Vigas do edifício: no apoio extremo em viga e em trecho "
                      "separado no meio do vão, negativo abaixo deste |Md| sem armadura própria (como o TQS; "
                      "0 = dimensiona todo negativo)", "Vigas: dimensionamento",
                      0.28, 0.0, 10.0, "momento", "NBR 6118 17.5.1.2; RELGER do TQS (D-2352, D-3134)",
                      ("escritório", "edifício"), ("dimensionamento de vigas",)),
    # VI.11f4h (25/12/2026, D-3134): no apoio extremo em pilar com o negativo de «0.0» tf·m, o RELGER do TQS arma em cima
    # 1/7 das barras de baixo do vão (71 apoios de sete obras processadas, sem exceção); em viga, nada (D-2352)
    DefinicaoCriterio("vigas_fracao_vao_apoio_sem_negativo", "Vigas do edifício: no apoio extremo em pilar com negativo "
                      "desprezível, fração das barras de baixo do vão adotada em cima (como o TQS; 0 = a mínima inteira)",
                      "Vigas: dimensionamento", 1.0 / 7.0, 0.0, 1.0, "adimensional",
                      "RELGER do TQS (D-3134); a mínima da 17.3.5.2.1 vale onde há momento fletor de cálculo",
                      ("escritório", "edifício"), ("dimensionamento de vigas",)),
    # VI.11f4m (25/12/2026, D-3152): o RELGER marca «VIGA DE COMPATIBILIZACAO - ARMADURAS IMPOSTAS POR CRITERIOS» e dá a mínima
    # em cima de todos os apoios e embaixo de todos os vãos (30 vigas de seis obras)
    DefinicaoCriterio("vigas_compatibilizacao_armadura_minima", "Vigas do edifício: na viga marcada «de compatibilização», "
                      "armadura mínima em todos os apoios e vãos, haja ou não momento de cálculo (como o TQS)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELGER do TQS (D-3152); mínima da NBR 6118 17.3.5.2.1",
                      ("escritório", "edifício"), ("dimensionamento de vigas",), tipo="sim/não"),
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
    # D-1764 (Eng. Rodrigo, 18/12/2026, OBRA-15: «manter as armaduras passivas detalhadas do TQS»; «deixe isso como
    # opção»): a protendida com desenho do TQS sai com a passiva desse desenho; desligado, com a passiva calculada
    DefinicaoCriterio("protensao_passiva_do_tqs",
                      "Protensão: passiva das vigas protendidas pelo desenho do TQS, quando houver (desligado: pelo "
                      "cálculo do Estructo)", "Vigas: protensão", True, 0.0, 0.0, "adimensional",
                      "critério do escritório (Eng. Rodrigo, 18/12/2026; D-1764)", _TODOS,
                      ("detalhamento de armaduras",), tipo="sim/não"),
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
          ("raio_minimo", "raio mínimo de curvatura da cordoalha (balanço curto: cabo passa direto)", 2.50, 0.5,
           10.0, "comprimento", "D-897 (padrão do V-PRO) e D-1700"),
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
                      "Vigas: detalhamento", (8.0, 10.0, 12.5, 16.0, 20.0, 25.0), 0.0, 0.0, "adimensional",
                      "TQS (docs.tqs.com.br id 3761; RELGER do edifício de teste: ø10 a ø16 pela As do trecho, "
                      "mínimo de 2 barras); D-1030; ø8 desde a CAL.6 (RELGER da OBRA-2: 2 ø8 nas seções de As "
                      "mínima, D-1825)", ("escritório", "edifício"),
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
    # FR.3a (procedimento França 9074, D-1163): balancim, gancho de fachada e impacto de veículo na borda da viga ou
    # da laje, verificação local fora das combinações (D-1064); `vigas.acao_local`
    DefinicaoCriterio("vigas_acao_local_balancim_forca",
                      "Vigas: ação local na borda: força por apoio do balancim",
                      "Vigas: dimensionamento", 14.709975, 0.0, 200.0, "forca",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_balancim_braco",
                      "Vigas: ação local na borda: braço do apoio do balancim à face da viga",
                      "Vigas: dimensionamento", 1.0, 0.0, 5.0, "comprimento",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_balancim_espacamento",
                      "Vigas: ação local na borda: distância entre apoios do balancim",
                      "Vigas: dimensionamento", 1.5, 0.3, 10.0, "comprimento",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_gancho_forca",
                      "Vigas: ação local na borda: força no gancho de fachada (topo da inversão)",
                      "Vigas: dimensionamento", 14.709975, 0.0, 200.0, "forca",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_gancho_largura_max",
                      "Vigas: ação local na borda: largura máxima de espraiamento do gancho",
                      "Vigas: dimensionamento", 1.5, 0.3, 10.0, "comprimento",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_gancho_inversao_minima",
                      "Vigas: ação local na borda: inversão até a qual a viga com gancho fica só com a armadura mínima",
                      "Vigas: dimensionamento", 0.3, 0.0, 2.0, "comprimento",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_gancho_inversao_maxima",
                      "Vigas: ação local na borda: inversão máxima do campo do procedimento (além dela, aviso)",
                      "Vigas: dimensionamento", 0.75, 0.0, 5.0, "comprimento",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_impacto_forca",
                      "Vigas: ação local na borda: força de impacto de veículo na borda (espraiamento a 45°)",
                      "Vigas: dimensionamento", 24.516624999999998, 0.0, 500.0, "forca",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_gama_balancim",
                      "Vigas: ação local na borda: coeficiente de majoração do balancim",
                      "Vigas: dimensionamento", 1.2, 1.0, 2.0, "adimensional",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_gama_gancho",
                      "Vigas: ação local na borda: coeficiente de majoração do gancho",
                      "Vigas: dimensionamento", 1.0, 1.0, 2.0, "adimensional",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_gama_impacto",
                      "Vigas: ação local na borda: coeficiente de majoração do impacto",
                      "Vigas: dimensionamento", 1.2, 1.0, 2.0, "adimensional",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_bw_minimo",
                      "Vigas: ação local na borda: largura mínima da viga com ação local (aviso)",
                      "Vigas: dimensionamento", 0.14, 0.0, 1.0, "comprimento",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_h_laje_minimo",
                      "Vigas: ação local na borda: espessura mínima da laje com ação local (aviso)",
                      "Vigas: dimensionamento", 0.11, 0.0, 1.0, "comprimento",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_laje_reto_minimo",
                      "Vigas: ação local na borda: trecho reto mínimo do negativo de borda da laje (balancim e gancho)",
                      "Vigas: dimensionamento", 1.40, 0.0, 5.0, "comprimento",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de lajes", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_acao_local_s_minimo_estribo",
                      "Vigas: ação local na borda: espaçamento mínimo dos estribos (abaixo dele, sobe a bitola)",
                      "Vigas: dimensionamento", 0.1, 0.03, 0.3, "comprimento",
                      "procedimento França 9074 (D-1163)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_desnivel_laje_estribo",
                      "Vigas: na viga de desnível entre duas lajes, somar a um ramo do estribo a armadura do negativo "
                      "da laje (procedimento França; desligado, como o TQS)",
                      "Vigas: dimensionamento", False, 0.0, 0.0, "adimensional",
                      "procedimento França 9504 (D-1167); o TQS não soma: desligado por padrão desde a D-3376", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="sim/não"),
    DefinicaoCriterio("vigas_desnivel_laje_minima",
                      "Vigas: viga de desnível: a armadura do negativo da laje no ramo respeita a mínima de flexão da "
                      "faixa de 100 cm × bw (desligado: só a calculada)",
                      "Vigas: dimensionamento", False, 0.0, 0.0, "adimensional",
                      "NBR 6118:2023 17.3.5.2.1; D-1167, padrão só a calculada desde a calibração CAL.1 (D-1733)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="sim/não"),
    DefinicaoCriterio("vigas_desnivel_laje_minimo",
                      "Vigas: desnível entre as lajes a partir do qual o estribo da viga recebe o negativo da laje",
                      "Vigas: dimensionamento", 0.01, 0.0, 1.0, "comprimento",
                      "D-1167 (o mesmo 1 cm da separação do negativo da laje, D-1166)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    # VI.10b8 (D-1229): resíduo da torção de compatibilidade desprezado abaixo de uma fração de TRd2, como o TQS
    # VT.1 (D-1630, 10/12/2026): seção T no dimensionamento das vigas do edifício, com a mesa da grelha (14.6.2.2)
    DefinicaoCriterio("vigas_secao_t",
                      "Vigas: dimensionar com a mesa colaborante das lajes (seção T), a mesma da grelha (1 sim, como o "
                      "TQS; 0 retangular)",
                      "Vigas: dimensionamento", 1.0, 0.0, 1.0, "adimensional",
                      "NBR 6118:2023 14.6.2.2, 17.2.2, 17.3.5.2.1 e 18.3.7; TQS-Vigas usa a seção T no "
                      "dimensionamento e nas armaduras mínimas (docs.tqs.com.br id 3586), D-1630",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_torcao_limite_trd2",
                      "Vigas: torção: TSd abaixo desta fração de TRd2 é desprezada no dimensionamento (0 considera "
                      "qualquer torção)",
                      "Vigas: dimensionamento", 0.05, 0.0, 0.50, "adimensional",
                      "NBR 6118:2023 14.6.6.2 e 17.5.1.2 (torção de compatibilidade); 5 % = «limite mínimo de momento "
                      "de torção» do CAD/Vigas do TQS (VC8_LIMDMT), D-1229", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    # VI.10b9b (D-1281): leitura do TSd do vão como o CAD/Vigas do TQS
    DefinicaoCriterio("vigas_torcao_pontos_leitura",
                      "Vigas: torção: pontos por vão, entre as faces dos apoios, em que se lê o maior TSd (0 usa o pico "
                      "em todos os pontos do diagrama)",
                      "Vigas: dimensionamento", 13, 0, 50, "adimensional",
                      "13 pontos por vão, sem média = leitura do CAD/Vigas do TQS (decisão do Eng. Rodrigo 09/12/2026, "
                      "D-1281)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    # VI.11l (D-2306): leitura do VSd do vão como o CAD/Vigas do TQS (Vsd do RELGER = 1,4 × máx |Q| dos 13 pontos)
    DefinicaoCriterio("vigas_cortante_pontos_leitura",
                      "Vigas: cortante: pontos por vão, entre os eixos dos apoios, em que se lê o maior VSd (0 usa o "
                      "maior |V| entre as faces dos apoios)",
                      "Vigas: dimensionamento", 13, 0, 50, "adimensional",
                      "13 pontos por vão = leitura do CAD/Vigas do TQS V26 (RELGER × VGESFS da obra-padrão, D-2306)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras")),
    # VI.11c3i (22/12/2026, D-2496): leituras do cortante até o eixo do pilar interno, como o RELDTVeT do TQS
    DefinicaoCriterio("vigas_cortante_eixo_apoio_tqs",
                      "Vigas do edifício: cortante lido até o eixo do pilar interno, com 1,5 % a mais nele, quando o eixo "
                      "efetivo do apoio não coincide com o do pilar (sim, como o CAD/Vigas do TQS; não, só entre os eixos "
                      "efetivos)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELDTVeT × VGESFS do TQS da obra-padrão e da geometria especial: 234 de 246 envoltórias de 13 "
                      "pontos refeitas a 0,01 tf (D-2496)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # VI.11d3c9 (22/12/2026, D-2454): altura útil do cortante pelo yg de cada faixa, como o RELDTVeT do TQS
    DefinicaoCriterio("vigas_cortante_yg_tqs",
                      "Vigas do edifício: altura útil do cortante pelo centro das barras que os momentos de cada terço do "
                      "vão pedem (sim, como o CAD/Vigas do TQS; não, a mesma altura útil no vão inteiro)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELDTVeT do TQS V26 em vigas isoladas: 12 seções, fck 25 a 40 e cobrimento de 2,5 a 4 cm; regressão "
                      "a 0,02 cm, de b = 14 cm em diante (D-2454)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # VI.11c3e (22/12/2026, D-2492): Md positivo do vão lido nos 13 pontos, como o «M.[+] Max» do RELGER do TQS
    DefinicaoCriterio("vigas_positivo_pontos_leitura",
                      "Vigas: flexão: pontos por vão, entre os eixos dos apoios, em que se lê o maior Md positivo (0 usa "
                      "o pico da envoltória, do lado da segurança)",
                      "Vigas: dimensionamento", 13, 0, 50, "adimensional",
                      "13 pontos = leitura do CAD/Vigas do TQS V26: «M.[+] Max» do RELGER com a «Abcis.» sempre num dos "
                      "13 pontos da VGESFS (Piso 2 V5 vão 5 da obra-padrão: pico de 24,4 kN·m entre os pontos, TQS "
                      "23,7) (D-2492; ligado com o d′ mínimo do positivo, D-2495)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras")),
    # VI.11d2s8 (23/12/2026, D-2624): ponta da viga em outra viga lida no eixo da que recebe, como o CAD/Vigas do TQS
    DefinicaoCriterio("vigas_extremo_em_viga_no_eixo",
                      "Vigas do edifício: na ponta que termina em outra viga, esforços lidos no eixo dela (sim, como o "
                      "CAD/Vigas do TQS; não, no eixo efetivo, a no máximo 0,3·h da face); só muda em viga de apoio larga",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "VGESFS e RELGER do TQS V26: V6 e V8 da Transição na V1 de 60 cm, momento do ponto 0 igual ao do "
                      "eixo da V1 (D-2624)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # VI.11c3b (22/12/2026, D-2438): TSd pela poligonal dos 13 pontos entre os eixos efetivos, como o CAD/Vigas do TQS
    DefinicaoCriterio("vigas_torcao_leitura_tqs",
                      "Vigas: torção: TSd como o CAD/Vigas do TQS, em linha reta entre os 13 pontos dos eixos efetivos "
                      "dos apoios e lido entre as faces, sem a faixa média (sim; não, os pontos e a faixa acima)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "RELGER × VGESFS do TQS V26 da obra-padrão e da geometria especial: 53 de 53 «Tsd» (D-2438)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # VI.10b9c (D-1282): média de |T| numa faixa de n·h antes da leitura do TSd
    DefinicaoCriterio("vigas_torcao_faixa_media",
                      "Vigas: torção: faixa, em múltiplos da altura h, em que |T| é tomado pela média antes da leitura do "
                      "TSd (0 lê o diagrama direto)",
                      "Vigas: dimensionamento", 2.0, 0.0, 10.0, "adimensional",
                      "2h = a região da torção de compatibilidade de 17.5.1.2 da NBR 6118; tira o par de momentos das "
                      "vigotas desencontradas dos dois lados da viga (D-1282, hipótese)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    # CAL.1 (D-1732): porta-estribos ancorados contam no MRd da face (o reforço não repete as mesmas barras)
    DefinicaoCriterio("vigas_porta_estribos_na_capacidade",
                      "Vigas: os porta-estribos contam na capacidade da face onde estão ancorados (a ℓb das pontas)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "barras corridas ancoradas são armadura de tração (17.2.2, 9.4.2.4); calibração do detalhamento "
                      "contra o TQS (D-1732, hipótese)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="sim/não"),
    # CAL.2 (D-1735): negativo longo escalonado (bitola grossa só onde |Md| não cabe em barras finas)
    DefinicaoCriterio("vigas_negativo_escalonado",
                      "Vigas: negativo longo escalonado: a bitola grossa vai só até onde |Md| cabe no mesmo número de "
                      "barras de bitola menor; as pontas seguem com a menor, emendadas",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.2.3.1 (cobertura da decalada) e 9.4.2.4 (ℓb de cada barra); calibração do "
                      "detalhamento contra o TQS (D-1735, hipótese conservadora: ℓb básico inteiro nas duas barras)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.3 (D-1736): o porta-estribo ancorado na ponta faz o papel do reforço curto ali
    DefinicaoCriterio("vigas_porta_estribos_como_reforco",
                      "Vigas: o reforço que iria da ponta da viga até o trecho descoberto vira o gancho do porta-estribo "
                      "que já passa ali (com área suficiente)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 9.4.2.5 (gancho calculado no apoio extremo, As,calc = As,ef) e 18.3.2.3.1; calibração do "
                      "detalhamento contra o TQS (D-1736, V101 da OBRA-2)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="sim/não"),
    # CAL.3 (D-1737): porta-estribo e barra principal iguais sobrepostos viram uma barra só
    DefinicaoCriterio("vigas_juntar_porta_estribos",
                      "Vigas: porta-estribo sobreposto a um negativo longo ou a um positivo que vai aos apoios, de mesma "
                      "quantidade e bitola, vira uma barra só com ele (sem o traspasse)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "barra contínua no lugar do traspasse (9.5.2); calibração do detalhamento contra o TQS (D-1737)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.4 (D-1739): positivo cortado que chega às pontas das que vão aos apoios vai aos apoios com elas
    DefinicaoCriterio("vigas_juntar_positivo_cortado",
                      "Vigas: positivo cortado cujo comprimento (aℓ + ℓb além do ponto necessário) já chega às pontas "
                      "das barras que vão aos apoios vai aos apoios com elas, numa posição só",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.2.3.1 e 18.3.2.4; calibração do detalhamento contra o TQS (D-1739)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # VI.11d2s7 (D-2621): barras de baixo até a As′ do negativo com armadura dupla
    DefinicaoCriterio("vigas_comprimida_do_apoio_embaixo",
                      "Vigas: as barras de baixo que chegam ao apoio cobrem a As′ do negativo com armadura dupla, "
                      "ancoradas além da face (sim, como o CAD/Vigas do TQS; não, só o aviso para conferir)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118:2023, 17.2.2, 14.6.4.3 e 9.4.2.5; RELDTFPS do TQS (D-2443, D-2569, D-2621)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.7 (D-1828): positivos iguais de vãos vizinhos corridos pelos apoios internos
    DefinicaoCriterio("vigas_juntar_positivos_apoios",
                      "Vigas: positivos que vão aos apoios em vãos vizinhos, de mesma quantidade e bitola, correm numa "
                      "barra só pelos apoios internos (mesmo fundo e largura dos dois lados, até 12 m)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.2.4 c (10φ além da face é o mínimo; continuar é a favor); calibração do "
                      "detalhamento contra o TQS (D-1828)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.8 (D-1829): emenda dos positivos corridos sobre o apoio onde a barra passaria de 12 m
    DefinicaoCriterio("vigas_emendar_positivos_apoio",
                      "Vigas: onde os positivos corridos pelos apoios param por passar de 12 m, as duas barras se "
                      "emendam por traspasse sobre o apoio (no lugar de parar 10φ além de cada face)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.2.4 (último parágrafo: contínuas ou emendadas sobre o apoio) e 9.5.2.2.1 "
                      "(ℓ0t, α0t = 2); calibração do detalhamento contra o TQS (D-1829)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.9 (D-2000): parte dos positivos corrida pelo apoio quando a quantidade muda entre os vãos
    DefinicaoCriterio("vigas_juntar_parte_positivos",
                      "Vigas: vãos vizinhos com positivos que vão aos apoios da mesma bitola e quantidades diferentes "
                      "correm a menor quantidade numa barra só pelo apoio interno; as que sobram param como antes",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.2.4 c (10φ além da face é o mínimo; continuar é a favor); calibração do "
                      "detalhamento contra o TQS (D-2000)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.10 (D-2001): ponta das barras de baixo nos apoios internos onde nenhuma atravessa
    DefinicaoCriterio("vigas_positivo_apoio_interno",
                      "Vigas: ponta das barras de baixo nos apoios internos onde nenhuma barra atravessa o apoio",
                      "Vigas: dimensionamento", "Emenda sobre pilares e onde há Md positivo (18.3.2.4.1)", 0.0, 0.0,
                      "adimensional",
                      "NBR 6118 18.3.2.4.1, último parágrafo (10φ só sem possibilidade de momento positivo no apoio, "
                      "por vento ou recalque; senão contínuas ou emendadas sobre o apoio) e 9.5.2.2.1 (ℓ0t, α0t = 2); "
                      "o TQS leva 30φ além da face; calibração do detalhamento (D-2001)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="escolha",
                      opcoes=("10φ além da face (18.3.2.4.1)", "Emenda sobre pilares e onde há Md positivo (18.3.2.4.1)",
                              "30φ além da face (como o TQS)")),
    # CAL.17 (D-2704): positivos contínuos sobre o apoio interno com momento positivo
    DefinicaoCriterio("vigas_positivo_continuo_no_apoio",
                      "Vigas: onde o momento é positivo no apoio interno, as barras de baixo que chegam a ele (também as "
                      "cortadas) passam para o vão vizinho, contínuas ou emendadas sobre o eixo, até 12 m e sem sair do concreto "
                      "no degrau do fundo (na raiz de balanço, fica o reforço do balanço)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.2.4.1, último parágrafo (contínuas ou emendadas sobre o apoio), 18.3.2.3.1 e "
                      "9.5.2.2.1 (ℓ0t, α0t = 2); o TQS leva a armadura inteira do vão às duas faces do apoio (D-2704)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.12 (D-2003): ancoragem das barras de baixo no apoio extremo pelo trecho reto, o resto em grampos
    DefinicaoCriterio("vigas_ancoragem_reta_no_apoio",
                      "Vigas: no apoio extremo, o trecho reto das barras de baixo dentro do apoio alcança o ℓb,nec com "
                      "gancho; o que faltar vai a grampos horizontais (no lugar de a perna do gancho completar o ℓb,nec)",
                      "Vigas: detalhamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.2.4.1 (ancoragem a partir da face do apoio) e 9.4.2.5 (α = 0,7 com gancho); "
                      "critério K4 = 1 do TQS (caso 3: barras com gancho complementadas por grampos); calibração do "
                      "detalhamento (D-2003, hipótese conservadora)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.13 (D-2110): força a ancorar no apoio extremo com a cortante do próprio apoio
    DefinicaoCriterio("vigas_ancoragem_cortante_do_apoio",
                      "Vigas: no apoio extremo, a força a ancorar Rst = (aℓ/d)·Vd usa a cortante daquele apoio (no "
                      "lugar da maior cortante do vão)",
                      "Vigas: detalhamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.2.4.1 (Vd é a força cortante no apoio); o TQS ancora Asapo[+] = Vd do apoio/fyd "
                      "(RELGER.LST); calibração do detalhamento (D-2110)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.13 (D-2111): trecho reto da D-2003 com o mínimo reduzido pelo gancho, como o TQS (fora da norma)
    DefinicaoCriterio("vigas_ancoragem_minimo_como_tqs",
                      "Vigas: no apoio extremo, o trecho reto das barras de baixo é comparado com 0,7·máx(ℓb·As,calc/"
                      "As,ef; ℓb,mín), como o TQS, no lugar do ℓb,nec da norma (o gancho reduz também o ℓb,mín)",
                      "Vigas: detalhamento", False, 0.0, 0.0, "adimensional",
                      "critério K4 = 1 do TQS (lbeg = 0,7·lbe, mínimos em lbe); a NBR 6118 9.4.2.5 manda ℓb,nec ≥ "
                      "ℓb,mín sem o α do gancho; calibração do detalhamento (D-2111)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.14 (D-2112): momento positivo do apoio extremo na força a ancorar (18.3.2.4 b, Emenda 1:2026)
    DefinicaoCriterio("vigas_ancoragem_momento_apoio",
                      "Vigas: no apoio extremo com momento positivo, a força a ancorar soma MSd/z ao (aℓ/d)·Vd",
                      "Vigas: detalhamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118:2023 com a Emenda 1:2026, 18.3.2.4 b (Fsd = MSd/z + (aℓ/d)·VSd, MSd positivo na "
                      "extremidade do vão efetivo); o TQS ancora a armadura de tração da seção do apoio (Asn, K4 = 1); "
                      "calibração do detalhamento (D-2112)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.15 (D-2113): bitola dos grampos de ancoragem pela quantidade, como o TQS
    DefinicaoCriterio("vigas_ancoragem_grampo_pela_quantidade",
                      "Vigas: grampos de ancoragem no apoio extremo com a bitola pela quantidade, como o TQS (ø6,3 até "
                      "2 grampos, ø8 até 4, ø10 acima), no lugar de ø10 sempre",
                      "Vigas: detalhamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.2.4.1 (a mesma força a ancorar); critério K4 = 1 do TQS, caso 3 (2ª, 3ª e 4ª "
                      "bitolas da tabela de flexão pela quantidade de grampos, docs.tqs.com.br id 1903876504); "
                      "calibração do detalhamento (D-2113)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.11 (D-2002): bitola dos grampos de suspensão
    DefinicaoCriterio("vigas_suspensao_grampo_mais_leve",
                      "Vigas: grampos de suspensão da bitola de menor peso (de φ do estribo até ø10), no lugar de ø10 "
                      "sempre",
                      "Vigas: detalhamento", False, 0.0, 0.0, "adimensional",
                      "NBR 6118 18.3.6 (a mesma As,susp = Rd/fywd, somada à da cortante); exemplos do escritório com "
                      "ø10 (D-405); calibração do detalhamento (D-2002)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras"),
                      tipo="sim/não"),
    # CAL.6 (D-1826, D-1827): porta-estribos e bitolas finas das barras longitudinais
    DefinicaoCriterio("vigas_bitola_porta_estribos",
                      "Vigas: bitola dos porta-estribos (mm; sobe à do estribo mais grosso da viga)",
                      "Vigas: detalhamento", 8.0, 5.0, 12.5, "adimensional",
                      "armadura construtiva, sem exigência da NBR 6118; ø10 fixo do VigaCalc até a CAL.5; o TQS usa ø5 a "
                      "ø10 nas obras do escritório (OBRA-2); calibração do detalhamento (D-1826, hipótese)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_bitolas_finas_max_barras",
                      "Vigas: número máximo de barras de bitola abaixo de ø10 numa seção (acima disso, ø10 ou mais; "
                      "0 = sem limite)",
                      "Vigas: detalhamento", 2.0, 0.0, 10.0, "adimensional",
                      "RELGER.LST do TQS nas OBRA-2 e OBRA-3: só 2 ø8 e 2 ø6,3, nunca 3 ou 4; calibração do "
                      "detalhamento (D-1825)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_bitolas_finas_so_se_economizam",
                      "Vigas: bitolas abaixo de ø10 (flexão e porta-estribos) só quando a viga fica mais leve com elas "
                      "(a viga é armada com e sem elas e fica a de menor peso)",
                      "Vigas: detalhamento", True, 0.0, 0.0, "adimensional",
                      "a escolha por seção (D-1030) pode separar barras que se juntariam numa só (V14, V117 da OBRA-3); "
                      "calibração do detalhamento (D-1827)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="sim/não"),
    # CAL.4 (D-1821): estribos por trecho do vão, cada um com a maior cortante dele (ESTRIB.LST do TQS)
    DefinicaoCriterio("vigas_estribo_trechos",
                      "Vigas: número máximo de trechos de estribos por vão, cada um com a maior cortante dele "
                      "(1 = o vão todo com a maior cortante do vão)",
                      "Vigas: dimensionamento", 4.0, 1.0, 8.0, "adimensional",
                      "NBR 6118 17.4.2 (cortante na seção); o CAD/Vigas do TQS divide o vão em até 4 trechos "
                      "(ESTRIB.LST); calibração do detalhamento (D-1821)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_estribo_trecho_minimo",
                      "Vigas: comprimento mínimo de um trecho de estribos (o vão tem no máximo ⌊ℓ/este⌋ trechos)",
                      "Vigas: dimensionamento", 1.0, 0.3, 5.0, "comprimento",
                      "hipótese pelos trechos do ESTRIB.LST do TQS na OBRA-2 (2,5 m: 2; 3,0 m: 3; 6,3 m: 4) (D-1821)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras")),
    # CAL.5 (D-1822, D-1823): torção nos estribos como o CAD/Vigas do TQS
    DefinicaoCriterio("vigas_torcao_minima_unica",
                      "Vigas: torção: a armadura mínima de estribos vale uma vez para a soma cortante + torção "
                      "calculadas (desligado: a cortante já com a mínima, mais a torção)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118:2023 17.7.2.3 com 17.4.1.1.1 e 17.5.1.2 (a mesma taxa 0,2·fctm/fywk); «Asw[C+T]» do "
                      "RELGER do CAD/Vigas do TQS; calibração do detalhamento (D-1822)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="sim/não"),
    DefinicaoCriterio("vigas_torcao_por_trecho",
                      "Vigas: torção: cada trecho de estribos do vão com o maior TSd lido nele (desligado: o TSd do vão "
                      "em todos os trechos)",
                      "Vigas: dimensionamento", True, 0.0, 0.0, "adimensional",
                      "NBR 6118:2023 17.5.1 (torção na seção); trechos de «T O R C A O» do RELGER do CAD/Vigas do TQS; "
                      "calibração do detalhamento (D-1823)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras"), tipo="sim/não"),
    DefinicaoCriterio("vigas_estribo_trecho_economia",
                      "Vigas: dois trechos vizinhos de estribos de mesma bitola só ficam separados se economizam pelo "
                      "menos este número de estribos (senão, um trecho com o menor espaçamento; 0 desliga)",
                      "Vigas: dimensionamento", 3.0, 0.0, 20.0, "adimensional",
                      "regra construtiva do escritório (menos trechos, detalhe mais simples); hipótese da calibração do "
                      "detalhamento (D-1824)", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    # CAL.1 (D-1731): espaçamento mínimo dos estribos de cortante e torção; abaixo dele, sobe a bitola
    # VI.11z38 (D-2364, 20/12/2026): 7 → 12 cm por decisão do Eng. Rodrigo (padrão do escritório); a obra importada lê o
    # eepmin do CAD/Vigas no PRJ-0001.INS dela (8 cm nas obras do escritório no TQS)
    DefinicaoCriterio("vigas_estribo_s_minimo",
                      "Vigas: espaçamento mínimo dos estribos (abaixo dele, sobe a bitola; 0 desliga)",
                      "Vigas: dimensionamento", 0.12, 0.0, 0.3, "comprimento",
                      "NBR 6118 18.3.3.2 (passagem do vibrador); 12 cm = decisão do Eng. Rodrigo em 20/12/2026 "
                      "(D-2364; antes 7 cm, D-1731); a obra importada usa o do TQS dela", ("escritório", "edifício"),
                      ("dimensionamento de vigas", "detalhamento de armaduras")),
    # FR.6 (procedimento França 9452 sobre os dois banzos da V.6c4b, D-1067 e D-1241): regras do reforço de furos
    DefinicaoCriterio("vigas_furo_estribo_banzo_min",
                      "Vigas: furo: altura interna mínima do estribo do banzo (menor que isso, o banzo fica sem estribo "
                      "e a cortante vai para o outro; 0 desliga)",
                      "Vigas: dimensionamento", 0.08, 0.0, 0.30, "comprimento",
                      "procedimento França 9452: só cabe estribo com h do banzo ≥ 8 cm + 2c (D-1241)",
                      ("escritório", "edifício"), ("dimensionamento de vigas", "detalhamento de armaduras")),
    DefinicaoCriterio("vigas_furo_estribos_banzo_modo", "Vigas: furo: quantidade de estribos de cada banzo",
                      "Vigas: detalhamento", "Espaçamento máximo", 0.0, 0.0, "adimensional",
                      "Espaçamento máximo: n = ⌊a/s⌋ + 1 com s ≤ 15 cm e o Asw do banzo (exemplo V5 do escritório, "
                      "D-416). Pela largura do furo: mínimo pela largura a + 2c (> 26 cm: 1; > 40: 2; > 60: 3; > 80: "
                      "4; > 100: 5) e o Asw calculado, dispensado abaixo do Asw mínimo (procedimento França 9452, "
                      "D-1241)", ("escritório", "edifício"), ("detalhamento de armaduras",), tipo="escolha",
                      opcoes=("Espaçamento máximo", "Pela largura do furo")),
    DefinicaoCriterio("vigas_furo_dispensa_asw_banzo",
                      "Vigas: furo: Asw calculado de um banzo (cm², no comprimento do furo) abaixo do qual o banzo "
                      "dispensa estribo calculado (só no modo «Pela largura do furo»)",
                      "Vigas: detalhamento", 0.4, 0.0, 5.0, "adimensional",
                      "procedimento França 9452: 0,4 cm² ≈ um estribo ø5 de 2 ramos (D-1241)",
                      ("escritório", "edifício"), ("detalhamento de armaduras",)),
    DefinicaoCriterio("vigas_furo_suspensao_quatro_ramos_bw",
                      "Vigas: furo: largura da viga acima da qual os estribos de suspensão têm 4 ramos (0 desliga)",
                      "Vigas: detalhamento", 0.35, 0.0, 2.0, "comprimento",
                      "procedimento França 9452 (bw > 35 cm: 4 ramos); NBR 6118:2023 18.3.3.2 (ramos a no máximo "
                      "0,6·d ≤ 35 cm com cortante alta) (D-1241)",
                      ("escritório", "edifício"), ("detalhamento de armaduras",)),
    DefinicaoCriterio("vigas_furo_ancoragem_50phi",
                      "Vigas: furo: barras acima e abaixo do furo passam no mínimo 50φ (múltiplo de 5 cm, ≥ 40 cm) além "
                      "das bordas (desligado: ℓb,nec da 9.4.2.5)",
                      "Vigas: detalhamento", False, 0.0, 0.0, "adimensional",
                      "procedimento França 9452; nunca menos que o ℓb,nec da NBR 6118:2023 9.4.2.5 (D-1241)",
                      ("escritório", "edifício"), ("detalhamento de armaduras",), tipo="sim/não"),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    "vigas_estribos_no_gabarito": ("Vigas",),
    "vigas_segunda_ordem_global": ("Vigas", "Análise"),
    "vigas_portico_elastico_com_transicao": ("Vigas", "Análise"),
    "vigas_d_pelo_arranjo": ("Vigas",),
    "vigas_d_vibrador_negativo": ("Vigas",),
    "vigas_d_camada_uma_barra": ("Vigas",),
    "vigas_d_espacamentos_tqs": ("Vigas",),
    "vigas_d_tabela_barras_tqs": ("Vigas",),
    "vigas_d_tolerancia_barras": ("Vigas",),
    "vigas_d_bitola_unica_apoio": ("Vigas",),
    "vigas_d_cg_minimo": ("Vigas",),
    "vigas_d_cg_minimo_positivo": ("Vigas",),
    "vigas_d_escolha_direta": ("Vigas",),
    "vigas_positivo_pontos_leitura": ("Vigas",),
    "vigas_extremo_em_viga_no_eixo": ("Vigas",),                                     # D-2624
    "vigas_d_comprimida_fixa": ("Vigas",),
    "vigas_d_comprimida_bitola": ("Vigas",),
    "vigas_torcao_leitura_tqs": ("Vigas",),
    "vigas_materiais_kgf_tqs": ("Vigas",),
    "vigas_d_estribo_do_vao": ("Vigas",),
    "vigas_mesa_extremo_eixo_efetivo": ("Vigas",),
    "vigas_mesa_extremo_a_eixo_efetivo": ("Vigas",),
    "vigas_mesa_extremo_pelo_momento": ("Vigas",),
    "vigas_d_estribo_s_minimo": ("Vigas",),
    "vigas_cortante_vao_efetivo": ("Vigas",),
    "vigas_cortante_eixo_apoio_tqs": ("Vigas",),
    "vigas_cortante_yg_tqs": ("Vigas",),
    "vigas_negativo_por_lado": ("Vigas",),
    "vigas_negativo_ponto_l12": ("Vigas",),
    "vigas_negativo_desprezivel_apoio_viga": ("Vigas",),
    "vigas_fracao_vao_apoio_sem_negativo": ("Vigas",),
    "vigas_compatibilizacao_armadura_minima": ("Vigas",),
    "vigas_envoltoria_janela": ("Vigas",),
    "protensao_ponta_protensao": ("Vigas", "Armações"),
    **{f"protensao_{k}": ("Vigas",) for k in ("beta", "a_inf", "a_sup", "inflexao", "fckj", "t0", "umidade",
                                               "encunhamento", "mu", "frac_g_ato", "comp_servico", "reto_face", "raio_minimo",
                                               "ativa", "nivel", "frac_fptk",
                                               "fretagem_phi", "fretagem_gama_p", "fretagem_min")},
    "protensao_massa_cordoalha": ("Vigas", "Armações"),
    "protensao_passiva_do_tqs": ("Vigas", "Armações"),
    "vigas_diametro_vibrador": ("Vigas",),
    "vigas_vibrador_todas_as_faces": ("Vigas",),
    "vigas_bitolas_flexao": ("Vigas", "Armações"),
    "vigas_bitola_flexao_modo": ("Vigas", "Armações"),
    "vigas_flexao_max_barras": ("Vigas", "Armações"),
    "vigas_flexao_folga_menos_barras": ("Vigas", "Armações"),
    "vigas_bitola_porta_estribos": ("Vigas", "Armações"),
    "vigas_bitolas_finas_so_se_economizam": ("Vigas", "Armações"),
    "vigas_bitolas_finas_max_barras": ("Vigas", "Armações"),
    **{f"vigas_acao_local_{k}": ("Vigas",) for k in (
        "balancim_forca", "balancim_braco", "balancim_espacamento", "gancho_forca", "gancho_largura_max",
        "gancho_inversao_minima", "gancho_inversao_maxima", "impacto_forca", "gama_balancim", "gama_gancho",
        "gama_impacto", "bw_minimo", "h_laje_minimo", "s_minimo_estribo", "laje_reto_minimo")},
    "vigas_desnivel_laje_estribo": ("Vigas",),
    "vigas_desnivel_laje_minimo": ("Vigas",),
    "vigas_desnivel_laje_minima": ("Vigas",),
    **{f"vigas_furo_{k}": ("Vigas",) for k in ("estribo_banzo_min", "estribos_banzo_modo", "dispensa_asw_banzo",
                                               "suspensao_quatro_ramos_bw", "ancoragem_50phi")},
}
