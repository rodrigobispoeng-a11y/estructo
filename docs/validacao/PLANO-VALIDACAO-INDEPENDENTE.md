# Plano de validação independente do TQS

**26/11/2026 • PLANEJAMENTO 19.5 • Proposta, AGUARDA VALIDAÇÃO do Eng. Rodrigo (item VI.0 do ROADMAP)**

Pedido do Eng. Rodrigo (26/11/2026): validar o programa ao final sem depender só dos testes contra o TQS. Uma
comparação com o TQS mostra que os dois programas concordam **com aqueles critérios ligados daquele jeito**. Ela
não prova que a regra é geral. Se uma hipótese, um critério ou uma configuração do TQS entrar no motor do Estructo
como se fosse regra, o programa fica "viciado": acerta os casos comparados e erra fora deles.

Este plano não muda o papel do TQS. O TQS continua sendo o baseline de aceite da análise e do dimensionamento
(PLANEJAMENTO 19.1, protocolo em `PROTOCOLO-TQS.md`, tolerâncias v1 em `TOLERANCIAS.md`). O plano acrescenta
camadas de verificação **que não dependem do TQS**, para que nenhuma verificação do Estructo tenha um oráculo só.

Nada aqui foi implementado. É só o plano: as camadas, a matriz de casos por elemento, as fontes, o esquema dos
critérios e as propriedades que serão testadas. Os testes saem depois, item por item, pelo fluxo normal do ROADMAP
(fase VI).

---

## 1. Princípios

1. **Duas fontes de natureza diferente.** Uma verificação só é dada como validada quando concorda com pelo menos
   dois oráculos de naturezas diferentes (seção 3): por exemplo, a norma aplicada à mão e um exemplo de livro, ou um
   livro e uma propriedade invariante. O TQS conta como mais uma fonte, nunca como a única.
2. **A norma é o oráculo, não o programa de referência.** Toda regra do motor cita o item da NBR (ou o livro) de
   onde vem. Uma regra que só se justifica porque "o TQS faz assim" vira **critério configurável** na Central de
   critérios (PLANEJAMENTO 7.2), com o padrão do TQS e a origem anotada. Ela não fica embutida no motor.
3. **Oráculo escrito antes do código rodar.** Os valores esperados de um caso novo entram num commit próprio, antes
   do commit que roda o motor contra eles. O histórico do git prova que o oráculo não foi ajustado depois de ver o
   resultado (CLAUDE.md: nunca ajustar oráculo, tolerância ou baseline).
4. **Motor portado de um app da família não é fonte independente.** O Estructo traz os motores do SapataCalc,
   FundaCalc, MuroCalc, CalcPunc e FNSvigas. Comparar o Estructo com o app de origem é teste de **regressão do
   porte**. O que é independente são os oráculos que o app já tinha (livros e GEO5), e esses vêm junto com o motor.
5. **Fonte ligada ao TQS não conta como independente dele.** Isso vale para o Kimura (*Informática aplicada em
   estruturas de concreto armado*, autor da TQS), para os manuais e o docs.tqs.com.br e para os critérios do TQS.
   Essas fontes servem para entender o TQS, não para confirmá-lo.
6. **O plano procura as divergências, não os acertos.** Toda divergência entre fontes é classificada pelas
   categorias da 19.2 (entrada, transformação, carga, solver, extração, dimensionamento, detalhamento,
   versão/regras, referência incompleta), mais uma categoria nova: **critério** (os dois estão certos com critérios
   diferentes).
7. **Ambiguidade da norma não se resolve no código.** Ela vai para `docs/duvidas/`, recebe a hipótese mais
   conservadora e aparece marcada como hipótese na memória (CLAUDE.md).

## 2. As camadas

| # | Camada | O que pega | O que não pega |
|---|---|---|---|
| C1 | Norma como oráculo, com testes de fronteira | Limite errado, desigualdade invertida, item esquecido, edição trocada | Erro de modelagem ou de integração |
| C2 | Soluções analíticas fechadas | Erro de formulação, unidade, sinal, transformação, integração | Casos sem solução fechada |
| C3 | Exemplos publicados e ensaios | Erro de interpretação da norma, hipótese implícita | Combinações que o livro não cobre |
| C4 | Outros programas | Erro de solver e de idealização num caso grande | Hipótese que os dois programas compartilham |
| C5 | Varredura combinatória dos critérios (pairwise) | Efeito cruzado de critérios, critério que "quebra" outro | Valor exato (precisa de C6 ou de C4 como oráculo) |
| C6 | Testes de propriedade (invariantes e relações metamórficas) | Vício de caso escolhido a dedo, borda do domínio, instabilidade numérica | Erro que preserva a propriedade |
| C7 | Testes de mutação | Teste fraco que passaria mesmo com o código errado | — (mede as outras camadas) |
| C8 | Verificação formal seletiva (Lean 4), piloto | Fórmula fechada derivada errada, regras contraditórias | O código Python e o ponto flutuante |
| C9 | Rastreabilidade | Resultado sem origem, critério que age em silêncio | — (torna as divergências explicáveis) |
| C10 | Edifícios reais executados | Situação real que nenhum caso sintético cobre | — (última camada, olha as divergências) |

### C1. Norma como oráculo, com testes de fronteira

- Cada dispositivo normativo usado no código ganha uma **ficha** numa matriz normativa
  (`docs/validacao/matriz-normativa/<norma>.md`). A ficha traz o item, o módulo e a função que aplicam o item, os
  testes que o cobrem e a edição (2014 ou 2023 com a Emenda 1:2026). A ficha cita o item e escreve a fórmula, sem
  reproduzir o texto da norma.
- Todo limite é testado **dos dois lados e no limite**: um pouco abaixo, exatamente no limite e um pouco acima. Exemplos
  são x/d no limite de ductilidade, λ1 da dispensa dos efeitos de 2ª ordem, ρ mínimo e máximo, smáx dos estribos,
  ℓb,mín, a classe de agressividade nos cobrimentos e fck = 50 MPa, onde as fórmulas do grupo II começam.
- O teste usa só a norma aplicada à mão, com as contas escritas no próprio teste.
- A cobertura é medida: um item citado no código sem ficha, ou uma ficha sem teste de fronteira, aparece no
  relatório de cobertura normativa (seção 6) como lacuna.
- O caso "delta 2014→2026" da 19.1A entra aqui. É o mesmo modelo rodado nos dois perfis, com a diferença explicada
  item a item.

### C2. Soluções analíticas fechadas

São casos em que o resultado exato é conhecido e não depende de programa nenhum. Parte já existe (Timoshenko e Gere
no solver; Timoshenko e Woinowsky-Krieger nas placas; Bares nas lajes; Blévot e Frémy nos blocos).

- **Barras:** biapoiada, engastada, balanço, viga contínua de dois e três vãos (método das forças), carga
  concentrada, distribuída e momento aplicado; torção uniforme; flambagem de Euler nos quatro casos de vinculação;
  pórtico plano de um andar com solução pelo método dos deslocamentos feita à mão.
- **Placas:** Navier para a placa simplesmente apoiada, Lévy e as tabelas de Bares e de Czerny; *patch tests* dos
  elementos de placa e de casca (MacNeal e Harder, 1985).
- **Seções:** retangular, T e circular na flexão simples e composta, com a integração do parábola-retângulo feita
  em forma fechada; área, inércia e centroide de seções L, U e T, conferidos contra a fórmula.
- **Fundações:** bloco de 2, 3 e 4 estacas por bielas (Blévot e Frémy); distribuição das reações nas estacas pelo
  método clássico (Nokkentved, Ri = N/n ± My·xi/Σx² ± Mx·yi/Σy²); sapata rígida com tensão linear (núcleo central,
  e ≤ B/6).
- **Empuxos:** Rankine ativo, passivo e em repouso (Jaky); Coulomb com a redução para Rankine quando δ = β = 0 e o
  paramento é vertical; acréscimo de empuxo da sobrecarga uniforme; empuxo hidrostático.

### C3. Exemplos publicados e ensaios

**Classes de fonte** (HANDOFF, Lição aprendida 7):

| Classe | Fonte | Uso |
|---|---|---|
| A | Norma aplicada à mão; livro consagrado com autor, edição e página; boletim (fib, CEB, IBRACON); ensaio publicado em periódico | Oráculo |
| B | Tese ou dissertação com dados e resultados publicados (Bavaresco 2016, Melges 1995, a tese de blocos com pilares de geometria complexa na pasta do projeto) | Oráculo, com a hipótese conferida |
| C | Apostila, notas de aula, TCC, planilha, curso | Só conferência, nunca oráculo único |
| P | Programa (TQS, SAP2000, GEO5, CAST, FTOOL, apps da família) | Comparação (C4), nunca oráculo único |

**Achado do levantamento de 26/11.** As notas de aula do Bastos (UNESP: flexão, cortante, torção, sapatas 2019,
lajes 2023) são usadas como oráculo em cerca de 15 testes do Estructo e nos testes de bibliografia do FNSvigas. Pela
classe C, cada uma dessas verificações precisa ganhar uma fonte A ou B ao lado (item VI.3 do ROADMAP). Nenhum
teste existente é apagado nem alterado: o oráculo novo entra como um teste a mais.

**Fontes candidatas por tema** (a página e o exemplo de cada caso são levantados no item da matriz, antes de
escrever o teste; o que não estiver no material do escritório entra na lista de pedidos da seção 7):

| Tema | Fontes A | Fontes B |
|---|---|---|
| Flexão, cortante e torção em vigas | Carvalho e Figueiredo Filho, *Cálculo e detalhamento de estruturas usuais de concreto armado*, v. 1, 4ª ed. (2014); Araújo, *Curso de concreto armado*, v. 1 e 2, 4ª ed. (2014); Fusco, *Estruturas de concreto: solicitações normais* e *solicitações tangenciais*; Leonhardt e Mönnig, *Construções de concreto*, v. 1 a 3; IBRACON, *Comentários e exemplos de aplicação da NBR 6118* | — |
| Pilares: flexo-compressão normal e oblíqua, 2ª ordem local | Araújo, v. 3; Carvalho e Pinheiro, *Cálculo e detalhamento...*, v. 2, 2ª ed. (2013); Fusco, *solicitações normais*; IBRACON, *Comentários e exemplos*; Timoshenko e Gere, *Theory of elastic stability* (estabilidade) | Ensaios de pilares publicados (a levantar) |
| Lajes maciças e nervuradas | Carvalho e Figueiredo Filho, v. 1, cap. 3 e 4 (já usado); Araújo, v. 2 e 4; Timoshenko e Woinowsky-Krieger, *Theory of plates and shells*, 2ª ed.; tabelas de Bares e de Czerny | — |
| Punção | IBRACON, *Comentários e exemplos*; fib Model Code 2010; ensaios publicados (bases de Regan e de Muttoni) | Melges (1995), já usado pelo CalcPunc |
| Sapatas | Calavera, *Cálculo de estructuras de cimentación*; CEB-70 (já usado pelo SapataCalc); Bowles, *Foundation analysis and design*, 5ª ed. (1996); Montoya, Meseguer e Morán, *Hormigón armado* | — |
| Blocos sobre estacas | Blévot e Frémy (1967), ensaios (já usado); Adebar, Kuchma e Collins (1990), ensaios (ACI Structural Journal); Montoya et al.; Calavera; Leonhardt e Mönnig, v. 3 | Bavaresco (2016), VF-05 e VF-06; tese de blocos com pilares de geometria complexa (pasta do projeto) |
| Estacas: capacidade de carga | Cintra e Aoki, *Fundações por estacas* (2010); Velloso e Lopes, *Fundações*, v. 2 (2010); Décourt e Quaresma; Aoki e Velloso (já usados pelo FundaCalc) | — |
| Muros e empuxos | Das, *Principles of foundation engineering*, 7ª ed. (já usado pelo MuroCalc); Moliterno, *Caderno de muros de arrimo*; Marchetti, *Muros de arrimo*; Bowles (1996) | — |
| Análise matricial e estabilidade global | McGuire, Gallagher e Ziemian, *Matrix structural analysis*, 2ª ed. (2000); Timoshenko e Gere; NAFEMS (*benchmarks* padrão); Chopra, *Dynamics of structures* (modal) | — |
| Ancoragem, emendas e detalhamento | Fusco, *Técnica de armar as estruturas de concreto*; Leonhardt e Mönnig, v. 3; IBRACON, *Comentários e exemplos* | — |

### C4. Outros programas

- **Regra.** Um programa nunca é oráculo único. Quando dois programas discordam, a hipótese que causa a diferença
  tem de ser escrita antes de escolher um lado. Quando concordam, isso não dispensa as camadas C1 a C3.
- **TQS (V26.8.42, baseline de aceite).** Segue o protocolo e as tolerâncias aprovadas. Uma novidade: o conjunto
  pairwise de critérios (C5) é rodado também no TQS, o que torna viável a varredura que o Eng. Rodrigo descreveu, em
  dezenas de rodadas e não em milhares.
- **Análise:** FTOOL (PUC-Rio, gratuito) para pórticos planos; SAP2000 ou Robot, se o escritório tiver licença; e
  OpenSees ou Code_Aster como programas externos. O Code_Aster é GPL, mas roda à parte, sem ligação com o Estructo,
  e só os resultados entram no repositório.
- **Bielas e tirantes:** CAST (Kuchma, UIUC) ou AStrutTie, para os casos VG-01 a VG-06 já preparados em
  `blocos-grade/`. Os casos VF-01 a VF-08 de `blocos-flexiveis/` vão para um modelo sólido em outro programa.
- **Geotecnia:** GEO5 (os casos de fichas do MuroCalc e do SapataCalc).
- **Apps da família:** servem como regressão do porte (princípio 4), não como fonte independente.

### C5. Varredura combinatória dos critérios (pairwise)

**Por que pairwise.** Testar todas as combinações de, digamos, 30 critérios com 3 valores cada é inviável (3³⁰
casos). A maior parte dos defeitos de interação aparece entre **dois** fatores. Um arranjo *pairwise* (todas as
combinações dois a dois aparecem em pelo menos um caso) cobre isso com algumas dezenas de casos por elemento.
Onde três critérios interagem sabidamente, usa-se cobertura **3-wise** só naquele grupo.

**Classificação dos critérios do catálogo** (`estructo/criterios/catalogo`, 26/11: Análise 65, Vigas 39, Pilares
50, Lajes 84, Fundações 28, Muros 10, com repetições entre categorias):

| Tipo | Exemplos | Tratamento |
|---|---|---|
| N: normativo | γc, γs, γf, ψ0, ψ1, ψ2 | Não entra no pairwise. É coberto em C1, com o valor da norma e os valores-limite admitidos |
| M: modelagem e análise | divisores de torção, flexibilização das ligações, trecho rígido, molas da base, plastificação, MULAXI, redutores de inércia, espaçamento da grelha | **Pairwise.** É aqui que mora o vício do TQS |
| D: dimensionamento e detalhamento | bitolas, métodos de reação dos blocos, solução da treliça, α_b, M1d,mín, variação de seção, emenda por traspasse, faixas das lajes (M̄ × maior) | **Pairwise**, com 3-wise nos grupos que interagem |
| V: visual e desenho | escalas, cores, posição do estribo, mapas de cores | Fora do pairwise de cálculo; coberto pelos testes de desenho |

**Níveis de cada fator.** Um critério de escolha usa todas as opções. Um sim/não usa os dois valores. Um numérico usa
o mínimo admitido, o padrão e o máximo admitido, mais o "desligado" quando o critério é uma chave 0/1 no estilo do
TQS.

**Restrições.** Combinações sem sentido são excluídas por regra (por exemplo, um critério de reações que não se
aplica a um método escolhido). As restrições ficam escritas junto da matriz, para não esconder um caso válido.

**Grupos 3-wise iniciais (proposta):**
- pilares: α_b (caso d), M1d,mín (parcelas e se altera M_b) e γf,máx de M0;
- lajes: M̄ × maior das demais, pm1/pm2 e economia mínima das faixas;
- blocos: método das reações, estacas sem tração e solução da treliça;
- análise: flexibilização das ligações, trecho rígido e divisor de torção das vigas.

**Ferramenta.** Um gerador determinístico, com semente fixa e restrições declaradas: PICT (Microsoft, licença MIT)
ou `allpairspy` (MIT). A matriz gerada fica versionada em `docs/validacao/pairwise/<elemento>.json`, para que a mesma
lista rode no Estructo e no TQS.

**Oráculo de um caso pairwise.** Um caso pairwise não tem resposta de livro. Ele é conferido de quatro formas:
1. pelas **propriedades invariantes** (C6), que têm de valer em todo caso;
2. por **relações metamórficas**: mudar um critério mexe no resultado para o lado previsto pela mecânica. Por
   exemplo, aumentar o divisor de torção das vigas não aumenta o momento torçor delas; ligar a flexibilização das
   ligações não reduz o momento positivo no meio do vão; aumentar γc não reduz As;
3. pela **rodada do mesmo conjunto no TQS**, quando o critério tem equivalente lá (mapa em
   `parametros-calibracao.md`). Aqui a diferença classificada como "critério" é esperada e explicada;
4. por uma **implementação de referência**, onde houver: uma segunda conta, escrita direto da fórmula e separada do
   motor (programação em N versões), para as verificações locais simples.

**Tamanho estimado** (ordem de grandeza, a confirmar quando a matriz for gerada): 25 a 45 casos por elemento, e de
150 a 250 casos no total, sobre poucos modelos-base por elemento.

### C6. Testes de propriedade

Milhares de casos aleatórios, com semente fixa e reprodutível, e entradas sorteadas dentro do domínio válido
(geometria, materiais, cargas, critérios). Cada caso confere propriedades que têm de valer **sempre**. Isso pega o
vício que um caso escolhido a dedo esconde.

- **Ferramenta:** Hypothesis. A licença é MPL 2.0, só para teste e sem ir no pacote distribuído; ela tem de ser
  registrada na tabela de licenças antes de entrar (CLAUDE.md).
- **Duas rodadas:** a suíte normal roda cerca de 200 exemplos por propriedade; uma rodada longa, noturna, no
  Predator, roda de 10 000 a 100 000.
- **Caso mínimo:** todo contraexemplo encontrado é reduzido ao caso mínimo e vira um teste fixo.

As propriedades por elemento estão na seção 5.

### C7. Testes de mutação

Um testador de mutação (`mutmut`, BSD) troca operadores e constantes do motor (`<` por `<=`, `1,4` por `1,5`, um
sinal) e roda os testes. Se os testes continuam passando com o código errado, eles são fracos. Essa camada não
valida o programa, mas **mede se as outras camadas pegariam um erro**.

- Roda por módulo de cálculo, só no Predator e fora do CI de cada PR.
- Meta proposta para os módulos de dimensionamento: pelo menos 80 % dos mutantes mortos. Os sobreviventes são
  revistos um a um: ou viram teste novo, ou são registrados como equivalentes.

### C8. Verificação formal seletiva (Lean 4), piloto

Pergunta do Eng. Rodrigo (26/11). O Lean 4, com a biblioteca Mathlib (licença Apache 2.0, sem ir no pacote
distribuído), prova teoremas matemáticos. Ele não verifica o programa Python nem a aritmética de ponto flutuante.
O uso proposto é restrito:

1. **Provar as fórmulas fechadas que o motor usa**, que passam a ser oráculos sem autor externo. Exemplos:
   a resultante e o braço do diagrama parábola-retângulo e a equivalência com o retangular simplificado
   (0,8x e 0,85fcd para fck ≤ 50 MPa); Coulomb reduzindo a Rankine quando δ = β = 0; o equilíbrio da treliça do bloco
   de 2 estacas.
2. **Provar que regras não se contradizem.** Por exemplo, para toda seção do domínio admitido, As,mín ≤ As,máx, e os
   limites de espaçamento e de cobrimento admitem pelo menos um arranjo de barras.
3. **Provar monotonicidades** que viram propriedades da C6. Por exemplo, MRd cresce com As na flexão simples
   dentro do domínio dúctil.

**Piloto:** de 5 a 10 lemas, da flexão simples e dos empuxos, numa pasta própria `formal/`, fora do pacote e com CI
separado. Ao fim do piloto, o Eng. Rodrigo decide se vale estender. O que fica de fora do Lean: a análise por
elementos finitos, as malhas e as tolerâncias numéricas (essas ficam com C2 e C6).

### C9. Rastreabilidade

PLANEJAMENTO 7.3 ("Por quê?") e 7.4 (memorial).

- Todo resultado de dimensionamento e de detalhamento carrega o item normativo, os critérios que o afetaram (com o
  valor efetivo e o escopo de onde veio: padrão, escritório, edifício, pavimento ou elemento) e a combinação
  governante.
- Um teste processa o edifício-modelo e falha se algum resultado sair sem origem.
- Quando o Estructo diverge do TQS, o relatório põe lado a lado os critérios dos dois programas, para separar o erro
  da escolha de critério.

### C10. Edifícios reais executados

O CT-17b (19.3), ampliado para pelo menos três edifícios do escritório já executados, anonimizados e guardados no
repositório privado. A comparação é feita contra o **projeto aprovado e executado**, revisado por engenheiro, e não
contra uma rodada nova do TQS.

- O relatório lista **as divergências, não os acertos**, cada uma classificada (princípio 6).
- **Revisão cega opcional:** o Eng. Rodrigo julga as divergências sem saber qual lado é o Estructo.

## 3. Naturezas de oráculo (para o princípio 1)

| Natureza | Camadas |
|---|---|
| Norma à mão | C1 |
| Matemática exata | C2, C8 |
| Bibliografia e ensaio | C3 |
| Programa independente | C4 |
| Propriedade e relação metamórfica | C5, C6 |
| Projeto executado | C10 |

Uma verificação validada tem pelo menos duas naturezas diferentes, uma delas C1, C2 ou C3.

## 4. Matriz de casos por elemento

Legenda: ✓ = já existe no repositório (pode precisar de reforço); ○ = planejado; — = não se aplica. O número do caso
segue o padrão `VI-<elemento>-<nn>`. A fonte de cada caso é fixada no item correspondente do ROADMAP (fase VI),
antes de escrever o teste.

### 4.1 Análise global (pórtico, grelha, casca)

| Verificação | C1 | C2 | C3 | C4 | C6 | Fontes |
|---|---|---|---|---|---|---|
| Barra axial, flexão em dois planos e torção | — | ✓ | ○ | ○ FTOOL | ○ | Timoshenko e Gere; McGuire et al. |
| Pórtico espacial, offsets e elemento girado | — | ○ | ○ | ○ SAP2000/OpenSees | ○ invariância | McGuire et al. |
| Grelha de lajes e de vigas | — | ✓ | ○ | ○ | ○ | Timoshenko e Woinowsky-Krieger; Bares |
| Placa e casca (patch test, convergência de malha) | — | ○ | ○ NAFEMS | ○ Code_Aster | ○ convergência | MacNeal e Harder (1985); NAFEMS |
| Combinações (γf, ψ, número de combinações) | ○ fronteira | — | ○ | ✓ TQS | ○ | NBR 8681; NBR 6118, 11.7 |
| γz e P-Δ | ○ limites | ○ coluna de Euler | ○ | ✓ TQS (CT-11) | ○ | Timoshenko e Gere; NBR 6118, 15.5 |
| Modal | — | ○ viga e pórtico de um andar | ○ | ○ | ○ | Chopra |

### 4.2 Vigas

| Verificação | C1 | C2 | C3 | C4 | C6 | Fontes |
|---|---|---|---|---|---|---|
| Flexão simples e dupla (domínios, x/d, As) | ○ x/d, As,mín, As,máx | ○ integração fechada | ✓ Bastos (C) → ○ Carvalho e Figueiredo, Araújo | ✓ TQS (CT-14) | ○ | NBR 6118, 17.2, 17.3.5.2, 14.6.4.3 |
| Seção T (mesa colaborante) | ○ bf | ○ | ○ | ○ | ○ | NBR 6118, 14.6.2.2 |
| Cortante, modelos I e II | ○ VRd2, ρsw,mín | — | ✓ Bastos (C) → ○ Araújo, Fusco | ○ | ○ | NBR 6118, 17.4 |
| Torção | ○ | — | ✓ Bastos (C) → ○ Leonhardt, Araújo | ○ | ○ | NBR 6118, 17.5 |
| Fissuração e flecha (ELS) | ○ wk, limites | ○ Branson | ○ | ○ | ○ | NBR 6118, 17.3, 13.3 |
| Ancoragem, decalagem e cobrimento do diagrama | ○ ℓb,mín, al | — | ○ Fusco (técnica de armar) | ○ | ○ | NBR 6118, 9.4, 17.4.2.2 |
| Protensão (perdas, ELS, ELU) | ○ | — | ✓ FNSvigas | ○ | ○ | NBR 6118, 9.6, 17.2.4.3 |

### 4.3 Pilares

| Verificação | C1 | C2 | C3 | C4 | C6 | Fontes |
|---|---|---|---|---|---|---|
| Flexo-compressão normal | ○ e1,mín, ρ | ○ seção retangular fechada | **○ lacuna** Araújo v. 3, Carvalho e Pinheiro v. 2 | ✓ TQS | ○ | NBR 6118, 17.2, 11.3.3.4.3 |
| Flexo-compressão oblíqua (envoltória) | ○ | ○ verificação aproximada da 17.2.5.2 | **○ lacuna** Araújo v. 3, IBRACON | ✓ TQS | ○ | NBR 6118, 17.2.5 |
| 2ª ordem local (pilar-padrão, curvatura e rigidez aproximadas, λ ≤ 90) | ○ λ1, α_b | ○ | ○ | ✓ TQS | ○ | NBR 6118, 15.8 |
| Seções L, U, T, circular, vazada | ○ | ○ propriedades | ○ | ○ CT-D6 | ○ | — |
| Pilar-parede (lâminas) | ○ | — | ✓ Kimura (ligado ao TQS) → ○ outra fonte | ○ CT-D6 | ○ | NBR 6118, 15.9 |
| Detalhamento (ρ com traspasse, estribos, grampos) | ○ | — | ○ Fusco | ○ | ○ | NBR 6118, 18.4, 18.2.4 |
| Tirante | ○ | — | ○ | ○ | ○ | NBR 6118, 17.3, 9.5.2.4 |

### 4.4 Lajes e punção

| Verificação | C1 | C2 | C3 | C4 | C6 | Fontes |
|---|---|---|---|---|---|---|
| Maciça: esforços por grelha × tabelas | — | ✓ Bares, Czerny | ✓ Carvalho e Figueiredo | ○ | ○ | Timoshenko e Woinowsky-Krieger |
| Maciça: As, faixas e negativos | ○ As,mín (19.3.3.2) | — | ✓ | ✓ TQS (CT-25) | ○ | NBR 6118, 19.3 |
| Nervurada e treliçada | ○ limites de nervura | — | ✓ Carvalho e Figueiredo, cap. 4 | ✓ TQS | ○ | NBR 6118, 13.2.4.2 |
| Flecha | ○ | ○ | ○ | ○ | ○ | NBR 6118, 17.3.2 |
| Punção | ○ τRd1, τRd2, τRd3 | — | ✓ Melges (B) → ○ IBRACON, ensaios | ○ | ○ | NBR 6118, 19.5 |

### 4.5 Sapatas e viga alavanca

| Verificação | C1 | C2 | C3 | C4 | C6 | Fontes |
|---|---|---|---|---|---|---|
| Tensões no solo e área comprimida | ○ | ✓ núcleo central | ✓ Bowles | ✓ GEO5 (SapataCalc) | ○ | NBR 6122:2022 |
| Rígida × flexível e armadura (bielas, CEB-70) | ○ h ≥ (A − ap)/3 | — | ✓ CEB-70; Bastos (C) → ○ Calavera, Montoya | ○ | ○ | NBR 6118, 22.6 |
| Punção na sapata flexível | ○ | — | ✓ CEB-70 | ○ | ○ | NBR 6118, 19.5 |
| Recalque | — | ✓ Bowles | ✓ Velloso e Lopes | ○ | ○ | — |
| Viga alavanca | ○ | ○ equilíbrio | ○ | ○ | ○ | — |

### 4.6 Blocos e estacas

| Verificação | C1 | C2 | C3 | C4 | C6 | Fontes |
|---|---|---|---|---|---|---|
| Reações das estacas (R1 a R4) | — | ✓ Nokkentved | ✓ Bavaresco (VF-05/06) | ○ sólido (VF) | ○ | — |
| Bielas e tirantes: 2, 3, 4 estacas | ○ fcd1, fcd2 (22.3.2) | ✓ Blévot | ✓ Blévot e Frémy (ensaio) | ○ CAST | ○ | NBR 6118, 22.7 |
| Blocos em grade (tirantes e escoras) | ○ | — | ○ Adebar et al. (ensaio) | ○ CAST, FEM não linear (VG) | ○ | — |
| Pilar de geometria complexa | ○ | — | ○ tese da pasta (B) | ○ | ○ | — |
| Capacidade da estaca (Aoki-Velloso, Décourt-Quaresma) | ○ FS | — | ✓ Cintra e Aoki, Velloso e Lopes | ○ | ○ | NBR 6122:2022 |
| Estrutural da estaca | ○ | — | ○ | ○ | ○ | NBR 6122:2022 |

### 4.7 Muros de arrimo

| Verificação | C1 | C2 | C3 | C4 | C6 | Fontes |
|---|---|---|---|---|---|---|
| Empuxo (Rankine, Coulomb, sobrecarga, água, camadas) | ○ | ✓ | ✓ Das, Moliterno, Marchetti (MuroCalc) | ✓ GEO5 | ○ | NBR 11682 |
| Estabilidade (tombamento, deslizamento, capacidade) | ○ FS | — | ✓ Das | ✓ GEO5 | ○ | NBR 11682; NBR 6122:2022 |
| Muro em casca e base em molas | — | ○ | ○ | ○ Code_Aster | ○ | — |
| Muro sobre estacas | ○ | ○ | ○ | ○ | ○ | D-400 |

## 5. Propriedades invariantes (C6)

**Gerais (todo modelo):**
- Equilíbrio: Σ reações = Σ cargas, por caso e por combinação, até a tolerância numérica.
- A matriz de rigidez é simétrica (reciprocidade de Maxwell-Betti) e a estrutura sem vínculos tem os seis modos de
  corpo rígido.
- Invariância: rodar ou transladar o modelo inteiro e renumerar os nós e as barras não muda os resultados físicos.
- Simetria: geometria e carga simétricas dão resultados simétricos.
- Superposição: na análise linear, R(a + b) = R(a) + R(b) e R(k·a) = k·R(a).
- Coerência dimensional: o mesmo caso em outras unidades de tela dá o mesmo resultado interno.
- Determinismo: o mesmo projeto dá o mesmo resultado em série e em paralelo, e em duas execuções seguidas.
- Convergência: o erro em relação à solução fechada não cresce com o refino da malha.

**Vigas:** As,mín ≤ As ≤ As,máx; MRd(armadura adotada) ≥ MSd em toda estação e combinação; VRd2 ≥ VSd; ρsw ≥ ρsw,mín;
espaçamentos ≤ smáx; x/d dentro do limite de ductilidade; As não decresce com Md; o diagrama deslocado de al
cobre o de cálculo; ℓb ≥ ℓb,mín.

**Pilares:** o par (NSd, MSd,x, MSd,y) de toda combinação e seção fica dentro da envoltória resistente da armadura
adotada; mais aço nunca reduz a envoltória; ρ entre o mínimo e 8 % com o traspasse; λ ≤ 200; e1,mín aplicado;
girar a seção 90° troca Mx e My; o lance superior nunca tem bitola maior nem mais barras que o inferior (regra do
escritório, critério).

**Lajes:** equilíbrio da faixa; As ≥ As,mín; λ > 2 dá comportamento em uma direção; placa quadrada simétrica dá
momentos iguais nas duas direções; τSd ≤ τRd nos contornos da punção.

**Sapatas:** a resultante das tensões no solo é igual a N mais o peso próprio e o reaterro; σmáx ≤ σadm; a área
comprimida respeita o critério; a classificação rígida ou flexível é coerente com h; As ≥ As,mín.

**Blocos e estacas:** Σ Ri = N + peso; Σ Ri·xi = My e Σ Ri·yi = Mx (no método rígido); Ri ≤ carga admissível; o ângulo
das bielas fica no intervalo do método; as tensões nas bielas ≤ fcd1 e fcd2; As do tirante ≥ Rst/fyd; com SPT não
decrescente com a profundidade, a capacidade da estaca não diminui com o comprimento.

**Muros:** Ka ≤ K0 ≤ Kp; Coulomb com δ = β = 0 e paramento vertical é igual a Rankine; o empuxo cresce com H²; a água
nunca reduz o empuxo total; a resultante das tensões na base é igual a ΣV; os FS são comparados com os critérios.

**Detalhamento (todos os elementos):** toda barra dentro da peça, respeitando o cobrimento; nenhuma colisão nova
(CT-20 a CT-23); a tabela de aço confere com a soma das barras; massa = comprimento × massa linear da bitola;
barra mais longa que a comercial tem emenda; armadura adotada ≥ calculada, ou aviso.

## 6. Como medir e aceitar

**Maturidade por verificação** (cada linha da matriz da seção 4):

| Nível | Exige |
|---|---|
| N0 | Implementada, sem validação independente |
| N1 | C1 completa (ficha e fronteiras) |
| N2 | N1 + pelo menos uma fonte A ou B (C2 ou C3) |
| N3 | N2 + propriedades (C6) e o pairwise do elemento (C5) verdes, mutação ≥ meta (C7) |
| N4 | N3 + comparação com o TQS dentro das tolerâncias, ou divergência classificada e aceita, + C10 sem divergência aberta |

**Gate G-VI (proposta).** Um elemento só entra numa versão para uso em projeto (R1 em diante) com todas as suas
verificações em N3, no mínimo, e as de ELU em N4.

**Relatórios gerados** (só com dados próprios, nunca com dados do TQS no repositório público):
- cobertura normativa: itens citados × fichas × testes de fronteira;
- matriz de maturidade por elemento;
- divergências abertas por categoria;
- resultado da mutação por módulo.

## 7. Pedidos e decisões para o Eng. Rodrigo

1. **Aprovar o plano** (item VI.0, `[validação]`), em especial: a regra das duas naturezas (princípio 1), as classes
   de fonte e a reclassificação das notas do Bastos como classe C (camada C3), e o gate G-VI com os níveis N0 a N4.
2. **Dependências de teste:** Hypothesis (MPL 2.0), mutmut (BSD), PICT ou allpairspy (MIT) e Lean 4 com Mathlib
   (Apache 2.0). Nenhuma vai no pacote distribuído. Elas entram no `requirements-dev.txt` e na tabela de licenças.
3. **Livros:** quais das fontes da camada C3 o escritório tem (físico ou PDF), para levantar exemplo e página antes de
   cada caso. Os que faltarem entram como pedido.
4. **Programas:** se há licença de SAP2000 ou Robot. Se não houver, a proposta é FTOOL e OpenSees na análise e CAST
   nos blocos.
5. **Edifícios reais (C10):** escolher três edifícios executados do escritório para anonimizar.
6. **Piloto Lean:** confirmar se o piloto entra (recomendado: sim, de 5 a 10 lemas, prazo curto).

## 8. Ordem proposta (fase VI do ROADMAP)

1. VI.0 Aprovação do plano.
2. VI.1 Infraestrutura: geradores pairwise e Hypothesis, rodada longa no Predator, relatório de cobertura normativa.
3. VI.2 Pilares (a maior lacuna): fichas C1, exemplos A de flexo-compressão normal e oblíqua, propriedades.
4. VI.3 Reforço das verificações apoiadas só em apostila (vigas, sapatas, lajes).
5. VI.4 Propriedades gerais da análise (equilíbrio, invariância, superposição, determinismo).
6. VI.5 Pairwise por elemento, na ordem: pilares, vigas, lajes, blocos, sapatas, muros; rodada do mesmo conjunto
   no TQS.
7. VI.6 Mutação nos módulos de dimensionamento.
8. VI.7 Piloto Lean.
9. VI.8 Outros programas (FTOOL, OpenSees, CAST, modelo sólido dos VF).
10. VI.9 Edifícios reais executados (C10) e aceite do G-VI.
