# Blocos sobre estacas: análise do que existe e proposta do solver

Pedido do Eng. Rodrigo em 12/11/2026 (08h26, Cuiabá): um solver para os blocos de coroamento, rígidos e flexíveis;
analisar o que existe no FundaCalc, no Nokkentved e no SapataCalc; detalhamento em DXF com o SapataCalc como
referência e os DXFs de blocos que ele vai fornecer seguidos fielmente; visualizador do bloco isolado em 2D e 3D, com
as cargas da envoltória do edifício e os carregamentos do dimensionamento à vista; Nokkentved (ou método mais
avançado) para as reações máximas nas estacas; visualização e tratamento das bielas e tirantes; blocos com vários
pilares de qualquer formato; todas as verificações avançadas; análise por vários métodos para comparar resultados e
convergência.

Estado: **Proposta** (Q.0). Decisões de arquitetura no ADR-0010. Dúvidas D-200 a D-211.
Nada aqui reproduz texto de norma: só o número do item e um resumo próprio.

---

## 1. O que existe na família e no TQS

### 1.1 FundaCalc `blocos/` (o Nokkentved atual, versão 2.0.0)

É a única implementação de blocos sobre estacas da família, e cobre só as **reações**:

- método de Nokkentved: bloco rígido, estacas verticais, iguais e articuladas; R_i = N/n + b·u_i + c·v_i, com a
  forma geral para eixos não principais (Σuv ≠ 0), pilar excêntrico e transferência de Fx e Fy pela altura h;
- blocos de 1 e 2 estacas (e estacas alinhadas): só o momento que o estaqueamento absorve, com o aviso de
  travamento e o momento que sobra para as vigas de travamento;
- leitura do `ESFORCOS-ATUANTES.TXT` / `PORLID.TXT` do TQS por caso (vento em várias direções, desaprumo,
  empuxo), com a `Convencao` de sinais conferida contra a planilha do B21;
- combinações por **soma direta** do caso 1 com cada um dos outros, para carga admissível (NBR 6122), com fator de
  vento de 1,15 sobre a admissível (valor do código, ainda não conferido no item da norma: D-201);
- catálogo de arranjos de 1 a 24 estacas a 2,5·Ø com o contorno do bloco (`arranjos.py`), lote e memorial em PDF;
- tf, tf·m e m (sem kN); 16 testes, nenhum com exemplo de livro para 3 ou mais estacas.

**Não existe**: estaca inclinada, estacas de rigidez diferente, bloco flexível, vários pilares, pilar de qualquer
forma, bielas e tirantes, armadura, desenho e verificação estrutural do bloco.

### 1.2 Repositório `Nokkentved`

Versão anterior do mesmo código (fator de vento 1,0, interface Streamlit própria). Não é fonte, por decisão de
08/11/2026 (inventário E.1).

### 1.3 SapataCalc

Não trata estacas, mas tem as peças mais maduras para reaproveitar:

- **padrão de detalhamento e desenho** (`sapcalc/armacao.py`, `sapcalc/cad.py`): um único modelo de desenho em cm
  que sai na tela (SVG), no DXF (ezdxf, camadas, cotas, hachura) e no PDF; planta com uma barra de cada posição e a
  linha de distribuição "9 N1 C/13", cortes A-A e B-B com o magro, croquis "N1 φ10 C/13 C=133" junto de cada corte,
  tabela de aço e resumo; regras de pernas, arredondamento e barra maior que 12 m. É a referência pedida;
- **placa sobre molas por elementos finitos** (`sapcalc/plate.py`): elemento ACM de 12 GL, molas que só comprimem,
  carga do pilar distribuída pela pressão linear N/A + M·e/I preservando força e momento. Adapta-se ao bloco
  flexível trocando o solo pelas molas das estacas;
- **verificações da sapata rígida** (`sapcalc/structure.py`): seções S1 e S2 do CEB-70, tirante das bielas
  (NBR 6118, 22.6.3), Wood-Armer no modelo de placa, ancoragem, arranque e punção conjunta.

### 1.4 MuroCalc `bloco_estacas.py`

Base corrida do muro sobre estacas, por metro: classificação pela 22.7.1, Blévot com braço 0,85·d, bielas junto ao
pilar (nó CCC, fcd1) e junto à estaca (nó CCT, fcd3), aviso de θ fora de 45° a 55°, punção da estaca no bloco
flexível e estribos pelo modelo I. Serve de referência das fórmulas e das fontes, não da geometria geral.

### 1.5 CalcPunc e FundaCalc (raiz)

- CalcPunc: punção pela NBR 6118, seção 19.5, com contornos, bordas e furos. Motor para o pilar e a estaca no bloco
  flexível (22.7.4.2).
- FundaCalc `calculo.py` e `analise.py`: capacidade da estaca pelo SPT, recalque de Aoki & Lopes (1975) e estaca sob
  carga transversal (Winkler). São a origem natural das **molas das estacas** (axial e transversal).

### 1.6 O que o TQS faz (ajuda da instalação V22, `C:\TQSW\SUPORTE\FUNDAC`, só resumida)

Três modelos à escolha:

1. **Simplificado**: reações pelo método de Schiel e flexão na seção S1 como viga em balanço com as estacas à
   frente dela;
2. **Grelha** (sugerido para blocos flexíveis, um ou mais pilares, estacas em qualquer posição): grelha com os
   pilares (inclusive discretizados) sobre apoios elásticos, com a mola calculada pelo diâmetro, comprimento da
   estaca e SPT dos critérios; detalhamento em 2 a 4 faixas;
3. **Bielas e tirantes** (sugerido para blocos rígidos, um ou mais pilares, estacas em qualquer posição): modelo
   tridimensional de barras; de cada quarto do pilar saem bielas para as estacas dentro de um ângulo máximo de
   inclinação (34° por padrão), tirantes entre as cabeças das estacas (por padrão todas ligadas) e entre os pilares;
   as barras podem ser editadas; As = força de cálculo do tirante / fyd, majorada por critério por ser distribuída.

A instalação tem três edifícios de teste com blocos (`USUARIO\TESTE\CTTQS_BLOCOS.IEF`, `CTTQS_BlocosEPP.IEF`,
`CTTQS_BlocosUniPle.IEF`) e o exemplo de prancha `SUPORTE\NGE\DWGSAMPLES\Fun_4_4_Armacao_de_blocos.DWG`. As telas
de critérios (`EXEC\FUNDAC\DPS\BLOC*.DPS`) são cifradas e não serão abertas (CLAUDE.md); o levantamento dos
critérios será por prints das telas (Q.1).

### 1.7 O que a NBR 6118:2023 pede (itens, resumo próprio)

- 22.3: método de bielas e tirantes. Treliça isostática autoequilibrada com as reações já obtidas por análise
  linear ou não linear (22.3.1); inclinação das bielas com tangente entre 0,57 e 2 em relação ao eixo da armadura
  (cerca de 29,7° a 63,4°); resistências fcd1 = 0,85·αv2·fcd (bielas prismáticas, nós CCC), fcd2 = 0,60·αv2·fcd
  (bielas cortadas por mais de um tirante, nós CTT e TTT) e fcd3 = 0,72·αv2·fcd (um tirante, nós CCT) (22.3.2);
  As = FSd/fyd (22.3.3).
- 22.7.1: rígido ou flexível pelo critério das sapatas (22.6.1).
- 22.7.2.1: bloco rígido com tração concentrada nas linhas sobre as estacas, em faixas de 1,2·Ø, forças do pilar às
  estacas por bielas, sem ruína por tração diagonal. 22.7.2.2: bloco flexível pede análise completa, da
  distribuição nas estacas à punção.
- 22.7.3: aceitos modelos tridimensionais lineares ou não lineares e modelos biela-tirante tridimensionais;
  fendilhamento sob o pilar pela 21.2; interação solo-estrutura quando houver forças horizontais significativas ou
  forte assimetria.
- 22.7.4.1: mais de 85 % da armadura de flexão nas faixas das estacas, de face a face com ganchos e ancorada a partir
  da face interna das estacas; estaca tracionada ancorada no topo do bloco (figura 22.7) ou com estribos; malha de
  distribuição de 20 % da tração total em cada direção; suspensão se a distribuição passar de 25 % ou o espaçamento
  entre estacas passar de 3·h; altura suficiente para ancorar o arranque do pilar; armaduras laterais e superior
  obrigatórias com estacas numa única linha. 22.7.4.2: bloco flexível segue lajes e punção.
- A Emenda 1:2026 não foi encontrada alterando 22.3 e 22.7 na busca de texto; conferir na leitura do Q.1.

**Conclusão do inventário.** A família tem as reações do bloco rígido com estacas verticais (Nokkentved), um bom
padrão de desenho de fundação (SapataCalc), uma placa sobre molas adaptável (SapataCalc) e as fórmulas soltas de
Blévot e da punção (MuroCalc, CalcPunc). Falta tudo o que é do bloco em si: modelo geral, bielas e tirantes,
verificações, armaduras e desenho. É código novo, apoiado nessas peças.

---

## 2. Reações nas estacas: cinco métodos, um quadro comparativo

A mesma entrada (bloco, estacas, pilares, combinações) roda em qualquer dos métodos. O usuário escolhe o **método de
projeto**; os outros aparecem lado a lado para comparar.

| Código | Método | Quando vale | Origem |
|---|---|---|---|
| R1 | Nokkentved | Bloco rígido, estacas verticais iguais | FundaCalc `blocos/` (porta em kN, oráculo de livro) |
| R2 | Bloco rígido de 6 GL (Schiel generalizado) | Bloco rígido; estacas verticais ou **inclinadas**, de diâmetros e comprimentos diferentes; rigidez axial por estaca; opcionalmente rigidez transversal e cabeça engastada | Novo. Schiel (1957); Velloso & Lopes, *Fundações*, v. 2 (cap. de estaqueamentos) |
| R3 | Grelha sobre molas | Bloco flexível, vários pilares, qualquer forma (como o TQS) | Novo, sobre o kernel de barras do ADR-0009 (`analitico/solver/nucleo.py`) |
| R4 | Placa sobre molas | Bloco flexível, alternativa à grelha | SapataCalc `plate.py` (ACM, Kirchhoff) adaptado; elemento de placa espessa (Mindlin, MITC4) como passo seguinte |
| R5 | Sólido 3D elástico | Referência "mais completa" (22.7.3); blocos altos, vários pilares, estacas inclinadas | Novo: elementos sólidos próprios (hexaedro de 20 nós ou tetraedro de 10 nós), estacas como barras ou molas |

- **R2 contém R1**: com estacas verticais iguais, articuladas e sem rigidez transversal, R2 tem de dar o Nokkentved à
  precisão da máquina. Esse é o primeiro teste de consistência entre métodos.
- **Molas das estacas** (R2 a R5): rigidez axial por EA/L com ponta, ou pela curva de recalque de Aoki & Lopes do
  FundaCalc com o SPT do furo, e transversal pelo Winkler do FundaCalc. A regra do TQS (diâmetro, comprimento e
  SPT) é a referência de paridade (D-207).
- **Estaca sem tração** (opcional, R2 a R5): iteração retirando as estacas tracionadas quando a estaca não resiste à
  tração, como a mola só comprimida do `plate.py`.
- **Interação entre estacas** (fatores de Poulos & Davis) fica para uma etapa posterior: muda as molas, não o
  método.
- **Convergência**: R3, R4 e R5 rodam em duas ou três malhas (h, h/2, h/4) com extrapolação de Richardson; o quadro
  mostra a reação de cada estaca por método, a diferença para o método de projeto e a ordem de convergência
  observada. Diferença acima da tolerância (a aprovar) gera aviso no "Por quê?": por exemplo, bloco classificado
  como rígido em que R5 redistribui mais de x % em relação a R2.

---

## 3. Bielas e tirantes: o modelo 3D gerado, editável e conferido por outros caminhos

| Código | Método | Papel |
|---|---|---|
| B1 | Blévot e Frémy (1967), fórmulas fechadas para 2, 3, 4 estacas (5 e 6 por analogia) | Conferência clássica e oráculo de livro |
| B2 | CEB-70 (seções S1 e S2) | Conferência por flexão e cortante; é o "simplificado" do TQS |
| B3 | **Treliça espacial gerada** (método de projeto do bloco rígido) | Qualquer forma, vários pilares, estacas inclinadas |
| B4 | Integração de tensões do sólido R5 | Força em cada faixa de tirante e campo de compressão das bielas, para comparar com B3 |
| B5 | Otimização topológica (SIMP) sobre a malha do R5 | Mostra o caminho de carga e sugere a topologia do B3 em geometrias incomuns |

### 3.1 Como o B3 monta a treliça

1. **Carga do pilar em sub-regiões.** A seção do pilar (polígono qualquer, girado) recebe a distribuição linear de
   tensões de N, Mx e My (flexão composta elástica, como a carga do pilar no `plate.py`). A seção é repartida em
   sub-regiões (quartos, como o TQS, ou faixas por estaca) e cada uma vira um nó superior com a sua resultante. Parte
   tracionada da seção vira força de arranque, ancorada no bloco e levada ao tirante superior ou vertical. Pilar
   parede ou núcleo é discretizado em trechos (D-204).
2. **Nós.** Nó superior no topo do bloco, sob a sub-região do pilar; nó inferior no eixo da estaca, na altura da
   armadura (d'). Braço z = d (Blévot) ou 0,85·d (Montoya); vale o menor dos dois enquanto a D-202 não for decidida.
3. **Bielas.** Cada nó superior liga-se às estacas cuja biela fica dentro da faixa de inclinação admissível
   (22.3.1; o ângulo padrão do TQS é critério de paridade, D-200).
4. **Tirantes.** Inferiores entre as cabeças das estacas (por padrão todas as ligações do contorno e as diagonais que
   a triangulação pede); superiores entre pilares quando há mais de um; verticais nas estacas tracionadas (figura
   22.7). O usuário edita, liga e desliga barras, como no TQS.
5. **Solução.** A treliça costuma ser hiperestática. Dois caminhos, comparados:
   - **elástico**: barras de treliça com EA de biela (concreto) e de tirante (aço estimado), no kernel do ADR-0009;
   - **mínimo volume de aço**: programação linear (scipy `linprog`, HiGHS, licença MIT) que acha as forças em
     equilíbrio com o menor Σ |F_tirante|·L, respeitando a capacidade das bielas (método de caminho de carga,
     Schlaich, Schäfer & Jennewein, 1987).
   As reações nas estacas que entram na treliça vêm do método de reações escolhido (22.3.1 pede reações obtidas
   antes).
6. **Verificação.**
   - bielas: tensão na seção junto ao pilar e junto à estaca (área do pilar ou da sub-região e área da estaca,
     ou a área ampliada de Fusco, D-203), contra fcd1, fcd2 ou fcd3 conforme o tipo do nó (CCC, CCT, CTT);
   - ângulos das bielas (22.3.1) e aviso fora de 45° a 55° quando o método for o de Blévot;
   - tirantes: As = FSd/fyd (22.3.3), com a majoração de critério para armadura distribuída (como o TQS), faixas de
     1,2·Ø (22.7.2.1) e a regra dos 85 % (22.7.4.1.1);
   - ancoragem do tirante a partir da face interna da estaca, com gancho (22.7.4.1.1, 9.4).

### 3.2 Comparação e convergência

- Em bloco de 4 estacas simétrico com um pilar quadrado, **B1 e B3 têm de coincidir** (Blévot é uma treliça).
- Em bloco rígido, a força do tirante do B3 contra a integral do B4 em malhas cada vez mais finas dá a medida de
  quanto a treliça escolhida representa o campo de tensões; a diferença sai no quadro.
- O B5 roda sob demanda (é caro) e serve para olhar, não para dimensionar.

---

## 4. Verificações (todas com item da norma, combinação crítica e "Por quê?")

Geotécnicas, com as combinações características da NBR 6122 (D-205):

- G1 carga admissível de compressão por estaca e combinação, com o fator de vento só depois da D-201;
- G2 tração na estaca, contra a admissível à tração ou como "não admite";
- G3 efeito de grupo (Converse-Labarre do FundaCalc) como aviso;
- G4 força horizontal e momento na cabeça da estaca (R2 a R5), passados ao dimensionamento da estaca (FundaCalc
  `armadura.py`).

Estruturais (ELU, NBR 6118 e NBR 8681):

- E1 classificação rígido ou flexível em cada direção e, com vários pilares, por estaca (22.7.1 com 22.6.1; D-211);
- E2 bielas junto ao pilar e junto à estaca, e regiões nodais (22.3.2);
- E3 inclinação das bielas (22.3.1);
- E4 tirantes principais, faixas e 85 % (22.3.3, 22.7.2.1, 22.7.4.1.1);
- E5 ancoragem dos tirantes sobre as estacas (22.7.4.1.1, 9.4);
- E6 malha de distribuição de 20 % (22.7.4.1.2) e suspensão (22.7.4.1.3);
- E7 armaduras laterais e superior (22.7.4.1.5), e a superior calculada quando houver tirante superior;
- E8 ancoragem do arranque do pilar na altura do bloco, tração e compressão (22.7.4.1.4, 9.4): costuma definir h;
- E9 pressão de contato e fendilhamento sob o pilar (21.2, pedido explícito da 22.7.3);
- E10 estaca tracionada: ancoragem da armadura da estaca no topo do bloco (figura 22.7);
- E11 cortante na seção S2 (CEB-70) como conferência no bloco rígido;
- E12 bloco flexível: flexão por faixas (Wood-Armer na placa), cortante e punção do pilar e das estacas, inclusive
  estaca de canto e junto à borda (22.7.4.2, 19.4, 19.5; motor do CalcPunc);
- E13 geometria mínima: espaçamento entre estacas, distância à borda, embutimento da estaca, altura mínima;
- E14 travamento nos blocos de 1 e 2 estacas e nas estacas alinhadas (momento que sobra para as vigas, D-210).

Serviço:

- S1 abertura de fissuras no tirante (17.3.3), com a tensão no aço das combinações frequentes.

---

## 5. Vários pilares e formas quaisquer

- Bloco com contorno poligonal qualquer (envoltória convexa automática do catálogo ou desenhado), altura constante
  (topo inclinado e chanfros depois).
- Estacas de diâmetros, comprimentos e inclinações diferentes no mesmo bloco, cada uma com a sua mola e a sua
  admissível.
- Pilares de qualquer seção (o Estructo já tem pilar poligonal), girados, quantos forem, inclusive pilar parede e
  núcleo discretizados em trechos.
- Os métodos R2 a R5 e o B3 tratam isso direto; o R1 e o B1 recusam a geometria fora do seu domínio com a razão
  escrita (nunca extrapolam em silêncio).
- Blocos de divisa com viga alavanca e blocos sobre tubulão ficam para depois, sobre o mesmo motor.

---

## 6. Cargas: da envoltória do edifício ao dimensionamento, à vista

- Origem das cargas, sempre identificada: **digitadas**, **importadas do TQS** (o leitor do `ESFORCOS-ATUANTES.TXT`
  do FundaCalc, com a `Convencao`) ou **do processamento do Estructo** (depois do G04 e do G07, pela frente de
  pilares e da análise).
- Esforços por pilar no topo do bloco, por caso de carregamento: N, Vx, Vy, Mx, My e T, simultâneos, no sistema
  global.
- Combinações geradas pelo motor de combinações do edifício: ELU (NBR 8681) para o concreto, características para a
  geotecnia (NBR 6122), frequentes e quase permanentes para fissuração. Peso próprio do bloco e do solo sobre ele
  entram como casos próprios, favoráveis ou desfavoráveis (D-206).
- A tela mostra a tabela de todas as combinações, a envoltória por estaca e, em cada verificação, a combinação que
  governa e as parcelas (N/n, Mx, My, Fx·h, peso próprio). Nada aparece sem dizer de onde veio.

---

## 7. Visualizador do bloco isolado (2D e 3D)

- **Planta 2D**: contorno, estacas numeradas com a reação e a cor do aproveitamento, pilares com o rótulo e as
  cargas, faixas dos tirantes, cotas; troca de combinação ou envoltória.
- **Cortes 2D** gerados por qualquer linha, com as bielas e os tirantes no plano.
- **3D** (renderer do ADR-0005): bloco transparente, estacas, pilares, **bielas e tirantes em cores pelo esforço e
  pelo aproveitamento**, nós com o tipo (CCC, CCT, CTT), seleção de barra com o "Por quê?", edição da topologia do
  B3; no R5, cortes do campo de tensões e trajetórias principais; no B5, a densidade da otimização.
- **Painéis**: carregamentos (seção 6), quadro comparativo de métodos e convergência (seções 2 e 3), lista de
  verificações com situação e item da norma, armaduras resultantes.
- Tudo no domínio sem Qt; a tela só desenha o que o resultado traz (CLAUDE.md, separação domínio e interface).

---

## 8. Detalhamento e DXF

- Posições do bloco: tirantes principais nas faixas (barra em U com ganchos de face a face), malha de distribuição
  inferior, armadura superior, laterais (estribos horizontais ou pele), suspensão, estribos verticais do bloco
  flexível, arranques do pilar com a espera, ancoragem das estacas tracionadas e armadura de montagem.
- Desenho no padrão do SapataCalc (planta com uma barra de cada posição e a linha de distribuição, cortes,
  croquis com comprimentos, tabela de aço e resumo), ajustado com fidelidade aos **DXFs de blocos do escritório**
  (a receber, D-209) e conferido com o exemplo de prancha do TQS (`Fun_4_4_Armacao_de_blocos.DWG`).
- Construído com as peças da Fase P (núcleo 2D, ferro inteligente, tabela, 3D, DXF) e camadas pelo `LAYERST.DAT` de
  armaduras. Editável, com reconciliação depois de novo cálculo (11.3).

---

## 9. Contrato de dados (resumo; o formal entra no Q.2)

Entrada (`BlocoEntrada`, versionado, kN, m, kPa, MPa, graus):

- bloco: id, contorno em planta, cota do topo, altura, materiais (fck, fyk, Es), cobrimentos e CAA, magro;
- estacas: id, posição, seção (circular Ø ou poligonal), inclinação (azimute e ângulo com a vertical), cota de
  arrasamento, embutimento, rigidez axial e transversal ou a origem delas (SPT, comprimento), admissíveis à
  compressão e à tração, armadura de topo existente;
- pilares: id, polígono local, rotação, ponto de inserção, armadura de arranque (bitolas, posição, gancho);
- casos de carga por pilar (N, Vx, Vy, Mx, My, T) com origem e convenção; combinações por estado limite;
- critérios: método de reações, método de bielas, faixa de ângulos, braço z, molas, tolerâncias de comparação.

Resultado (`BlocoResultado`):

- por método de reação: reação axial, transversal e momento na cabeça de cada estaca por combinação, e envoltórias;
- modelo de bielas e tirantes: nós (posição, tipo), barras (biela ou tirante, força, tensão, área, limite,
  aproveitamento) por combinação crítica;
- verificações: código (G1…E14, S1), item da norma, valor, limite, combinação, situação, texto do "Por quê?";
- armaduras requeridas por tirante e faixa, e complementares;
- comparação: quadro método × estaca, diferenças, ordem de convergência.

A frente de pilares (outra thread) entrega os esforços na base por combinação e a armadura de arranque; o detalhe
desse ponto comum se fecha com ela.

---

## 10. Oráculos e validação

- **Livros** (edição e página no teste; D-208): Blévot e Frémy (1967) e os exemplos resolvidos de blocos de 2, 3 e
  4 estacas na literatura brasileira (Alonso, *Exercícios de fundações*; Bastos, *Blocos de fundação*, UNESP;
  Campos, *Fundações: dimensionamento geotécnico e estrutural*); Velloso & Lopes v. 2 para Schiel e estacas
  inclinadas; Fusco, *Técnica de armar as estruturas de concreto*; Schlaich et al. (1987) e fib Bulletin 61 para
  bielas e tirantes gerais; CEB, Boletim 73 (1970).
- **Consistência entre métodos**: R2 = R1 nas hipóteses do R1; B3 = B1 no bloco simétrico; R5 → R2 quando E do
  bloco cresce; convergência de malha com ordem medida.
- **Elementos finitos próprios**: patch test e soluções analíticas (viga, placa de Navier, cubo sob compressão) antes
  de qualquer bloco.
- **TQS**: os três edifícios de teste com blocos da instalação V22, processados pelo Eng. Rodrigo, com tolerâncias
  aprovadas antes; baselines no repositório privado.

---

## 11. Fases (ROADMAP, Fase Q; gate G10B)

| Item | Conteúdo |
|---|---|
| Q.0 | [validação] Aceite desta proposta, do ADR-0010 e das D-200 a D-211 |
| Q.1 | Referências: critérios de blocos do TQS (prints), DXFs de blocos do escritório, prancha de exemplo do TQS, livros com página; especificação de desenho de blocos |
| Q.2 | Domínio e contrato (`estructo/fundacoes/blocos/`): bloco, estacas, pilares, casos; arquivo de projeto e comandos |
| Q.3 | Reações: Q.3a R1, Q.3b R2, Q.3c R3, Q.3d R4, Q.3e R5, Q.3f quadro comparativo e convergência |
| Q.4 | Cargas: digitadas, importadas do TQS, combinações transparentes; envoltória do edifício depois do G04/G07 |
| Q.5 | Bielas e tirantes: Q.5a B1, Q.5b B2, Q.5c B3 com um pilar, Q.5d vários pilares e formas quaisquer, Q.5e edição da treliça, Q.5f nós e ancoragens, Q.5g B4 e B5 |
| Q.6 | Verificações complementares (E5 a E14, G1 a G4, S1) |
| Q.7 | Bloco flexível: flexão, cortante e punção |
| Q.8 | Visualizador 2D e 3D do bloco isolado com os painéis |
| Q.9 | Solução de barras e DXF fiel ao escritório |
| Q.10 | Memorial do bloco |
| Q.11 | [validação] Aceite do G10B: livros e edifícios de teste do TQS |

Ordem recomendada: **bloco rígido completo primeiro** (Q.2, Q.3a, Q.3b, Q.4, Q.5a a Q.5c, Q.6 e uma primeira tela do
Q.8), porque é o caso da maioria dos blocos e já dá reações, bielas, tirantes e verificações à vista; depois os
métodos de comparação (R3 a R5, B4, B5), o bloco flexível, vários pilares e o detalhamento, este último quando a
Fase P tiver a tabela e o DXF prontos e os DXFs do escritório chegarem.
