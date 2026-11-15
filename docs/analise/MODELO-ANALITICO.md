# Especificação do modelo analítico (contrato `AnalysisSnapshot`)

**09/11/2026 • Item H.4c do ROADMAP (é o K.1, adiantado para o G01) • PLANEJAMENTO 6.1, 6.2, 6.3, 8.1, 8.2 e 16**

Situação: **aprovada pelo Eng. Rodrigo em 09/11/2026**, com as propostas de Q1 a Q5 (seção 12). Nada aqui é código ainda. O solver, o backend e
o gerador continuam dependentes dos ADRs do G04 e do G05. Esta especificação fixa o que o gerador
entrega e o que o solver recebe, para que o modelo físico do G01 (H.1 a H.4b) já guarde o que o
analítico vai precisar e para que os casos calibradores (CT-C1 a CT-C5) saibam o que comparar.

Fora do escopo: formulação de cascas (ANA-04, gate próprio), Modelo VI completo (G08), não linearidade
e etapas construtivas (G09, G12). Os campos que eles vão usar ficam reservados e marcados assim.

As perguntas que precisam de decisão estão reunidas na seção 12.

---

## 1. Princípios

1. **Derivado, nunca editado à mão.** O modelo analítico é gerado do modelo físico, dos critérios e dos
   parâmetros de calibração. O usuário muda o físico ou o critério, e o gerador refaz o analítico. Ajustes
   locais (uma rótula, uma mola) são propriedades do elemento físico ou critérios por elemento. Não são
   objetos soltos do analítico.
2. **Determinístico.** A mesma entrada dá o mesmo modelo, com os mesmos IDs, a mesma ordem e o mesmo hash.
   Sem aleatoriedade, sem depender da ordem das listas do arquivo (a regra do `revisoes.calcular_hash`).
3. **Rastreável.** Toda barra, nó, offset, vínculo e carga diz de que elemento físico veio, em que trecho,
   e por qual regra do gerador (o "motivo"). Uma barra sem origem física (um elo rígido, por exemplo) tem
   motivo declarado.
4. **Neutro.** O contrato não conhece Qt, renderer nem backend (PLANEJAMENTO 6.6). É dado puro
   (dataclasses congeladas e arrays), gravável e comparável.
5. **Uma estratégia por snapshot.** Modelo IV (grelhas + pórtico) e Modelo VI (lajes no global) geram
   snapshots distintos. Não se comparam entre si pela igualdade (6.1).

## 2. Referencial, unidades e sinais

### 2.1 Referencial global

- Eixos X e Y em planta, os mesmos do modelador (`Pilar.x`, `Viga.pontos`, `Laje.contorno`). Z para cima.
- Origem: a do edifício (a mesma das plantas). Edifícios distintos do projeto não compartilham snapshot.
- Z de uma planta: a cota estrutural do piso (`Pavimento.cota`). Na repetição k de um pavimento tipo, a
  cota da instância (`cota + (k − 1)·altura`, já em `Edificio.instancias`).
- Sistema dextrógiro: X × Y = Z. Rotações positivas pela regra da mão direita.

### 2.2 Unidades (ADR-0001)

Interno e no contrato: kN, m, kN·m, kPa (tensões de solo e pressões), MPa só nos materiais (fck, E), rad.
A tela mostra força em tf (decisão de 05/11/2026). A conversão fica na borda, nunca no contrato.

### 2.3 Eixos locais da barra

- **x local**: do nó i para o nó j (pelo trecho deformável, depois dos offsets). No pilar, o nó i é sempre o
  de baixo (x local para cima); na viga, o nó i é o do início do eixo (`Viga.pontos[0]`, no sentido da
  polilinha). Assim o sinal dos esforços não depende da ordem em que o gerador visitou os nós.
- **Vetor de orientação** (`v_ref`), gravado em cada barra, que define o plano x–z local: em todas as barras ele é a
  referência do z local (z = v_ref ortogonalizado em relação a x, y = z × x; ADR-0009, seção D, unificado no S.2b2):
  - viga (barra horizontal ou quase): z local = projeção do Z global no plano normal a x. Então y local
    fica horizontal, e z local aponta para cima;
  - pilar (barra vertical ou quase): y local = direção em planta em que se mede a dimensão `b` do lance
    (o "x local" da planta em `LancePilar`, girado de `Pilar.angulo` em torno de Z); z local = x × y.
    Assim `b` é medida em y local da barra e `h` em z local da barra; o gerador grava como `v_ref` a direção de
    `h`, (−sen a, cos a, 0), que é esse z local;
  - barra inclinada (pilar inclinado ou viga em rampa): mesma regra da categoria física de origem, com o
    vetor de referência ortogonalizado em relação a x (Gram–Schmidt); "quase vertical" é ângulo entre x
    local e Z ≤ 1·10⁻⁶ rad;
  - elo rígido: vertical usa a regra do pilar de origem; horizontal, a da viga de origem. Como não tem
    rigidez nem esforço próprio, o `v_ref` dele só serve para exibir.
- Seção: `Iz` = inércia em torno do z local (flexão no plano x–y); `Iy` = em torno do y local; `Iyz` =
  produto de inércia. Em seção assimétrica (pilar L ou U) os eixos y, z não são principais: a seção
  guarda também o ângulo dos eixos principais, e o solver usa a flexão com `Iyz` (ou gira para os eixos
  principais e volta). A fórmula de σ da seção 2.4 é a dos eixos principais.

### 2.4 Sinais dos esforços

Proposta, para validar (pergunta Q1):

| Esforço | Positivo quando |
|---|---|
| N | tração |
| Vy, Vz | no sentido +y, +z local na face positiva (a de normal +x) |
| T | vetor momento no sentido +x local na face positiva |
| My, Mz | vetor momento no sentido +y, +z local na face positiva |

**Na tela e nos dimensionadores**, a viga usa a convenção de engenharia brasileira, a mesma do TQS:
momento fletor positivo traciona a face inferior. Com o z local para cima, `My` positivo pela tabela
traciona a face de cima (σ = N/A + My·z/Iy − Mz·y/Iz, em eixos principais), então `M_viga = −My`. O `ResultManifest` grava a
convenção de cada consumidor, e o teste de sinal do G04T (importação de esforços do TQS) confere a
conversão. A convenção interna nunca vaza para a tela sem conversão.

## 3. Nós

```
NoAnalitico
  id                 estável (seção 9)
  x, y, z            m, no referencial global
  gl_ativos          6 booleanos (UX, UY, UZ, RX, RY, RZ); na grelha só UZ, RX, RY
  corpo              id do corpo (juntas de dilatação separam corpos, PLANEJAMENTO 6.2)
  planta_id, ocorrencia   a planta e a repetição do tipo (1 nas plantas de uma ocorrência)
  origem             lista de OrigemAnalitica (seção 8)
```

Regras de geração dos nós no pórtico (Modelo IV):

- **Pilar**: um nó por instância de planta por onde o lance passa, no **centroide da seção do lance**,
  na cota da planta. O centroide sai de `x`, `y`, `insercao` (centro ou canto 1 a 4), `angulo` e `b`, `h`
  do lance. Mudança de seção entre lances com centroides diferentes gera dois nós na mesma cota ligados
  por elo rígido (motivo `mudanca_secao`), em vez de deslocar o eixo do pilar.
- **Viga**: um nó em cada ponta do eixo (`Viga.pontos`), em cada cruzamento com outra viga, em cada apoio
  (pilar ou viga) e em cada mudança de direção da polilinha. Nós intermediários para carga e estação de
  resultado ficam a critério do gerador (parâmetro "comprimento máximo da barra"), sem mudar a rigidez.
- **Cota da barra de viga** (pergunta Q2, D-22). Proposta: o nó de viga fica no **centroide da seção**, na
  cota `cota − dfs − h/2` (com a mesa, no centroide da seção T usada no pórtico), e a ponta da viga liga
  ao nó do pilar, que está na cota da planta, por **offset rígido vertical** (seção 5). O pilar **não**
  ganha nó a mais: vigas de alturas ou DFS diferentes chegando ao mesmo pilar ficam todas no mesmo nó,
  cada uma com o seu offset. A alternativa (barra de viga na cota do piso, sem offset vertical) é mais
  simples e pode ser a do TQS; quem decide é o Eng. Rodrigo ou o CT-C5.
- **Cota do nó de base do pilar**: a da planta em que nasce, menos `Pilar.rebaixo_base`; com
  `altura_fundacao` preenchida (nasce na fundação), hipótese a confirmar: a base fica em `cota da planta − altura_fundacao`.
  O topo do último lance desce `Pilar.desnivel_topo`. Cada ajuste vira nó próprio, não offset.
- Nós coincidentes (distância ≤ TOL, a mesma 1 µm do `geometria.poligonos`) do mesmo corpo se fundem.
  De corpos diferentes, nunca.

## 4. Barras

```
BarraAnalitica
  id                 estável (seção 9)
  tipo               "portico" | "grelha_viga" | "grelha_laje" | "elo_rigido"
  no_i, no_j
  v_ref              vetor de orientação (seção 2.3)
  secao_id, material_id
  formulacao         "euler_bernoulli" | "timoshenko" (P17: padrão Euler–Bernoulli, como o TQS)
  liberacoes_i/j     6 booleanos cada (rótulas)
  molas_i/j          rigidez por GL (kN/m, kN·m/rad) ou vazio (ligação flexibilizada, P1 a P3, P12)
  offset_i/j         Offset (seção 5) ou vazio
  modificadores      por conjunto de rigidez: {"<conjunto>": (fA, fIy, fIz, fJ)} (P5, P6, P8, P9; seção 4.1)
  largura_tributaria m, só nas barras de grelha de laje (seção 7)
  origem             lista de OrigemAnalitica (seção 8)
```

- **Pilar**: uma barra por lance entre nós consecutivos (base e cota da planta de cima). Vigas que chegam
  fora da cota do piso ligam-se por offset vertical (seção 3), sem partir o lance. O lance só é partido
  se outro pilar ou um apoio (pilar nascendo em viga, por exemplo) chegar nele no meio da altura; as
  barras ficam com a mesma origem e intervalos complementares.
- **Viga**: uma barra entre nós consecutivos do eixo.
- **Tipo de trabalho**: viga "Tirante" ou "Escora" e pilar "Só tração" ou "Só compressão" ficam
  marcados na barra; no solver linear (G04) entram como barra normal e o diagnóstico avisa que a
  hipótese não foi verificada (não linearidade, G09).
- **Modificadores por conjunto de rigidez** (seção 4.1): o padrão vem dos critérios já existentes
  (`inercia_vigas` 0,4, `inercia_pilares` 0,8, `inercia_lajes` 0,3) e dos que faltam criar (P9 ELS = 1,0).
  O divisor de torção (P6, G1 a G3) entra como `fJ = 1/divisor`.

### 4.1 Conjuntos de rigidez

O MULAXI (P5) vale para os casos marcados "afetado por MULAXI" (verticais) e não para o vento. Então, no
mesmo ELU, casos diferentes usam rigidezes diferentes. Por isso o contrato não indexa a rigidez por ELU e
ELS, e sim por **conjunto de rigidez**:

```
ConjuntoRigidez
  id                 ex.: "ELU_vertical" (P8 + MULAXI), "ELU_horizontal" (P8), "ELS" (P9)
  regras             a origem de cada fator (critério, padrão do perfil)
CasoAnalise
  id, conjunto_id    cada caso de carga aponta para um conjunto
```

- Cada conjunto é uma matriz de rigidez própria (uma fatoração). Casos do mesmo conjunto se superpõem;
  a combinação de casos de conjuntos diferentes (vertical com MULAXI + vento sem MULAXI) soma
  **resultados** de análises lineares distintas. Que o TQS faz o mesmo com o MULAXI (e como a P15 separa as respostas) fica a confirmar no CT-C2. Essa soma é
  aproximação declarada no snapshot e no relatório, nunca escondida (6.4).
- Com P10 desligado (pórticos ELU e ELS juntos), há um conjunto só por grupo MULAXI.

### 4.2 Seções analíticas

```
SecaoAnalitica
  id; forma de origem ("Retangular", "Em L", ..., "T" com mesa)
  A, Iy, Iz, Iyz, ângulo dos eixos principais, J, Ay, Az, centroide (yc, zc) e origem da seção
  fonte              "formula_fechada" | "integracao_numerica"
```

- A constante de torção `J` não é a soma das inércias (6.2). Retângulo: série de Saint-Venant
  (Timoshenko & Goodier, *Theory of Elasticity*, 3.ª ed., seção 109), com teste de oráculo pela tabela
  do livro. Seções abertas compostas (L, U, T): soma dos retângulos, cada um com o coeficiente de
  Saint-Venant da própria relação de lados (e não `b·t³/3`, que superestima J em abas grossas, comuns no
  pilar L), marcada como aproximação até haver integração numérica com teste. A viga T usa a mesma regra
  (alma + mesa). A seção exata do livro para seções abertas entra com o teste de oráculo.
- Pilar com `pilar_parede = "Discretizado"` (U.11d, D-232, hipótese D-363): no lugar da barra única, uma barra por
  lâmina (`pilares.laminas`), retangular comprimento × espessura, no centro da lâmina, entre os nós do centroide do
  pilar, com offsets rígidos horizontais (motivo `lamina_pilar`). A segunda origem da barra marca a lâmina
  (`lamina:<id>`). Peso próprio pela área de cada lâmina. `esforcos_de_laminas` entrega o `EsforcoLamina`, e
  `esforcos_de_pilares` soma as lâminas no centroide.
- Mesa colaborante (P11): a largura vem de `Viga.mesa` ("Padrão da norma", "Máxima" ou "Fixa") e da
  NBR 6118, item 14.6.2.2, citado pelo número, nunca transcrito. Na grelha do Modelo IV a
  laje já tem rigidez própria; a seção T no pórtico é critério separado, para não duplicar rigidez
  (ANA-02).

### 4.3 Cascas (S.7b1, ADR-0012; esquema 8)

- `CascaAnalitica`: id, 4 nós (ordem anti-horária em torno da normal local e3 = (x3 − x1) × (x4 − x2)), espessura (m),
  material (E pela NBR 6118, item 8.2.8, e ν = 0,2 pelo 8.2.9), modificadores por conjunto de rigidez
  (f_membrana, f_flexao), origem, trabalho ("parede") e, desde o esquema 9 (S.7b2), `apoio_elastico` = (kh, kv) em
  kN/m³ (Winkler distribuído, matriz consistente; base do muro no solo). Elemento do solver: `solver/casca.py` (MITC4 + membrana com
  drilling).
- `CargaSuperficie` (kN/m²) por caso: `pressao` nos 4 nós, na normal +e3, bilinear (empuxo), e `q` global uniforme
  (peso próprio).
- Resultado por caso e por combinação: esforços por metro no centro, nos eixos locais (nx, ny, nxy, mx, my, mxy, qx,
  qy; e solo_x, solo_y, solo_z, a força por área do apoio elástico na casca) e os eixos e1, e2, e3. A força do solo
  não aparece em `reacoes` (que são só dos vínculos): o equilíbrio e a estabilidade (S.7f) integram solo_* nas cascas
  da base. solo_* sai no centro do elemento; a tensão na borda (máxima de Das) pede a extrapolação no S.7f. A casca exige os 6 GL ativos nos seus nós; nó de grelha ou mestre de diafragma bloqueia.
- O drilling não engasta uma barra ligada a um só nó no plano da casca: a ligação no plano é por elos rígidos na
  altura da seção (nota do S.7b0 no ADR-0012).

## 5. Offsets, trechos rígidos e excentricidades

O PLANEJAMENTO 6.2 distingue offset, trecho rígido, região de rigidez aumentada, rótula, mola e
deslocamento gráfico. Cada um é um objeto diferente no contrato:

```
Offset
  id                 estável (seção 9)
  no_analitico       o nó de onde ele parte
  vetor              m, global, do nó analítico ao ponto onde começa o trecho deformável
  base               "eixo_pilar" | "face_pilar" | "altura_viga" (T1)
  ponto_fisico       o ponto do elemento físico que ele representa
  motivo             "ligacao_viga_pilar" | "excentricidade_viga" | "mudanca_secao" | ...
  rigido             True: cinemática de corpo rígido e transporte de força com momento de excentricidade
```

- **Ligação viga–pilar (P4, T1, T2)**: com o offset rígido ligado, a barra da viga começa a uma distância
  do nó do pilar. O padrão do perfil 2014 do TQS é o método 2, pela altura da viga: o trecho rígido vai
  do eixo do pilar até a face menos `0,3·h` da viga (T2). O modelador já guarda
  `Viga.apoia_pilar_pelas_faces`. Valor efetivo a confirmar no CT-C5 (D-18). Se `0,3·h` passar da distância
  do eixo do pilar à face (pilar estreito, viga alta), o trecho rígido fica nulo, nunca negativo, e o
  gerador registra aviso.
- **Excentricidade da viga em planta**: `Viga.alinhamento` (eixo ou face) e `Viga.excentricidade`
  deslocam o eixo da viga em relação à linha desenhada. Se o eixo resultante não passa pelo centroide do
  pilar, o offset leva a ponta da viga até o nó do pilar e transporta o momento da excentricidade.
- **Trecho rígido** é a parte do offset com rigidez infinita, sem nó a mais (como o TQS em P4). **Região
  de rigidez aumentada** é uma barra real com modificador > 1 e tem de aparecer como tal. **Elo rígido**
  é barra entre dois nós (mudança de seção, pilar nascendo fora do eixo da viga de transição).
- **Esforços no eixo e na face**: proposta (depende do ADR do solver, G04): o solver devolve no fim do
  trecho deformável (a face). A consulta no
  eixo do nó transporta com o braço do offset uma vez só (6.2: "sem duplicar o braço"), com teste.
- **Deslocamento gráfico** não entra no contrato analítico. É assunto do desenho.

## 6. Vínculos, molas e diafragma

### 6.1 Base dos pilares

| `Pilar.nasce_em` | No pórtico (Modelo IV) |
|---|---|
| Vinculado no solo; Pilar, sapata, bloco, tubulão ou cortina (D-276) | Vínculo no nó da base conforme `Pilar.vinculo` |
| Viga | O nó da base é um nó da viga de transição (sem vínculo externo; D-20) |
| Laje | No Modelo IV o pilar descarrega como carga na grelha da laje; no VI, nó da malha da laje. Pergunta Q5 |

`Pilar.vinculo`:
- "Conforme critérios": molas padrão do edifício (P18: RZ, TX e TY = 50 000 no TQS V22; RX, RY e TZ = 0),
  convertidas para kN/m e kN·m/rad. **A unidade e o significado do 0 ficam a conferir no CT-C5** (D-18):
  o valor vem de linhas de posição fixa, e 0 pode querer dizer "restrito" (o mais provável; com TZ livre
  o pilar ficaria sem apoio vertical, um mecanismo). Até lá, o gerador trata 0 como restrito;
- "Articulado contínuo" e "Articulado independente": translações presas, rotações livres;
- "Elástico contínuo" e "Elástico independente": `mola_translacao` e `mola_rotacao` do pilar;
- a diferença entre "contínuo" e "independente" é hipótese a confirmar com o Eng. Rodrigo ou no CT-C1:
  proposta de que só muda o apoio das vigas e lajes na grelha (G7 e G11, uma mola por barra ou uma para
  todas), sem efeito na base do pórtico, que é única.
- Folgas (`folga_positiva`, `folga_negativa`): contato unilateral, reservado para o G13. No linear, avisa.

Não há engaste implícito em lugar nenhum (6.3). Vínculo sempre declarado, com origem.

### 6.2 Diafragma

Duas formas, por pergunta Q3:

- **(a) Restrição cinemática**: por instância de planta e por corpo, um nó mestre (no centroide da
  planta, sem massa nem rigidez próprias) e os nós da planta escravos só em UX, UY e RZ. Não vincula a
  flexão vertical (6.2). O gerador impede mestre que una corpos ou torres e impede escravo em dois
  mestres. Efeitos declarados: o axial das vigas no plano do piso fica nulo (afeta a transferência de
  normal às vigas, P13), e a restrição é linear, válida para pequenas rotações; com P-Δ (G09) a hipótese
  é revista.
- **(b) Como o TQS (P16)**: sem restrição; as barras de viga recebem inércia lateral elevada. O padrão V22
  é "inércia lateral fixa (opção 1) = 10", lido de linhas de posição fixa: se 10 é multiplicador ou valor
  fixo (e em que unidade) fica a conferir no CT-C (D-18).

Proposta: (b) no perfil de validação contra o TQS e (a) disponível como alternativa declarada, com o
mesmo snapshot dizendo qual foi usada. Plantas com grandes aberturas ficam com aviso para diafragma
semirrígido (6.2), sem decisão automática.

Muro integrado (S.7b4, D-193 item 5): a laje apoiada no muro trava o topo do fuste. Os nós do topo ao alcance de uma
laje da ocorrência (de qualquer tipo, com o topo na altura dela) entram como escravos do diafragma (a). Com o P16 em uso, a planta com muro travado recebe o
diafragma (a) mesmo assim, e as outras seguem com o P16 (hipótese D-197, aviso `S7-MURO-DIAFRAGMA`). O topo sem laje
ao alcance fica livre, com aviso `S7-MURO-TOPO`.

Aterro do muro integrado (S.7c, D-270; `analitico/empuxo_muro.py`): três casos próprios, `Empuxo` e `Peso do
aterro` (permanentes) e `Sobrecarga no aterro` (variável), no conjunto ELU_vertical. Empuxo do solo (K·σ'v) e água
(γw = 10 kN/m³) como pressão nas cascas do fuste entre o topo da base e a superfície do aterro da última etapa; peso
do aterro (γ acima do NA, γsat abaixo) e q sobre o talão. K: Rankine, ou o maior entre Rankine e Coulomb na face real
(componente horizontal); com o topo travado pela laje, repouso K0 = 1 − sen φ' ≥ Ka (critério
`muros_empuxo_repouso_travado`). A malha corta no topo da base, na superfície do aterro, no NA e na face do talão, e a
pressão linear por casca fica exata. Coesão desprezada e subpressão no S.7f (avisos `S7-MURO-COESAO`,
`S7-MURO-SUBPRESSAO`); etapas construtivas no S.7g (`S7-MURO-ETAPAS`).
Desde o S.7h (D-364), as pressões e o peso sobre o talão vêm do motor do MuroCalc (`empuxo_muro.perfil`), o mesmo do
cálculo isolado. Isso inclui o terrapleno inclinado β, as camadas (a malha corta nas interfaces) e a coesão pelos
critérios do app. O NA de cálculo segue a drenagem: sem `drenagem_eficaz`, o aterro satura até a superfície (D-279,
aviso `S7-MURO-SATURADO`).

Elementos apoiados no muro integrado (S.7d, D-193):
- pórtico: a malha do muro passa, ao longo da linha, pela projeção na superfície média do fuste da base de cada
  pilar que nasce no topo e dos vértices e cruzamentos com a linha do eixo de cada viga apoiada nele (cortes a menos de
  5 cm se juntam), para a peça ligar na sua posição e não ao nó vizinho da malha. A viga cujo fundo e topo abrangem o
  topo do fuste ganha nó na projeção de cada nó do topo do muro a até (b + t_topo)/2 + folga laje–viga do eixo,
  ligado a ele por elo rígido (apoio contínuo, no passo da malha do muro; um nó do muro por nó da viga, o mais
  próximo); o pilar que nasce na cota do topo, a até t_topo/2 + folga da linha do topo, liga ao nó mais próximo por
  elo rígido e perde o vínculo externo (aviso `S7-PILAR-NO-MURO`). O pilar que atravessa o muro (nasce abaixo do topo)
  não liga ao fuste (aviso `S7-MURO-PARCIAL`);
- grelha: o muro é apoio rígido em Z na linha do meio do topo (x = a + t_topo/2), sem rotação (hipótese do item 2 da
  D-193, aviso `S7-MURO-APOIO-GRELHA`: a favor da segurança no vão, contra no negativo sobre o muro). No pórtico, o nó
  do topo fica na superfície média do fuste trapezoidal, x_m = a + (t_base + t_topo)/4; a diferença de linha entre os
  dois modelos é coberta pelo momento de transporte da transferência. A faixa do topo tem esquadria nos vértices da
  polilinha e, na ponta que encontra outro muro de mesmo topo, avança t_topo além dela (cobre o canto externo da
  junta; no T com laje dos dois lados do muro corrido, abre um entalhe de t_topo × t_topo na laje do outro lado). Os cortes
  a 5 cm de outro podem dar casca de proporção até 10 no topo (aceito: só no passo de uma fileira). A viga oblíqua
  rasa sobre o muro pode ligar a mais de um nó do topo (elos laterais, até (b + t_topo)/2 + folga do eixo), o que
  põe torção nela, como faria o apoio contínuo largo. A laje cuja altura
  alcança o topo (rebaixo ≤ dfs ≤ rebaixo + espessura) tem a faixa do topo como obstáculo, e as linhas da malha vão da
  borda à linha do meio, onde apoiam; a viga sobre o muro apoia em Z em cada nó dela sobre a faixa;
- transferência: a reação de cada apoio de muro da grelha vai ao nó do topo do muro mais próximo em planta, na mesma
  ocorrência, como carga nodal (`CargaNodal`, nova no contrato) com o momento de transporte (X − Q) × F. As cargas
  nodais entram no balanço das cargas (com o momento), nos casos de desaprumo e no γz (S.6), como as concentradas.

Esforços do muro integrado por faixa (S.7e1, `analitico.esforcos_muro`): de cada casca do muro, no centro, n, m e v
por metro na direção do dimensionamento do L (como o MuroCalc): no fuste, a seção horizontal (t vertical); na base,
a seção vertical perpendicular à linha (t da ponta ao talão), pela transformação do tensor de placa. Sinais: n de
tração positiva; m do fuste positivo tracionando a face do aterro e m da base positivo tracionando a face inferior; v
do fuste é a força do aterro na parte acima da seção (para o lado livre), v da base é a resultante para cima das
cargas do lado da ponta. Cada valor leva o trecho da linha, as abscissas da faixa no trecho e a altura (fuste) ou a
abscissa da ponta (base). O trecho sai da paralela da própria malha (esquadria nos vértices), e s é a fração ao longo
do trecho dela vezes o comprimento do trecho lançado (fica entre 0 e L). A envoltória toma mínimo e máximo por trecho e fileira, sobre as faixas e os casos ou
combinações dados. O valor no centro converge com O(h²): com a malha padrão de 0,5 m, o momento do fuste no empuxo
fica cerca de 3 % acima da seção (lado da segurança); com 0,125 m, abaixo de 1 %. Perto das bordas livres de um muro
curto a faixa difere da média (efeito de placa), e a envoltória pega o maior.

Muro não integrado (S.7e2, hipótese D-360): não entra no pórtico, mas apoia o que se apoia nele. A viga sobre o topo
ganha vínculo rígido só em Z nos pontos do topo que a malha do muro integrado teria (aviso `S7-MURO-ISOLADO`); o
pilar que nasce no topo mantém o vínculo da base, com o muro na origem; na grelha, o mesmo apoio rígido em Z do muro
integrado. As reações viram as cargas do cálculo isolado do muro (`esforcos_muro.cargas_no_muro_isolado`): do
pórtico, o contrário da reação de cada vínculo do muro por caso; da grelha, pela transferência
(`Transferencia.cargas_muros`), que não as leva ao pórtico e as conta no balanço.

Etapas construtivas do muro integrado (S.7g, hipótese D-361): o pórtico global calcula a obra pronta (última etapa).
Cada etapa anterior vai para um modelo próprio, só com o muro (`etapas_muro.modelo_da_etapa`), com o aterro, a
sobrecarga, o NA e a situação dela: em balanço com o empuxo ativo, ou, se a etapa é travada pela laje e o pórtico
global tem laje no topo daquela ocorrência, com presos em X e Y só os nós do topo que o pórtico global trava (a laje
rígida no plano; o resto do topo livre) e o empuxo pelo critério do repouso (D-198). Sem as cargas das peças apoiadas e sem vento. A malha de todos os modelos tem as fileiras
de todas as etapas, e o dimensionamento e a estabilidade usam a envoltória (`esforcos_muro.envoltoria`) da obra
pronta e das etapas; os esforços saem por caso, e a combinação pela situação da etapa (Permanente ou Transitória,
NBR 8681) fica com o dimensionamento (P.6c8) e a estabilidade (S.7f).

Estabilidade do muro integrado (S.7f, hipótese D-362, `estabilidade_muro`): por trecho e combinação característica,
as reações das molas da base (−k·u integrado por Gauss 2 × 2 em cada casca) dão N, H e o momento em torno da ponta por
metro, com o atrito levado à face inferior. As verificações são as do motor do P.6c8a: e/B e σ total máxima de base
rígida (contato parcial sem tração), subpressão linear pelo NA da etapa, deslizamento N'·tg(2/3·φ')/H. O tombamento
não se aplica com o topo travado pela laje; sem travamento, vale o cálculo isolado do P.6c8a. Os modelos das etapas
(S.7g) passam pela mesma função.

Escada em balanço com pilar no Início e no Fim (S.8a, K.10d2): a viga inclinada (`escadas.viga_inclinada`) é barra do
pórtico entre os pilares, com nós no topo da seção e offset vertical (h/2)/cos α até o centroide; salto do patamar e
ligação aos pilares por elos rígidos (o pilar ganha nó na cota da chegada). Sem divisor de torção (torção de equilíbrio,
hipótese D-199). Cargas: as do editor por metro de eixo; a torção da carga excêntrica, m = (braço·n) × q, por
momentos concentrados a cada 0,25 m no máximo. A escada sai das pontas da grelha (K.9b2). Aviso `S8-ESCADA-BALANCO`.

## 7. Grelha do pavimento e transferência ao pórtico (Modelo IV)

Por instância de planta (as repetições do tipo sem exceção compartilham a grelha; com exceção, a
ocorrência ganha grelha própria, pela regra do `pavimento_tipo.elementos_da_ocorrencia`):

- **Barras de viga**: as mesmas vigas do pórtico, com GL de grelha (UZ, RX, RY). Divisor de torção G2/G3.
- **Barras de laje**: malha nas direções X e Y com espaçamento G4 (critério `grelha_espacamento_macica`,
  35 cm pela D-18; o efetivo do caso se confirma no CT-C3), origem e ângulo
  G5. Cada barra tem largura tributária igual ao espaçamento (ou à faixa até o bordo), espessura da laje,
  divisor de torção G1. Furos e aberturas cortam a malha; bordos livres ficam sem apoio.
- **PavPlus (S.5c1)**: a laje lisa nervurada da Impacto entra como nervurada (K.3d8b, D-99) com a fôrma Impacto
  do catálogo; a faixa sem cubeta em volta do pilar é maciça. Seção e consumo conferem com a tabela do fabricante
  (`tests/test_grelha_pavplus_s5c.py`). O divisor de torção e a malha que o TQS usa na PavPlus se conferem no CT-D4.
- **Modos de vibração (S.10, D-365)**: `snapshot.modos_snapshot` e `modal.modos_da_combinacao` resolvem
  K·φ = ω²·M·φ com a rigidez do conjunto do caso e a massa do peso das cargas (|Fz|/g; combinação frequente pelo 23.3 da
  NBR 6118:2023). As formas saem normalizadas pela massa.
- **Apoio das vigas e lajes nos pilares**: G7 a G11 (mola de pilar fictício, divisor REDMOL e
  multiplicador de largura LEPMOL),
  plastificação G12 e G13, barras rígidas dentro do pilar G14.
- **Cargas**: distribuídas na laje viram cargas nas barras pela área tributária, preservando a resultante
  e o momento (6.3). O peso próprio sai da geometria, com a marca `Viga.sem_peso_proprio`.
- **Transferência ao pórtico (ANA-02)**: as forças que as barras de laje aplicam nas barras de viga da
  grelha (força e momento) viram cargas
  nas barras de viga do pórtico, no ponto exato, sem levar junto a rigidez da laje e sem somar o peso
  duas vezes. Cada carga transferida guarda a barra de origem na grelha. O balanço (soma das reações da
  grelha = soma das cargas recebidas pelo pórtico) é teste obrigatório do gerador.
  Implementado no S.3b (`analitico.transferencia`): carga concentrada (S.3a) na viga do pórtico, no ponto do trecho
  deformável mais próximo do nó da grelha, com o momento de transporte (X − Q) × F; apoio da laje no pilar vai à
  ponta do lance do pilar; carga de parede ou escada na barra de viga da grelha, pela resultante no meio dela (D-184).
  O balanço confere força e momento por planta e caso.

## 8. Origem: do analítico ao físico

```
OrigemAnalitica
  elemento_id        o ID do PhysicalElement (H.1)
  elemento_revisao   a revisão dele quando o snapshot foi gerado (H.4)
  papel              "barra" | "trecho_rigido" | "apoio" | "carga" | "no"
  intervalo          (s0, s1): trecho ao longo do elemento físico, em m pelo eixo (viga),
                     em m de altura a partir da base do lance (pilar), ou vazio (nó, laje)
  ocorrencia         repetição do tipo (1 se a planta só tem uma)
  sentido            +1 ou −1 (o x local da barra no sentido do eixo físico, ou contrário)
  motivo             regra do gerador que criou o objeto
```

- A relação é **muitos para muitos** (8.1): uma viga vira várias barras, e um elo rígido tem duas origens
  (a viga e o pilar que ele liga). A barra de grelha de laje é cortada no limite de cada laje, para ter
  uma laje de origem só.
- O resultado é consultado pela peça física e pela estação ao longo dela (`ResultStation`, 8.2), nunca só
  pelo número da barra. Por isso o intervalo e o sentido são obrigatórios.
- Um elemento físico sem nenhuma origem no analítico (uma abertura, uma viga sem eixo) aparece no
  relatório do gerador, com o motivo (por exemplo "viga sem eixo, aviso do H.1").

## 9. Identidade, hash e procedência

```
AnalysisSnapshot
  versao_esquema
  revisao_origem, hash_origem      do revisoes.Snapshot do modelo físico (H.4)
  estrategia                       "IV" | "VI" | "pavimento_isolado"
  gerador                          nome e versão do gerador
  parametros                       todos os valores efetivos de P1–P20, G1–G15, T1–T2 usados, com a fonte
                                   de cada um (critério do edifício, da planta, do elemento, padrão)
  nos, barras, secoes, materiais, offsets (por id; as barras apontam para eles), vinculos, diafragmas,
  conjuntos_rigidez
  casos, acoes, combinacoes, etapas   (estrutura no G05/G06; etapas reservadas para o G12)
  diagnosticos                     do gerador (seção 10)
  hash                             SHA-256 do JSON canônico do snapshot, sem os campos de revisão
                                   (revisao_origem e elemento_revisao), como no revisoes.calcular_hash
```

- **IDs estáveis**: o ID de um nó ou barra é derivado da origem (elemento, intervalo, ocorrência, motivo),
  por hash curto, e não de um contador. Editar uma viga não muda os IDs das barras de outra viga. Mudar a
  geometria de uma viga pode mudar os IDs das barras dela (os intervalos mudam), e isso é esperado.
- **Hash sem revisão**: o mesmo conteúdo físico em revisões diferentes dá o mesmo hash analítico
  (princípio 2 e equivalência da 8.3); a revisão fica gravada, mas fora do hash.
- **Procedência**: todo resultado aponta para o `hash` do AnalysisSnapshot, que aponta para o hash do
  modelo físico. Com o modelo físico em outra revisão, o resultado continua identificado pela revisão de
  origem e só vale como atual se o conteúdo for equivalente (8.3, já implementado no `revisoes.estado`).
- O mesmo físico com outros parâmetros de calibração dá outro AnalysisSnapshot (outro hash). É assim que
  os CT-C comparam "flexibilização ligada" e "desligada".

## 10. Diagnósticos do gerador

Antes de entregar ao solver, o gerador verifica e relaciona cada achado ao elemento físico:

- nó solto (sem barra), barra de comprimento ≤ TOL, nós fundidos de corpos diferentes;
- mecanismo previsível (viga só com rótulas, pilar sem vínculo nem diafragma), restrição contraditória,
  mestre de diafragma unindo corpos, escravo em dois mestres;
- elemento físico sem origem no analítico, e o motivo;
- parâmetro com valor "a conferir no CT-C" (D-18) usado no snapshot;
- balanço da transferência grelha → pórtico (seção 7).

Erro bloqueia o snapshot; aviso fica registrado nele. Mola artificial nunca é criada para esconder
mecanismo (6.6).

## 11. O que já existe no modelo físico e o que falta

| Precisa | Existe (G01) | Falta, e onde entra |
|---|---|---|
| Posição, seção, inserção e ângulo do pilar retangular por lance | `Pilar` e `LancePilar` (H.1) | — |
| Seção do pilar perfil (circular no K.2e1, D-81; L e U pelas abas no K.2e3, D-83) | Só `Pilar.forma`; `LancePilar` tem só `b` e `h` | **Campo novo**: contorno (ou dimensões das abas) por lance, para A, I, Iyz, J e centroide. Até lá o gerador recusa essas formas com erro |
| Eixo e apoios da viga, DFS, alinhamento, excentricidade | `Viga.pontos`, `apoios`, `dfs`, `alinhamento`, `excentricidade` | — |
| Contorno, furos, espessura e rebaixo da laje; aberturas | `Laje`, `Abertura` (H.1) | Contorno da laje no pavimento-tipo com exceção: já resolvido por ocorrência (H.3) |
| Vínculo e molas da base | `Pilar.vinculo`, `mola_rotacao`, `mola_translacao` | Critério de edifício P18 |
| Divisores e redutores | `Viga.divisor_torcao`, `divisor_flexao`; critérios `inercia_*` | P6/P9/G1–G3 como critérios de edifício (G05) |
| Ligação viga–pilar | `Viga.engaste_inicio/fim`, `apoia_pilar_pelas_faces` | P1–P4, P12, T1, T2 como critérios (G05) |
| Juntas e corpos | Um edifício por corpo (D-82, 11/11/2026) | — (cada edifício gera o seu modelo) |
| Revisão e hash de origem | `revisoes.congelar` (H.4) | — |
| Materiais (E, G, ν) por fck | fck por elemento, planta e edifício | Regra do módulo de elasticidade pela NBR 6118, item 8.2.8, com teste (G04) |
| Malha da grelha | critério `grelha_espacamento_macica` | Origem e ângulo (G5) |

Campos novos no modelo físico: a geometria da seção dos pilares não retangulares (por lance) e a marca
"viga com torção" (G3). Os demais parâmetros que faltam são critérios (C.7, Central de critérios). Os
campos novos entram com o gerador (G05), não no G01; até lá, pilar não retangular não gera seção.

## 12. Perguntas para o Eng. Rodrigo

- **Q1 — Sinais.** Aprovar a convenção interna da seção 2.4 (N positivo de tração; momentos pelo vetor
  na face positiva) com conversão para "momento positivo traciona embaixo" na tela e nos dimensionadores?
- **Q2 — Cota do eixo da viga no pórtico.** O eixo da barra de viga fica na cota do piso (como a grelha) ou
  no centroide da seção (cota − DFS − h/2), ligado ao nó do pilar na cota da planta por offset rígido
  vertical, sem nó a mais no pilar? A proposta da seção 3 é a segunda, por ser **fiel à geometria**; não
  é "a favor da segurança", e a escolha muda a rigidez do pórtico. O CT-C5 mostra o que o TQS faz.
  Registrado como D-22.
- **Q3 — Diafragma.** Aprovar: (b) inércia lateral elevada (P16, como o TQS) no perfil de validação, e (a)
  restrição mestre–escravo como alternativa declarada?
- **Q4 — Ordem de implementação.** Começar o gerador pelo pórtico do Modelo IV (barras de pilares e vigas,
  sem grelha), depois a grelha do pavimento isolado (ANA-01), depois a transferência (ANA-02)? É a ordem
  que permite comparar o CT-C1 e o CT-C5 primeiro.
- **Q5 — Pilar nascendo em laje.** No Modelo IV, tratar como carga concentrada na grelha da laje (com aviso
  de que a laje é transição), sem nó no pórtico abaixo dele?

## 13. Como isto vira teste (para o G04 e o G05)

Cada regra acima ganha teste com oráculo escrito à mão antes do código:

- offset vertical da viga (Q2): nó de viga em `cota − dfs − h/2` e momento de transporte da força
  horizontal pelo braço vertical, à mão;
- dois conjuntos de rigidez (com e sem MULAXI): a combinação soma resultados das duas análises, e o
  snapshot declara a aproximação;
- nós e barras de um pórtico de um pavimento com dois pilares e uma viga: coordenadas, IDs estáveis e
  origem com intervalos esperados;
- offset de ligação viga–pilar: comprimento do trecho deformável = vão livre + 2·0,3·h (método 2, T2),
  conferido à mão;
- transporte do esforço do eixo para a face: o braço aparece uma vez (força × offset);
- seção retangular: `J` contra a tabela de Timoshenko & Goodier; seção L: soma de retângulos com o coeficiente de Saint-Venant de cada relação de lados;
- grelha: soma das cargas nas barras = carga total da laje (resultante) e momento em relação a dois eixos;
- transferência grelha → pórtico: balanço de força e momento;
- determinismo: gerar duas vezes com as listas em ordem diferente dá o mesmo hash;
- diagnósticos: um caso por achado da seção 10.
