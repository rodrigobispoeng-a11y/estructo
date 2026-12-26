"""Critérios do catálogo: Fundações: blocos sobre estacas e sapatas.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio, _BLOCOS, _B_ESC

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    # Blocos sobre estacas (regra geral do Eng. Rodrigo, 13/11/2026: toda opção configurável vai para os critérios)
    DefinicaoCriterio("blocos_espacamento_min_d", "Blocos: espaçamento mínimo entre eixos de estacas (× D), para aviso",
                      "Blocos sobre estacas", 3.0, 2.0, 6.0, "adimensional",
                      "NBR 6122:2022 (estacas); FundaCalc/Nokkentved; decisão D-242", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_folga_borda", "Blocos: folga do eixo da estaca à borda além de D/2",
                      "Blocos sobre estacas", 0.15, 0.0, 1.0, "comprimento",
                      "FundaCalc/Nokkentved (distância à borda); D-242", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_embutimento_min", "Blocos: embutimento mínimo da cabeça da estaca no bloco, para aviso",
                      "Blocos sobre estacas", 0.05, 0.0, 0.30, "comprimento",
                      "pranchas do escritório (D-249); decisão do Eng. Rodrigo, 27/11/2026 (D-653)", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_altura_min", "Blocos: altura mínima do bloco, para aviso", "Blocos sobre estacas",
                      0.40, 0.20, 2.0, "comprimento", "D-245 (menor altura do lançamento); D-653", _B_ESC, _BLOCOS),
    # Q.4d (D-700, hipótese): γ do solo sobre o topo do bloco, o mesmo padrão do reaterro das sapatas (18 kN/m³); a
    # altura do solo é a do bloco no modelo (padrão: o desnível do topo abaixo da planta)
    DefinicaoCriterio("blocos_gama_solo", "Blocos: peso específico do solo sobre o bloco", "Blocos sobre estacas",
                      18.0, 10.0, 25.0, "peso_especifico", "SapataCalc (γ do reaterro); D-278; D-700", _B_ESC,
                      _BLOCOS),
    DefinicaoCriterio("blocos_eficiencia_grupo", "Blocos: verificar o grupo pela eficiência de Converse-Labarre",
                      "Blocos sobre estacas", True, 0.0, 0.0, "adimensional",
                      "Converse-Labarre (FundaCalc); decisão D-242", _B_ESC, _BLOCOS, tipo="sim/não"),
    DefinicaoCriterio("blocos_metodo_reacoes", "Blocos: método das reações nas estacas", "Blocos sobre estacas",
                      "Rígido 6 GL (R2)", 0.0, 0.0, "adimensional", "ADR-0010 (R1 Nokkentved, R2 Schiel, R3 grelha, R4 placa)", _B_ESC,
                      _BLOCOS, tipo="escolha", opcoes=("Rígido 6 GL (R2)", "Nokkentved (R1)", "Grelha sobre molas (R3)",
                                                    "Placa sobre molas (R4)")),
    DefinicaoCriterio("blocos_estacas_sem_tracao", "Blocos: estacas que não resistem à tração (R2, conjunto ativo)",
                      "Blocos sobre estacas", False, 0.0, 0.0, "adimensional", "Q.3b2a; D-243", _B_ESC, _BLOCOS,
                      tipo="sim/não"),
    DefinicaoCriterio("blocos_solucao_trelica", "Blocos: solução da treliça de bielas e tirantes",
                      "Blocos sobre estacas", "elástica", 0.0, 0.0, "adimensional",
                      "ADR-0010 (B3: elástica ou mínimo volume de aço)", _B_ESC, _BLOCOS, tipo="escolha",
                      opcoes=("elástica", "mínimo aço")),
    DefinicaoCriterio("blocos_tirantes", "Blocos: tirantes inferiores entre as estacas", "Blocos sobre estacas",
                      "contorno", 0.0, 0.0, "adimensional", "ADR-0010 (B3: contorno, Delaunay ou todas)", _B_ESC,
                      _BLOCOS, tipo="escolha", opcoes=("contorno", "delaunay", "todas")),
    DefinicaoCriterio("blocos_momento_nao_absorvido", "Blocos: momento que as estacas não absorvem",
                      "Blocos sobre estacas", "travamento", 0.0, 0.0, "adimensional",
                      "D-210 e D-246 (1 e 2 estacas ou estacas alinhadas: o momento vai às vigas de travamento, cada "
                      "pilar com a sua contribuição ao momento; ou recusar o bloco)", _B_ESC, _BLOCOS, tipo="escolha",
                      opcoes=("travamento", "recusar")),
    DefinicaoCriterio("blocos_no_pilar", "Blocos: tensão da biela junto ao pilar", "Blocos sobre estacas",
                      "área ampliada (Fusco, TQS)", 0.0, 0.0, "adimensional",
                      "D-2074 (Eng. Rodrigo, 12/12/2026): na área ampliada de Fusco como o TQS, ou em cada quarto do "
                      "pilar com a biela mais deitada (NBR 6118:2023, 22.3.2)", _B_ESC, _BLOCOS, tipo="escolha",
                      opcoes=("área ampliada (Fusco, TQS)", "quarto do pilar")),
    DefinicaoCriterio("blocos_folgas_3d", "Blocos: folgas do detalhe para as barras não se cruzarem (pele por fora "
                      "das malhas, camada de dentro após a dobra, superior por dentro da inferior)",
                      "Blocos sobre estacas", True, 0.0, 0.0, "adimensional",
                      "D-384 (Eng. Rodrigo, 23/11/2026: ligada como padrão); NBR 6118:2023 Tabela 9.1 e 18.3.2.2",
                      _B_ESC, _BLOCOS, tipo="sim/não"),
    DefinicaoCriterio("blocos_fator_horizontal", "Blocos: fator da carga admissível nas combinações com ação "
                      "horizontal", "Blocos sobre estacas", 1.0, 1.0, 1.3, "adimensional",
                      "hipótese conservadora até a D-201", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_beta_bielas", "Blocos: cota do nó superior da treliça (β·d acima do tirante)",
                      "Blocos sobre estacas", 0.85, 0.5, 1.0, "adimensional",
                      "Blévot (β = 1) e Montoya (β = 0,85); D-202", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_tg_min", "Blocos: tg θ mínima das bielas", "Blocos sobre estacas", 0.57, 0.57, 1.0,
                      "adimensional", "NBR 6118:2023, 22.3.1", _B_ESC, _BLOCOS),
    # D-2590 (VI.11b2c4): o bloco do TQS baixo para a carga é armado com o aviso de ângulo; aqui a recusa da D-247 e a subida da
    # altura automática (D-428) continuam o padrão, e o importador do TQS liga na obra importada
    DefinicaoCriterio("blocos_bielas_rasas", "Blocos: treliça sem solução, aceitar bielas abaixo da tg θ mínima, até 25°, "
                      "com aviso", "Blocos sobre estacas", False, 0.0, 0.0, "adimensional",
                      "ACI 318-19, 23.2.7 (25°); fora da faixa da NBR 6118:2023, 22.3.1; D-2590", _B_ESC, _BLOCOS,
                      tipo="sim/não"),
    DefinicaoCriterio("blocos_tg_altura", "Blocos: tg θ alvo das bielas na altura automática", "Blocos sobre estacas",
                      0.57, 0.57, 2.0, "adimensional",
                      "D-247 (provisório até a rodada de testes): 0,57 é o limite da 22.3.1; 0,675 (34°, usual) "
                      "ou 1,0 (45°, Blévot) a critério do escritório", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_fracao_distribuicao", "Blocos: armadura de distribuição (fração da principal)",
                      "Blocos sobre estacas", 0.20, 0.20, 1.0, "adimensional",
                      "NBR 6118:2023, 22.7.4.1.2 (mínimo)", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_consumo_cimento", "Blocos: consumo de cimento para a armadura de pele (kg/m³)",
                      "Blocos sobre estacas", 400.0, 200.0, 600.0, "adimensional",
                      "Araújo (2012), seção 7; hipótese D-241", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_wk_pele", "Blocos: abertura de fissura da armadura de pele (mm)",
                      "Blocos sobre estacas", 0.2, 0.1, 0.4, "adimensional",
                      "Araújo (2012), seção 7; 13.4.2; hipótese D-241", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_phi_pele", "Blocos: bitola da armadura de pele (mm)", "Blocos sobre estacas",
                      10.0, 5.0, 20.0, "adimensional", "preferência do engenheiro", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_phi_tirante", "Blocos: bitola do tirante para a ancoragem (mm)", "Blocos sobre estacas",
                      20.0, 8.0, 40.0, "adimensional", "preferência do engenheiro (9.4.2.5)", _B_ESC, _BLOCOS),
    DefinicaoCriterio("blocos_phi_d_linha", "Blocos: bitola para a cota do tirante d' (mm)", "Blocos sobre estacas",
                      25.0, 8.0, 40.0, "adimensional", "D-202 (barras sobre as cabeças das estacas)", _B_ESC, _BLOCOS),
    # Q.9f1 (D-253, hipótese até a resposta): acima deste número de estacas o detalhe segue o arranjo de bloco maior
    # das pranchas 006/007 do escritório (planta com as barras inferiores desenhadas)
    DefinicaoCriterio("blocos_estacas_bloco_maior", "Blocos: desenho de bloco maior acima de quantas estacas",
                      "Blocos sobre estacas", 4.0, 1.0, 100.0, "adimensional", "D-253 (pranchas 006/007)", _B_ESC,
                      _BLOCOS),
    # Q.9g2 (D-254, D-255 hipótese até a resposta): o detalhe da estaca é o do FundaCalc, que pede o tipo e o
    # comprimento; a estaca do modelo ainda não os tem (o comprimento é opcional, só para a rigidez axial)
    DefinicaoCriterio("estacas_tipo", "Estacas: tipo das estacas moldadas no local (detalhe do FundaCalc)",
                      "Blocos sobre estacas", "Hélice contínua", 0.0, 0.0, "adimensional",
                      "D-255 (hipótese; NBR 6122:2022, tabela 4)", _B_ESC, _BLOCOS, tipo="escolha",
                      opcoes=("Hélice contínua", "Escavada sem fluido estabilizante",
                              "Escavada com fluido estabilizante", "Estaca raiz", "Estaca Strauss",
                              "Estaca Franki (fuste apiloado)")),
    DefinicaoCriterio("estacas_comprimento", "Estacas: comprimento quando a estaca não o tem", "Blocos sobre estacas",
                      12.0, 1.0, 60.0, "comprimento", "D-255 (hipótese, só para o detalhe)", _B_ESC, _BLOCOS),
    # 10/12/2026 (OBRA-7 002, D-1498): a gaiola da estaca comprimida que não precisa de armadura em todo o comprimento
    # vai até este comprimento a partir do topo (NBR 6122:2022, tabela 4: 4,0 m na hélice e escavada com fluido; as
    # entregas do escritório usam 6,0 m); o maior entre este e o da tabela 4
    DefinicaoCriterio("estacas_armadura_comprimento_min", "Estacas: comprimento mínimo da armadura (gaiola)",
                      "Blocos sobre estacas", 6.0, 2.0, 30.0, "comprimento",
                      "NBR 6122:2022, tabela 4 (mínimo 4,0 m); D-1498 (6,0 m das entregas do escritório, recomendação)", _B_ESC, _BLOCOS),
    # SE.8a (D-2798): a armadura do fuste pela interação solo-estrutura
    DefinicaoCriterio("estacas_armadura_por", "Estacas: armadura do fuste pela interação solo-estrutura", "Blocos sobre estacas",
                      "cada estaca", 0.0, 0.0, "adimensional", "D-2798 (cada estaca com os seus esforços, ou a mais solicitada em todo o bloco)",
                      _B_ESC, _BLOCOS, tipo="escolha", opcoes=("cada estaca", "uma por bloco")),
    DefinicaoCriterio("estacas_armadura_barras_min", "Estacas: número mínimo de barras do fuste pela interação solo-estrutura",
                      "Blocos sobre estacas", 6.0, 4.0, 12.0, "adimensional",
                      "NBR 6118:2023, 18.4.2.1 (6 barras na seção circular); D-2798", _B_ESC, _BLOCOS),
    # BR.1 (D-1400, D-1402): estaca broca (escavada à mão, pequeno diâmetro, só sob viga baldrame), detalhe do FundaCalc
    DefinicaoCriterio("brocas_tipo", "Estacas broca: tipo da estaca no detalhe do FundaCalc",
                      "Blocos sobre estacas",
                      "Escavada sem fluido estabilizante", 0.0, 0.0, "adimensional",
                      "NBR 6122:2022, tabela 4 (escavada sem fluido); D-1400", _B_ESC, ("detalhamento de armaduras",),
                      tipo="escolha", opcoes=("Escavada sem fluido estabilizante", "Estaca Strauss")),
    DefinicaoCriterio("brocas_diametro_maximo", "Estacas broca: maior diâmetro reconhecido como broca na importação do TQS",
                      "Blocos sobre estacas", 0.30, 0.15, 0.50, "comprimento",
                      "D-1402 (pilar circular que nasce no solo sem fundação e morre na planta seguinte)", _B_ESC,
                      ("detalhamento de armaduras",)),
    # Q.7 (D-650, hipóteses até a resposta): bloco flexível pelo modelo sólido sobre as molas das estacas
    DefinicaoCriterio("blocos_flexivel", "Blocos: dimensionamento do bloco flexível", "Blocos sobre estacas",
                      "automático (D-211)", 0.0, 0.0, "adimensional",
                      "NBR 6118:2023, 22.7.1 e 22.7.2.2 (flexível pede a análise da distribuição de esforços); "
                      "classificação pela D-211; modelo sólido D-438, critérios D-439, processamento D-650",
                      _B_ESC, _BLOCOS, tipo="escolha",
                      opcoes=("automático (D-211)", "só bielas e tirantes", "sempre pelo sólido")),
    # Q.5j1/Q.5k8 (D-702): seção do pilar no B1 (Blévot), opções do TQS (docs.tqs.com.br, id 3870); padrão
    # «retangular» como o INB padrão do TQS V26 (rodada da ponte de 30/11/2026)
    DefinicaoCriterio("blocos_secao_pilar_b1", "Blocos: seção do pilar nos métodos de Blévot (B1) e Fusco",
                      "Blocos sobre estacas", "retangular", 0.0, 0.0, "adimensional",
                      "IBRACON, Estruturas de concreto armado v. 2 (2023), 14.4.3 a 14.4.5; opções do TQS; D-702",
                      _B_ESC, _BLOCOS, tipo="escolha", opcoes=("quadrado equivalente", "retangular", "nenhuma")),
    # D-704 (Eng. Rodrigo, 29/11/2026): coeficiente adicional γn dos blocos sobre estacas, como o TQS («elementos
    # especiais»), sobre os esforços de cálculo do dimensionamento (treliça, nós, complementares e fendilhamento)
    DefinicaoCriterio("blocos_gama_n", "Blocos: coeficiente adicional γn dos esforços de dimensionamento",
                      "Blocos sobre estacas", 1.2, 1.0, 1.5, "adimensional",
                      "padrão do TQS para elementos especiais; D-704 (decisão de 29/11/2026)", _B_ESC, _BLOCOS),
    # D-2079b (OBRA-7, 13/12/2026): o TQS confere a tensão da biela junto à estaca (TensEst do BLOCO.LST) sem o γn,
    # que ele aplica no tirante e na área ampliada do pilar (BE19: 188,2 × 1,4 / (2 · 1257 · sen² 65,2°) = 127 ≈ 126,2)
    DefinicaoCriterio("blocos_gama_n_no_estaca", "Blocos: γn na tensão do nó da estaca (1 sim; 0 não, como o TQS)",
                      "Blocos sobre estacas", 0.0, 0.0, 1.0, "adimensional",
                      "TensEst do BLOCO.LST do TQS sem γn; D-2079", _B_ESC, _BLOCOS),
    # D-705 (decisão de 29/11/2026): malha uniforme dos blocos fora de grade (D-437) multiplicada como no TQS; nos ensaios
    # de Blévot (1967) o arranjo só em malha rompeu com ≈ 80 % da carga (Bastos, Blocos de fundação, UNESP, 2023, 8.3)
    DefinicaoCriterio("blocos_mult_malha", "Blocos: multiplicador da armadura em malha distribuída",
                      "Blocos sobre estacas", 1.25, 1.0, 1.5, "adimensional",
                      "padrão do TQS; Blévot (1967): malha ≈ 80 % da ruptura; D-705 (decisão de 29/11/2026)", _B_ESC,
                      _BLOCOS),
    # D-706 (30/11/2026): braço da treliça; «TQS» = z = d − x/2 do MBT do TQS (rodada da ponte), «β·d» = D-202
    DefinicaoCriterio("blocos_braco_bielas", "Blocos: braço da treliça (nó superior)", "Blocos sobre estacas", "TQS",
                      0.0, 0.0, "adimensional", "MBT do TQS (z = d − x/2) ou β·d da D-202; D-706", _B_ESC, _BLOCOS,
                      tipo="escolha", opcoes=("TQS", "β·d")),
    # D-2365 (20/12/2026, obra-padrão VI.11, BLOCO.LST do TQS V26): tirantes principais dos blocos de 2 a 6 estacas em
    # grade, com um pilar centrado, pelo MBT do TQS (reação igual em todas as estacas, 1,4·FEq/n com o peso próprio;
    # Rs = Rd·c/z com o nó a ap/4; bloco «quadrado» com x e y igualados pela maior); «treliça do Estructo» = B3
    DefinicaoCriterio("blocos_tirante_principal", "Blocos: tirantes principais (2 a 6 estacas em grade, pilar centrado)",
                      "Blocos sobre estacas", "MBT do TQS", 0.0, 0.0, "adimensional",
                      "Ibracon-MBT do TQS (BLOCO.LST: FEq, Fmx = FEq/n, Rs = Rd·c/z) ou a treliça B3; D-2365", _B_ESC,
                      _BLOCOS, tipo="escolha", opcoes=("MBT do TQS", "treliça do Estructo")),
    # D-2365: «Coef. redução de altura útil (COEFRED)» do INB padrão do TQS; z = coef·(h − estaca no bloco − x/2)
    DefinicaoCriterio("blocos_coef_altura_util", "Blocos: coeficiente da altura útil do MBT (0 = d pela bitola do "
                      "tirante)", "Blocos sobre estacas", 0.9, 0.0, 1.0, "adimensional",
                      "COEFRED 0,90 do TQS: z = 0,9·(h − estaca no bloco − x/2); D-2365", _B_ESC, _BLOCOS),
    # D-3122 (25/12/2026, BLOCO.LST da OBRA-8, 20 blocos): com o pilar fora do centro o TQS faz a mesma conta com ele no centro das
    # estacas e a excentricidade como momento; 0 = só a treliça com a posição real (D-709, D-710)
    DefinicaoCriterio("blocos_mbt_pilar_excentrico", "Blocos: MBT também com o pilar fora do centro das estacas (1 sim, 0 não)",
                      "Blocos sobre estacas", 1.0, 0.0, 1.0, "adimensional",
                      "BLOCO.LST do TQS: FEq com a excentricidade como momento; D-3122", _B_ESC, _BLOCOS),
    # D-3786 (26/12/2026, BLOCO.LST da EST-OP-FUNDACOES, B6 sob dois pilares): a conta do TQS com um pilar só, o retângulo que contém
    # todos; a treliça com cada pilar no lugar fica como mínimo (substitui a D-709 pela regra «padrão = TQS»)
    DefinicaoCriterio("blocos_mbt_varios_pilares", "Blocos: MBT também com vários pilares, pelo retângulo que os contém (1 sim, 0 não)",
                      "Blocos sobre estacas", 1.0, 0.0, 1.0, "adimensional",
                      "BLOCO.LST do TQS: pilar fictício envolvente; D-3786", _B_ESC, _BLOCOS),
    # D-3787 (26/12/2026, BLOCO.LST do TQS, 5 blocos de três estacas): Rs = Rd·c/(z·√3) nos três lados
    DefinicaoCriterio("blocos_mbt_triangular", "Blocos: MBT do TQS no bloco de três estacas em triângulo (1 sim, 0 não)",
                      "Blocos sobre estacas", 1.0, 0.0, 1.0, "adimensional",
                      "BLOCO.LST do TQS: Rs = Rd·c/(z·√3); D-3787", _B_ESC, _BLOCOS),
    # D-3861 (26/12/2026, BLOCO.LST do TQS, seis blocos de cinco estacas): pentágono e quadrado com uma estaca no centro
    DefinicaoCriterio("blocos_mbt_cinco_estacas", "Blocos: MBT do TQS com cinco estacas, em pentágono ou em quadrado com uma no centro "
                      "(1 sim, 0 não)", "Blocos sobre estacas", 1.0, 0.0, 1.0, "adimensional",
                      "BLOCO.LST do TQS: Rs = Rd·c/(z·2·sen 36°) no pentágono e a conta da grade no quadrado; D-3861", _B_ESC, _BLOCOS),
    # D-2446 (22/12/2026, BLOCO.LST do TQS V26, 13 blocos): a área espraiada do nó sob o pilar não passa de 0,85 da largura
    DefinicaoCriterio("blocos_largura_no_superior", "Blocos: largura máxima do nó sob o pilar, fração da largura do "
                      "bloco (0 = sem limite)", "Blocos sobre estacas", 0.85, 0.0, 1.0, "adimensional",
                      "BLOCO.LST do TQS: (a + 2x) ≤ 0,85·Lx e (b + 2x) ≤ 0,85·Ly no MBT; D-2446", _B_ESC, _BLOCOS),
    # D-2365: o TQS considera «quadrado» o bloco com lados que diferem até 9 cm e iguala as armaduras de x e y
    DefinicaoCriterio("blocos_quadrado_tolerancia", "Blocos: diferença dos lados para igualar x e y (bloco quadrado, "
                      "com o MBT do TQS)", "Blocos sobre estacas", 0.09, 0.0, 0.50, "comprimento",
                      "critério de projeto do TQS (9 cm, BLOCO.LST); D-2365", _B_ESC, _BLOCOS),
    # D-2444 (22/12/2026, EST-OP-TRANS-16, BLOCO.LST e INB do TQS V26): blocos de 7 a 24 estacas em grade, com um pilar
    # centrado, pelo «Método CEB-FIP» do TQS (flexão na S1 na largura toda, mínima 0,15 %)
    DefinicaoCriterio("blocos_tirante_7_24", "Blocos: armadura principal (7 a 24 estacas em grade, pilar centrado)",
                      "Blocos sobre estacas", "CEB-FIP do TQS", 0.0, 0.0, "adimensional",
                      "CEB-FIP, Bulletin 73, Ap. 4, 3.1 (S1), como no BLOCO.LST do TQS, ou a treliça B3; D-2444", _B_ESC,
                      _BLOCOS, tipo="escolha", opcoes=("CEB-FIP do TQS", "treliça do Estructo")),
    DefinicaoCriterio("blocos_ceb_mult", "Blocos: multiplicador da armadura principal pelo CEB-FIP (7 a 24 estacas)",
                      "Blocos sobre estacas", 1.25, 1.0, 1.5, "adimensional",
                      "125 % da tabela de detalhamento do TQS (INB) para 7 a 24 estacas; D-2444", _B_ESC, _BLOCOS),
    # Q.5j2 (D-703, hipótese): taxa da armadura do pilar no Fusco A (x pela tabela da Fig. 11.2-c); 3 % = maior x
    DefinicaoCriterio("blocos_taxa_pilar_fusco", "Blocos: taxa da armadura do pilar no método Fusco A",
                      "Blocos sobre estacas", 0.03, 0.01, 0.03, "adimensional",
                      "Fusco, Técnica de armar as estruturas de concreto, 2ª ed. (2013), Fig. 11.2-c, p. 350; D-703",
                      _B_ESC, _BLOCOS),
    # Muros de arrimo (P.6c7c; decisão do Eng. Rodrigo de 13/11/2026 na D-271: 20 kN/m³, mas configurável). Vale
    # quando o γsat do edifício e o do muro estão vazios (`estructo.modelo.empuxo`); só entra no cálculo com NA.
    # P.6i3d2 (D-278, hipótese): γ do solo de reaterro sobre a sapata, o padrão do SapataCalc (18 kN/m³); entra só na
    # pressão bruta no solo, centrado, com o fator do peso próprio da combinação
    DefinicaoCriterio("sapatas_gama_reaterro", "Sapatas: peso específico do reaterro", "Sapatas", 18.0, 10.0, 25.0,
                      "peso_especifico", "SapataCalc (γ do reaterro); D-278", _B_ESC, ("dimensionamento de sapatas",)),
    # D-2366 (obra-padrão VI.11 × DIMSAP.LST do TQS, as 11 sapatas): a S1 do CEB-70 do TQS fica 0,15·ap + o colar (folga
    # da trapezoidal) para dentro da face do pilar, e o momento usa a pressão bruta (N + PP), sem descontar o peso
    # próprio. «Não» = o SapataCalc (S1 a 0,15·ap, pressão líquida q − g)
    # Revisto em 26/12/2026 (VI.11g7): 59 sapatas de cinco obras (balanço de 60 e 100 cm) mostram que o TQS usa a pressão
    # líquida, sem o colar, vezes GamaN = 1,20 (`sapatas_gama_n`); com um só balanço as duas leituras davam o mesmo momento
    DefinicaoCriterio("sapatas_gama_n", "Sapatas: coeficiente adicional γn do momento de dimensionamento da isolada rígida",
                      "Sapatas", 1.2, 1.0, 1.5, "adimensional",
                      "critério de projeto do TQS (GamaN do DIMSAP.LST); D-2366", _B_ESC, ("dimensionamento de sapatas",)),
    DefinicaoCriterio("sapatas_s1_recua_colar", "Sapatas: a seção S1 da flexão recua o colar (folga) para dentro do "
                      "pilar", "Sapatas", False, 0.0, 0.0, "adimensional",
                      "critério de projeto do TQS (DIMSAP.LST); CEB-70 (S1 a 0,15·ap); D-2366", _B_ESC,
                      ("dimensionamento de sapatas",), tipo="sim/não"),
    # VI.11c2v (21/12/2026, D-2430): fck e fyk de classe lidos em kgf/cm² como o TQS (C30 = 300 kgf/cm² = 29,42 MPa,
    # CA-50 = 490,3 MPa), como nas vigas (D-2429): o Prin. do BLOCO.LST fica 2,1–2,7 % acima do Estructo com 30/500 e o
    # limite da compressão diagonal do DIMSAP.LST é 0,27·αv2·fcd com fcd = 300/1,4 kgf/cm² (50,91 kgf/cm²)
    DefinicaoCriterio("fundacoes_materiais_kgf_tqs", "Fundações: fck e fyk do cálculo de sapatas e blocos lidos em "
                      "kgf/cm² e convertidos com g = 9,80665 (sim, como o TQS: 300 kgf/cm² = 29,42 MPa; não, os "
                      "valores da classe)", "Sapatas", True, 0.0, 0.0, "adimensional",
                      "BLOCO.LST e DIMSAP.LST do TQS (D-2430)", _B_ESC,
                      ("dimensionamento de sapatas", "dimensionamento de blocos"), tipo="sim/não"),
    DefinicaoCriterio("sapatas_flexao_pressao_bruta", "Sapatas: flexão com a pressão bruta no solo (sem descontar o "
                      "peso próprio)", "Sapatas", False, 0.0, 0.0, "adimensional",
                      "critério de projeto do TQS (DIMSAP.LST); D-2366", _B_ESC, ("dimensionamento de sapatas",),
                      tipo="sim/não"),
    # D-2439 (22/12/2026): a concentração do CEB-70 da sapata alongada só na As de flexão, não na mínima
    DefinicaoCriterio("sapatas_ceb70_so_calculo", "Sapatas: concentração do CEB-70 na sapata alongada só sobre a "
                      "armadura de flexão (a mínima fica sem o fator 2A/(A + W))", "Sapatas", True, 0.0, 0.0,
                      "adimensional", "DIMSAP.LST do TQS da obra-padrão: S5 As Y = ρmín·Ac (D-2439)", _B_ESC,
                      ("dimensionamento de sapatas",), tipo="sim/não"),
    # D-2499 (24/12/2026): o momento do dimensionamento em kN·m a 10 kN/tf, com fck e fyk a 9,80665 (D-2430)
    DefinicaoCriterio("sapatas_momento_10kn_tf_tqs", "Sapatas: armadura de flexão com o momento a 10 kN por tf (sim, "
                      "como o TQS: 2 % a mais; não, a 9,80665)", "Sapatas", True, 0.0, 0.0, "adimensional",
                      "DIMSAP.LST do TQS: Mdmin e As,calc de 23 sapatas (D-2499)", _B_ESC,
                      ("dimensionamento de sapatas",), tipo="sim/não"),
    # D-3688 (26/12/2026): a mínima da sapata pelo Md,mín da seção real; com C40 a Tabela 17.3 dá 0,179 % e o TQS lista 0,150 %
    DefinicaoCriterio("sapatas_minima_md_min", "Sapatas: armadura mínima de flexão pelo momento mínimo da seção S1, com piso "
                      "de 0,15 % (sim, como o TQS; não, a taxa da Tabela 17.3 sobre a área)", "Sapatas", True, 0.0, 0.0,
                      "adimensional", "NBR 6118:2023, 17.3.5.2.1; DIMSAP.LST do TQS (D-3688)", _B_ESC,
                      ("dimensionamento de sapatas",), tipo="sim/não"),
    # D-3689 (26/12/2026): o TQS usa Ypil + 2·colar como largura da plataforma nas duas seções S1
    DefinicaoCriterio("sapatas_plataforma_y_nas_duas_tqs", "Sapatas: seção S1 das barras em y com a largura da plataforma em y "
                      "(sim, como o TQS; não, a largura em x, a da seção)", "Sapatas", True, 0.0, 0.0,
                      "adimensional", "DIMSAP.LST do TQS: Mdmin de 12 sapatas (D-3689)", _B_ESC,
                      ("dimensionamento de sapatas",), tipo="sim/não"),
    # D-3863 (26/12/2026, DIMSAP.LST de três associadas): embaixo, também a S1 do pilar único que envolve todos, com γn e a mínima dela
    DefinicaoCriterio("sapatas_associada_envolvente_tqs", "Sapatas: associada também armada embaixo pela seção S1 do pilar que envolve "
                      "todos, com a mínima pelo Md,mín (sim, como o TQS; não, só os cortes com os pilares no lugar e a Tabela 17.3)",
                      "Sapatas", True, 0.0, 0.0, "adimensional", "DIMSAP.LST do TQS: pilar fictício da associada (D-3863)", _B_ESC,
                      ("dimensionamento de sapatas",), tipo="sim/não"),
    # D-725 (28/11/2026): limite da distorção angular entre pilares na bacia de recalques, β ≤ 1/n; 1/500 de Skempton &
    # MacDonald (1956) e Bjerrum (1963), o padrão do SapataCalc (`distortion_limit`)
    DefinicaoCriterio("fundacoes_distorcao_limite", "Fundações: distorção angular admissível (1/n, informe n)",
                      "Sapatas", 500.0, 100.0, 2000.0, "adimensional",
                      "Skempton & MacDonald (1956); Bjerrum (1963); D-725", _B_ESC, ("bacia de recalques",)),
    # SE.10 (24/12/2026, D-2861): 25 mm é o recalque limite do TQS nos tubulões e, com os 20 mm de diferença, o de Terzaghi & Peck
    DefinicaoCriterio("fundacoes_recalque_limite", "Fundações: recalque admissível de sapatas e tubulões (mm)",
                      "Sapatas", 25.0, 5.0, 200.0, "adimensional",
                      "Terzaghi & Peck (1967); D-2861", _B_ESC, ("bacia de recalques",)),
    DefinicaoCriterio("fundacoes_recalque_diferencial_limite",
                      "Fundações: recalque diferencial admissível entre pilares vizinhos (mm)",
                      "Sapatas", 20.0, 2.0, 200.0, "adimensional",
                      "Terzaghi & Peck (1967); D-2861", _B_ESC, ("bacia de recalques",)),
    # Fatia «placa sobre molas» (escolha do Eng. Rodrigo de 28/11/2026): a sapata flexível pela placa do SapataCalc,
    # com as molas calibradas pela sondagem mais próxima (D-750); «sempre base rígida» é o cálculo anterior
    DefinicaoCriterio("sapatas_modelo_contato", "Sapatas: modelo de contato com o solo", "Sapatas",
                      "automático (placa na flexível)", 0.0, 0.0, "adimensional",
                      "NBR 6118:2023, 22.6.1 (rígida e flexível); SapataCalc (placa de Kirchhoff sobre molas de "
                      "Winkler, kv pelo recalque de Steinbrenner); D-750", _B_ESC, ("dimensionamento de sapatas",),
                      tipo="escolha", opcoes=("automático (placa na flexível)", "sempre base rígida")),
    # D-2022 (C5, fundações da OBRA-3; TQS ESPACIAL/FLCARRPO.LST, grupo ELU2 «Pilares e fundações» = casos principais com
    # a transição × MULETR e os do VTN): com a viga de transição enrijecida (D-996), sapatas e blocos tomam o enrijecido
    # e o VTN, como os pilares (D-1846, D-2020). Sim = o pórtico elástico também entra; não (padrão, decisão do Eng.
    # Rodrigo em cartão de 12/12/2026, «Sim, como o TQS») = só o que o enrijecido não monta (P-Δ)
    DefinicaoCriterio("fundacoes_envoltoria_elastico_com_transicao",
                      "Fundações: com transição enrijecida, o pórtico elástico também entra na envoltória (o VTN já "
                      "cobre a transição sem enrijecer)", "Sapatas", False, 0.0, 0.0, "adimensional",
                      "critério de modelo (TQS Fundações, grupo ELU2 do FLCARRPO.LST; D-996, D-2020, D-2022)", _B_ESC,
                      ("dimensionamento de sapatas", "dimensionamento de blocos"), tipo="sim/não"),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    **{k: ("Fundações",) for k in ("blocos_espacamento_min_d", "blocos_folga_borda", "blocos_embutimento_min",
                                   "blocos_altura_min", "blocos_eficiencia_grupo",
                                   "blocos_fator_horizontal", "blocos_beta_bielas", "blocos_tg_min", "blocos_tg_altura",
                                   "blocos_bielas_rasas",
                                   "blocos_fracao_distribuicao", "blocos_consumo_cimento", "blocos_wk_pele",
                                   "blocos_phi_pele", "blocos_phi_tirante", "blocos_phi_d_linha",
                                   "blocos_metodo_reacoes", "blocos_estacas_sem_tracao", "blocos_solucao_trelica",
                                   "blocos_tirantes", "blocos_momento_nao_absorvido", "estacas_tipo",
                                   "blocos_flexivel", "blocos_gama_solo", "blocos_secao_pilar_b1",
                                   "blocos_taxa_pilar_fusco", "blocos_gama_n", "blocos_gama_n_no_estaca", "blocos_mult_malha", "blocos_braco_bielas",
                                   "blocos_no_pilar", "blocos_tirante_principal", "blocos_coef_altura_util",
                                   "blocos_mbt_pilar_excentrico", "blocos_mbt_varios_pilares", "blocos_mbt_triangular",
                                   "blocos_mbt_cinco_estacas",
                                   "blocos_largura_no_superior",
                                   "blocos_quadrado_tolerancia", "blocos_tirante_7_24", "blocos_ceb_mult",
                                   "estacas_comprimento", "estacas_armadura_comprimento_min", "estacas_armadura_por",
                                   "estacas_armadura_barras_min")},
    "sapatas_gama_reaterro": ("Fundações",),                           # P.6i3d2
    "brocas_tipo": ("Fundações",),                                     # BR.1 (D-1400)
    "brocas_diametro_maximo": ("Fundações",),                          # BR.1 (D-1402)
    "fundacoes_distorcao_limite": ("Fundações",),                      # D-725
    "fundacoes_recalque_limite": ("Fundações",),                       # D-2861
    "fundacoes_recalque_diferencial_limite": ("Fundações",),           # D-2861
    "sapatas_modelo_contato": ("Fundações",),                          # placa sobre molas (28/11/2026)
    "sapatas_gama_n": ("Fundações",),                                  # D-2366
    "sapatas_s1_recua_colar": ("Fundações",),                          # D-2366
    "sapatas_flexao_pressao_bruta": ("Fundações",),                    # D-2366
    "sapatas_ceb70_so_calculo": ("Fundações",),                        # D-2439
    "sapatas_momento_10kn_tf_tqs": ("Fundações",),                     # D-2499
    "sapatas_minima_md_min": ("Fundações",),                           # D-3688
    "sapatas_plataforma_y_nas_duas_tqs": ("Fundações",),               # D-3689
    "sapatas_associada_envolvente_tqs": ("Fundações",),                # D-3863
    "fundacoes_materiais_kgf_tqs": ("Fundações",),                     # D-2430
    "fundacoes_envoltoria_elastico_com_transicao": ("Fundações",),     # D-2022
}
