# ADR-0016 — Lajes dentro do pórtico (Modelo VI), em todas as plantas do edifício (IP.2k)

Estado: Aprovado pelo Eng. Rodrigo em 10/12/2026 21h59 Cuiabá («vamos seguir da mesma forma que o TQS trabalha; precisamos fazer testes também em lajes maciças») | Data: 10/12/2026 | Revisa o ADR-0009 (solver) no ponto
«Modelo IV: lajes só nas grelhas dos pavimentos».

## Contexto

O pórtico do Estructo é o Modelo IV: vigas e pilares no pórtico, lajes nas grelhas, reações das grelhas como carga nas
vigas. O pilar que nasce em laje (obra OBRA-10, P302–P307 do ático sobre a laje treliçada da cobertura) foi tratado pela
frente IP.2 com uma aproximação: a base do pilar fica numa mola 3 × 3 tirada da grelha da planta (D-1372, D-1376,
D-1377) e recebe a laje carregada pelo equivalente de Thévenin (D-1373, D-1410).

Com isso a normal e a descida da base batem com o TQS (P302: N 0,90 × 0,88 tf; uz −28 × −30 mm), mas o momento dos
pilares ainda fica abaixo do TQS (pórtico, G+Q, base: P302 0,94; P303 0,89; P304 0,78; P305 0,94; P306 0,96; P307 0,73
do TQS), e o aço de 0,68 a 0,91 do TQS. Pela deformação das pontas de cada barra (IP.2k), o que falta vem do giro da
laje na base dos P303, P304 e P307 e do deslocamento horizontal do ático. Foram conferidos e descartados: malha e
seções da laje (1086 nós coincidentes com o FOR0007M.GRE), vigas do ático (seções 36 a 39 do .POR), acoplamento entre
os pilares na mesma laje (< 0,3 %) e a ligação do pilar à laje do TQS (cantos rígidos e pontas I/40).

Pelo Eng. Rodrigo (10/12/2026): o TQS não aceita pilar nascendo em laje no Modelo IV; ele exige o Modelo VI, com a
laje no pórtico. A aproximação da IP.2 é, portanto, um caminho próprio do Estructo, sem par no TQS.

O que o TQS faz na OBRA-10 (Modelo VI, PORFOR.LST «Modelo com vigas, pilares e lajes discretizados»): a grelha de cada
planta (FOR<n>M.GRE, «ESPAC», nervuras 0,30·Ic e vigas 0,40·Ic, 15.7.3) entra no pórtico como superelemento
(FOR0001SE.*). As vigas do pórtico ficam divididas nos nós da laje (cobertura: 681 barras; ático: 106) e a laje é
diafragma rígido no plano (ux e uy iguais em todos os nós do FOR0007M.RSX). A laje do ático também está no pórtico, o
que segura o topo dos pilares (giro TQS 1,8 × Estructo 2,5 a 3,4 mrad).

## Opções

A. **Laje no pórtico nas plantas que pedem (recomendada).** A grelha reduzida (15.7.3) da planta onde nasce um pilar
   em laje, e da planta onde esse pilar morre, entra no pórtico no lugar das vigas dessa planta: as barras de viga e de
   laje da grelha passam a barras do pórtico (6 GL), ligadas aos pilares nos nós de apoio da grelha e ao pilar que nasce
   pelo nó mestre da seção (D-1376); o plano fica no diafragma da planta. Para não pesar o sistema, a laje (nós internos)
   é condensada nos nós de ligação (vigas, pilares) por condensação estática exata (Guyan), como o superelemento do
   TQS. As cargas da planta entram direto nas barras da grelha (sem transferência para as vigas nessa planta). Nas
   outras plantas continua o Modelo IV. É o mínimo que o TQS exige para ter o pilar (ele pede o Modelo VI). As molas e o Thévenin da IP.2 deixam de valer onde a laje estiver no pórtico.
B. **Modelo VI no edifício inteiro.** O mesmo mecanismo da opção A em todas as plantas, pela escolha
   `modelo_estrutural = "VI"` dos dados do edifício (já existe no modelo, sem solver). Mais fiel quando o TQS da obra
   está em VI, mas pesa (OBRA-4 tem plantas de milhares de nós) e muda os esforços de todas as vigas e pilares.
C. **Ficar no Modelo IV com aproximações.** Acrescentar ao topo dos pilares do ático uma mola da laje de cima, como na
   base. Barato, mas não reproduz o diafragma nem a divisão das vigas, e a IP.2k já mostrou que as aproximações locais
   param perto de 0,75–0,95.

## Decisão (10/12/2026)

Como o TQS: o Modelo VI é uma escolha do edifício (`modelo_estrutural = "VI"`, já nos dados do edifício e lido do TQS na
importação). Com o VI, a grelha reduzida (15.7.3) de TODAS as lajes de TODAS as plantas entra no pórtico como
superelemento condensado nos nós de ligação (opção B, com o mecanismo descrito na opção A), e não só a planta com pilar
nascendo em laje (Eng. Rodrigo, 10/12/2026 22h00 Cuiabá: «no modelo VI todas as lajes de todos os pavimentos são
integrados ao pórtico»). A opção A fica descartada. Pilar nascendo em laje num edifício em Modelo IV gera aviso
pedindo o VI (o TQS não aceita); enquanto o usuário não troca, fica a aproximação da IP.2 (D-1371 a D-1410), marcada como
tal na memória de cálculo.

Fatias:

1. Superelemento da grelha: condensação estática dos nós internos da laje (`solver`), com a recuperação dos
   deslocamentos internos (flecha e esforços da laje).
2. Montagem do pórtico em VI: vigas e laje de cada planta vindas da grelha reduzida, ligadas aos pilares nos nós de apoio
   da grelha e ao pilar que nasce pelo nó mestre da seção (barras rígidas aos cantos, como o FOR0007M.GRE); diafragma
   rígido no plano.
3. Cargas das plantas direto no superelemento; sem a transferência grelha → vigas (ANA-02) em VI.
4. Aviso «pilar nascendo em laje pede Modelo VI» no Modelo IV.
5. Comparação com o TQS: OBRA-10 (laje treliçada, FOR0001.RSX e LISPIL) e um edifício de teste EST-… com LAJE MACIÇA e
   pilar nascendo nela, rodado no TQS em Modelo VI (pedido do Eng. Rodrigo).

Oráculos:
1. Condensação: deslocamentos dos nós de ligação e dos internos iguais aos do modelo completo sem condensar (a
   condensação estática é exata, Guyan 1965; Soriano, *Análise de Estruturas*, cap. 5), em grelha pequena de laje
   maciça e de laje nervurada.
2. Pórtico de um vão com laje maciça: viga apoiada em dois pilares com a laje ligada; equilíbrio vertical e o momento no
   pilar pelo método dos deslocamentos à mão, com e sem a laje.
3. Coerência com a IP.2: com uma laje só e um pilar, a rigidez condensada no nó mestre é a K = F⁻¹ da D-1377.

## Consequências

- Mexe no solver (ADR-0009) e na transferência; os testes do G04 e da IP.2 continuam valendo onde a planta fica no
  Modelo IV.
- Nas plantas com laje no pórtico, as vigas e lajes passam a ter esforços do pórtico (como no TQS Modelo VI); o
  dimensionamento delas lê do pórtico.
- O γz e o P-Δ (ADR-0015) passam a ver a rigidez da laje nessas plantas.
- Comparação com o TQS na OBRA-10 antes de declarar paridade; tolerâncias as da Q.3f (1/5/10 %).
