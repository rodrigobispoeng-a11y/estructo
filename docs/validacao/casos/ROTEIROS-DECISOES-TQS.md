# Roteiros de teste no TQS para as decisões pendentes (CT-D)

**12/11/2026 • Pedido do Eng. Rodrigo (12/11/2026 13h42, Cuiabá) • Segue o `PROTOCOLO-TQS.md` e o formato do
`ROTEIROS-E8.md` • AGUARDA o Eng. Rodrigo rodar os modelos**

O TQS medido é o oráculo. Cada roteiro diz o modelo mínimo a lançar, o que processar, o que trazer de volta e o que
cada hipótese prevê, com a conta à mão, para que o número lido decida a dúvida. Nada aqui é saída do TQS: as saídas
vão para o repositório privado `estructo-baselines` (ou, até ele existir, para a pasta privada do projeto,
`estructo/privado/CT-D/`).

Três modelos cobrem tudo:

| Modelo | O que é | Dúvidas que decide |
|---|---|---|
| **CT-D1** | Edifício de 4 pilares, 4 vigas e 1 laje; Fundação, Tipo e Cobertura | D-183 (molas G7 e P1), D-185 (elástico independente, base do pórtico), D-184 (parede sobre viga), D-180 (J do pilar em L), D-215 (desaprumo, ângulos, Mz), D-227 (αb), "Tipo ≈ 3×", D-260 (E em tf/m²), D-261 (E do pórtico) |
| **CT-D2** | Laje lisa 3 × 3 pilares, depois nervurada com capitel | D-97 (G13, G14, G11 com pilar no meio da laje), D-99 (linhas da grelha no capitel) |
| **CT-D3** | Pilar-parede isolado com força no topo | D-181 (deformação por cortante) |

A escada (D-114, D-115) entra como rodada opcional do CT-D1. A D-116 não é comportamento do TQS (limites de conforto,
forma do degrau no escritório) e fica fora.

## 0. Pré-análise com o que já veio (Mod-Padrão, pasta privada)

Os `.GRE` e o `.POR` do MODELO-PADRÃO-ESTRUCTO, já recebidos, respondem boa parte da D-183 e da D-184 antes de
qualquer modelo novo. Os números estão só na pasta privada (`estructo/privado/MOD-PADRAO/PRE-ANALISE-CT-D.md`); aqui
vai só a regra que eles sustentam.

1. **Mola G7 "conforme critérios" (apoio da viga no pilar, grelha).** Cada extremo de viga no pilar recebe três
   molas, e todas as 30 combinações do Tipo, da Cobertura e do Reserv batem com:
   - flexão da viga: `k = 4·E·(LEPMOL·bw)·d³/12 · Σ(1/Lᵢ) / REDMOL`, com d = dimensão do pilar na direção da viga;
   - rotação em torno do eixo da viga: `k = 4·E·I_pilar · Σ(1/Lᵢ) / 4`, com o pilar inteiro (sem bw nem LEPMOL);
     o divisor 4 é o padrão do REDMOL, e falta saber se é o REDMOL ou uma constante (rodada D1-1);
   - translação vertical: `k = E·A / L_abaixo` (só o lance de baixo, sem divisor);
   - Σ(1/Lᵢ) soma o lance de baixo e o de cima quando o pilar continua acima, cada um com o seu pé-direito.
   O E é o do material da grelha (linha MATERIAIS do `.GRE`).
2. **D-184.** No `.POR`, a carga distribuída lançada na viga (parede) chega à barra do pórtico como carga
   distribuída (`FUZLL`), somada ao peso próprio da viga, e não como forças da grelha. Falta ver a carga parcial e a
   carga linear lançada na laje sobre a viga (rodada D1-0).
3. **D-260.** O E da grelha do Mod-Padrão bate com Ecs(C25) dividido por 10 (1 tf = 10 kN), não por 9,80665.
4. **D-261.** O E do pórtico é 1,1 vez o da grelha, e as inércias das barras vêm reduzidas (pilares 0,8; vigas 0,4,
   15.7.3 da NBR 6118). Conferir se o 1,1 vem de um critério do pórtico.
5. **P1 (flexibilização viga–pilar no pórtico).** As barras de viga do `.POR` trazem dois números por extremo
   (ex.: 1,2·10⁻⁴) que parecem flexibilidades, mas a fórmula do item 1 com LEPMOL 1,5 não fecha exatamente. A rodada
   D1-1 decifra.

Por isso o CT-D1 não precisa descobrir a fórmula do G7 do zero: ele a confirma com dados de propósito diferentes
(viga mais estreita que o pilar, LEPMOL e REDMOL fora do padrão, pilar mais largo que LEPMOL·bw).

## 1. Regras comuns

**Versão usada (12/11/2026):** o Eng. Rodrigo rodou o CT-D1 no TQS V26.8.42 (critérios de pilar com NBR 6118:2023). As
respostas valem para essa versão; se algum ponto precisar de paridade com o V22, repetir a rodada no V22.
**Decisão do Eng. Rodrigo (12/11/2026, 21h22, Cuiabá):** a referência oficial de paridade passa a ser o **TQS V26.8.42**, no lugar
do V22. Os resultados do CT-D1 e do CT-D3 valem como referência; a premissa "TQS V22 plena" abaixo fica só como histórico.

As do `ROTEIROS-E8.md` (seção 1): TQS V22 plena, perfil NBR 6118:2014, C30, CA-50, granito, cargas em tf e tf/m²,
critérios no padrão salvo o que a rodada manda mudar. Diferenças para estes casos:

- **Peso próprio ligado** (o somatório e as molas precisam dele como no edifício real).
- **Uma rodada = uma cópia do edifício** (`CT-D1-0`, `CT-D1-1`…), para que os arquivos não se sobrescrevam. O nome
  da pasta é o da rodada.
- **O que trazer de cada rodada** (o mesmo para todas, salvo indicação): a pasta do edifício compactada inteira
  (zip), ou, se for grande, os `.GRE` e `.Lst` de cada pavimento, a pasta `ESPACIAL` (`.POR`, `.Lst`, `PORALF.LST`),
  o `ESFORCOS-ATUANTES.TXT` ou `PORLID.TXT` e os relatórios de pilar pedidos. Mais uma **captura de cada janela de
  critério ou de pilar alterada**, para registrar onde fica cada opção.
- Os valores esperados abaixo usam E = 2 683 840 tf/m² (Ecs do C30 com granito, 26 838 MPa, dividido por 10, como o
  Mod-Padrão sugere). Se o `.GRE` trouxer outro E, multiplicar os esperados pela razão; as razões entre rodadas não
  mudam.

## 2. CT-D1 — Edifício de 4 pilares

### 2.1 Modelo

Croqui da planta e das cargas: `CT-D1-croqui-cargas.png` (nesta pasta).

- **Pavimentos:** Fundação (0,00), Tipo (3,00, uma repetição) e Cobertura (5,50). Pé-direito: 3,00 do Tipo e 2,50
  da Cobertura.
- **Pilares** (todos nascem na Fundação e morrem na Cobertura, base engastada no padrão):

  | Pilar | Centro | Seção (x × y) |
  |---|---|---|
  | P1 | (0; 0) | **L**: abas de 60 cm com 20 cm de espessura, canto externo em (−0,10; −0,10), uma aba ao longo de +x e outra ao longo de +y |
  | P2 | (6,00; 0) | 60 × 25 cm (60 na direção x) |
  | P3 | (0; 4,00) | 25 × 50 cm (50 na direção y) |
  | P4 | (6,00; 4,00) | 30 × 30 cm |

- **Vigas** (eixo nos alinhamentos dos pilares, nos dois pavimentos): V1 em y = 0 (P1–P2) 15 × 50; V2 em y = 4,00
  (P3–P4) 15 × 50; V3 em x = 0 (P1–P3) 15 × 50; **V4 em x = 6,00 (P2–P4) 20 × 50**.
- **Laje** L1 maciça de 12 cm no painel, nos dois pavimentos.
- **Cargas no Tipo** (na Cobertura, só a laje):
  - L1: permanente 0,20 tf/m² e acidental 0,15 tf/m²;
  - parede na V2, viga inteira: 0,80 tf/m (carga distribuída na viga);
  - parede parcial na V1, de x = 1,00 a x = 3,00 m: 0,60 tf/m (carga distribuída parcial na viga);
  - carga linear na laje L1 sobre o eixo da V3 (de y = 0,30 a 3,70 m): 0,50 tf/m;
  - carga linear na laje L1 no meio do painel, em y = 2,00 (de x = 0,30 a 5,70 m): 0,40 tf/m.
- **Vento** NBR 6123: V0 = 30 m/s, categoria IV, classe A, S1 = S3 = 1,0, nos ângulos padrão do TQS (0°, 90°, 180°,
  270°). **Desaprumo** ligado.
- **Pórtico** Modelo IV, flexibilização das ligações viga–pilar no padrão (ligada, LEPMOL 1,5, REDMOL 1,0).

### 2.2 Rodadas

| Rodada | Muda em relação à D1-0 | Para decidir |
|---|---|---|
| **D1-0** | Nada (padrão) | D-183, D-184, D-180, D-215, D-260, D-261, base do somatório |
| **D1-1** | Grelha: REDMOL (G8) = 2 e LEPMOL (G9) = 2,0. Pórtico: REDMOL = 2 e LEPMOL = 2,0 | O divisor 4 da torção, o limite de LEPMOL·bw pela largura do pilar, a fórmula P1 |
| **D1-1b** | Flexibilização das ligações do pórtico desligada | Qual campo do `.POR` é a mola P1 (ele zera ou some) |
| **D1-2** | No Tipo: P4 "Elástico contínuo" (X = 500, Y = 800 tf·m/rad, Z = 20 000 tf/m, todas as plantas); opcional P2 "Articulado independente". (O "Elástico independente" não aceita mola digitada: pergunta 1 respondida pelo print de 12/11 20h27) | D-185 pergunta 2 |
| **D1-3** | Base do P4 articulada no pórtico, pelo lugar em que o TQS oferece isso (janela do pilar ou critério de fundação; **anotar onde fica**, com captura). Processar também o dimensionamento dos pilares, com o critério "M1d,mín altera MB" desligado | D-227, D-185 pergunta 2 |
| **D1-3b** | D1-3 com "M1d,mín altera MB" ligado | O que o critério do TQS faz |
| **D1-4** | Tipo com **3 repetições** (pavimentos a 3,00, 6,00 e 9,00; Cobertura a 11,50) | "Tipo ≈ 3×" |
| **D1-5** | Vento desligado, só desaprumo | D-215 (desaprumo como ação principal) |
| D1-6 (opcional) | Escada reta de um lance da Fundação ao Tipo, apoiada na V1 e numa viga nova a meia altura (ou no piso), largura 1,20, espelho 17,6, piso 28, laje 10 cm | D-114, D-115 |

### 2.3 D-183 — molas G7 na grelha (D1-0 e D1-1)

**Ler:** no `.GRE` do Tipo e da Cobertura, seção `RESTRICOES`, as três molas de cada nó de extremo de viga dentro
dos pilares P2, P3 e P4 (o P1 em L fica só registrado). Identificar a viga pelo nó (coordenadas na seção `NOS`).

**Esperado em D1-0** (LEPMOL 1, REDMOL 4). Tipo: Σ(1/L) = 1/3,00 + 1/2,50 = 0,7333 m⁻¹; Cobertura: 1/2,50 = 0,4 m⁻¹.

| Extremo | d (ao longo da viga) | Flexão no Tipo | Torção no Tipo | Flexão na Cobertura | Torção na Cobertura |
|---|---|---|---|---|---|
| V1 em P2 | 0,60 | 5 314 | 1 538 | 2 899 | 839 |
| V4 em P2 | 0,25 | 512,5 | 8 857 | 279,6 | 4 831 |
| V2 em P3 | 0,25 | 384,4 | 5 125 | 209,7 | 2 796 |
| V3 em P3 | 0,50 | 3 075 | 1 281 | 1 677 | 698,9 |
| V2 em P4 | 0,30 | 664,3 | 1 329 | 362,3 | 724,6 |
| V4 em P4 | 0,30 | 885,7 | 1 329 | 483,1 | 724,6 |

(tf·m/rad.) Conta da primeira linha: flexão = 4 × 2 683 840 × (1 × 0,15) × 0,60³/12 × 0,7333 / 4 = 5 314; torção =
4 × 2 683 840 × (0,60 × 0,25³/12) × 0,7333 / 4 = 1 538. Translação Z (tf/m), E·A/L de baixo: P2 134 192 e 161 030
(Tipo e Cobertura), P3 111 827 e 134 192, P4 80 515 e 96 618.

Hipótese rival (só o lance de baixo, Σ = 1/3,00): flexão da V1 em P2 = 2 416 no Tipo. Se o Tipo der esse valor, a
soma dos lances não vale para pé-direitos diferentes.

**Esperado em D1-1** (LEPMOL 2, REDMOL 2), no Tipo:

| Extremo | Flexão, LEPMOL·bw limitado à largura do pilar | Flexão, sem limite | Torção com /REDMOL | Torção com /4 fixo |
|---|---|---|---|---|
| V1 em P2 (2·0,15 = 0,30 > 0,25) | **17 713** | **21 256** | 3 075 | 1 538 |
| V3 em P3 (0,30 > 0,25) | **10 251** | **12 301** | 2 563 | 1 281 |
| V4 em P4 (2·0,20 = 0,40 > 0,30) | **2 657** | **3 543** | 2 657 | 1 329 |
| V4 em P2 (0,40 < 0,60) | 2 050 | 2 050 | 17 713 | 8 857 |

A coluna que bater decide se o TQS limita LEPMOL·bw pela largura do pilar e se o divisor da torção é o REDMOL.

**P1 do pórtico (D1-0, D1-1, D1-1b).** Ler, no `.POR`, os campos extras das barras de viga que chegam aos pilares
(os quatro números depois de `000000`). Hipótese de partida, da ajuda do V22: mola = Σ 4·E_pórtico·(LEPMOL·bw)·d³/12
/ Lᵢ / REDMOL, escrita como flexibilidade 1/k. Para a V1 em P2 no Tipo, D1-0 (E_pórtico = 1,1 × 2 683 840, LEPMOL
1,5, REDMOL 1): k = 4 × 2 952 224 × 0,225 × 0,216/12 × 0,7333 = 35 070 tf·m/rad, 1/k = 2,85·10⁻⁵. Em D1-1 (LEPMOL 2,
REDMOL 2): k = 23 380, 1/k = 4,28·10⁻⁵ (sem limite pela largura) ou 19 480 e 5,13·10⁻⁵ (com limite). Em D1-1b os
campos devem sumir ou zerar. Se nenhum número bater, as três rodadas juntas bastam para ajustar a regra pelo
`.POR` (três valores de LEPMOL·bw/REDMOL num mesmo nó).

### 2.4 D-185 — elástico independente e base do pórtico (D1-2 e D1-3)

**Pergunta 1 (D1-2).** Ler no `.GRE` do Tipo as restrições dos nós do P3 (extremos da V2 e da V3 e, se houver, os
nós da laje na face do pilar) e do P4.

| Hipótese | P3, cada extremo de viga | P4 |
|---|---|---|
| H1: a mola digitada vale inteira em cada viga (e barra de laje) | X 1 000, Y 2 000, Z 30 000 em cada nó (giradas para os eixos da viga, como o G7 grava) | Um nó no centroide com 500, 800, 20 000 |
| H2: reparte entre as vigas (2) | 500, 1 000, 15 000 | idem |
| H3: reparte entre vigas e barras de laje que chegam ao pilar (n contado no `.GRE`) | 1 000/n, 2 000/n, 30 000/n | idem |

Na Cobertura, o P4 (todas as plantas) deve aparecer com as mesmas molas e o P3 (só a planta atual) voltar ao G7.

**Pergunta 2 (D1-2 e D1-3).** Ler no `.POR` a seção `RESTRICOES` do nó da base do P4 (o mais baixo, cota 0).

| Hipótese | D1-2 (P4 elástico contínuo no Tipo e na Cobertura) | D1-3 (base articulada) |
|---|---|---|
| H1: a base do pórtico lê o vínculo da grelha (hipótese atual do Estructo, D-51) | Molas 500, 800, 20 000 na base | Rotações livres |
| H2: a base vem só dos critérios do pórtico ou da fundação | Igual à D1-0 (no Mod-Padrão: 50 000 nas translações e rotações presas, ou as molas do critério) | Rotações livres, pelo comando da D1-3 |

Se for H2, o pórtico do Estructo para de ler o vínculo da grelha na base.

### 2.5 D-184 — cargas sobre a viga no pórtico (D1-0)

**Ler:** no `.POR`, seção `CARREG` do caso de permanentes, as cargas das barras da V1, V2 e V3 do Tipo; e no `.GRE`
do Tipo, as cargas das barras dessas vigas.

| Carga | H1: vai ao pórtico como carga distribuída na viga | H2: vai pela grelha (forças concentradas `FCZLL` nos nós) |
|---|---|---|
| Parede inteira na V2 (0,80) | `FUZLL` = −(0,80 + 0,1875) = −0,9875 tf/m em todas as barras da V2 (0,1875 = PP da viga 0,15 × 0,50 × 2,5) | `FUZLL` só com −0,1875 e forças nos nós |
| Parede parcial na V1 (0,60 de 1,00 a 3,00) | Carga parcial nas barras da V1 entre x = 1 e 3 (ou `FUZLL` −0,7875 nessas barras se o pórtico tiver nó em 1 e 3) | Forças nos nós, 1,20 tf no total |
| Linear na laje sobre a V3 (0,50) | Igual à parede da V2 | Forças nos nós da V3, total 0,50 × 3,40 = 1,70 tf |

O Mod-Padrão já indica H1 para a carga na viga (seção 0, item 2). O que este caso decide é a carga parcial e a
carga linear lançada na laje sobre a viga, que é como o Estructo trata a parede (K.4d). Também conferir se a
carga linear no meio da laje (y = 2,00) só chega ao pórtico pelas reações da grelha (o esperado).

### 2.6 D-180 — torção do pilar em L (D1-0)

**Ler:** no `.POR`, seção `SECOES`, a linha das barras do P1: o J (constante de torção) e o divisor de torção.

| Hipótese | J (m⁴), antes do divisor |
|---|---|
| Soma de dois retângulos sem sobreposição (60 × 20 + 40 × 20), β de Timoshenko | 1,997·10⁻³ |
| Dois retângulos 60 × 20 sobrepostos no canto | 2,529·10⁻³ |
| Integração numérica (Prandtl, a hipótese da D-180) | 2,441·10⁻³ |
| Parede fina, (1/3)·Σb·t³ com b = 60 + 40 | 2,667·10⁻³ |

As hipóteses diferem 4 % ou mais umas das outras; a tolerância de seção é 0,5 %.

### 2.7 D-215 — desaprumo, ângulos e Mz (D1-0 e D1-5)

**Ler:** a lista de combinações do pórtico (ELU e ELS, com os coeficientes de cada caso; captura da janela de
combinações), o `PORALF.LST` e o `ESFORCOS-ATUANTES.TXT` (ou `PORLID.TXT`) da Fundação.

1. **ψ0 do desaprumo.** Procurar a combinação ELU com vento principal em que entra o desaprumo, e a com desaprumo
   principal. Hipóteses: (a) desaprumo como ação variável, ψ0 = 0,6 quando não é o principal (hipótese atual);
   (b) ψ = 1,0, como permanente indireta; (c) o TQS não soma vento e desaprumo: gera o caso "vento + desaprumo" como
   uma ação só (11.3.3.4.1 c) ou escolhe um dos dois pela regra dos 30 %. Anotar também o γ do desaprumo.
2. **Valor do desaprumo** (conta à mão para conferir o caso): H = 5,50 m, θ1 = 1/(100·√5,50) = 1/234,5, entre 1/300
   e 1/200; n = 4 prumadas, θa = θ1·√((1 + 1/4)/2) = 0,003371 rad (11.3.3.4.1). Força em cada piso = θa × carga
   vertical do piso (a do somatório do pórtico).
3. **Ângulos.** Para cada caso de vento e de desaprumo (0°, 90°, 180°, 270°), anotar o sinal do Fx e do Fy na base
   do P4 no `ESFORCOS-ATUANTES`. Se o TQS mede os dois do mesmo jeito, vento 90° e desaprumo 90° dão o mesmo sinal no
   mesmo eixo. Esperado, se o ângulo é medido a partir de +x no sentido anti-horário e o arquivo dá a ação sobre a
   fundação: 0° → Fx > 0, 90° → Fy > 0, 180° → Fx < 0, 270° → Fy < 0.
4. **Sinal do Mz.** A planta é assimétrica (P2 rígido em x em y = 0, P3 rígido em y em x = 0), então o vento gira o
   diafragma. Para o vento 0°, ler no `.Lst` do pórtico a rotação em torno de z (RZ) de um nó do diafragma do Tipo e
   o Mz da base de cada pilar no `ESFORCOS-ATUANTES`. Regra da mão direita: se o arquivo dá a ação do pilar sobre a
   fundação, Mz tem o mesmo sinal de RZ; se dá a reação, o sinal oposto. Basta um caso para fixar a `Convencao`.

### 2.8 D-227 — αb com momento abaixo do mínimo (D1-3 e D1-3b)

**Ler:** o relatório de cálculo do P4, lance do Tipo (Fundação–Tipo), nas duas direções: Nd, M1d,A (topo), M1d,B
(base), M1d,mín, αb, e1/h, λ, λ1 e se a 2ª ordem foi considerada. Captura da tela do relatório.

Com a base articulada, M1d,B = 0 e o topo recebe o momento das vigas: M1d,B < M1d,mín < M1d,A (conferir no relatório;
se M1d,A ficar abaixo do mínimo, aumentar a parede da V2 para 2,0 tf/m e reprocessar). Mínimo do P4 (h = 0,30):
M1d,mín = Nd × (0,015 + 0,03 × 0,30) = 0,024·Nd (11.3.3.4.3).

| Leitura do caso d) da 15.8.2 | αb esperado | λ1 |
|---|---|---|
| (1) Basta um extremo abaixo do mínimo (padrão atual do Estructo) | 1,0 | (25 + 12,5·e1/h)/1,0, entre 35 e 90 |
| (2) Só quando o maior extremo fica abaixo do mínimo | 0,6 + 0,4 × 0/M1d,A = 0,60 | (25 + 12,5·e1/h)/0,60, entre 35 e 90 |

D1-3b mostra o efeito do critério "M1d,mín altera MB": anotar o M1d,B e o αb que o relatório passa a mostrar. Se o
P4 sair com λ ≤ 35, a dispensa acontece nas duas leituras, mas o αb lido continua decidindo.

### 2.9 "Tipo ≈ 3×" (D1-0 e D1-4)

**Ler:** a soma das reações verticais do Tipo no `.Lst` da grelha, por caso (peso próprio, permanentes, acidentais),
e no `.GRE` o número de nós e de barras.

Carga de uma ocorrência do Tipo, à mão (tf), para conferir a ordem de grandeza: laje 24 m² × (0,12 × 2,5) = 7,2 de
PP; vigas cerca de 18 m × 0,19 = 3,4 de PP; permanentes 24 × 0,20 + 0,80 × 5,6 + 0,60 × 2,0 + 0,50 × 3,4 + 0,40 × 5,4
≈ 14,3; acidental 24 × 0,15 = 3,6. A medida exata é a da D1-0 (W).

| Hipótese | Σ na D1-4 / Σ na D1-0 | Nós e barras na D1-4 |
|---|---|---|
| A grelha é uma por planta e a listagem dá uma ocorrência | 1,0 | iguais à D1-0 |
| A listagem soma as repetições | 3,0 | iguais |
| O `.GRE` repete a planta por repetição (como parecia no FOR0003M) | 3,0 | 3 × |

**Resultado (D1-4 no TQS V26.8.42, 13/11/2026):** primeira hipótese. A grelha do Tipo com 3 repetições tem os mesmos nós,
barras e soma de reações da D1-0 (razão 1,0); o pórtico leva as 3 ocorrências. As molas G7 da grelha do Tipo usam o
pé-direito típico dos dois lados (Σ = 1/3 + 1/3), e não o lance da Cobertura acima da última repetição. Números na
pasta privada (`privado/CT-D/RESULTADOS-CT-D1-0.md`).

### 2.10 Escada (D1-6, opcional)

**Ler:** o `.GRE` do Tipo e o da escada, se houver (no Mod-Padrão há um `GREESC.ERR`). Decide se o TQS põe a escada
na grelha como barras ou só como carga nos apoios (D-114) e o peso próprio por metro em projeção. Conta à mão (D-115):
α = atan(17,6/28) = 32,15°; espessura média em projeção = 0,10/cos α + 0,176/2 = 0,1182 + 0,088 = 0,2062 m; PP =
0,2062 × 2,5 = 0,516 tf/m² em projeção.

## 3. CT-D2 — Laje lisa e nervurada com capitel

### 3.1 Modelo

- **Pavimentos:** Fundação (0,00) e um pavimento a 3,00.
- **Pilares** 30 × 30 cm numa malha de 3 × 3 com vãos de 5,00 m (o P5 no centro, em (5,00; 5,00)).
- **Vigas de borda** 15 × 50 no contorno; nenhuma viga interna.
- **Laje** lisa maciça de 20 cm em todo o painel de 10 × 10 m.
- **Cargas:** permanente 0,20 tf/m², acidental 0,30 tf/m².

### 3.2 Rodadas e o que ler

Em todas, trazer o `.GRE` do pavimento e uma captura da grelha em volta do P5 (visualizador de grelha do TQS, com
números de barra).

| Rodada | Muda | O que ler no `.GRE` | Para decidir |
|---|---|---|---|
| D2-0 | Padrão (G11 = 0, G13 e G14 ligados) | Barras com o material RIGID ou com seção de inércia alta dentro do P5; barras com divisor de plastificação (seções com o 40 do G13) em volta dele; como o P5 está preso (nó único ou um por barra) | D-97: em que barras entra o G13 e em quais o G14 |
| D2-1 | G13 desligado | Idem | O que some com o G13 |
| D2-2 | G14 desligado | Idem | O que some com o G14 |
| D2-3 | G11 = 1 (apoio elástico independente da laje no pilar) | Molas em cada nó de laje na face do P5 e os divisores 4 e 4 | D-97 e D-94 (G13 e G14 com G11 = 1) |
| D2-4 | Laje nervurada: uma fôrma do catálogo do TQS de 60 × 60 cm (anotar o nome, a altura e a capa), capitel maciço de 2,20 × 2,20 m centrado no P5 | Coordenadas das linhas da grelha dentro do capitel (x e y), larguras das barras do capitel, distância da primeira nervura à face do capitel | D-99: regra das linhas do capitel |
| D2-5 | D2-4 com capitel de 1,60 × 1,60 m | Idem | D-99 |
| D2-6 | D2-4 com o capitel deslocado 0,30 m em x (assimétrico) | Idem | D-99 |

**Esperado em D2-4** pela leitura do FOR0004M.GRE (D-99): na direção x, linhas a cada e/2 dentro do capitel e
largura das barras = largura do capitel / número de intervalos (metade nas linhas de borda); na direção y, a meio
intereixo só depois da primeira nervura. Com intereixo e = 0,60 (a confirmar com a fôrma escolhida): 2,20 / 0,30 =
7,33 intervalos, o que não é inteiro, e é por isso que o caso é útil: mostra se o TQS arredonda para 7 ou 8
intervalos (largura 0,314 ou 0,275) ou mantém e/2 e deixa uma sobra junto da borda. As rodadas D2-5 (1,60 / 0,30 =
5,33) e D2-6 dão a regra nas duas direções.

## 4. CT-D3 — Pilar-parede isolado (D-181)

### 4.1 Modelo

- **Pavimentos:** Fundação (0,00) e um pavimento a 3,00.
- **Pilar** P1 de 200 (x) × 20 (y) cm, base engastada, sem discretização em malha (pilar comum, Modelo IV). Uma viga
  15 × 40 em balanço de 1,00 m saindo do topo, na direção y, só para existir o pavimento.
- **Carga:** 10,0 tf horizontal em x no topo do pilar (carga em pilar), num caso só; peso próprio, se não puder ser
  desligado, fica e é anotado.

### 4.2 O que ler e o esperado

Ler no `.Lst` do pórtico o deslocamento em x do nó do topo do P1 no caso da força, e no `.POR` o E, a área e a
inércia da seção do P1 (com o redutor que vier, ELU ou ELS: anotar qual combinação/listagem).

Com E = 2 683 840 tf/m², I = 0,20 × 2,00³/12 = 0,1333 m⁴, A = 0,40 m², G = E/2,4 = 1 118 267 tf/m², L = 3,00 m:

| Hipótese | δ (mm) |
|---|---|
| Sem cortante (Euler-Bernoulli, hipótese atual): δ = P·L³/(3EI) | 0,252 |
| Com cortante (Timoshenko, κ = 5/6): + 1,2·P·L/(G·A) = 0,080 | 0,332 |
| Sem cortante com I × 0,8 (se a listagem for a do ELU) | 0,314 |
| Com cortante e I × 0,8 | 0,395 |

A diferença entre ter ou não cortante é de 32 %, muito acima da tolerância. Se o E ou a inércia lidos forem outros,
refazer as contas com eles; a razão δ_cortante/δ_flexão = 0,72·h²/L² × (I_nominal/I_usada) não depende do E.

## 5. Ordem sugerida e tempo

1. **CT-D1, D1-0** primeiro: sozinha já decide D-184, D-180, D-215, D-260, D-261 e a maior parte da D-183.
2. D1-1 e D1-1b (só critérios), D1-2 (duas janelas de pilar), D1-3 e D1-3b (base e critério de pilar), D1-4
   (repetições), D1-5 (vento). Cada uma é uma cópia do edifício com uma mudança.
3. **CT-D3** (rápido, um pilar).
4. **CT-D2** por último (laje lisa e nervurada).

## 6. Quem recebe cada resultado

| Dúvida | Frente |
|---|---|
| D-183, D-184, D-185, D-180, D-181, D-260, D-261, D-97, D-99, "Tipo ≈ 3×" | Análise |
| D-215 | Blocos |
| D-227 | Pilares |
| D-114, D-115 | Volumetria (escadas) |

Quando o Eng. Rodrigo trouxer as saídas, o agente monta o manifesto (PROTOCOLO-TQS), compara com as tabelas acima e
registra a resposta na dúvida correspondente.
