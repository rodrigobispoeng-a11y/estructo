"""Cortina de estacas moldadas in loco em balanço (Fase 8; ESPECIFICACAO, "Cortina de estacas
moldadas in loco"; D-64 a D-85). Cálculo puro, sem Streamlit. Unidades: kN, m, kPa, graus.

Módulos:
- `geometria` (item 8.2): estacas em planta (posição, numeração, primárias/secundárias, cantos),
  largura de cálculo por estaca armada, sobreposição/corda das secantes e áreas em planta.
- `pressoes` (item 8.3): diagramas de pressão por metro dos dois lados (ativo, passivo, água,
  sobrecarga, coesão/fenda, pressão mínima de fluido equivalente, sobreescavação), como funções
  lineares por trechos (`Diagrama`) com resultantes, momentos e raízes exatos (D-86).
- `ficha` (item 8.4): ficha da cortina em balanço pelo método completo (equilíbrio de forças e de
  momentos com a inversão das pressões abaixo do ponto de rotação; Das, cap. 9; Bowles, cap. 13),
  segurança por Fp sobre o passivo ou γ sobre a ficha (D-66), ficha imposta → FS obtido (D-87);
  Blum simplificado (contraforça no ponto de rotação, ficha × 1,2) e regra de adoção 'maior' /
  'completo' / 'blum' (item 8.5; D-65, D-88).
- `largura` (item 8.6): larguras de cálculo por estaca armada (ESPACADA ativo s / passivo D;
  JUSTAPOSTA s; SECANTE 2·s — D-68, D-70, D-89) aplicadas aos diagramas (`por_estaca`) e conversão
  por metro (÷ espaçamento entre armadas); `ficha.ficha_trecho`/`ficha_projeto` calculam por estaca.
- `esforcos` (item 8.7): M(z) e V(z) exatos ao longo de toda a estaca a partir do equilíbrio adotado
  (completo; Blum com a contraforça concentrada), por estaca e por metro; Mmáx no cortante nulo,
  Vmáx; Mk/Vk pela D-67 (passivo reduzido × passivo pleno com a ficha adotada) e Md/Vd = γf·Mk/Vk
  com o γf dos Critérios (NBR 8681; D-90); desde o item 8.34 (D-146) a origem de Mk/Vk é critério
  (`origem_Mk_Vk`: A = D-67; B, padrão = passivo pleno pelo equilíbrio-limite, D-158; C = ações × γf
  com passivo pleno, EC7 DA1-C1).
- `hidraulica` (item 8.8): ruptura hidráulica de fundo com desnível de água (Terzaghi, prisma D/2;
  perda de carga linear em volta do pé; FS = i_c/i = W'/U contra `fs_hidraulica`; D-75, D-91).
- `externa` (item 8.9): estabilidade global (NBR 11682; NBR 9061) e ruptura de fundo em argila mole
  (Bjerrum-Eide, não drenada — fora da v1) como verificação externa no padrão da D-62 (D-81), com as
  limitações da ruptura hidráulica simplificada quando há NA do lado contido acima do fundo (D-91).
- `secao_circular` (item 8.10): flexão da seção circular com N = 0 (D-80) por compatibilidade de
  deformações (NBR 6118:2026, 17.2.2; barras discretas, bloco = segmento circular com 0,9·αc·ηc·fcd),
  pior orientação das barras, ductilidade pelos domínios do ELU (barra mais tracionada escoando,
  εs ≥ εyd, 17.2.2 — item 8.30, D-139; x/d só informativo), armaduras mínima (maior entre flexão e
  pilar — D-72) e máxima (17.3.5.3), nº de barras, Ø e espaçamentos (18.4.2); sugestão n × Ø (D-92).
- `cortante_circular` (item 8.11): cortante da seção circular pelo modelo I (NBR 6118:2026, 17.4.2.2;
  VRd2, Vc0, Vsw), menor entre as leituras bw/d de Feltham (2004) e do quadrado de mesma área;
  espiral com (π/4)·cos β, mínimo (17.4.1.1.1), Ø e passo (18.4.3, 18.3.3.2); sugestão Ø_t × passo
  (D-73, D-93).
- `fissuracao_circular` (item 8.12): ELS-W da estaca da cortina permanente (provisória → "Não
  aplicável", D-74): M_ser da combinação frequente (8.7 refeito com q·ψ1), estádio II da seção
  circular com barras discretas (αe = 15), wk (17.3.3.2) com Acri em setor de coroa contra a CAA
  (Tab. 13.4) e Tab. 17.2 informativa (D-94).
- `processo` (item 8.13): limites do processo executivo (NBR 6122:2022, Tab. 4 e 8.6.2 — valores a
  conferir, D-71): fck = mín(material, classe da tabela), γc = máx(material, tabela), mínimos com o
  fck real e fissuração com o limitado; checks de classe do concreto, cobrimento e comprimento
  armado (`parametros_estruturais`, usada por flexão, cortante e fissuração — D-95).
- `vedacao` (item 8.14): ESPACADA sem vedação — vão livre s − D contra o admitido nos Critérios
  (arqueamento, D-69); com concreto projetado — laje contínua entre estacas sob o ativo pleno + água
  líquida, parede rente à face escavada (vão entre cordas no plano médio), vão efetivo da 14.7.2.2,
  envoltória p·l²/8 e 5·p·l/8, tela única centrada, flexão, As,mín pelo Md,mín com o d/h real,
  VRd1, fissuração (permanente), Ø/espaçamento e cobrimento (NBR 6118:2026; D-96).
- `viga_coroamento` (item 8.16): viga de coroamento da cortina em balanço, sem carga calculada (D-78):
  largura ≥ max(D, Dp), cabeça da estaca dentro dos estribos, ancoragem reta das barras da estaca
  (ℓb,nec com As,calc/As,ef = 1, gancho opcional) contra h − c, longitudinal mínima em cada face e
  máxima, pele com h > 60 cm, estribos mínimos, Øt, espaçamentos longitudinal e entre ramos (VSd = 0),
  espaçamento livre das longitudinais e cobrimento; concreto dos materiais (NBR 6118:2026; D-98).
- `deslocamento` (item 8.17; item 8.35 — P5, D-147): deslocamento do topo como ESTIMATIVA — aviso
  até 3× o limite, "Não atende (ELS — deslocamento)" acima (salvo "deslocamento não governa"):
  serviço com q·ψ1, EI = fator·Ecs·Ic (8.2.8; fck do processo; αE 0,7); (a) balanço engastado no
  ponto de rotação mais fundo entre os equilíbrios de serviço com Fp = 1 e de projeto (área de
  momentos) e (b) viga sobre molas (Winkler, diferenças finitas; nh de Terzaghi por φ', argila mole
  de Davisson & Prakash para c' > 0, 67·su de Davisson; patamar passivo), adotado o maior,
  contra desloc_limite·H (D-99).
- `predimensionamento` (item 8.18): sugere o bloco `cortina` de um trecho (sem gravar): o MENOR D da
  lista usual do processo (prática, D-100) com algum s que atende a todos os checks resolvíveis da
  estaca e, para ele, o MAIOR s (ESPACADA ≤ 3·D e vão sem vedação; JUSTAPOSTA D + 2 cm; SECANTE com
  e_pe > 0); armadura de menor área com flexão, ductilidade (εs ≥ εyd) e ELS-W (D-101), espiral do 8.11, viga do 8.16
  (D-102), tela da vedação (D-103), ficha calculada (D-104); reverificação com os itens 8.4–8.17 e
  melhor tentativa com as falhas quando nada atende.
- `verificacao` (item 8.19): `verificar_cortina` (checks geotécnicos: ficha, contraforça de Blum,
  ruptura hidráulica, arqueamento, secantes, deslocamento (aviso até 3× o limite, Não atende acima — D-147); estabilidade global em
  `externas`) e `dimensionar_cortina` (checks estruturais: processo, flexão, cortante, fissuração,
  vedação-laje, viga) no formato de `checks` do muro, com o espaçamento real, a ficha calculada uma
  vez e qualquer erro de etapa como "Não verificado" (D-105 a D-107); `interface.comum.analise()`
  despacha o trecho CORTINA para elas.
"""
