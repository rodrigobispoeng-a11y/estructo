# Tolerâncias de comparação com o TQS, por grandeza

> **PROPOSTA — aguarda aprovação do Eng. Rodrigo; nenhum valor vale antes disso.**
> Nenhum caso comparativo pode ser aceito com estes números enquanto este aviso estiver aqui.
> Aprovação parcial é possível (por id). Dúvidas abertas: `docs/DUVIDAS.md`, D-18.

Item E.7 do ROADMAP (ponto de validação). Base: PLANEJAMENTO 2.1 (pontos de validação e regras
invioláveis), 19.1 (níveis VAL-00 a VAL-07), 19.1A (perfis 2014/2026), 19.2 (métrica e ordem de
exigência), 19.3 e 19.4 (casos CT e CT-C); `docs/validacao/PROTOCOLO-TQS.md` (seções 6.1 a 6.7);
`docs/validacao/parametros-calibracao.md` (PC-NN); `estructo/validacao/manifesto.py`
(`GrandezaComparada.tolerancia_ref`, formato `TOL-XXX[-YYY]`, D-15 hipótese 7).

Estado: **Proposto** (05/11/2026). Versão da tabela: **v1-proposta**.

Este documento não tem código. Quem vai aplicar as tolerâncias é o comparador (item futuro, depois
do E.9); o manifesto só guarda a **referência** (`TOL-...`), nunca o valor.

## 1. O que o PLANEJAMENTO já fixa (e este documento só aplica)

| Trecho | O que fixa | Como entra aqui |
|---|---|---|
| 19.2, 2º parágrafo | Métrica geral **\|E − T\| ≤ atol + rtol × escala**, "com escala e tolerâncias por grandeza, caso e domínio" | Todas as tolerâncias têm essa forma; cada id define atol, rtol e **escala** |
| 19.2, idem | "deslocamentos, forças, momentos, frequências, indicadores, áreas de aço e comprimentos não compartilham tolerância" | Um id por grandeza física (força e momento separados, mesmo no mesmo tema) |
| 19.2, idem [v0.5] | Ordem de exigência: reações globais e somatórios (mais rígidas) → deslocamentos → esforços em barras → esforços em lajes por faixa → indicadores de estabilidade → área de aço requerida → comprimentos de barra | rtol não decrescente nessa ordem dentro de **ELEM** e dentro de **EDIF**. No domínio **ISOL** a ordem **não** é seguida: TOL-COMP-ISOL (0,5 %) é mais rígida que TOL-AS-ISOL (2 %), inversão declarada e justificada na seção 7 e submetida na D-18 P2 |
| 19.2, idem | "a aprovar pelo Eng. Rodrigo antes do primeiro caso e sem valor de aceite até lá" | Aviso do topo |
| 19.2, 1º parágrafo | Normalizar unidades, eixos, sinais, orientação, estações e eixo/face antes de comparar; malhas diferentes por regiões/estações físicas; picos junto a singularidades com regra de extração e estudo de malha | Regras gerais R1 a R3 e R9 |
| 19.2, 3º parágrafo | Relatório com diferença absoluta e relativa, valores, posição, combinação, critério e origem; vetores concomitantes preservados; requerida separada de adotada; classificação das divergências; acima do aceite bloqueia; mudar tolerância depois da falha exige justificativa registrada e não apaga o histórico | Seções 5 e 6 |
| 19.1, último parágrafo | Modelos não compatibilizados são "comparação de idealizações", não aprovação/reprovação do solver | Regra R2: tolerância só vale para modelo compatibilizado |
| 19.1A | Paridade provada no perfil 2014; perfil 2026 só VAL-01 a VAL-03 | Coluna "Níveis" da tabela |
| 2.1 e CLAUDE.md | Nunca ajustar oráculo, tolerância ou baseline para passar | Seção 6 |

O PLANEJAMENTO **não fixa nenhum valor numérico** de atol ou rtol. Todos os números abaixo são
**proposta do agente**.

## 2. Fontes consultadas e o que elas sustentam

Nenhuma fonte encontrada dá valores numéricos de tolerância para comparar dois programas de análise
de edifícios de concreto. As fontes abaixo sustentam a **forma** da métrica e o raciocínio; os
**valores** são proposta do agente, derivados das regras da seção 3.

| Ref. | Fonte | Verificação nesta sessão | O que sustenta |
|---|---|---|---|
| [F1] | NumPy, `numpy.isclose`, notas da documentação (docstring da versão 2.5.3, lida localmente) | Lida: fórmula `absolute(a - b) <= (atol + rtol * absolute(b))`, "não é simétrica em a e b — supõe que b é o valor de referência"; alerta de que o atol padrão não serve quando a referência é menor que 1 | A forma da 19.2 com escala = valor de referência (TQS), e a necessidade de atol próprio por grandeza |
| [F2] | Python, `math.isclose` (PEP 485), ajuda da função lida localmente (Python 3) | Lida: tolerância relativa à magnitude das entradas, simétrica, `abs_tol` independente da magnitude | Contraste: aqui se escolhe a forma **assimétrica** (o TQS é a referência absoluta, 19.1) |
| [F3] | IEEE 754-2019, formato binary64: épsilon de máquina 2^−52 ≈ 2,2 × 10^−16 | Conhecimento geral do padrão (não aberto) | O arredondamento de ponto flutuante é desprezível diante de qualquer valor proposto; a diferença vem de modelo, discretização e impressão |
| [F4] | ASME V&V 10-2019, *Standard for Verification and Validation in Computational Solid Mechanics* | Só resumo do buscador (catálogo ASME/ANSI); texto não aberto | É um arcabouço: os critérios de aceite são definidos por quem usa o modelo, não pela norma. Justifica que os valores precisem de aprovação do responsável |
| [F5] | W. L. Oberkampf e C. J. Roy, *Verification and Validation in Scientific Computing*, Cambridge University Press, 2010 | Conhecimento geral (não aberto) | Separação entre verificação de código (aqui: casos elementares, solução conhecida) e comparação de modelos; métricas de validação sem valor universal |
| [F6] | P. J. Roache, "Perspective: A Method for Uniform Reporting of Grid Refinement Studies", *Journal of Fluids Engineering* 116 (1994), p. 405–413 (Grid Convergence Index) | Conhecimento geral (não aberto) | Quando a malha difere (lajes), a diferença precisa de estudo de malha antes de virar tolerância (regra R9) |

Nenhuma página da TQS foi aberta (domínios bloqueados no ambiente, como no E.6). **A resolução com
que cada listagem do TQS imprime os números não é conhecida pelo agente** e é a principal pergunta
da D-18 (P1).

## 3. Regras gerais

Valem para todos os ids. Uma comparação só é aceita se passar pelas regras **e** pela tolerância.

- **R1 — Sinais, convenções, unidades e eixos não têm tolerância.** Antes de comparar, o comparador
  normaliza unidade (ADR-0001, na borda, com teste dimensional), eixos locais/globais, sentido
  positivo, estação e eixo/face (19.2). Sinal trocado é divergência de **transformação**, qualquer
  que seja o módulo, exceto quando os dois valores estão abaixo do atol do id (sinal de um número
  praticamente nulo não tem significado). Fator constante entre E e T (ex.: 1,4; g = 9,80665 versus 10;
  2,5 tf/m³ versus 25 kN/m³) é divergência de entrada/convenção a explicar, nunca "dentro da tolerância".
- **R2 — Só depois de compatibilizar o modelo.** As tolerâncias valem apenas para manifesto
  `compatibilizado` (PROTOCOLO 6.1, passo 3), com critérios e parâmetros de calibração (PC-NN)
  registrados e equivalentes. Em "comparação de idealizações" (19.1) os números são relatados com
  diferença absoluta e relativa, **sem** aprovar ou reprovar. A tolerância não absorve diferença de
  entrada: peso específico, Eci, Ca do vento, divisor de torção ou flexibilização diferentes são
  corrigidos na entrada, não "cabem" na tolerância.
- **R3 — Normalização do TQS antes de comparar.** Esforços de combinação ELU que o TQS liste com os
  ponderadores divididos (PC-91, D-17 P2), carga vertical ponderada do γz (PC-74) e desaprumo
  apresentado como vento (PC-65) são convertidos para a mesma base do Estructo **antes** da
  métrica. Se a base do número lido não for conhecida, a grandeza não é comparada (limitação no
  manifesto que "afeta a conclusão").
- **R4 — Piso de arredondamento.** O atol efetivo é
  `atol_ef = max(atol_tabela, ½ × resolução impressa pelo TQS convertida para a unidade interna)`.
  Ex.: força impressa em tf com 2 casas → resolução 0,01 tf = 0,098 kN → piso 0,049 kN. Nenhuma
  tolerância pode exigir mais do que a listagem consegue mostrar. A resolução de cada coluna vem da
  extração (E.9) e entra no relatório. Se o TQS imprimir em notação com poucos algarismos
  significativos, o piso é ½ unidade do último algarismo impresso, valor a valor.
- **R5 — Piso absoluto para valores pequenos.** Todo id tem atol > 0. Sem ele, valores próximos de
  zero (ponto de momento nulo, reação de apoio pouco carregado, deslocamento numa direção sem carga)
  reprovariam por diferença relativa grande e irrelevante [F1].
- **R6 — Escala.** A escala é sempre do lado do **TQS** (referência, [F1]). Para valores isolados
  (reações globais, γz, área de aço numa seção) escala = |T|. Para valores de um diagrama ou campo
  (esforços ao longo de uma barra, deslocamentos de um conjunto de nós, momentos ao longo das faixas
  de uma laje) escala = **max |T| da família**: mesmo elemento (ou conjunto de nós), mesma
  componente, mesmo caso/combinação. Isso evita reprovar perto do ponto de inflexão. A diferença
  relativa local |E − T|/|T| continua no relatório.
- **R7 — Decisões discretas não têm tolerância (`TOL-DECISAO`).** Combinação ou estado governante,
  "atende/não atende", classificação (nós fixos/móveis, aplicabilidade do γz, domínio de
  deformação), bitola e número de barras adotados com os mesmos critérios: igualdade exata.
  **Exceção de fronteira:** se a grandeza contínua que decide estiver, nos dois programas, dentro da
  própria tolerância em torno do limite (ex.: γz do TQS = 1,098 e do Estructo = 1,102, limite 1,10),
  a diferença vai para o relatório como "fronteira" e exige decisão do Eng. Rodrigo; não é
  aprovada automaticamente. Empate de combinação governante (duas combinações com valores dentro da
  tolerância entre si) segue a mesma regra.
- **R8 — Concomitância.** Em envoltórias, compara-se o valor governante **e** os concomitantes da
  mesma combinação, cada um com o seu id (19.2: vetores concomitantes preservados). Valor governante
  certo com concomitantes errados reprova.
- **R9 — Estações e malhas.** Compara-se só em estações físicas comuns (nós, faces, seções
  declaradas no roteiro do caso). Não se interpola para achar pico. Em lajes com malhas diferentes,
  compara-se por faixa/região integrada (19.2); picos junto a pilares, cantos reentrantes e cargas
  concentradas ficam **fora** da tolerância até haver regra de extração e estudo de malha [F6].
- **R10 — Domínio do caso.** Os valores dependem do domínio, como pede a 19.2:
  - **ELEM** — casos elementares e calibradores (CT-01 a CT-05, CT-11 quando de pórtico pequeno,
    CT-13 elementar, CT-C1 a CT-Cn): geometria simples, malha igual, solução quase exata;
  - **EDIF** — edifícios e cadeia completa (CT-06 em diante, CT-17, CT-17b): erros se propagam de
    etapa em etapa;
  - **ISOL** — etapa isolada: o Estructo recebe como entrada a saída do TQS da etapa anterior
    (ex.: dimensiona com os esforços extraídos do TQS; detalha com a armadura requerida do TQS).
    Isola o dimensionamento e o detalhamento do erro herdado da análise.
  O id carrega o domínio no sufixo. O roteiro do caso (E.8) declara o domínio de cada grandeza.
- **R11 — Uma tolerância por grandeza, sem acumulação.** Passar em todas as grandezas não autoriza
  relaxar uma delas. Também não se compensa: equilíbrio global certo não "salva" esforço local fora.
- **R12 — Versão da tabela.** O relatório de comparação registra a versão desta tabela (e o commit
  do repositório) usada. Mudar valor de um id cria nova versão da tabela; o id permanece e o
  histórico também (seção 8).

## 4. Tabela de tolerâncias proposta

Legenda: **Unid.** = unidade em que atol é dado (interna do ADR-0001 ou a de apresentação indicada;
o comparador converte); **Escala** = |T| (valor TQS do próprio ponto) ou max|T|fam (R6); níveis
VAL do 19.1. "Perfil" = perfis do Estructo em que o id se aplica (19.1A).

### 4.1 VAL-01 Geometria (perfis 2014 e 2026)

| Id | Grandeza (unid.) | Métrica | atol | rtol | Escala | Onde | Justificativa |
|---|---|---|---|---|---|---|---|
| TOL-GEOM-COORD | Coordenadas de nós, cotas, vãos, offsets (comprimento, mm) | absoluta | 1 mm | 0 | — | Elemento/nó, todos os domínios | A geometria é a **mesma entrada** nos dois programas; só pode diferir por arredondamento de impressão (R4). Erro relativo não faz sentido em coordenada (depende da origem). 1 mm é bem menor que qualquer tolerância de execução e não muda rigidez de forma mensurável |
| TOL-GEOM-AREA | Área de seção bruta (area_secao, cm²) | relativa com piso | piso R4 | 0,1 % | \|T\| | Seção | Mesma seção, mesma fórmula; resta impressão. 0,1 % cobre seção de 12 × 30 cm impressa com 1 casa |
| TOL-GEOM-INERCIA | Momento de inércia e constante de torção (inercia, cm⁴) | relativa com piso | piso R4 | 0,1 % (flexão); torção: ver nota | \|T\| | Seção | Idem. **Nota:** a constante de torção de seção retangular é calculada por fórmula aproximada, que varia entre programas; se o TQS usar outra aproximação, é diferença de entrada (R2), não tolerância. Divisor de torção (PC) aplicado à parte |

### 4.2 VAL-02 Ações (perfis 2014 e 2026)

| Id | Grandeza (unid.) | Métrica | atol | rtol | Escala | Onde | Justificativa |
|---|---|---|---|---|---|---|---|
| TOL-ACAO-F | Resultantes de carga por caso: peso próprio, permanentes, sobrecargas, por pavimento e total (força, kN) | relativa com piso | 0,1 kN | 0,2 % | \|T\| | Global e por pavimento; cada caso de carregamento | Soma direta de volumes × peso específico e áreas × carga; mesma geometria e mesmos valores. Diferença só por arredondamento e por **sobreposição de volumes** (viga × laje × pilar), que é critério a compatibilizar, não tolerância. Mais rígida da tabela, como pede a 19.2 |
| TOL-ACAO-M | Momentos resultantes das ações (excentricidade de carga, momento de tombamento por caso) (momento, kN·m) | relativa com piso | 0,5 kN·m | 0,2 % | \|T\| | Global e por pavimento | Mesmo raciocínio; separado de força pela 19.2 |
| TOL-VENTO-F | Força de vento por pavimento e cortante na base por caso de vento (força, kN) | relativa com piso | 0,1 kN | 0,5 % | \|T\| | Por pavimento e global; cada direção de vento | Mesmos V0, S1, S2 (categoria, classe), S3 e **Ca informado** (o Ca lido de ábaco pelo programa difere entre implementações: deve ser entrada, R2). Sobra o arredondamento de S2 e das alturas de pavimento impressas; por isso um pouco mais folgado que TOL-ACAO-F |

### 4.3 VAL-03 Solver (perfis 2014 e 2026)

| Id | Grandeza (unid.) | Métrica | atol | rtol | Escala | Onde | Justificativa |
|---|---|---|---|---|---|---|---|
| TOL-REACG-F-ELEM | Somatório de reações por direção, por caso/combinação (força, kN) | relativa com piso | 0,1 kN | 0,1 % | \|T\| | Global; ELEM | Equilíbrio global: o somatório de reações tem de igualar o somatório de cargas nos dois programas, independente da rigidez. Só pode diferir pela impressão (R4) |
| TOL-REACG-F-EDIF | idem | relativa com piso | 1 kN | 0,5 % | \|T\| | Global; EDIF | Idem, mais a soma de centenas de reações impressas, cada uma arredondada (o erro de arredondamento se soma) e a transferência grelha → pórtico (Modelo IV, PC-28). 0,5 % ainda acusa carga perdida ou dobrada (6.4) |
| TOL-REACG-M-ELEM | Momento global das reações em relação a um ponto, por caso (momento, kN·m) | relativa com piso | 0,1 kN·m | 0,1 % | \|T\| | Global; ELEM | Equilíbrio de momentos; separado de força (19.2) |
| TOL-REACG-M-EDIF | idem | relativa com piso | 1 kN·m | 0,5 % | \|T\| | Global; EDIF | Idem |
| TOL-REACA-F-ELEM | Reação de cada apoio (força, kN) | relativa com piso | 0,1 kN | 0,5 % | \|T\| | Por apoio; ELEM | Em estrutura hiperestática a reação de cada apoio depende da rigidez relativa, logo tem a exigência de esforço, não de somatório |
| TOL-REACA-F-EDIF | idem | relativa com piso | 2 kN | 5 % | \|T\| | Por apoio/pilar na fundação; EDIF | Mesma classe dos esforços em barras do edifício (TOL-BARRA-F-EDIF) |
| TOL-REACA-M-ELEM | Momento de reação em apoio engastado (momento, kN·m) | relativa com piso | 0,1 kN·m | 0,5 % | \|T\| | Por apoio; ELEM | Idem |
| TOL-REACA-M-EDIF | idem | relativa com piso | 2 kN·m | 5 % | \|T\| | Por apoio; EDIF | Idem |
| TOL-DESL-ELEM | Deslocamentos nodais em análise linear (comprimento, mm) | relativa à família com piso | 0,05 mm | 0,5 % | max\|T\|fam | Nós declarados; por caso; ELEM | Com malha e rigidez iguais, a diferença vem da formulação do elemento (deformação por cortante, trecho rígido) e da impressão. 0,5 % acusa erro de rigidez sem reprovar por formulação equivalente |
| TOL-DESL-EDIF | Deslocamentos horizontais por pavimento e verticais da grelha, em análise linear (comprimento, mm) | relativa à família com piso | 0,5 mm | 2 % | max\|T\|fam | Por pavimento/nó; por caso de vento ou vertical; EDIF | Soma de diferenças pequenas de rigidez em muitos elementos (trechos rígidos PC, diafragma PC-15, ligação viga-pilar). Os deslocamentos alimentam o γz: rtol menor que o da estabilidade, como manda a ordem da 19.2 |
| TOL-ROT-ELEM | Rotações nodais (angulo, rad) | relativa à família com piso | 1 × 10⁻⁵ rad | 0,5 % | max\|T\|fam | Nós; ELEM | Mesmo raciocínio dos deslocamentos; unidade diferente, id próprio |
| TOL-ROT-EDIF | idem | relativa à família com piso | 1 × 10⁻⁴ rad | 2 % | max\|T\|fam | Nós; EDIF | Idem |
| TOL-BARRA-F-ELEM | N, Vy, Vz em barras, por estação (força, kN) | relativa à família com piso | 0,1 kN | 0,5 % | max\|T\|fam | Barra, estação comum, componente, caso/combinação; ELEM | Em casos elementares a diferença esperada é só a de formulação e impressão |
| TOL-BARRA-F-EDIF | idem (vigas e pilares do pórtico, barras da grelha) | relativa à família com piso | 1 kN | 5 % | max\|T\|fam | Idem; EDIF | Esforços hiperestáticos dependem de rigidezes relativas (redutores PC-12 a PC-14, MULAXI, flexibilização) e da transferência de carga; mesmo compatibilizado, pequenas diferenças se somam. 5 % é proposta: acima disso a diferença muda armadura de forma visível |
| TOL-BARRA-M-ELEM | My, Mz, T em barras, por estação (momento, kN·m) | relativa à família com piso | 0,1 kN·m | 0,5 % | max\|T\|fam | Idem; ELEM | Idem; separado de força (19.2) |
| TOL-BARRA-M-EDIF | idem | relativa à família com piso | 1 kN·m | 5 % | max\|T\|fam | Idem; EDIF | Idem. Torção é muito sensível ao divisor de torção (PC); com divisor diferente é R2, não tolerância |
| TOL-LAJE-M-ELEM | Momento fletor por faixa/região de laje (momento por largura, kN·m/m) | relativa à família com piso | 0,1 kN·m/m | 2 % | max\|T\|fam | Faixa/região declarada; CT-05 e calibradores de laje; ELEM | Com a **mesma** discretização (mesma grelha ou mesma malha). Malha diferente: R9 e estudo de malha [F6] antes de qualquer valor |
| TOL-LAJE-M-EDIF | idem | relativa à família com piso | 0,5 kN·m/m | 10 % | max\|T\|fam | Faixa/região; EDIF | Discretização (PC-20), apoio sobre pilar e vigas flexíveis afetam a redistribuição; 10 % é a folga que a 19.2 coloca abaixo dos esforços em barras |
| TOL-LAJE-V-ELEM | Cortante por faixa de laje (força por comprimento, kN/m) | relativa à família com piso | 0,1 kN/m | 2 % | max\|T\|fam | Idem; ELEM | Idem; separado de momento |
| TOL-LAJE-V-EDIF | idem | relativa à família com piso | 0,5 kN/m | 10 % | max\|T\|fam | Idem; EDIF | Idem; picos junto a apoios fora (R9) |
| TOL-FREQ-ELEM | Frequências naturais (Hz) | relativa com piso | 0,001 Hz | 0,5 % | \|T\| | Por modo, pareado por forma modal; ELEM | f ∝ √(K/M): erro relativo de f é cerca de metade do de rigidez ou massa. Modos pareados por forma, não por número de ordem |
| TOL-FREQ-EDIF | idem | relativa com piso | 0,005 Hz | 2 % | \|T\| | Por modo; EDIF (CT-16) | Idem; massa por pavimento depende da combinação de massa adotada (R2) |

### 4.4 VAL-04 Estabilidade (só perfil 2014)

A grandeza comparada é o **acréscimo** δ = γz − 1 (ou M2/M1 − 1), não o γz: um γz de 1,10 com rtol
de 2 % aceitaria de 1,078 a 1,122, ou seja, ±22 % do efeito de segunda ordem (δ = 0,10). Escala = |δT|.

| Id | Grandeza (unid.) | Métrica | atol | rtol | Escala | Onde | Justificativa |
|---|---|---|---|---|---|---|---|
| TOL-GAMAZ-ELEM | δ = γz − 1 (adimensional) | relativa sobre δ com piso | 0,001 | 2 % | \|δT\| | Por direção de vento e combinação; ELEM (CT-11) | δ ≈ ΔM/M1 herda os erros de deslocamento (0,5 %) e de carga (0,2 %); 2 % dá folga para a ponderação da carga vertical (PC-74) já compatibilizada |
| TOL-GAMAZ-EDIF | idem | idem | 0,002 | 10 % | \|δT\| | Por direção e combinação; EDIF | Herda TOL-DESL-EDIF (2 %) e a carga vertical. Ex.: γz,T = 1,08 → limite 0,002 + 0,1 × 0,08 = 0,010. A classificação nos limites normativos segue R7 (decisão exata, com fronteira) |
| TOL-AMPLIF-ELEM | δ = M2/M1 − 1 no P-Delta (adimensional) | idem | 0,001 | 2 % | \|δT\| | Por pilar/pavimento e combinação; ELEM | Idem; separado do γz (PLANEJAMENTO 6.5: γz e P-Delta são métodos separados) |
| TOL-AMPLIF-EDIF | idem | idem | 0,002 | 10 % | \|δT\| | EDIF | Idem |
| TOL-FLECHA-ELS-ELEM | Flecha com fissuração e fluência (comprimento, mm) | relativa com piso | 0,5 mm | 5 % | \|T\| | Ponto declarado; ELEM (CT-13) | **Só com o mesmo método** (ex.: grelha não linear × grelha não linear; inércia equivalente × inércia equivalente). Métodos diferentes = comparação de idealizações (R2). Flecha elástica imediata usa TOL-DESL |
| TOL-FLECHA-ELS-EDIF | idem | relativa com piso | 1 mm | 15 % | \|T\| | Ponto de flecha máxima de cada vão declarado; EDIF | A rigidez fissurada depende da armadura adotada e do histórico de carga (etapas, PC); diferença pequena de armadura muda a inércia fissurada. Não está na lista de ordem da 19.2; o nível (VAL-04, VAL-05 ou VAL-03) também está em aberto (D-18 P3) |

### 4.5 VAL-05 Dimensionamento (só perfil 2014)

| Id | Grandeza (unid.) | Métrica | atol | rtol | Escala | Onde | Justificativa |
|---|---|---|---|---|---|---|---|
| TOL-AS-ISOL | Área de aço longitudinal **requerida** por seção (area_secao, cm²) | relativa com piso | 0,05 cm² | 2 % | \|T\| | Seção e combinação governante; ISOL | Mesmos esforços (os do TQS) e mesmos critérios: sobra o arredondamento intermediário (braço de alavanca, profundidade da LN, iterações de flexão oblíqua em pilares). Armadura mínima governando deve dar igual (R4) |
| TOL-AS-EDIF | idem | relativa com piso | 0,10 cm² | 10 % | \|T\| | Seção; EDIF | As é quase proporcional ao momento: herda os 5 % dos esforços e os 10 % das lajes; 10 % segue a ordem da 19.2 |
| TOL-ASM-ISOL | Área de aço requerida por metro: estribos (Asw/s) e lajes (cm²/m) | relativa com piso | 0,05 cm²/m | 2 % | \|T\| | Seção/faixa; ISOL | Idem |
| TOL-ASM-EDIF | idem | relativa com piso | 0,10 cm²/m | 10 % | \|T\| | Seção/faixa; EDIF | Idem |
| TOL-DECISAO | Decisões discretas: combinação/estado governante, atende/não atende, domínio, classificação, bitola e número de barras adotados com os mesmos critérios | **exata** | — | — | — | Qualquer nível | R7. Armadura **adotada** é comparada separada da requerida (19.2) |

### 4.6 VAL-06 Detalhamento (só perfil 2014)

| Id | Grandeza (unid.) | Métrica | atol | rtol | Escala | Onde | Justificativa |
|---|---|---|---|---|---|---|---|
| TOL-COMP-ISOL | Comprimento de barra, ancoragem, traspasse (comprimento_armadura, mm) | absoluta + relativa | max(10 mm, passo de arredondamento do TQS) | 0,5 % | \|T\| | Barra/posição; ISOL (mesma armadura adotada e mesmos critérios de ancoragem) | Com a mesma armadura e o mesmo critério, sobra o arredondamento de comprimento que o TQS aplica (passo a conferir, D-18 P4) |
| TOL-COMP-EDIF | idem | absoluta + relativa | max(50 mm, passo de arredondamento do TQS) | 10 % | \|T\| | Barra/posição; EDIF | Comprimento depende de As,calc/As,ef, da bitola adotada e da posição dos apoios; é o fim da cadeia, a mais folgada da ordem da 19.2 |

### 4.7 VAL-00 e VAL-07

- **VAL-00 Configuração**: não tem tolerância numérica. Versão, build, módulos, modelo IV/VI,
  critérios e PC-NN são conferidos por igualdade de texto (PROTOCOLO 6.5). Usa `TOL-DECISAO` quando
  precisar de referência no manifesto.
- **VAL-07 Documentação** (pranchas, escalas, cotas): **sem proposta nesta versão**. Fica para o
  gate de desenho (G03/G11A), depois do ADR do motor 2D. Não se usa id deste documento em VAL-07.

## 5. Tabela-resumo

Domínio: E = ELEM, D = EDIF, I = ISOL. "abs" = só absoluta; "rel+piso" = atol + rtol × escala.

| Id | Nível | Grandeza | Dom. | Métrica | atol | rtol | Escala |
|---|---|---|---|---|---|---|---|
| TOL-GEOM-COORD | VAL-01 | coordenadas, cotas, offsets | todos | abs | 1 mm | 0 | — |
| TOL-GEOM-AREA | VAL-01 | área de seção | todos | rel+piso | R4 | 0,1 % | \|T\| |
| TOL-GEOM-INERCIA | VAL-01 | inércia, torção | todos | rel+piso | R4 | 0,1 % (flexão); torção: ver nota da 4.1 | \|T\| |
| TOL-ACAO-F | VAL-02 | resultantes de carga | todos | rel+piso | 0,1 kN | 0,2 % | \|T\| |
| TOL-ACAO-M | VAL-02 | momentos das ações | todos | rel+piso | 0,5 kN·m | 0,2 % | \|T\| |
| TOL-VENTO-F | VAL-02 | vento por pavimento | todos | rel+piso | 0,1 kN | 0,5 % | \|T\| |
| TOL-REACG-F-ELEM | VAL-03 | Σ reações (força) | E | rel+piso | 0,1 kN | 0,1 % | \|T\| |
| TOL-REACG-F-EDIF | VAL-03 | Σ reações (força) | D | rel+piso | 1 kN | 0,5 % | \|T\| |
| TOL-REACG-M-ELEM | VAL-03 | Σ reações (momento) | E | rel+piso | 0,1 kN·m | 0,1 % | \|T\| |
| TOL-REACG-M-EDIF | VAL-03 | Σ reações (momento) | D | rel+piso | 1 kN·m | 0,5 % | \|T\| |
| TOL-REACA-F-ELEM | VAL-03 | reação por apoio (força) | E | rel+piso | 0,1 kN | 0,5 % | \|T\| |
| TOL-REACA-F-EDIF | VAL-03 | reação por apoio (força) | D | rel+piso | 2 kN | 5 % | \|T\| |
| TOL-REACA-M-ELEM | VAL-03 | reação por apoio (momento) | E | rel+piso | 0,1 kN·m | 0,5 % | \|T\| |
| TOL-REACA-M-EDIF | VAL-03 | reação por apoio (momento) | D | rel+piso | 2 kN·m | 5 % | \|T\| |
| TOL-DESL-ELEM | VAL-03 | deslocamentos lineares | E | rel+piso | 0,05 mm | 0,5 % | max fam |
| TOL-DESL-EDIF | VAL-03 | deslocamentos lineares | D | rel+piso | 0,5 mm | 2 % | max fam |
| TOL-ROT-ELEM | VAL-03 | rotações | E | rel+piso | 1e-5 rad | 0,5 % | max fam |
| TOL-ROT-EDIF | VAL-03 | rotações | D | rel+piso | 1e-4 rad | 2 % | max fam |
| TOL-BARRA-F-ELEM | VAL-03 | N, V em barras | E | rel+piso | 0,1 kN | 0,5 % | max fam |
| TOL-BARRA-F-EDIF | VAL-03 | N, V em barras | D | rel+piso | 1 kN | 5 % | max fam |
| TOL-BARRA-M-ELEM | VAL-03 | M, T em barras | E | rel+piso | 0,1 kN·m | 0,5 % | max fam |
| TOL-BARRA-M-EDIF | VAL-03 | M, T em barras | D | rel+piso | 1 kN·m | 5 % | max fam |
| TOL-LAJE-M-ELEM | VAL-03 | momento por faixa | E | rel+piso | 0,1 kN·m/m | 2 % | max fam |
| TOL-LAJE-M-EDIF | VAL-03 | momento por faixa | D | rel+piso | 0,5 kN·m/m | 10 % | max fam |
| TOL-LAJE-V-ELEM | VAL-03 | cortante por faixa | E | rel+piso | 0,1 kN/m | 2 % | max fam |
| TOL-LAJE-V-EDIF | VAL-03 | cortante por faixa | D | rel+piso | 0,5 kN/m | 10 % | max fam |
| TOL-FREQ-ELEM | VAL-03 | frequências | E | rel+piso | 0,001 Hz | 0,5 % | \|T\| |
| TOL-FREQ-EDIF | VAL-03 | frequências | D | rel+piso | 0,005 Hz | 2 % | \|T\| |
| TOL-GAMAZ-ELEM | VAL-04 | γz − 1 | E | rel+piso | 0,001 | 2 % | \|δT\| |
| TOL-GAMAZ-EDIF | VAL-04 | γz − 1 | D | rel+piso | 0,002 | 10 % | \|δT\| |
| TOL-AMPLIF-ELEM | VAL-04 | M2/M1 − 1 | E | rel+piso | 0,001 | 2 % | \|δT\| |
| TOL-AMPLIF-EDIF | VAL-04 | M2/M1 − 1 | D | rel+piso | 0,002 | 10 % | \|δT\| |
| TOL-FLECHA-ELS-ELEM | VAL-04 | flecha fissurada/fluência | E | rel+piso | 0,5 mm | 5 % | \|T\| |
| TOL-FLECHA-ELS-EDIF | VAL-04 | flecha fissurada/fluência | D | rel+piso | 1 mm | 15 % | \|T\| |
| TOL-AS-ISOL | VAL-05 | As requerida (seção) | I | rel+piso | 0,05 cm² | 2 % | \|T\| |
| TOL-AS-EDIF | VAL-05 | As requerida (seção) | D | rel+piso | 0,10 cm² | 10 % | \|T\| |
| TOL-ASM-ISOL | VAL-05 | As requerida por metro | I | rel+piso | 0,05 cm²/m | 2 % | \|T\| |
| TOL-ASM-EDIF | VAL-05 | As requerida por metro | D | rel+piso | 0,10 cm²/m | 10 % | \|T\| |
| TOL-DECISAO | todos | decisões discretas | todos | exata | — | — | — |
| TOL-COMP-ISOL | VAL-06 | comprimentos de barra | I | abs + rel | max(10 mm, passo) | 0,5 % | \|T\| |
| TOL-COMP-EDIF | VAL-06 | comprimentos de barra | D | abs + rel | max(50 mm, passo) | 10 % | \|T\| |

Em todos: atol efetivo nunca abaixo do piso de impressão (R4). 41 ids.

## 6. Quando uma comparação falha

1. **Não ajustar nada.** Tolerância, baseline e oráculo ficam como estão (CLAUDE.md, PLANEJAMENTO
   2.1). O caso fica bloqueado (PROTOCOLO 6.6, passo 4).
2. **Conferir as regras antes do número**: unidades, sinais, eixos, estação, base do valor (R1, R3);
   compatibilização e PC-NN (R2); resolução da listagem (R4).
3. **Classificar a divergência** numa das categorias da 19.2 (entrada, transformação, geração,
   carga, solver, extração, dimensionamento, detalhamento, versão/regras, referência incompleta),
   com responsável e estado.
4. **Reduzir a um caso mínimo** que reproduza a diferença (de preferência um calibrador CT-C, 19.4).
   Se o caso mínimo mostrar que o TQS usa uma idealização diferente, o caso original vira
   "comparação de idealizações" (nova revisão do manifesto), não "aprovado por tolerância".
5. **Erro do Estructo**: corrigir o código, com teste (oráculo independente), e repetir a comparação
   com a mesma tolerância.
6. **Diferença legítima** (o TQS faz diferente e o Estructo está certo pela norma ou pela
   idealização escolhida): justificativa escrita, revisada e **aceita pelo Eng. Rodrigo**, registrada
   no relatório; a tolerância não muda.
7. **Proposta de mudar a tolerância** só depois de esgotados 2 a 6, como item próprio em
   `DUVIDAS.md`, com a falha que a motivou, a justificativa técnica e o efeito em todos os casos já
   aceitos. Vale só após aprovação (ponto de validação) e não apaga o histórico (seção 8).

## 7. Conferência da ordem de exigência da 19.2

rtol, em ordem, por domínio ("—" = o domínio não tem id para a grandeza):

| Ordem da 19.2 | ELEM | EDIF | ISOL |
|---|---|---|---|
| Reações globais e somatórios | 0,1 % (ações: 0,2 %) | 0,5 % (ações: 0,2 %) | — |
| Deslocamentos | 0,5 % | 2 % | — |
| Esforços em barras (e reação por apoio) | 0,5 % | 5 % | — |
| Esforços em lajes por faixa | 2 % | 10 % | — |
| Indicadores de estabilidade (sobre γz − 1) | 2 % | 10 % | — |
| Área de aço requerida | — | 10 % | 2 % |
| Comprimentos de barra | — | 10 % | **0,5 % (inversão)** |

- **EDIF:** a ordem vale (não decrescente).
- **ELEM:** a ordem vale entre os ids `-ELEM`. Os ids de ações (TOL-ACAO-F/M, 0,2 %, comuns a todos os
  domínios) ficam um pouco mais folgados que TOL-REACG-ELEM (0,1 %) no mesmo degrau "somatórios":
  a soma de cargas depende da impressão da geometria e dos pesos, o somatório de reações de um caso
  elementar não. No EDIF ficam mais rígidos (0,2 % contra 0,5 %), porque não passam pelo solver nem
  pela soma de centenas de reações impressas.
- **ISOL: a ordem da 19.2 NÃO é seguida.** TOL-COMP-ISOL (0,5 %) é mais rígida que TOL-AS-ISOL
  (2 %). Justificativa da proposta: no ISOL o comprimento é calculado com a **mesma armadura adotada
  e os mesmos critérios de ancoragem** do TQS, por fórmula fechada (resta só o passo de
  arredondamento, que já entra no atol); a área requerida, mesmo com os esforços do TQS, passa por
  procedimentos iterativos (linha neutra, flexão oblíqua de pilares) em que as implementações
  diferem mais. Além disso, no ISOL cada etapa é comparada sem o erro herdado da análise, e a ordem
  da 19.2 foi lida como uma ordem de propagação de erro na cadeia completa.
- **Alternativa que respeita a ordem literal**, se o Eng. Rodrigo preferir: TOL-COMP-ISOL com rtol
  2 % (igual à TOL-AS-ISOL), mantendo o atol max(10 mm, passo). Pergunta D-18 P2. A ACAO-F (0,2 %) fica mais rígida
que a REACG-F-EDIF (0,5 %) porque é a soma direta da entrada, sem passar pelo solver nem pela
impressão de centenas de reações.

## 8. Histórico da tabela

| Versão | Data | O que mudou | Aprovado por |
|---|---|---|---|
| v1-proposta | 05/11/2026 | Proposta inicial do agente (E.7) | — (aguarda o Eng. Rodrigo) |

Cada mudança futura acrescenta uma linha; ids nunca são reaproveitados para outra grandeza. Id
retirado fica na tabela marcado "retirado em vN".

## 9. Pendências

- Aprovação do Eng. Rodrigo (por id ou em bloco) e respostas da D-18.
- Resolução de impressão das listagens do TQS V22 (D-18 P1): sem ela o piso R4 não pode ser
  calculado e nenhum caso pode ser aceito.
- `estructo.unidades.GRANDEZAS` não tem momento por largura (kN·m/m), área por metro (cm²/m) nem
  frequência (Hz): as grandezas TOL-LAJE-M, TOL-ASM e TOL-FREQ não podem ser declaradas no manifesto
  hoje (D-18 P5). Não alterado neste item.
- O manifesto não guarda a resolução impressa nem o domínio da grandeza; ficam na extração (E.9) e
  no roteiro (E.8) (D-18 P6).
- Comparador que aplique estas regras: item futuro, só depois da aprovação.
