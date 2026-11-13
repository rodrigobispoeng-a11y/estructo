# Estudo da D-247: blocos baixos, bloco de 5 estacas e blocos flexíveis

Data: 13/11/2026. Pedido do Eng. Rodrigo (via coordenador): analisar a D-247 com calma, antes de decidir como tratar
os blocos flexíveis. Este documento **não muda o cálculo**. A hipótese em vigor continua: o bloco cuja treliça não
fecha é recusado com o motivo. Todos os números abaixo foram rodados no código atual (`bielas.calcular`) ou num
protótipo fora do repositório. O protótipo só existe para medir as opções e não entra no código sem decisão.

Normas citadas por item, sem transcrever texto (NBR 6118:2023: 22.3.1, 22.6.1, 22.7.1 a 22.7.4, 21.2, 19.4 e 19.5).

## 1. Resumo para decidir

1. **O problema não é de bloco flexível.** Todos os blocos que falharam são **rígidos** pela 22.7.1 com a 22.6.1.
   O critério de rigidez (h ≥ (a − ap)/3) e a faixa de ângulos das bielas (0,57 ≤ tg θ ≤ 2, 22.3.1) são condições
   diferentes. Um bloco pode ser rígido e mesmo assim não ter bielas dentro da faixa. A altura automática de hoje
   (D-211) só garante a primeira condição.
2. **A causa nos blocos baixos é geométrica.** Num bloco baixo, a biela de um quarto do pilar até a estaca do outro
   lado fica abaixo de tg 0,57 e sai do modelo. Cada quarto passa a falar só com as estacas do seu lado. Com
   momento, a carga dos quartos de um lado deixa de bater com a reação das estacas desse lado. A diferença teria de
   passar pela região nodal, que só tem barras horizontais, e a treliça vira mecanismo.
3. **A causa no bloco de 5 estacas é de modelo.** A estaca sob o pilar tem tg θ ≈ 6 (> 2), fica sem biela e é ligada
   a um único nó do pilar, o mais próximo. Com momento, esse nó pode ter menos carga que a reação da estaca, e o
   equilíbrio fica impossível só com bielas comprimidas.
4. **Recomendo**, nesta ordem:
   - (a) tratar a estaca sob o pilar como **carga direta**, ligada a todos os nós do pilar e verificada como
     compressão localizada, não como biela da 22.3.1. No protótipo, isso resolveu todos os casos de 5 estacas com
     momento até 50 kN·m, em todas as alturas;
   - (b) a altura automática passa a ser a maior entre a D-211 e uma **altura pelo ângulo das bielas**, calculada em
     forma fechada, sem resolver a treliça. O ângulo alvo fica nos critérios (padrão 0,57 da norma; o escritório
     pode preferir 34° como o TQS ou 45° como Blévot);
   - (c) o bloco rígido que ainda assim não fecha continua **recusado**, com o aviso na Central de avisos (não
     bloqueia o processamento). Uma alternativa para depois é aceitar a redistribuição de carga entre os quartos
     do pilar (limite inferior da plasticidade), mas ela pede uma decisão sua;
   - (d) o **bloco flexível** ganha um caminho próprio: placa espessa (MITC4, o mesmo elemento da casca do
     ADR-0012) sobre as molas das estacas, com flexão por faixas, cortante e punção do pilar e das estacas
     (22.7.2.2 e 22.7.4.2; 19.5 com o motor do CalcPunc). A grelha sobre molas (R3) entra como comparação e para
     paridade com o TQS.
5. As perguntas para você estão na seção 9.

## 2. Casos medidos

Bloco quadrado de 1,90 × 1,90 m, 4 estacas Ø 40 cm nos cantos (eixos em ±0,60 m, espaçamento 1,20 m = 3·Ø),
fck 25 MPa, d' = 0,062 m e β = 0,85 (D-202). Combinação ELU com N = 1000 kN e um dos esforços: Mx = 50 kN·m,
My = 50 kN·m ou Vx = 30 kN. "OK" significa que a treliça B3 resolveu; "x", que foi recusada.

| Pilar (cm) | Esforço | 0,60 | 0,65 | 0,70 | 0,75 | 0,80 | Altura D-211 |
|---|---|---|---|---|---|---|---|
| 30 × 30 | N, My, Mx, Vx | OK | OK | OK | OK | OK | 0,55 |
| 20 × 40 | My ou Vx | x | OK | OK | OK | OK | 0,60 |
| 20 × 40 | Mx | x | x | OK | OK | OK | 0,60 |
| 40 × 20 | My ou Vx | x | x | OK | OK | OK | 0,60 |
| 60 × 40 | My ou Vx | x | x | OK | OK | OK | 0,50 |
| 20 × 80 | Mx | x | x | x | OK | OK | 0,60 |
| 80 × 20 | My ou Vx | x | x | x | OK | OK | 0,60 |
| qualquer | só N | OK | OK | OK | OK | OK | |

Quando a direção do momento coincide com a dimensão longa do pilar, os quartos ficam afastados entre si e a falha
aparece. Na outra direção, o pilar 20 × 80 com My resolve em todas as alturas.

**Bloco de 5 estacas** (as 4 acima mais uma no centro, sob o pilar 30 × 30):

| Esforço | 0,60 a 1,40 m |
|---|---|
| só N | OK em todas |
| My = 10 kN·m | OK em todas |
| My = 50 kN·m ou Mx = 50 kN·m | x em todas ("sem solução só com bielas comprimidas") |
| Vx = 30 kN | OK em todas |

> Correção à D-247: lá está escrito que, só com N, o bloco de 5 estacas resolvia a partir de 1,00 m. Nesta varredura
> (estacas a ±0,60 m), ele resolve já com 0,60 m. A falha com momento se confirma em todas as alturas.

### 2.1 Por que o bloco baixo falha (pilar 20 × 80, Mx = 50 kN·m, h = 0,60 m)

| Nó do pilar | Carga (kN) | tg θ até E1 | E2 | E3 | E4 |
|---|---|---|---|---|---|
| P1.1 (y = −0,21) | 297 | **0,60** | **0,68** | 0,47 | 0,44 |
| P1.2 (y = −0,21) | 297 | **0,68** | **0,60** | 0,44 | 0,47 |
| P1.3 (y = +0,19) | 203 | 0,45 | 0,48 | **0,66** | **0,59** |
| P1.4 (y = +0,19) | 203 | 0,48 | 0,45 | **0,59** | **0,66** |

Reações (Nökkentved/R2): E1 = E2 = 271 kN, E3 = E4 = 229 kN. Em negrito, as bielas dentro da faixa.

- Os nós P1.1 e P1.2 somam 594 kN e só alcançam E1 e E2, que somam 542 kN.
- A diferença de 52 kN não tem caminho vertical. A treliça acusa mecanismo (resíduo de 61 kN).
- Com h = 0,75 m, as bielas cruzadas entram na faixa (tg de 0,56 a 0,61) e a treliça fecha.

### 2.2 Por que o bloco de 5 estacas falha (My = 50 kN·m, h = 0,80 m)

- Nós do pilar: 83, 250, 250 e 417 kN.
- Reações: cantos com 179 e 221 kN; estaca central com 200 kN.
- A estaca central tem tg θ ≈ 6 até qualquer nó, fora da faixa. Pela regra atual ela é ligada ao nó mais próximo,
  que aqui é o de 83 kN. Esse nó não consegue entregar 200 kN só com bielas comprimidas.
- Com My = 10 kN·m, o nó mais próximo tem 217 kN, mais que os 200 kN da estaca, e a treliça fecha. A falha depende de qual nó fica mais perto, o
  que é frágil.

## 3. Rígido ou flexível (22.7.1 com 22.6.1) e o que isso não garante

- A 22.7.1 classifica o bloco pelo critério das sapatas: rígido se h ≥ (a − ap)/3 em cada direção. Com vários
  pilares ou pilar fora do centro, a D-211 adotou também o critério por estaca, h ≥ 2c/3, com c a distância do eixo
  da estaca à face do pilar mais próximo, e vale o maior.
- Bloco rígido: a 22.7.2.1 descreve o caminho por bielas até as estacas e tirantes sobre elas. O modelo é a treliça
  da 22.3 e da 22.7.3, com bielas na faixa da 22.3.1.
- Bloco flexível: a 22.7.2.2 pede uma análise mais completa, da distribuição das cargas nas estacas até a punção, e
  a 22.7.4.2 manda detalhar como laje, com punção.
- **A lacuna.** Nada na 22.7.1 garante que o bloco rígido tenha bielas dentro de 0,57 ≤ tg θ ≤ 2. Para 4 estacas a
  1,20 m e pilar 30 × 30:
  - rigidez (D-211): 0,55 m;
  - treliça fechando nos casos medidos: 0,60 a 0,75 m;
  - todas as bielas dos quartos a todas as estacas dentro de tg 0,57: 0,75 m;
  - Blévot com 45° (literatura clássica, faixa de 45° a 55°): cerca de 1,20 m.

  A altura mínima do D-211 fica abaixo do que o modelo de bielas precisa, e o lançamento automático cai justamente
  nessa faixa.

## 4. Altura automática considerando o ângulo das bielas (pergunta 1 da D-247)

| Opção | Como | Custo | Prós | Contras |
|---|---|---|---|---|
| A1. Manter só a D-211 | Como hoje | nenhum | Simples | Lança bloco que a treliça recusa logo depois |
| A2. Resolver a treliça no lançamento | Sobe h de 5 em 5 cm até fechar | De 0 s (1 pilar) a ~36 s (2 pilares, 6 estacas, medido no Q.8b1); o bloco de 5 estacas nunca fecha | Altura mínima exata para os esforços daquele momento | Lento; depende dos esforços, que mudam a cada processamento; não fecha no caso de 5 estacas |
| A3. **Forma fechada pelo ângulo** | h ≥ d' + tg_alvo · D_max / β, com D_max a maior distância em planta entre um quarto do pilar e uma estaca comprimida | instantâneo | Não depende dos esforços; garante todas as bielas na faixa, e com isso a treliça tem caminho para qualquer momento (prova na nota abaixo) | Um pouco conservadora (0,75 m contra 0,65 a 0,75 m reais no exemplo); pode crescer muito em blocos grandes, com vários pilares |
| A4. A3 por pilar | O mesmo, mas cada pilar só precisa alcançar as estacas da sua área de influência | instantâneo | Menos conservadora em blocos longos de vários pilares | Precisa definir a área de influência (Voronoi ou Nökkentved por pilar) |

> Nota: se cada nó do pilar alcança todas as estacas comprimidas, a parte vertical é um problema de transporte com
> origens e destinos positivos, que sempre tem solução com bielas comprimidas. A parte horizontal, nos casos medidos, fecha pelos
> tirantes e pela região nodal. Por isso a A3 elimina a falha do item 2.1.

Alturas pela A3 nos casos do item 2 (tg_alvo 0,57, β = 0,85, d' = 0,062 m), arredondadas para cima de 5 em 5 cm:

| Pilar (cm) | D-211 | A3 com tg 0,57 | A3 com 45° (tg 1) | Treliça fecha a partir de |
|---|---|---|---|---|
| 30 × 30 | 0,55 | 0,75 | 1,20 | 0,60 |
| 20 × 40 ou 40 × 20 | 0,60 | 0,75 | 1,20 | 0,65 a 0,70 |
| 60 × 40 | 0,50 | 0,80 | 1,30 | 0,70 |
| 20 × 80 ou 80 × 20 | 0,60 | 0,80 | 1,30 | 0,75 |

**Recomendação:**
- adotar a A3 com o ângulo alvo nos critérios. O padrão é tg 0,57, que é o limite da norma; o escritório pode
  escolher 34° (padrão do TQS) ou 45° (Blévot);
- a altura automática fica sendo a maior entre a D-211, a A3 e a ancoragem do arranque do pilar (E8 da proposta);
- a treliça continua sendo resolvida no cálculo, não no lançamento. Se ainda assim recusar, o aviso vai para a
  Central de avisos.

## 5. Estaca sob o pilar (pergunta 2 da D-247)

O que dizem as fontes:
- CRSI, *Design Guide for Pile Caps* (2015), cap. 5: uma estaca diretamente sob o pilar não cisalha o bloco. Ela
  funciona como **continuação do pilar** e leva só a sua parcela da carga. Nos exemplos de 5 estacas (8.3 e 8.6), a
  estaca central fica fora das verificações de cortante.
- Pela NBR 6118, a faixa da 22.3.1 vale para bielas inclinadas entre nós. A carga que desce quase na vertical do
  pilar para a estaca é transferência direta de compressão. Ela é verificada como região nodal ou pressão de contato
  (22.3.2; 21.2 pede o fendilhamento sob o pilar), não como biela inclinada.

| Opção | Como | Resultado no protótipo |
|---|---|---|
| C1. Como hoje | Estaca central ligada ao nó mais próximo | Falha com My = 50 kN·m em qualquer altura |
| C2. **Carga direta de todos os nós** | Estaca cuja projeção cai na seção do pilar (ou com tg θ > 2 até todos os nós) recebe uma barra de cada nó do pilar, marcada "carga direta", fora da verificação de ângulo; tensão verificada no nó com fcd1 e na pressão de contato (21.2) | Resolve My de 0 a 50 kN·m em 0,60, 0,80 e 1,00 m. Com My = 100 kN·m: falha em 0,60, resolve em 0,80 e 1,00 |
| C3. Descontar a estaca antes | A reação da estaca central sai direto do pilar; a treliça só leva o resto às outras estacas | Equivalente à C2 em equilíbrio, mas fixa a quanto de carga cada nó entrega à estaca; menos geral com vários pilares |
| C4. Ligar ao nó com mais carga | Troca "mais próximo" por "mais carregado" | Remendo: falha quando a reação passa da carga de um nó |

Tirante máximo no bloco de 5 estacas, só N = 1000 kN, para dar ordem de grandeza:

| h (m) | C1 (hoje) | C2 | 4 estacas, sem a central |
|---|---|---|---|
| 0,60 | 157 | 141 | 301 |
| 0,80 | 115 | 103 | 219 |
| 1,00 | 90 | 81 | 173 |

A C2 dá tirantes cerca de 10 % menores que a C1, porque reparte a carga direta entre os quatro quartos em vez de
concentrá-la num só. **Recomendação: C2**, com a verificação de compressão localizada (CCC com fcd1 e 21.2). É a
única que segue o comportamento descrito pelo CRSI sem depender de qual nó fica mais perto.

## 6. Bloco rígido que ainda não fecha

Mesmo com a A3, um usuário pode fixar uma altura menor, e blocos de vários pilares podem não fechar.

- B1. **Recusar com o motivo** (hoje). O aviso vai para a Central e não bloqueia o processamento, pela regra geral
  de 13/11. Conservador e honesto.
- B2. **Redistribuição entre os quartos do pilar.** As cargas dos nós do pilar viram incógnitas, com N, Mx e My
  fixos e a tensão de cada sub-região limitada a fcd1. É o limite inferior da plasticidade (Schlaich, Schäfer e
  Jennewein, 1987) e dá mais casos resolvidos. Muda a hipótese da distribuição linear no pilar (D-204 e D-244) e por
  isso pede a sua decisão.
- B3. **Cair para o B2 da proposta (CEB-70, seções S1 e S2)**, que é o "simplificado" do TQS. É um método
  seccional, sem ângulo de biela. Dá armadura, mas não segue o modelo de bielas que a 22.7.3 aceita para o bloco
  rígido.

**Recomendação:** B1 agora. B2 como estudo separado, depois do G10B, se os blocos de vários pilares do escritório
recusarem muito.

## 7. Bloco flexível (22.7.2.2 e 22.7.4.2)

Em uso, o bloco flexível aparece em radier estaqueado, bloco de muitas estacas com vários pilares e bloco longo sob
pilar-parede. O que o modelo precisa entregar, pela norma:

- distribuição das cargas nas estacas com a flexibilidade do bloco (a hipótese do bloco rígido deixa de valer);
- flexão por faixas, com armadura distribuída como em laje;
- cortante (19.4);
- punção do pilar e das estacas, inclusive de canto e junto à borda (19.5).

| Opção | Base no Estructo | Prós | Contras |
|---|---|---|---|
| F1. **Placa espessa sobre molas** (R4) | MITC4, o elemento de flexão da casca do ADR-0012, já aprovado e no kernel; molas das estacas pela D-207 | Mindlin, vale para placas espessas; momentos para a armadura por faixas (Wood-Armer); reações já com a flexibilidade; mesmo kernel do edifício | Para h/vão perto de 1, a placa ainda é uma aproximação. Na transição entre rígido e flexível vale comparar com a treliça |
| F2. Grelha sobre molas (R3) | Barras do ADR-0009 | É o modelo que o TQS sugere para o bloco flexível; útil para paridade | Rigidez à torção e largura das faixas arbitrárias; momentos sensíveis à malha |
| F3. Laje equivalente com apoios rígidos e depois molas | Recomendação de curso (só conferência): calibrar as molas para recalques de 10 a 15 mm | Simples | Não é bibliografia robusta; molas arbitrárias |
| F4. Vigas equivalentes (Rocha, 1974) | Fórmula fechada | Conferência rápida | Unidirecional; não pega o caso geral |
| F5. Sólido 3D (R5) | Q.3e | Referência mais completa da 22.7.3 | Caro e sem armadura direta; serve de validação |

**Recomendação:** F1 como método principal do bloco flexível e F2 como comparação e paridade com o TQS. A punção
usa o motor do CalcPunc (já planejado no E12 da proposta). Na faixa de transição, o bloco é calculado pelos dois
caminhos (treliça e placa) e vale a maior armadura, se você concordar (pergunta 4).

**Quando usar cada caminho.** Pela D-211, a classificação é por direção e por estaca. Proposta:

- rígido em tudo: treliça B3;
- flexível em alguma direção ou estaca: placa F1;
- usuário pode forçar um dos dois nos critérios do bloco.

## 8. O que o TQS faz (o que se sabe sem abrir arquivos cifrados)

- Ajuda da instalação (V22, resumida na proposta, seção 1.6):
  - bielas e tirantes sugeridos para bloco rígido: de cada quarto do pilar saem bielas para as estacas dentro de
    um ângulo mínimo (34° por padrão), e as barras podem ser editadas;
  - grelha sobre apoios elásticos sugerida para bloco flexível;
  - um "simplificado" por seção S1 e Schiel.
- TQS Docs (id 3870): θ > 45° no Blévot e θ > 34° no Fusco e nas bielas e tirantes. O pilar pode entrar como
  quadrado equivalente, retangular ou nenhum.
- **Não se sabe** como o TQS V26 trata a estaca sob o pilar e o bloco baixo com momento. A paridade só se declara
  com o caso rodado. Proposta: incluir os dois blocos deste estudo (4 estacas com pilar 20 × 80 e Mx; 5 estacas com
  My) no roteiro CT-D de blocos, com h = 0,60 e 0,80 m.

## 9. Perguntas para o Eng. Rodrigo

1. **Altura automática:** adotar a A3 (forma fechada pelo ângulo) com o ângulo alvo nos critérios? Qual ângulo
   padrão: tg 0,57 (norma), 34° (TQS) ou 45° (Blévot)?
2. **Estaca sob o pilar:** adotar a C2 (carga direta de todos os nós do pilar, verificada como compressão
   localizada)?
3. **Bloco rígido que não fecha:** manter a recusa (B1) e deixar a redistribuição (B2) para um estudo depois?
4. **Bloco flexível:** placa espessa MITC4 sobre molas como principal e grelha como comparação? Na transição,
   calcular pelos dois e ficar com a maior armadura?
5. **TQS:** incluir os dois blocos deste estudo no roteiro CT-D de blocos?

## Referências

- ABNT NBR 6118:2023, itens 19.4, 19.5, 21.2, 22.3.1, 22.3.2, 22.6.1, 22.7.1 a 22.7.4 (citados, não transcritos).
- CRSI. *Design Guide for Pile Caps*. Concrete Reinforcing Steel Institute, 2015, cap. 5 e exemplos 8.3 e 8.6.
- SCHLAICH, J.; SCHÄFER, K.; JENNEWEIN, M. Toward a consistent design of structural concrete. *PCI Journal*,
  v. 32, n. 3, 1987.
- BLÉVOT, J.; FRÉMY, R. Semelles sur pieux. *Annales de l'ITBTP*, n. 230, 1967 (faixa de 45° a 55°).
- CEB-FIP, Bulletin 73 (1970), seções S1 e S2.
- Bathe, *Finite Element Procedures*, 2.ª ed., 2014, seção 5.4 (MITC4, ADR-0012).
- Só conferência: curso "Blocos de coroamento complexos" (métodos para bloco flexível e de vários pilares) e a ajuda
  do TQS (proposta, seção 1.6). Material na pasta privada; nada copiado.
