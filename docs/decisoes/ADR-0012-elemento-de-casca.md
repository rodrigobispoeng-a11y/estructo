# ADR-0012 — Elemento de casca plana no solver próprio (muro integrado, escadas especiais, paredes)
Estado: Aprovado pelo Eng. Rodrigo em 13/11/2026 10h46 ("adr-12 APROVO") | Data: 13/11/2026 | Gate: G04 (extensão do kernel), pedido S.7 e K.9d.
Dúvida de origem: D-193 (muro de arrimo integrado ao pórtico).

## Problema
O solver do ADR-0009 só tem barras. Três pedidos do Eng. Rodrigo precisam de uma superfície que trabalhe ao mesmo tempo
à flexão fora do plano e como chapa no plano:
- o muro de arrimo integrado ao pórtico (13/11/2026, S.7). O Eng. Rodrigo recusou o artifício do TQS: viga-parede com
  empuxo indo ao pilar, ou pilares simulando estacas de cortina (D-193);
- as escadas especiais por MEF (K.9d, 12/11/2026), já pedidas em cascas;
- depois: pilar-parede discretizado (U.11d/U.11c), núcleos e cortinas.

Decidir:
1. o elemento (formulação de flexão e de membrana);
2. código próprio ou biblioteca;
3. como entra no contrato e nos resultados.

## Alternativas consideradas

### A. Representação do muro
1. **Casca plana quadrilátera com 6 GL por nó (escolhida).** É compatível com os nós das barras (pilares, vigas). O
   empuxo entra como pressão. O muro contraventa no próprio plano.
2. **Malha de barras no plano do fuste (grelha vertical).** Já existe no kernel e dá a flexão fora do plano, como a
   grelha das lajes. A rigidez no plano da parede sai errada sem diagonais, e o subsolo depende dela. Rejeitada como
   representação principal; pode ficar como modo simplificado.
3. **Artifício do TQS (viga-parede e pilares fictícios).** Rejeitado pelo Eng. Rodrigo (D-193).

### B. Formulação do elemento
1. **Flexão: MITC4 (Dvorkin e Bathe, 1984; Bathe, *Finite Element Procedures*, 2.ª ed., 2014, seção 5.4) (escolhida).**
   - Reissner-Mindlin sem travamento por cortante: vale para paredes espessas (20–40 cm em malha de 0,5 m) e finas.
   - Exato no teste de remendo (patch test) de flexão constante.
2. **Membrana: quadrilátero com modos incompatíveis e GL de rotação no plano (drilling) por penalidade
   (Ibrahimbegovic, Taylor e Wilson, 1990; Hughes e Brezzi, 1989) (escolhida).**
   - O drilling dá ao nó da casca o 6.º GL (ver a nota do S.7b0 no fim: ele não engasta sozinho a barra no plano).
3. **DKQ (Batoz e Tahar, 1982) para a flexão.** Só placa fina (Kirchhoff). Fica como alternativa se o MITC4 der
   problema em malha distorcida.
4. **Triângulo (DKT + CST).** É pior na membrana. Fica só para fechar a malha em contornos irregulares, se preciso.

### C. Código
1. **Código próprio no `estructo/analitico/solver/` (escolhido).** Mesma montagem esparsa e a mesma solução scipy do
   ADR-0009. Cada matriz é conferida termo a termo contra o livro.
2. **Bibliotecas de MEF com casca** (OpenSees, Code_Aster, CalculiX). Têm licença incompatível ou exigem processo
   externo (ADR-0009, seção A).

## Decisão (proposta)
- Elemento `casca_q4`: MITC4 mais membrana com modos incompatíveis e drilling por penalidade. Eixos locais pelo plano
  médio do quadrilátero (casca plana; quadrilátero empenado acima de uma tolerância é recusado com diagnóstico).
  Espessura constante por elemento; o fuste trapezoidal entra com a espessura média de cada faixa.
- Contrato:
  - `AnalysisSnapshot` ganha `cascas` (nós, espessura, material, conjunto de rigidez) e `cargas_de_superficie`
    (pressão uniforme ou com variação linear, para o empuxo);
  - o elemento declara o que sabe fazer, como no ADR-0009 ("parâmetro não suportado bloqueia").
- Resultados por elemento e por nó:
  - esforços por metro: mx, my, mxy, vx, vy (flexão) e nx, ny, nxy (membrana);
  - os mesmos integrados ao longo de faixas, para o dimensionamento (S.7e e o P.6c8 do editor).
- Muro (S.7b–S.7d):
  - malha de cerca de 0,5 m (critério) ao longo da linha do muro e da altura do fuste;
  - pilar, viga e laje apoiados ligados nos nós;
  - empuxo como caso de carga próprio.
- Base do muro realista, como o MuroCalc (resposta do Eng. Rodrigo à D-193, item 3: o engaste muda a estabilidade):
  - a sapata corrida é modelada (casca ou barras de base);
  - a sapata se apoia no solo por molas verticais que só comprimem (Winkler sem tração);
  - com base rígida, as molas reproduzem a distribuição linear de tensões do MuroCalc: trapezoidal, ou triangular
    com a base parcialmente comprimida (Das, cap. 8; Bowles);
  - o coeficiente de reação vertical é critério (solo de fundação);
  - o equilíbrio horizontal da base fica numa mola horizontal no fundo;
  - em fundação por estacas, molas nas estacas (binário do MuroCalc, `estacas.reacoes_binario`).
- As verificações do MuroCalc rodam por trecho com as reações do modelo global, em `estructo/` (código trazido do
  MuroCalc, seção 9 do PLANEJAMENTO):
  - tombamento, deslizamento com atrito e passivo reduzido, tensão no solo contra a admissível;
  - os mesmos fatores de segurança dos critérios da NBR 11682.
- Engaste da base: só como opção explícita, com aviso de que a estabilidade não é verificada nesse modo.
- Contato sem tração é não linear: iterar, tirando as molas tracionadas até estabilizar. Fica no ELU e no ELS, por
  combinação, e não por superposição de casos. Aviso quando não convergir.

## Validação (oráculos independentes, antes de qualquer resultado na tela)
- Testes de remendo de membrana e de flexão (MacNeal e Harder, 1985).
- Placa quadrada simplesmente apoiada e placa engastada sob pressão uniforme: Timoshenko e Woinowsky-Krieger, *Theory of
  Plates and Shells*, 2.ª ed., tabelas 8 e 35.
- Placa em balanço (muro sob empuxo triangular), com a solução de viga de largura unitária à mão.
- Parede em balanço com carga no plano: deflexão de viga de Timoshenko com cortante.
- Base sobre molas sem tração, muito rígida, sob N e M: a tensão converge para a fórmula de Das (trapezoidal com
  |e| ≤ B/6 e triangular com |e| > B/6), comparada com `distribuicao_tensoes` do MuroCalc e com a conta à mão.
- Muro do exemplo resolvido do MuroCalc (Moliterno ou Marchetti), isolado no modelo global: fatores de segurança ao
  tombamento e ao deslizamento iguais aos do livro.
- Telhado de Scordelis-Lo (MacNeal e Harder, 1985), para a casca no espaço.
- Convergência com o refino da malha registrada em cada caso.

## Consequências
- Custo: o elemento, os testes e o contrato vêm antes do muro (S.7b). O mesmo trabalho serve ao K.9d e ao pilar-parede.
- A vista analítica precisa desenhar a casca e os esforços por metro (junto com o K.5b).
- Nenhuma dependência nova.
- Sem paridade com o TQS: ele não tem muro (D-193). A validação é só pelos oráculos de livro e por um caso de muro
  calculado à mão.

Aprovado em 13/11/2026 (S.7z).

Nota de 13/11/2026 (S.7b0, revisão do elemento): o drilling por penalidade só tira a singularidade do 6.º GL. Ele não
transmite o momento de uma barra ligada a um único nó no plano da parede: um momento concentrado num contínuo é
singular, e a ligação fica praticamente rotulada, pior a cada refino (teste `test_drilling_nao_engasta_barra_no_plano`).
O fator é pequeno (γ = 10⁻³·G) porque γ = G trava a membrana com integração 2 × 2. A ligação barra–parede no plano
(viga engastada na parede, pilar nascendo no muro) passa a ser feita no S.7b por elos rígidos do nó da barra aos nós da
parede na altura da seção. Isso corrige a justificativa da alternativa 2, sem mudar a escolha.

Nota de 23/12/2026 (K.9d1): o quadrilátero empenado continua recusado por padrão. A escada helicoidal usa a opção
`Casca.empenada`, que põe o elemento no plano médio e liga cada nó à projeção dele por um braço rígido na normal (D-2723).
