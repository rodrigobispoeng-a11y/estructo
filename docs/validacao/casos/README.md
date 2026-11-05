# Roteiros dos casos de comparação com o TQS (CT-01 a CT-04, CT-C1 a CT-C5)

Item E.8 do ROADMAP (ponto de validação). Base: PLANEJAMENTO 6.1, 19.1, 19.1A, 19.2, 19.3 e 19.4;
`docs/validacao/PROTOCOLO-TQS.md` (seção 6.1); `docs/validacao/parametros-calibracao.md` (ids
`PC-NN`); `docs/validacao/TOLERANCIAS.md` (ids `TOL-...`, **v1-proposta, não aprovada**); esquema
`estructo/validacao/manifesto.py`. Dúvidas deste item: `docs/DUVIDAS.md`, **D-19**.

Estado: **proposta** (05/11/2026), aguarda o Eng. Rodrigo. Nada aqui é resultado do TQS nem
paridade. Os números dos roteiros são **oráculos do agente** (cálculo manual) ou valores
**prescritos** de entrada; nenhum foi lido no TQS.

## 1. Para que servem

Cada roteiro diz ao Eng. Rodrigo o que modelar no TQS V22, como configurar, o que extrair e o que
comparar. Os casos são pequenos e cada um isola um efeito:

| Caso | Roteiro | Efeito isolado | VAL | Domínio | Modelo TQS | Execuções | PC que muda |
|---|---|---|---|---|---|---|---|
| CT-01 | [CT-01.md](CT-01.md) | Barra: axial, flexão em dois planos, torção de equilíbrio | 01–03 | ELEM | IV | 1 | — |
| CT-02 | [CT-02.md](CT-02.md) | Elemento girado 30°, viga excêntrica, momento no eixo × face | 01–03 | ELEM | IV | 1 | — |
| CT-03 | [CT-03.md](CT-03.md) | Pórtico plano e espacial: reações, esforços concomitantes, deformada | 02–03 | ELEM | IV | 1 (2 edifícios) | — |
| CT-04 | [CT-04.md](CT-04.md) | Rótulas, apoio elástico (viga sobre viga), diafragma, mecanismo (caso de falha: decisão, sem número) | 00–03 | ELEM | IV | 1 (3 edifícios) | — |
| CT-C1 | [CT-C1.md](CT-C1.md) | Ligação viga–pilar: trecho rígido; flexibilização | 03 | ELEM | IV | 3 (ref, A, B) | PC-10; PC-11 |
| CT-C2 | [CT-C2.md](CT-C2.md) | MULAXI padrão × 1,0 | 03 | ELEM | IV | 2 (ref, A) | PC-12 |
| CT-C3 | [CT-C3.md](CT-C3.md) | Divisor de torção de vigas; de lajes | 03 | ELEM | IV | 5 (ref, A1, A2, B1, B2) | PC-13; PC-22 |
| CT-C4 | [CT-C4.md](CT-C4.md) | Laje lisa sobre pilares: apoio elástico; plastificação | 03 | ELEM | IV (a conferir) | 3 (ref, A, B) | PC-23/24; PC-25 |
| CT-C5 | [CT-C5.md](CT-C5.md) | Redutores de rigidez: Pórtico ELU × ELS; redutores padrão × 1,0 | 02–04 | ELEM | IV | 2 (ref, A) | PC-14 (e PC-02, PC-07 lidos) |

Manifestos de rascunho (um por caso): `docs/validacao/casos/manifestos/CT-xx-r01.manifesto.json`.

**Paridade nunca é presumida** (CLAUDE.md, PROTOCOLO seção 7). Os oráculos servem para testar o
Estructo com cálculo independente e para entender o TQS; a comparação Estructo × TQS só vale depois
de o caso ser executado, conferido e aceito, com as tolerâncias aprovadas.

## 2. Ordem sugerida de execução

1. CT-01, CT-02 e as partes A/B e D do CT-04 (só carga vertical, sem vento: os mais simples).
2. CT-03 e a parte C do CT-04 (força horizontal).
3. Calibradores: CT-C1, CT-C2, CT-C3, CT-C4, CT-C5 (19.4: antes de qualquer edifício CT-06+).

Antes de qualquer comparação: tolerâncias aprovadas (E.7) e PC-90/PC-91/PC-50 lidos e registrados
(mapa, seção 5). A modelagem pode começar antes, porque não depende das tolerâncias.

## 3. Convenções comuns a todos os roteiros

### 3.1 Eixos, cotas e nomes
- Eixos globais: **X** para a direita e **Y** para cima na planta; **Z** vertical para cima.
  Origem no centro do pilar P1, na cota da fundação.
- Coordenadas de planta em **cm** (como no Modelador do TQS). Centro de pilar = ponto de inserção.
- Pavimentos: Fundação na cota 0,00; pavimento 1 na cota +3,00 m (nível osso, D-08); pé-direito
  3,00 m em todos os casos. Nos casos de 4 pavimentos: +3,00, +6,00, +9,00, +12,00.
- Nomes de pilares (P1, P2...), vigas (V1...) e lajes (L1...) como nos croquis. Se o TQS
  renumerar, anotar a correspondência no manifesto (campo `observacoes`) antes de extrair.
- Eixo das vigas passando pelo **centro** dos pilares, salvo onde o roteiro diz outra coisa
  (CT-02, pórtico C). "Face" = face do pilar (ou da viga de apoio) na direção do eixo da barra.

### 3.2 Materiais (todos os casos)
- Concreto **C30**, agregado **granito ou gnaisse** (αE = 1,0). Aço CA-50 (não afeta a análise).
- Valores de referência do Estructo (NBR 6118:2014, perfil de validação):
  - Eci = αE · 5600 · √fck = 5600 · √30 = **30 672 MPa** (8.2.8);
  - αi = 0,8 + 0,2 · 30/80 = 0,875; Ecs = αi · Eci = **26 838 MPa** (8.2.8);
  - Gc = Ecs / 2,4 = **11 183 MPa** (8.2.9); ν = 0,2 (8.2.9);
  - peso específico do concreto armado 25 kN/m³ (8.2.2).
- Qual E o TQS usa em cada pórtico **não é conhecido** (PC-07, D-17 P3): o Eng. Rodrigo lê na V22
  e registra. Os oráculos de deslocamento são dados com **Ecs**; com Eci, multiplicar por
  Ecs/Eci = 0,875. Esforços dos casos com um só material não dependem de E.
- Classe de agressividade II e cobrimentos padrão do TQS (não afetam a análise linear).

### 3.3 Cargas e casos
- Unidades de entrada no TQS: **tf, tf/m, tf/m², cm, m** (como o TQS pedir). Os oráculos estão em
  tf, tf·m e mm; no Estructo, 1 tf = 9,80665 kN (ADR-0001), conversão só na borda.
- "Carga aplicada" = carga lançada pelo roteiro, como **permanente adicional** (sem parcela
  acidental), salvo onde o roteiro indica "acidental". Se o TQS pedir a parcela acidental de uma
  carga permanente, informar zero (a conferir no TQS).
- Peso próprio: gerado pelo TQS. É comparado **à parte** (caso simples de peso próprio, VAL-02),
  porque depende da convenção de sobreposição de volumes viga × pilar × laje (D-19 P7).
- Compara-se por **caso simples** (peso próprio, carga aplicada, vento/força horizontal), não por
  combinação, para não depender da divisão dos ponderadores por 1,4 (PC-91). Exceções: CT-03
  (vetor concomitante) e CT-C5 (γz), que dizem qual combinação ler.
- Vento: só nos casos com força horizontal (CT-03, CT-04C, CT-C1, CT-C2, CT-C5).

### 3.4 Força horizontal H
- **Preferência:** força horizontal concentrada nos nós do topo dos pilares, dividida em partes
  iguais (H/2 por nó num pórtico plano, H/4 num pórtico de quatro pilares), H = 1,00 tf no sentido
  +X. Se a V22 permitir esse lançamento (D-19 P2), usar.
- **Alternativa:** um caso de vento com a configuração da tabela abaixo. A força que vale é a que o
  TQS **listar** para o pavimento (grandeza VAL-02); os oráculos estão por 1,00 tf e escalam
  linearmente. Conferir se a listagem não é desaprumo apresentado como vento (PC-65).

| Parâmetro de vento (PC-60/61) | Valor prescrito |
|---|---|
| V0 | 30 m/s |
| S1 | 1,00 |
| S2 | categoria IV, classe A |
| S3 | 1,00 |
| Coeficiente de arrasto | 1,00, informado (não calculado), se o TQS permitir |
| Ângulos | só 0° (+X); CT-C5 também 90° (+Y) |

### 3.5 Parâmetros prescritos nos casos CT-01 a CT-04 (compatibilização)
Para que o oráculo manual valha, os casos elementares fixam os parâmetros de calibração em valores
"neutros". Cada valor é **registrado no manifesto como lido na tela** depois de ajustado. Os
efeitos dos valores padrão são estudados nos calibradores.

| PC | O que | Valor nos CT-01 a CT-04 | Por quê |
|---|---|---|---|
| PC-01 | Modelo | IV | primeiro modelo a validar (D-05) |
| PC-03 | Efeito incremental | desligado | tira a sequência construtiva |
| PC-05, PC-06, PC-75 | P-Delta, dinâmica, NLFG | desligados | análise linear de 1ª ordem |
| PC-07 | E de cada pórtico | **ler** | oráculo dado com Ecs e fator 0,875 |
| PC-10 | Trecho rígido (OFFRIG) | **desligado** | oráculos sem trecho rígido (o CT-C1 estuda) |
| PC-11 | Flexibilização viga–pilar | **desligada** | ligações rígidas (o CT-C1 estuda) |
| PC-12 | MULAXI | **1,0** | rigidez axial real dos pilares (o CT-C2 estuda) |
| PC-13 | Divisor de torção de vigas | padrão, **ler** | os oráculos não dependem dele, salvo a rotação do CT-01 B |
| PC-14 | Redutores do Pórtico ELU | **1,0** em vigas e pilares | esforços do ELU com rigidez integral (o CT-C5 estuda) |
| PC-15 | Diafragma no Modelo IV | **ler** | o CT-04 C revela |
| PC-50 | Base | engastada, SISEs desligado | oráculos com base engastada |
| PC-90, PC-91 | Combinações, divisão por 1,4 | **ler** | compara-se por caso simples |

Se algum desses valores não puder ser ajustado na V22, registrar o valor lido e marcar no manifesto
uma limitação "afeta a conclusão" para as grandezas atingidas.

### 3.6 O que extrair (todos os casos)
Só formatos documentados (CLAUDE.md): listagens texto, relatórios e DXF. Nomes exatos de arquivo a
conferir na V22 (D-19 P13):
- listagem/relatório do **pórtico espacial ELU**: esforços por barra nas extremidades (e nas seções
  intermediárias, se houver), reações de apoio, por caso simples;
- listagem do **pórtico espacial ELS**: deslocamentos e rotações nodais por caso simples;
- **cargas na fundação** (reações por pilar, por caso);
- quando houver laje: **GREANA01.LST** (grelha) e a listagem de reações da grelha;
- CT-C5: relatório de **estabilidade global** (γz) e as forças de vento por pavimento;
- tela "sobre" ou equivalente com **versão e build**, e a lista de **módulos** usados.

Capturas de tela ajudam a conferir, mas **nunca** são fonte de valor (o manifesto recusa).

### 3.7 Entrega e guarda
- Tudo vai para o repositório **privado** `estructo-baselines`, em `casos/CT-xx/r01/tqs/`, como
  saiu do TQS, sem editar (PROTOCOLO 6.2 e 6.4). Nada do TQS entra neste repositório público.
- Calibradores: cada execução numa **cópia da pasta do edifício** (`CTC1-ref`, `CTC1-A`, ...),
  no **mesmo build**; entre ref e a variante muda **só** o parâmetro indicado no roteiro.
- Anotar qualquer opção que não esteja no roteiro e qualquer mensagem de aviso do processamento.

## 4. Manifestos de rascunho

- Um JSON por caso em `manifestos/`, estado `rascunho`, válido pelo validador:
  `.venv\Scripts\python -m estructo.validacao.manifesto docs\validacao\casos\manifestos\CT-01-r01.manifesto.json`
  (PowerShell 5.1 e 7). O teste `tests/test_roteiros_casos.py` valida todos.
- **Não têm nenhum valor do TQS**: `build_tqs` vazio, sem módulos, sem arquivos, sem commit, sem
  `fonte` nas grandezas. Parâmetros com `<...>` são marcadores para o texto lido na tela da V22.
- Na execução, o Eng. Rodrigo (ou o agente, com os arquivos entregues) copia o rascunho para o
  `estructo-baselines`, troca os marcadores pelo texto lido, preenche build, módulos, arquivos
  (caminho e SHA-256), commit e `fonte` de cada grandeza, e avança para `executado` (PROTOCOLO
  6.2). O manifesto real fica **só** no privado (D-15, hipótese 5).
- `tolerancia_ref` aponta para ids da **v1-proposta** do E.7; se o Eng. Rodrigo mudar algum id na
  aprovação, os rascunhos mudam junto.
- Calibradores: as execuções ref/A/B ficam **no mesmo manifesto**, com o prefixo da variante no id
  da grandeza (`ref-...`, `a-...`) e, no parâmetro que varia, o valor de cada variante no texto.
  Motivo: o esquema não aceita id `CT-C1a` e cada manifesto tem um só build. Hipótese a aprovar
  (D-19 P5).

## 5. Como os oráculos foram obtidos

- Fórmulas da resistência dos materiais e do método dos deslocamentos, escritas passo a passo em
  cada roteiro, com a hipótese de cada uma (Euler–Bernoulli; com e sem deformação por cortante;
  com e sem deformação axial). Livros de referência das fórmulas clássicas: S. P. Timoshenko e
  J. M. Gere, *Mechanics of Materials*; J. C. Sussekind, *Curso de Análise Estrutural*, vol. 2 e 3
  (método dos deslocamentos); W. C. Young e R. G. Budynas, *Roark's Formulas for Stress and
  Strain*, 7ª ed., tabela 10.7 (constante de torção do retângulo); S. Timoshenko e
  S. Woinowsky-Krieger, *Theory of Plates and Shells*, 2ª ed., tabela 8 (placa quadrada
  simplesmente apoiada). As páginas não foram conferidas nesta sessão: as fórmulas são as
  clássicas e estão deduzidas no próprio roteiro.
- O agente conferiu todos os números com um cálculo matricial próprio de pórtico espacial, feito
  fora do repositório só para essa conferência (diferenças abaixo de 0,01 %). Esse cálculo **não**
  é o Estructo nem o TQS.
- Onde o caso não tem solução fechada (hiperestático com muitas incógnitas, lajes), o roteiro dá só
  **verificações exatas** (equilíbrio, simetria, cinemática, proporção) e tendências; números
  aproximados, quando aparecem, são marcados "estimativa, não é oráculo".

## 6. O que o Eng. Rodrigo precisa validar (E.8)

1. As geometrias, cargas e prescrições de parâmetro de cada caso (seção 3.5 e roteiros).
2. As hipóteses da D-19 (modelagem dos casos elementares no TQS, força horizontal, variantes no
   mesmo manifesto, rascunhos no repositório público, entre outras).
3. A lista de grandezas e o id de tolerância de cada uma (depende da aprovação do E.7).
4. Os pontos "a conferir no TQS" de cada passo a passo (nomes de menu e opções que o agente não
   pôde ver).
