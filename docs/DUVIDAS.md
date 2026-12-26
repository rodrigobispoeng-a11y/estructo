# Dúvidas abertas

Normas ambíguas, dados faltando e bloqueios. Formato de cada entrada: data, item do ROADMAP,
pergunta, hipótese conservadora adotada (e onde ela está marcada no código), estado (aberta /
respondida em <data>).

Numeração por frente (12/11/2026): Análise D-90 a D-99 e, depois, D-180 a D-199; Volumetria D-100 a D-129; Fase J,
desenho, editor e lajes D-130 a D-159; Fase M (controle por IA via MCP) D-160 a D-179; Fase Q (blocos sobre estacas) D-200 a D-215 e D-240 a D-259 (D-216 a D-219 cedidas ao Q.2b da Fase M); Fase U (pilares) D-220 a D-239. Por isso os números não são
contínuos.

Perguntas de produto ainda abertas no PLANEJAMENTO (seção 21): tipo de acesso à V25 do TQS (P13).

---

## D-154 — Centro da faixa sob pilar não retangular (hipótese adotada, 12/11/2026, P.6a4a)

- Data: 12/11/2026. Item: P.6a4a. Código: `estructo/aplicacoes/sapata.py` (`centro_pilar`, `_faixas`), marcado
  "Hipótese D-154".
- Pergunta: a faixa transversal sob o pilar da sapata associada fica centrada em qual ponto quando o pilar não é
  retangular (L, U, poligonal)? O SapataCalc só tem pilar retangular.
- Hipótese adotada: o centro da caixa envolvente do contorno (a faixa cobre a caixa toda, que contém o pilar). Para
  pilar retangular é o próprio centro, igual ao SapataCalc.
- Lado conservador: a faixa centrada na caixa cobre o pilar inteiro; centrar no centroide poderia deixar uma aba do
  L fora da faixa. A largura da faixa (quantidade e espaçamento) continua sendo a do dimensionamento.
- Estado: aberta (aguarda o aceite junto com a D-149).

## D-153 — Como a aplicação de sapata põe a posição no documento (hipótese adotada, 12/11/2026, P.6a2a)

- Data: 12/11/2026. Item: P.6a2a. Código: `estructo/aplicacoes/sapata_desenho.py`, `distribuicao.Faixa.quantidade_fixa`.
- Pergunta: no SapataCalc a posição aparece duas vezes (a barra representativa na planta com a linha de distribuição
  e o croqui em U com as medidas). No editor do Estructo, qual dessas é o ferro que conta na tabela?
- Hipótese adotada: um `Ferro` por posição. O eixo é o croqui em U, pelas medidas externas (a convenção "externas"
  da D-139 dá no U a mesma soma de trechos do SapataCalc), e a faixa é a linha de distribuição da planta, com a
  quantidade e o espaçamento escrito do dimensionamento (`[início, fim, s, n]`). A barra na planta, a linha até a
  faixa, o ponto e as medidas dos trechos são desenho refeito pela aplicação e não contam na tabela. A faixa com
  quantidade fixa vale para qualquer ferro: editar o espaçamento no editor volta à conta teto(L/s) + 1; editar só
  marca, bitola ou aço mantém n. Arrastar a ponta da faixa pelo grip mantém n e o espaçamento escrito (o comprimento
  é desenho; quem refaz a sapata é a aplicação, P.6a3).
- Refazer a sapata pelo formulário (P.6a3) troca os objetos gerados pela aplicação: uma mudança feita à mão num
  deles (mover um texto, editar o ferro) se perde; o que foi desenhado à mão no documento fica.
- Lado conservador: a quantidade da tabela é sempre a do dimensionamento, nunca uma recontagem pelo desenho.
- Formato dos textos (ponto decimal e ø nos ferros, cabeçalho de 1 linha) pelo padrão do Estructo até a D-149.
- Estado: aberta (aguarda o aceite junto com a D-149).

## D-152 — Vibrador e prioridade de camadas no nó viga–pilar (hipótese adotada, 12/11/2026, P.4c)

- Data: 12/11/2026. Item: P.4c. Código: `estructo/colisao/ocorrencias.py` (`VIBRADOR`, `concretagem`,
  `nos_viga_pilar`).
- Pergunta 1: qual diâmetro de agulha do vibrador o escritório adota no critério do C4? O PLANEJAMENTO 12.2 deixa
  configurável, com a NBR 14931 como referência, e o 18.3.2.2 da NBR 6118 pede espaço para o vibrador quando ele
  passa pela armadura.
- Hipótese adotada: 45 mm, a agulha comum de obra, o lado que avisa mais. O C4 só olha a camada de cima das
  vigas, porque o concreto entra por cima. Pilares e lajes ficam para depois.
- Pergunta 2: no nó viga–pilar, qual viga passa por cima?
- Proposta padrão, sempre mostrada com a alternativa e com a perda em d:
  1. fica por cima a viga mais alta;
  2. com alturas iguais, desce a que precisa descer menos;
  3. com as duas iguais, fica por cima a de negativo mais grosso.
  O TQS usa critério próprio do edifício. Quando houver os esforços (G04T), a regra pode passar a olhar o momento.
- Limitações registradas na revisão:
  - O nó só olha vigas que se cruzam a mais de cerca de 45°.
  - Barra sem `elemento` fica fora do nó. Ela ainda aparece no C1.
  - Viga sem hospedeiro de mesmo id tem altura 0, e a prioridade passa a depender só da descida.
  - O C4 não conta a abertura entre a barra da ponta e o estribo ou a fôrma.
  - No menu (P.4d), o C1 é um por par de barras, no pior ponto. Se esse ponto está dentro do pilar de um nó, o C1 fica
    atrás do nó, e uma segunda interpenetração do mesmo par fora do pilar só aparece depois de resolvido o nó.
- Estado: aberta.

---

## D-151 — Agregado graúdo e alcance do hospedeiro na colisão (hipótese adotada, 12/11/2026, P.4b)

- Data: 12/11/2026. Item: P.4b. Código: `estructo/colisao/ocorrencias.py` (`DMAX_PADRAO`) e `hospedeiro.py`.
- Pergunta 1: o espaçamento mínimo livre (NBR 6118:2023 18.3.2.2 e 18.4.2.2, conferido no texto da 2023, sem mudança
  na Emenda 1:2026) depende da dimensão máxima do agregado graúdo. Os critérios do edifício ainda não guardam esse dado.
  Qual é o valor padrão do escritório?
- Hipótese: 19 mm (brita 1), passada como argumento até entrar nos critérios. Com brita 2 (25 mm), o mínimo horizontal
  passa de 22,8 mm para 30 mm.
- Pergunta 2: o concreto é a união dos hospedeiros (prismas). A face de um hospedeiro só é externa onde não está dentro
  de outro, e isso hoje só vale para vizinho convexo.
- Hipótese conservadora: um vizinho não convexo (pilar em L ou U) não abre furo. A face conta inteira e o C3 pode acusar
  a mais, nunca a menos.
- Limitações registradas na revisão (ficam para o P.4c, ou para quando houver o dado):
  - no C2, o feixe declarado só é excluído como par em contato; contra outra barra, a regra pede o diâmetro do feixe,
    ø·√n;
  - a vertical do C2 é a global (z), e uma viga inclinada deveria usar o eixo do hospedeiro;
  - o C2 não olha trechos em arco.
- Estado: aberta.

---

## D-150 — Diâmetro envolvente das barras para a colisão (hipótese adotada, 12/11/2026, P.4a)

- Data: 12/11/2026. Item: P.4a. Código: `estructo/colisao/barra3d.py` (`FATOR_ENVOLVENTE`, `diametro_envolvente`).
- Pergunta: o PLANEJAMENTO 11.1 pede um diâmetro envolvente por bitola (nervuras incluídas), "de tabela da NBR 7480 ou
  do fabricante". Qual tabela usar? A NBR 7480 fixa massa e tolerâncias das barras, mas não dá um diâmetro
  envolvente pronto.
- Hipótese adotada, a confirmar: envolvente = 1,15 × nominal (ø10 → 11,5 mm). Nervuras de 0,05ø a 0,07ø dão de 1,10ø
  a 1,14ø, e o 1,15 cobre essa faixa (revisão do P.4a). É configurável por bitola (tabela no critério) e por barra.
  Só a tabela do fabricante confirma que nenhuma nervura real passa do valor.
- Também adotado: a cadeia de cordas de cada dobra tem flecha máxima de 0,5 mm, e o raio da cápsula soma a flecha. A
  distância informada desconta a flecha (lado conservador). Efeito colateral: perto do limite pode sair um C1 de até a soma das flechas
  (≤ 1 mm) sem interpenetração real. Refinar a corda nesses casos fica para o P.4b.
- Estado: aberta. Se o escritório tiver a tabela de um fabricante (Gerdau, ArcelorMittal), ela entra no lugar do fator.

---

## D-149 — Formato e tolerâncias da aplicação de sapata (aberta, aguarda validação, 12/11/2026, P.6a)

- Data: 12/11/2026. Item: P.6a. Documento: `docs/desenho/REFERENCIA-SAPATACALC.md`.
- Pergunta: o P.6a reproduz o padrão do SapataCalc, que difere do Estructo em símbolo (φ × ø), separador decimal
  (vírgula × ponto), fonte (Arial × Romans), comprimento da barra (soma dos trechos × externas com correção de dobra),
  perdas (0 × 7,5 %), nome do CA-60 (60B × 60A) e cabeçalho da tabela. Qual formato vale, e com que tolerâncias se
  compara o DXF do Estructo com o do app?
- Hipótese proposta (seções 9 e 10 do documento): conteúdo e números iguais aos do app (convenção `simples`, trechos
  para cima em cm, espaçamento para baixo em 0,5 cm, perdas 0 % na aplicação de sapata), formato do Estructo com a
  opção «formato da família»; quantidades, comprimentos e pesos exatos, geometria ±0,1 cm, arranjo da folha não
  comparado.
- Estado: aberta. AGUARDA VALIDAÇÃO do Eng. Rodrigo antes do primeiro caso comparativo.
- 12/11/2026: o Eng. Rodrigo pediu o detalhe da sapata igual ao DXF do SapataCalc (`armadura-S1.dxf`): o
  «formato da família» passou a ser o da aplicação de sapata e de viga alavanca. Seguem abertas as tolerâncias da
  comparação e as diferenças da D-157.
- VALIDADO por Eng. Rodrigo em 13/11/2026 (chat do projeto, «ok»): tolerâncias da seção 10 de
  REFERENCIA-SAPATACALC aceitas; formato da família na aplicação de sapata e de viga alavanca.

---

## D-148 — Camadas, anotações e edição no CAD do DXF do editor (hipótese adotada, 12/11/2026, P.5)

- Data: 12/11/2026. Item: P.5. Código: `estructo/desenho/dxf_documento.py`.
- Pergunta: (1) sem o arquivo único de conversão da F.5, que nome de camada cada nível recebe? (2) Como gravar as
  anotações que o DXF não tem pronto (nível, inclinação, título, nuvem, chamada, tag, cotas angular, de arco, de raio e
  de diâmetro)? (3) Ao reabrir, uma entidade do Estructo mexida no CAD vale como no CAD ou como no Estructo?
- Adotado: (1) a tabela de conversão do tipo do documento quando dada (`camadas.converter`), senão
  `N<número em 3 dígitos>-<nome do nível>`, cor ACI = número do nível (D-136); (2) essas anotações vão como POINT no
  ponto de inserção com o objeto em XDATA (voltam inteiras ao reabrir) e o relatório as conta; desenhá-las no DXF vem
  com o perfil "compatível TQS" (PADRAO-DESENHO-ARMACAO 9); (3) os dados do Estructo são a fonte (ADR-0007, decisão 2):
  o objeto volta como foi gravado e a mudança feita no CAD nas entidades dele se perde; desenho novo feito no CAD entra
  como desenho simples. Unidade padrão cm.
- Estado: aberta (hipótese adotada).

## D-240 — Classe do nó da estaca com dois tirantes (respondida, 12/11/2026, Q.5f)

- Data: 12/11/2026. Item: Q.5f. Código: `estructo/fundacoes/blocos/nos.py`.
- Pergunta: no bloco de 4 ou mais estacas, o nó sobre a estaca recebe dois tirantes (os lados) e as bielas. A 22.3.2
  da NBR 6118:2023 dá fcd2 para nós CTT e fcd3 para nós CCT; parte da literatura trata esse nó como CCT (um só sistema
  de tirantes ancorado). Qual classe usar?
- Hipótese adotada (conservadora): classe pela contagem de barras de aço tracionadas ancoradas no nó (nenhuma CCC, uma
  CCT, duas ou mais CTT), então o nó da estaca com dois tirantes é CTT (fcd2 = 0,60·αv2·fcd). O aviso da verificação
  cita esta dúvida.
- Junto: o α da ancoragem do tirante (9.4.2.5) fica em 1,0 até o detalhamento (Q.9) confirmar gancho com cobrimento
  ≥ 3φ no plano normal; e o arranque usa como comprimento disponível h − d' (da face superior até o tirante).
- Estado: RESPONDIDA por Eng. Rodrigo em 12/11/2026: manter a hipótese atual (nó da estaca com dois ou mais tirantes
  como CTT, fcd2). O α = 1,0 e o arranque com h − d' seguem como hipóteses até o Q.9.

## D-241 — Armaduras complementares e pressão de contato no bloco rígido (aberta, 12/11/2026, Q.6a)

- Data: 12/11/2026. Item: Q.6a. Código: `estructo/fundacoes/blocos/complementares.py`.
- Lacunas: (1) a 22.7.4.1.3 exige suspensão nos casos que cita, mas não fixa a parcela da carga a equilibrar;
  (2) a 22.7.4.1.5 torna obrigatórias as armaduras laterais e superior com estacas numa única linha, sem fixar a
  quantidade; (3) a 21.2.1 pede reduzir a resistência com carga não uniforme, sem fixar quanto; (4) Ac1 com pilar
  excêntrico ou de forma qualquer.
- Hipóteses adotadas: (1) e (2) só se aponta a exigência, sem quantidade, até o Eng. Rodrigo definir o
  critério do escritório; (3) a tensão comparada é a máxima da flexão composta elástica da seção do pilar;
  com aviso quando a seção fica parcialmente tracionada (aí a σ da seção não fissurada pode ficar abaixo da real, e a
  hipótese deixa de ser conservadora); (4) Ac1 é o pilar ampliado em torno do próprio centroide até tocar o contorno do
  bloco (homotética, Ac1/Ac0 = k²); retângulo em qualquer orientação com lados em proporção maior que 2, pilar fora do
  bloco e bloco não convexo ficam sem aumento; (5) a sobreposição das Ac1 de pilares vizinhos não é considerada.
- Resposta parcial do Eng. Rodrigo em 12/11/2026 ("armadura lateral siga o artigo do José Milton de Araújo"):
  item (2) segue ARAÚJO, J. M. Armaduras de pele para blocos de concreto armado. Engenharia Estudo e Pesquisa, v. 12,
  n. 2, p. 28-38, 2012 (seção 7), aplicado às faces laterais e ao topo de todo bloco (`pele.py`). Hipóteses do
  procedimento: consumo de cimento padrão 400 kg/m³ (limite superior da faixa do artigo, maior ΔT) e wk = 0,2 mm, até
  virem dos critérios do edifício; φ 10 mm. O exemplo 2 do artigo escreve c = 10 cm mas calcula com 5,0 cm; o código
  usa o cobrimento do bloco.
- Estado: aberta nos itens (1), (3), (4) e (5).

## D-236 — Altura H do θ1 nas imperfeições locais (aberta, 12/11/2026, U.7b)

- Data: 12/11/2026. Item: U.7b (`estructo/pilares/fluencia.py`).
- A expressão de θ1 da 11.3.3.4.1 usa H como altura total da edificação; a Figura 11.2 (imperfeição local) usa a
  altura do lance Hi. Hipótese conservadora adotada: θ1 = 1/(100·√Hi) com Hi do lance, entre 1/300 e 1/200 (θ1
  maior). A outra leitura (H do edifício) quase sempre dá 1/300.
- Estado: Aberta (hipótese conservadora).

## D-235 — Que fontes podem ser oráculo nos testes de pilares (respondida em parte, 12/11/2026, U.1)

- Data: 12/11/2026. Item: U.1 (proposta em `docs/pilares/PROPOSTA-PILARES.md`, 1.6).
- Orientação do Eng. Rodrigo (12/11/2026, 09h04, na frente de blocos, aplicada aqui): exemplos resolvidos não são
  oráculo, porque podem conter erro, a menos que venham de bibliografia técnica robusta.
- Adotado: oráculo só por solução analítica fechada, norma aplicada à mão no teste, livro consolidado aprovado e ensaio
  publicado; a apostila de Kimura e as aulas ficam como comparação informativa (divergência vira investigação).
- Falta: o Eng. Rodrigo aprovar a lista de livros e ensaios que o U.1 vai propor.
- Estado: aberta (lista de bibliografia).

## D-234 — Formato do contrato de esforços e arranques com blocos e sapatas (aberta, 12/11/2026, U.9)

- Data: 12/11/2026. Item: U.9 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: N > 0 compressão no motor de pilares (como o TQS); N, Vx, Vy, Mx, My, T simultâneos por combinação nos eixos globais e nos principais, kN e kN·m, regra da mão direita; conversão da convenção do solver (ADR-0009) só na borda, com teste de sinal. Para a Fase Q: esforços na base do primeiro lance (ELU, característicos e frequentes) e arranque com barras, gancho, tração ou compressão na combinação crítica e As,calc/As,ef (9.4.2.5).
- U.9a (12/11): convenção implementada igual à do contrato dos blocos: N > 0 compressão; Mx, My, T vetores pela
  regra da mão direita nos eixos globais (My > 0 comprime +x, Mx > 0 comprime −y); passagem ao núcleo da seção
  girada: Mx_núcleo = −(c·Mx + s·My), My_núcleo = −s·Mx + c·My. Arranque: força no aço por barra e combinação de
  ELU, tração negativa. Falta o Eng. Rodrigo conferir a convenção de sinais.
- Estado: Combinar com a frente de blocos; o Eng. Rodrigo só confere a convenção de sinais.

## D-233 — Biblioteca dos gráficos 2D (respondida, 12/11/2026, U.12)

- Data: 12/11/2026. Item: U.12 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: pyqtgraph (MIT) para as curvas interativas, com exportação SVG para o memorial; alternativa sem dependência nova: desenho próprio sobre o núcleo 2D da Fase P. QtCharts fora (GPL ou licença comercial do Qt).
- Estado: Respondida em 12/11/2026 (09h11): ok para pyqtgraph (MIT), a registrar no requirements e em LICENCAS quando entrar (U.12). Registrado no U.12a (pyqtgraph 0.13.7).

## D-232 — Pilar-parede discretizado no pórtico (aberta, 12/11/2026, U.11d)

- Data: 12/11/2026. Item: U.11d (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: Com `pilar_parede = "Discretizado"`, o gerador troca a barra única por barras verticais por lâmina ligadas em cada nível (elos ou barras horizontais), e a geometria das lâminas é a mesma do dimensionamento (`LaminaPilar`). Até existir, decomposição linear dos esforços da barra única, marcada como aproximação.
- Estado: Combinar com a frente Análise antes do U.11d.
- 14/11/2026 (U.11d1): combinado com a frente da Análise. A geometria das lâminas e o `EsforcoLamina` estão em `estructo/pilares/laminas.py` e `contrato.py`. A Análise vai gerar uma barra por lâmina, ligada por elos rígidos ao nó do centroide em cada nível, a converter para os eixos globais (ângulo e inserção do pilar) do lado do gerador. O gerador ainda não foi feito. O pilar-parede retangular sai como uma lâmina só, e a subdivisão ao longo do comprimento fica para o caso CT-D6.

## D-231 — Referência de detalhamento: imagem Eberick e pranchas de pilares do escritório (respondida, 12/11/2026, U.1, U.13)

- Data: 12/11/2026. Item: U.1, U.13 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: A imagem Eberick citada no PLANEJAMENTO (`design/referencias/eberick-detalhamento-pilar-referencia-v01.png`) não está no repositório. Pedir de novo a imagem e, se houver, DXFs ou PDFs de pranchas de pilares do escritório (bitolas preferidas, emendas por pavimento, arranques, grampos).
- Recebido em 12/11/2026 (09h12, Cuiabá): dois DXFs de pranchas de pilares do escritório ("PILARES 2" e "PILARES 3"),
  na pasta privada `pilares-referencias/` (fora do repositório). Conteúdo: um pilar (ou grupo de pilares iguais, "P112=P116")
  por coluna, com todos os lances empilhados do bloco ao último teto; em cada lance, seção 1:25 com barras, estribos e
  grampos cotados, chamadas `n N# ø C=` e estribo `N# ø C/esp C=`, nível e pé-direito; elevação 1:50 com as barras
  corridas, emendas e arranque no bloco; quadro de detalhes construtivos (ganchos, disposição das barras no traspasse,
  variação de seção com engarrafamento ou com ancoragem de cima para baixo, estribos na interseção com vigas), notas,
  tabela de cobrimentos, tabela de ferros por elemento e resumo de aço. Linguagem gráfica do TQS (bloco `_PLWTQS`,
  camadas numeradas).
- Estado: respondida em 12/11/2026 (09h21, Cuiabá): os DXFs do escritório **substituem** a referência Eberick no
  detalhamento de pilares. PLANEJAMENTO, ROADMAP, padrão de desenho e ADR-0007 atualizados.

## D-230 — Tolerâncias de comparação entre métodos e com o TQS (aberta, 12/11/2026, U.8, U.16)

- Data: 12/11/2026. Item: U.8, U.16 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: Propor no U.8, antes do primeiro quadro: P3 contra P4 dentro do domínio do P3 e P1/P2 contra P3, em Md,tot e aproveitamento; TQS pelo protocolo da seção 19.
- Estado: Aberta; aprovação antes de comparar.

## D-229 — Fluência no pilar (15.8.4) (aberta, 12/11/2026, U.7)

- Data: 12/11/2026. Item: U.7 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: φ por critério do edifício (padrão a confirmar) e parcela quase permanente de N tirada da combinação quase permanente correspondente; sem ela, usa-se Nsg = Nd/γf (conservador) e o memorial marca a hipótese.
- U.7b (12/11): `excentricidade_fluencia` aplica a hipótese (Nsg = Nd/1,4 e Msg = M1d/1,4) quando a combinação quase
  permanente não é dada, e marca `hipotese_conservadora`. φ fica por conta de quem chama (critério do edifício a
  definir). Usa 2,718 como a 15.8.4.
- Ressalva da revisão do U.7b: a hipótese só é a favor da segurança nos casos usuais (γ = 1,4 em tudo). Pode ficar
  abaixo do real com γg < 1,4 e pouca carga variável (Q = 0: Nd/1,4 = 0,93·G < G) e quando a excentricidade quase
  permanente é maior que a de cálculo (momento quase todo permanente e N com grande parcela variável). Proposta:
  exigir a combinação quase permanente sempre que ela existir no modelo; a hipótese só como último recurso.
- U.7b2 (12/11): alternativa da literatura (EN 1992-1-1, 5.8.6(4)) no método geral: diagrama do concreto alongado
  por (1 + φef). Na EN, φef = φ·M0Eqp/M0Ed; com a hipótese acima, φef = φ/1,4. Fica a critério do Eng. Rodrigo
  adotá-la como opção de projeto; o padrão continua o ecc da 15.8.4.
- Estado: Aberta (hipótese conservadora).

## D-228 — Seleção de arranjo e uniformização entre lances (aberta, 12/11/2026, U.10)

- Data: 12/11/2026. Item: U.10 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: Menor peso de aço que passa em todas as combinações, com bitolas da lista do escritório; uniformizar com os lances vizinhos quando a diferença de área for pequena (limite e número de bitolas a mais como critérios, como no TQS).
- U.10b1 (12/11): busca do menor peso implementada para o retângulo simétrico (`arranjos.py`), com a lista de bitolas
  como parâmetro (padrão: as barras CA-50 da NBR 7480 a partir de 10 mm, até a lista do escritório; emenda por traspasse
  em cada lance considerada no As,máx); empate de peso fica com menos
  barras. Uniformização entre lances ainda não feita.
- U.10b2b (13/11): bitolas mistas no retângulo (cantos maiores) como critério `pilares_bitolas_mistas_saltos`,
  padrão 0 (bitola única) até a decisão do Eng. Rodrigo.
- Resposta do Eng. Rodrigo (15/11/2026): seguir os critérios do TQS, "Seleção das bitolas" do TQS Pilar
  (docs.tqs.com.br, id=1050474647; leitura parafraseada no `privado/`), e um critério explícito: o lance de cima
  nunca com bitola maior nem com mais barras que o lance de baixo.
- U.10b2n (15/11): `estructo/pilares/uniformizacao.py` com três critérios na categoria Pilares:
  `pilares_lance_superior_nao_excede` (regra do Eng. Rodrigo, padrão ligado, aplicada por último de cima para baixo,
  só aumentando a armadura de baixo), `pilares_selecao_bitolas_lances` (os três modos do K39: "Por lance",
  "Intervalos de suavização", "Intervalo único") e `pilares_porcentagem_admissivel_lances` (p, %). A documentação do
  TQS não dá os padrões do K39 nem de p: ficaram "Por lance" e 10 % (o exemplo da página usa 10 % e 15 %), a
  confirmar pelo escritório. A leitura de cada modo (o que a página descreve, sem pseudocódigo) está no cabeçalho do
  módulo; o número de bitolas e a porcentagem limite entre áreas das bitolas do K39 = 0 viraram "a bitola do lance de
  baixo quando a área fica até (1 + p) × a mínima".
- Estado: Respondida (padrões do K39 e de p a confirmar).

## D-227 — "M1d,mín altera MB" e envoltória mínima com 2ª ordem (caso d respondido, 12/11/2026, U.5)

- Roteiro de teste no TQS: CT-D1, rodadas D1-3 e D1-3b (`docs/validacao/casos/ROTEIROS-DECISOES-TQS.md`, 2.8).
- Resultado do TQS (CT-D1 no TQS V26.8.42, rodada D1-3, 13/11/2026; números em `privado/CT-D/RESULTADOS-CT-D1-0.md`): num lance com
  |M_B| < M1d,mín < M_A, o relatório do TQS dá αb = 0,6 + 0,4·M_B/M_A com o M_B real e o limite de 0,4 (0,400 no caso),
  e não 1,0. O TQS segue a leitura (2) (só o maior extremo abaixo do mínimo leva a αb = 1). Para a paridade, o perfil
  TQS do Estructo usa a opção `maior_extremo`; a escolha do padrão de projeto continua com o Eng. Rodrigo. Nessa
  rodada o critério do TQS "Aplicação do M1d,mín" [K132] (Critérios > Concreto > Elem. Estruturais > Pilar > Esforços >
  Imperf. geométricas) estava em "Não altera MB" (print de 12/11/2026 20h39); a outra opção é "Altera MB em certos
  casos". Falta o efeito dela (D1-3b).
- Ajuda do K132 (print de 12/11/2026 20h41, figura do TQS na pasta privada): seis situações do diagrama de 1ª ordem no
  lance (I a VI), com o mínimo como linhas tracejadas. Em I, IV e VI as duas opções são iguais; em II, III e V
  (extremo M_B abaixo do mínimo, inclusive com sinal oposto ao de M_A) a opção "Altera" troca o M_B pelo mínimo antes
  de calcular, e a "Não altera" mantém o diagrama original. O caso do P4 na D1-3 é a situação II. O valor e o sinal
  que o TQS põe no lugar do M_B ficam para a D1-3b.
- Resultado da D1-3b (CT-D1 no TQS V26.8.42, 13/11/2026; mesmo edifício da D1-3, K132 em "Altera MB em certos
  casos"; números em `privado/CT-D/RESULTADOS-CT-D1-0.md`): os momentos de topo e base não mudam; muda o αb e o momento
  do MEIO, que o TQS lista como αb·M_A. Regra que reproduz os 400 valores de αb do P4 (2 lances, x e y, diferença
  ≤ 0,005), com M_A o maior extremo em valor absoluto e s o sinal de M_A:
  1. |M_A| < M1d,mín: αb = 1 (igual nas duas opções).
  2. M_B com sinal oposto ao de M_A (curvatura dupla), qualquer |M_B|: M_B' = M_B + s·M1d,mín (o diagrama inteiro
     desloca do mínimo para o lado de M_A).
  3. M_B com o mesmo sinal de M_A e |M_B| < M1d,mín: M_B' = s·M1d,mín.
  4. Mesmo sinal com |M_B| ≥ M1d,mín: não apareceu no caso (sem alteração, pela ajuda).
  Depois αb = 0,6 + 0,4·M_B'/M_A, entre 0,4 e 1,0. Exemplo, P4 lance 1, comb. 1, x: M_A = 47,0, M_B = −27,9,
  M1d,mín = 41,8 tf·cm → M_B' = 13,9 → αb = 0,718 (0,400 com "Não altera"). Comb. 20: M_A = 53,9, M_B = 2,4,
  mínimo 46,3 → M_B' = 46,3 → αb = 0,944. A previsão do roteiro (0,96 ou 0,40) não se confirmou: o TQS não troca M_B
  pelo mínimo com o sinal de M_A na curvatura dupla, ele soma o mínimo. A regra 2 vale até com |M_B| > M1d,mín
  (comb. 14: −51,2 com mínimo 47,6 → αb 0,579 em vez de 0,4), o que vai além das situações da ajuda e não tem apoio
  no texto da 15.8.2; é a opção menos conservadora (αb maior, λ1 maior). Proposta: o padrão do Estructo fica sem a
  alteração (leitura (2), igual ao "Não altera" do TQS); a regra acima entra como opção de paridade `altera_mb_tqs`,
  marcada como critério do TQS e não da norma.

- Data: 12/11/2026. Item: U.5 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: Pela 11.3.3.4.3, comparar o momento de 1ª ordem com o mínimo por direção e, na seção retangular, usar a envoltória elíptica; na leitura conservadora, quando o mínimo governa, αb = 1. O critério do TQS que altera MB fica como opção de paridade.
- U.5 (12/11): o caso d) da 15.8.2 ("momentos menores que o mínimo") admite duas leituras. (1) Basta um extremo
  abaixo do mínimo, inclusive M_B, para αb = 1: é a mais conservadora (menor λ1) e é o padrão do código.
  (2) Só quando o maior extremo, M_A, fica abaixo do mínimo (leitura usual da literatura): opção `maior_extremo`.
  Exemplo do teste: pilar 20 × 50, Nd = 1000 kN, M = 25 e −10 kN·m, mínimo 21: a leitura (1) dá λ1 = 35 e exige
  2ª ordem (λ = 48,5); a (2) dá λ1 = 60,4 e dispensa. A opção do TQS "M1d,mín altera MB" não foi implementada.
  [Superado: o padrão passou à leitura (2) no U.5b, e "Altera MB" entrou como opção no U.5c.] Impacto da leitura (1): todo pilar com um extremo de momento pequeno (base quase articulada, M_B ≈ 0) recebe
  αb = 1, e o caso a) quase não se aplica.
- U.6d (12/11): na flexão oblíqua (15.8.3.3.5) o M1d,A de cada direção já vem com o mínimo, e os dois Md,tot atuam
  juntos na seção intermediária (mínimos simultâneos nas duas direções, conservador perante a envoltória elíptica,
  que é verificada à parte). Hipótese a marcar no memorial.
- Resposta do caso d) (12/11/2026, roteiro CT-D, caso D1-3, rodado no TQS V22 pelo Eng. Rodrigo; resultado
  repassado à frente de pilares pelo coordenador em 12/11 20h37): com M_B abaixo do mínimo e M_A
  acima, o TQS calcula αb pela fórmula da 15.8.2 com M_B real e aplica o limite de 0,40; não usa αb = 1. É a
  leitura (2). U.5b: o padrão do código passa a `maior_extremo`; `qualquer_extremo` fica como opção.
- D1-3b (12/11/2026, rodado no TQS V22, regra conferida pela frente TQS nos αb do P4): com "Altera MB", o TQS soma
  o mínimo ao M_B no sentido do M_A (sinais opostos: M_B + mín; mesmo sinal com |M_B| < mín: o mínimo) antes da
  fórmula, com αb = 1 se |M_A| < mín e limites 0,40 e 1,0. U.5c: opção `altera_mb_tqs` de paridade; o padrão do
  Estructo é "Não altera".
- Estado: Respondida (caso d) pela leitura do TQS; "Altera MB" como opção de paridade).

## D-226 — Seções de verificação do lance (aberta, 12/11/2026, U.9)

- Data: 12/11/2026. Item: U.9 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: Topo, base e a seção intermediária com αb M1d,A + M2 (15.8.3.3); com carga no lance ou momento externo, também a seção do máximo de 1ª ordem; cada uma com a combinação que governa.
- U.7c1 (12/11): no método geral com molas de rotação, a 2ª ordem pode reduzir o momento nos extremos abaixo do M1
  do pórtico (giro adicional restringido; 8,44 contra 10 no teste). Proposta conservadora: verificar as seções de
  extremidade com o maior entre |M| do método geral e |M1|.
- U.9c (12/11): implementado em `estructo/pilares/secoes_lance.py` com a proposta e estas HIPÓTESES CONSERVADORAS,
  marcadas no código: (1) direção com a 2ª ordem dispensada entra na seção intermediária com o M1d,A (com o
  mínimo); (2) a intermediária e a envoltória mínima são verificadas com o N do topo e com o da base (a 2ª ordem
  usa o maior); (3) com carga no lance (momento do vão fora da reta dos extremos, só nessa direção αb = 1), o máximo
  de 1ª ordem recebe o M2 da sua direção e o Md,tot da outra direção; (4) nos extremos com molas, componente a componente o maior entre método geral e 1ª ordem. A
  envoltória mínima com 2ª ordem (11.3.3.4.3 e 15.3.2) é uma estação própria. Governa a combinação de maior
  aproveitamento com N constante (D-224).
- Estado: Aberta (as hipóteses acima valem até a resposta).

## D-225 — Método de projeto do pilar-parede (respondida, 12/11/2026, U.11c)

- Data: 12/11/2026. Item: U.11c (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: Faixas da 15.9.3 como padrão normativo; modelo com malha (método geral do conjunto) como opção de projeto por pilar, porque corrige as faixas independentes; os dois no quadro.
- Estado: Respondida em 12/11/2026 (09h11): aceita (faixas da 15.9.3 como padrão; modelo com malha como opção de projeto).

## D-224 — Definição do aproveitamento da seção (aberta, 12/11/2026, U.3)

- Data: 12/11/2026. Item: U.3 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: Raio no plano Mx-My com N constante (uso corrente); os raios a partir da origem e do ponto de 1ª ordem mostrados como informação.
- U.3: as três definições estão em `estructo/concreto/secao/elu.py` (`aproveitamento_n_constante`, padrão de
  projeto, e `aproveitamento_radial` com origem ou ponto de 1ª ordem). Momentos em relação à origem das coordenadas
  da seção (o eixo do pilar); num N em que nem M = 0 resiste (seção assimétrica, numa faixa que pode ser larga,
  inclusive com tração moderada) o aproveitamento com N constante é infinito, e a tela deve avisar; o radial não
  tem essa limitação (pertinência medida a partir do centro da curva Mx-My).
- Hipótese conservadora do U.3: com armadura assimétrica, N(t) no pivô C tem pico antes da compressão uniforme
  (cerca de 1 % acima no caso conferido); o N máximo adotado é o da compressão uniforme εc2. Perto do N máximo o
  efeito no aproveitamento radial pode passar de 10 % (conservador; caso da revisão: 0,628 contra 0,566).
- Estado: Aberta.

## D-223 — Diagrama tensão-deformação e γf3 na 2ª ordem (aberta, 12/11/2026, U.4, U.7)

- Data: 12/11/2026. Item: U.4, U.7 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: 15.3.1: 1,10 fcd no diagrama da 2ª ordem e esforços divididos por γf3 = 1,1 na análise, multiplicados no fim; ELU da seção com 0,85 fcd. Conferir com o TQS (critério "Ponderador aprox. de projeto").
- Leitura adotada no código (U.2, hipótese conservadora): pico da parábola de 2ª ordem = 1,10·0,85·ηc·fcd
  (0,935 fcd até C40), não 1,10 fcd literal; dá rigidez menor e 2ª ordem maior. Decidir junto com a D-223.
- Estado: Aberta.
- (12/12/2026) No método geral do lance esbelto (λ > 90) o Eng. Rodrigo decidiu o pico literal 1,10·fcd (Figura 15.1),
  critério `pilares_segunda_ordem_1_10_fcd`, padrão sim: ver `docs/duvidas/D-2021.md`. Os outros usos do diagrama da
  2ª ordem (pilar-padrão N-M-1/r, barra do U.7) continuam com a hipótese antiga.

## D-222 — Flexão oblíqua no lance esbelto (aberta, 12/11/2026, U.6d)

- Data: 12/11/2026. Item: U.6d (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: Método de projeto: verificação da seção pela superfície exata; 2ª ordem por direção (15.8.3.3.5) nos métodos aproximados e vetorial no N-M-1/r e no método geral; a fórmula da 17.2.5 só como comparação.
- Estado: Aberta.

## D-221 — Alcance do método geral (respondida, 12/11/2026, U.7)

- Data: 12/11/2026. Item: U.7 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: Obrigatório para λ > 140; opcional por pilar ou por edifício abaixo disso; em todos os pilares só se o tempo medido no U.7 couber na meta (lance usual < 0,5 s).
- Estado: Respondida em 12/11/2026 (09h11): aceita (obrigatório para λ > 140; opcional por pilar ou edifício abaixo).

## D-220 — Método de projeto padrão e ordem de entrega (respondida, 12/11/2026, U.0)

- Data: 12/11/2026. Item: U.0 (proposta em `docs/pilares/PROPOSTA-PILARES.md`).
- Proposta: λ ≤ 90 seção retangular: κ aproximado (iterativo); λ ≤ 90 outras seções e 90 < λ ≤ 140: N-M-1/r; λ > 140: método geral; os outros no quadro como comparação. Ordem: seção, lance isolado com esforços digitados, comparação, dimensionamento, pilar-parede, visualizador, detalhamento.
- Estado: Respondida em 12/11/2026 (09h11, Cuiabá): hipótese aceita, com o método de projeto **configurável nos critérios de pilares, de forma clara** (um critério por faixa de esbeltez e forma de seção, com o padrão acima e o domínio de cada método à vista).

## D-147 — Tabela de ferros no detalhe típico da biblioteca (hipótese adotada, 12/11/2026, P.3g2)

- Data: 12/11/2026. Item: P.3g2. Código: `documento.para_detalhe`, `relacao_ferros.TabelaFerros`.
- Pergunta: a tabela de ferros e o resumo de aço postos no documento vão junto quando o desenho é gravado como detalhe
  típico da biblioteca? E quando o detalhe é inserido numa folha, cada detalhe traz a sua tabela ou a folha tem uma só?
- Adotado: a tabela e o resumo são da folha, não do detalhe: `para_detalhe` grava primitivas, anotações e ferros e
  deixa as tabelas de fora; a tabela que junta os ferros dos detalhes inseridos entra com a prancha (P.6, PLANEJAMENTO
  13.6). A tabela conta os ferros de todos os níveis, também os escondidos (ela é da folha). Conferir com o costume
  do escritório (pranchas da D-132).
- Estado: aberta (hipótese adotada).

## D-146 — Marca com ferros diferentes na tabela de ferros (hipótese adotada, 12/11/2026, P.3g1)

- Data: 12/11/2026. Item: P.3g1. Código: `estructo/desenho/relacao_ferros.py`.
- Pergunta: quando ferros diferentes (critério da D-144) levam a mesma marca, o que a tabela de ferros e o resumo de aço
  mostram até o usuário renumerar? E como o TQS se comporta nesse caso?
- Adotado (conservador): o resumo de aço soma ferro a ferro, cada um no seu aço e na sua bitola, então o peso é
  sempre o do desenho; a linha da tabela é a do ferro de maior massa por barra, com a quantidade da marca toda; a
  conferência avisa MARCA-DIVERGENTE com os objetos apontados. A chamada usa o espaçamento nominal da faixa (o que o
  texto da faixa escreve) só quando todos os ferros da marca têm o mesmo; senão, aviso ESPACAMENTO-DIVERGENTE.
- Estado: aberta (hipótese adotada).

## D-211 — Rígido ou flexível em bloco com vários pilares ou geometria qualquer (aberta, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: a 22.7.1 manda usar o critério das sapatas (22.6.1, h ≥ (a − ap)/3), que supõe um pilar centrado. Com vários pilares, pilar excêntrico ou estacas em posição qualquer, o que é "a" e "ap"?
- Proposta (hipótese conservadora até a resposta): classificar por estaca: a distância c do eixo da estaca à face do pilar mais próximo, com rígido se h ≥ 2c/3 em todas; e, por direção, a leitura literal (a − ap)/3. Vale a mais conservadora (a mesma regra que o MuroCalc adotou na D-199 dele). Bloco com uma estaca "flexível" é tratado como flexível.
- Estado: **DECIDIDA em 28/11/2026 (10h41 Cuiabá)**: o Eng. Rodrigo confirmou a hipótese conservadora acima (cartão do Q.0b; pesquisa no TQS em `docs/blocos/CRITERIOS-TQS-BLOCOS.md`).

## D-210 — Travamento dos blocos de 1 e 2 estacas (aberta, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: o momento que o estaqueamento não absorve (FundaCalc: aviso e momento para as vigas de travamento) é dimensionado aqui ou na frente de vigas?
- Proposta (hipótese conservadora até a resposta): o bloco calcula e entrega o momento e a força por direção como carga das vigas de travamento ou de equilíbrio; a viga é dimensionada pela frente de vigas. Bloco sem travamento lançado no modelo é erro, não aviso.
- Estado: **DECIDIDA em 28/11/2026 (10h41 Cuiabá)**: o Eng. Rodrigo confirmou a hipótese conservadora acima (cartão do Q.0b; pesquisa no TQS em `docs/blocos/CRITERIOS-TQS-BLOCOS.md`).

## D-209 — DXFs de blocos do escritório (respondida, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: o Eng. Rodrigo vai fornecer DXFs de blocos para serem seguidos fielmente. Quais tipos (2, 3, 4, n estacas, vários pilares, divisa) e onde ficam?
- Proposta (hipótese conservadora até a resposta): até chegarem, o Q.9 não começa; o padrão provisório é o do SapataCalc (`armacao.py`) e a prancha de exemplo do TQS. Sugestão de pasta: `Estructo_v0.1\REF-BLOCOS` (fora do repositório, como os DXFs do TQS).
- Estado: **RESPONDIDA em 12/11/2026 (08h40)**: quatro pranchas de blocos do escritório recebidas, guardadas em
  `privado/REF-BLOCOS/` (fora do repositório, obra de cliente); padrão resumido em `docs/blocos/PADRAO-DESENHO-BLOCOS.md`.

## D-216 — Bloco no modelo: ponto do pilar, materiais padrão e o que fica fora (hipóteses adotadas, 12/11/2026, Q.2b1)

- Data: 12/11/2026. Item: Q.2b1. Combinado com a frente de blocos: o elemento do modelo converte para o
  `contrato.Bloco` sem duplicar campos (as estacas do modelo são as próprias `contrato.Estaca`).
- Hipóteses adotadas:
  - o bloco é da planta (normalmente a Fundação), com origem, ângulo e contorno locais (o sistema do contrato); o topo
    fica na cota da planta menos o desnível do topo (positivo para baixo, como o DFS);
  - pilar no bloco: o ponto onde chegam os esforços é o centroide da seção do pilar na planta do bloco; o polígono vai
    já girado (rotação 0), para valer em qualquer forma de pilar. Se o pórtico (U.9) entregar os esforços em outro
    ponto (o de inserção, por exemplo), a conversão translada os momentos; a combinar com a frente de pilares;
  - fck vazio = fck das fundações do edifício; fyk vazio = 500 MPa (CA-50); cobrimento vazio = o do usuário no
    edifício para "em contato com o solo" ou o nominal da NBR 6118, tabela 7.2, nessa linha, pela CAA e pela edição;
  - o peso próprio do bloco não entra no somatório da planta: vai pelo `Carregamento` do contrato (D-206);
  - 3D: estaca vertical como cilindro de mesma área (D-81), com o comprimento informado ou um toco de 1 m só para a
    vista; estaca inclinada ainda não é desenhada.
- Pergunta aberta: o pilar que nasce no bloco deve ter "Nasce em" = "Pilar, bloco, sapata ou tubulão" obrigatório
  (hoje não há aviso) e a ligação deve ser automática ao lançar o bloco sob o pilar (Q.2b2)?

## D-215 — Combinações do bloco: desaprumo, caso misto do TQS e sinal de Mz (respondida, 13/11/2026, Q.4)

- Roteiro de teste no TQS: CT-D1, rodadas D1-0 e D1-5 (`docs/validacao/casos/ROTEIROS-DECISOES-TQS.md`, 2.7).
- Resultado (CT-D1 no TQS V26.8.42, rodada D1-0, 12/11/2026 20h14; números só na pasta privada, `privado/CT-D/RESULTADOS-CT-D1-0.md`): (1) nas combinações ELU do pórtico o desaprumo entra com o mesmo
  coeficiente das permanentes (1,0 antes do γ) em todas, inclusive com o vento principal e com 0,6·vento; logo ψ = 1,
  não 0,6. O TQS gera os 16 pares desaprumo × vento (todas as direções) e também as combinações sem desaprumo.
  (2) Ângulos: vento 0° = +X, 90° = +Y; o desaprumo é aplicado como momentos nos nós (soma horizontal nula) e o
  Desaprumo (n) tem a mesma direção do Vento (n). (3) Mz: ver o resultado da D1-4 abaixo.
- Resultado do item 3 (CT-D1 no TQS V26.8.42, rodada D1-4, 13/11/2026; tabela da "Planta de cargas" do Pórtico-TQS,
  casos Vento 90° e 0°, sistema global, sem módulo; captura na pasta privada): a listagem do pórtico (`FOR0001.Lst`)
  dá a reação do apoio sobre a estrutura, com a regra da mão direita nos eixos globais (Z para cima). A planta de
  cargas, que é o que vai para a fundação, dá a ação da estrutura no apoio. Fx, Fy, Mx, My e Mz saem com o sinal
  trocado em relação à listagem, ainda na mão direita global, e Fz sai positivo para baixo (compressão), igual ao FZ
  da listagem. As notas da tabela dizem a mesma coisa: momento positivo gira o apoio no sentido horário em torno do
  eixo, olhando no sentido do eixo. O Mz deste edifício é nulo (−0,00 na planta e 0,00 na listagem), então o sinal do
  Mz vem da convenção comum aos três momentos e do sinal do zero, não de um valor medido. Conclusão: a hipótese 3 está
  confirmada. A entrada de esforços no bloco usa a ação na fundação, mão direita global para Mx, My e Mz e Fz positivo
  de compressão. Um caso com Mz não nulo ainda seria bom para fechar de vez.

- Data: 12/11/2026. Itens: Q.4a e Q.4b.
- Perguntas:
  1. Com que γ e ψ o desaprumo entra nas combinações do bloco?
  2. Como combinar o "Caso 1" do TQS, que já soma permanentes e acidentais?
  3. Qual é o sinal do Mz exportado pelo TQS?
- Hipóteses adotadas:
  1. O desaprumo tem γ e ψ do vento. As três alternativas do 11.3.3.4.1 da NBR 6118:2023 são geradas: só vento, só
     desaprumo e os dois somados como uma ação variável, pareados pela direção (todos os pares se a direção não vier).
     Pela nota do item, o desaprumo fica fora das combinações de serviço. O critério de 30% do item não é aplicado
     para descartar alternativas; gerar as três é o lado conservador. Fica para a resposta: o desaprumo não principal
     entra com ψ0 = 0,6, como o vento; se for tratado como ação permanente indireta (11.3.3), o lado seguro seria ψ = 1.
     Também falta conferir, com um arquivo real, se o TQS mede o ângulo do vento e o do desaprumo do mesmo jeito.
  2. O Caso 1 recebe γg = 1,4 sem ψ, o que é conservador para compressão. A combinação favorável (permanentes com
     γ = 1,0) não é gerada quando há caso misto, nem para o peso próprio, e um aviso pede G e Q separados para verificar a tração nas estacas.
  3. O Mz entra com o mesmo sinal (regra da mão direita), como entrada da `Convencao`, até ser conferido com um
     arquivo do TQS.
- Resposta (13/11/2026, rodada CT-D1-0 do TQS V22, resultados na pasta privada): item 1 FECHADO. O TQS põe o
  desaprumo com coeficiente 1,0 em todas as combinações ELU, inclusive com o vento principal e com o vento secundário,
  em todos os pares desaprumo × vento (16 com 4 e 4), e também gera combinações sem desaprumo. Desaprumo n tem a
  direção do Vento n (0° = +X, 90° = +Y). Implementado no Q.4e: o desaprumo entra com γq·1,0 no ELU e 1,0 na
  característica; continua fora das combinações de serviço (nota do 11.3.3.4.1). Hipóteses conservadoras que o
  resumo não cobre: também saem "só desaprumo" e "permanentes + desaprumo" sem as variáveis verticais (NBR 8681,
  5.1.3.1), e o desaprumo leva γq mesmo com as permanentes favoráveis. Item 3 (sinal de Mz) segue aberto:
  a rodada não trouxe o ESFORCOS-ATUANTES. Item 2 segue com a hipótese.
- Resposta do item 3 (13/11/2026, TQS V26, CT-D1 rodada D1-4, resultados na pasta privada): a planta de cargas do
  pórtico exporta a ação da estrutura sobre o apoio (menos a reação), mão direita, eixos globais, Z para cima, Fz
  positivo para baixo. Confirma a hipótese 3 (Mz com o mesmo sinal). Ressalva: o Mz do edifício de teste era nulo; o
  sinal vem da convenção comum aos três momentos, não de valor medido.
- Estado: respondida nos itens 1 e 3; o item 2 (caso misto) segue com a hipótese adotada.

## D-214 — Hipóteses de barra da treliça B3 (aberta, 12/11/2026, Q.5c)

- Data: 12/11/2026. Item: Q.5c.
- Pergunta: como tratar três casos que a norma não fixa?
  1. Tirante superior entre pilares comprimido na solução elástica.
  2. Tirante inferior comprimido sob cargas horizontais.
  3. Força horizontal que o estaqueamento não absorve.
- Hipóteses adotadas:
  1. O tirante superior comprimido entra com EA do aço da área mínima, uma rigidez baixa que pende para o lado
     conservador, porque joga a carga para as bielas.
  2. O tirante inferior comprimido é o concreto entre as cabeças das estacas trabalhando como biela horizontal. Ele
     sai como aviso, sem custo de aço. A tensão nessa biela horizontal ainda não é verificada e entra no Q.5f.
  3. A força horizontal não absorvida vai às cabeças das estacas em partes iguais, com aviso, já que a verificação de
     travamento é a D-210.
- Estado: aberta.

## D-212 — Cota do tirante e do nó superior na treliça B3 (aberta, 12/11/2026, Q.5c)

- Data: 12/11/2026. Item: Q.5c (`estructo/fundacoes/blocos/bielas.py`).
- Pergunta: a que cota ficam o eixo do tirante (d') e os nós superiores? Blévot põe o nó superior no topo, e Gomes
  (2015) desce 7,5 cm. O TQS não mostra o valor nas telas.
- Hipótese adotada: d' = max(cobrimento, embutimento) + φ/2 com φ = 25 mm, porque as barras se apoiam nas cabeças das
  estacas, como nos DXFs do escritório. O nó superior fica a β·d acima do tirante, com β = 0,85 (D-202). As duas são
  entradas do cálculo.
- Estado: aberta.

## D-213 — Tração na região nodal sob o pilar (aberta, 12/11/2026, Q.5c)

- Data: 12/11/2026. Item: Q.5c.
- Pergunta: quando as bielas de um pilar abrem para estacas em direções diferentes, a treliça pede tração entre as
  sub-regiões do pilar (por exemplo, 50 kN para 1400 kN em 2 estacas com pilar 40 × 40). O que fazer com essa força?
- Hipótese adotada: é a força de fendilhamento sob o pilar. A 22.7.3 remete à 21.2, então a força sai como aviso a
  verificar por esse item, e o "mínimo aço" a conta no volume de aço. A armadura de fretagem fica para o Q.6.
- Estado: aberta.

## D-208 — Livros para os oráculos (respondida em parte, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: quais destes o Eng. Rodrigo tem (edição e página para os testes): Alonso (Exercícios de fundações), Bastos (Blocos de fundação, UNESP), Campos (Fundações), Velloso & Lopes v. 2, Fusco (Técnica de armar), Schlaich et al. (1987), fib Bulletin 61, CEB Boletim 73?
- Proposta (hipótese conservadora até a resposta): usar os que estiverem disponíveis; sem livro, cálculo manual passo a passo no próprio teste (CLAUDE.md), marcado como tal.
- Resposta parcial (Eng. Rodrigo, 12/11/2026 09h00): enviou 12 referências, catalogadas em
  `docs/blocos/REFERENCIAS-BLOCOS.md` (Gomes 2015, Macedo 2022, Santos et al. 2019, CRSI 2015, Bavaresco 2016, van de
  Graaf 2006, CEB-FIP 1970, CSFM 2020, Araújo e outras). Os livros da lista acima não vieram.
- Estado: respondida em parte; segue aberta para os livros da lista. (28/11/2026: IBRACON v. 2, 2023, catalogado e usado no Q.5a2; o Q.3a2 foi fechado com Alonso, *Exercícios de fundações*, p. 87–88, no #718; o Fusco, *Técnica de armar*, foi pedido para o Q.5j2.)

## D-207 — Rigidez das molas das estacas (aberta, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: no R2 a R5, de onde vem a rigidez axial e a transversal da estaca: EA/L, curva de Aoki & Lopes com o SPT do furo, ou a regra do TQS (diâmetro, comprimento e SPT dos critérios)?
- Proposta (hipótese conservadora até a resposta): R2 com estacas iguais usa só rigidez relativa (o resultado não depende do valor); com estacas diferentes, EA/L com o comprimento real e ponta engastada, que dá a maior diferença de rigidez (mais desfavorável para a estaca mais rígida). Aoki & Lopes e a regra do TQS entram como critério depois do Q.1.
- Estado: **DECIDIDA em 28/11/2026 (10h41 Cuiabá)**: o Eng. Rodrigo confirmou a hipótese conservadora acima (cartão do Q.0b; pesquisa no TQS em `docs/blocos/CRITERIOS-TQS-BLOCOS.md`).

## D-206 — Peso próprio do bloco e do solo sobre ele (aberta, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: entram em todas as verificações? Com que coeficiente quando são favoráveis (tração na estaca, tombamento)?
- Proposta (hipótese conservadora até a resposta): casos próprios de carga; desfavoráveis com γ do caso permanente; favoráveis com γ = 1,0 no ELU e sem o solo sobre o bloco na verificação de tração da estaca.
- Estado: **DECIDIDA em 28/11/2026 (10h41 Cuiabá)**: o Eng. Rodrigo confirmou a hipótese conservadora acima (cartão do Q.0b; pesquisa no TQS em `docs/blocos/CRITERIOS-TQS-BLOCOS.md`).

## D-205 — Combinações para a verificação geotécnica (aberta, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: a carga admissível da estaca (NBR 6122) é verificada com que combinações: a soma direta do FundaCalc (caso 1 + cada caso), as características da NBR 6122 ou as de serviço da NBR 8681?
- Proposta (hipótese conservadora até a resposta): combinações características (ações permanentes + principal variável + demais com ψ0), que contêm a soma direta do FundaCalc como caso particular; o FundaCalc fica como conferência.
- Estado: **DECIDIDA em 28/11/2026 (10h41 Cuiabá)**: o Eng. Rodrigo confirmou a hipótese conservadora acima (cartão do Q.0b; pesquisa no TQS em `docs/blocos/CRITERIOS-TQS-BLOCOS.md`).

## D-204 — Repartição da carga do pilar em sub-regiões (respondida em 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: o TQS reparte o pilar em quartos. Para pilar de qualquer forma, pilar parede ou com seção parcialmente tracionada, como repartir?
- Proposta (hipótese conservadora até a resposta): tensão linear da seção (N, Mx, My) integrada em quartos pelos eixos principais; pilar com lado maior que 5 vezes o menor é discretizado em trechos de comprimento ≤ 2,5 vezes a espessura; a parte tracionada vira força de arranque levada a tirante superior e vertical.
- Implementado no Q.5d (12/11/2026): a seção é cortada pela linha neutra da tensão linear; a parte comprimida e a
  tracionada são divididas cada uma pelos eixos principais (ou em faixas, se alongadas), e a tracionada vira nós de
  arranque ancorados até a cota do tirante. A tensão linear supõe a seção não fissurada; com a seção fissurada a
  tração seria menor e mais concentrada no aço. Fica para a resposta se o arranque deve vir do dimensionamento do
  pilar (frente de pilares) em vez da tensão linear.
- RESPONDIDA por Eng. Rodrigo em 12/11/2026 10h23 (Cuiabá): os arranques vêm do dimensionamento do pilar. A força
  de arranque e a posição das barras tracionadas passam a vir da frente de pilares (Q.5d3); até lá a tensão linear da
  seção não fissurada fica como hipótese provisória, marcada nos avisos.
- Estado: respondida (implementação no Q.5d3).

## D-203 — Área da biela junto à estaca (aberta, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: a tensão na biela junto à estaca usa a área da estaca (Blévot) ou a área ampliada pela inclinação (Fusco e outros)?
- Proposta (hipótese conservadora até a resposta): área da estaca (menor área, maior tensão); a ampliada aparece como comparação.
- Estado: **DECIDIDA em 28/11/2026 (10h41 Cuiabá)**: o Eng. Rodrigo confirmou a hipótese conservadora acima (cartão do Q.0b; pesquisa no TQS em `docs/blocos/CRITERIOS-TQS-BLOCOS.md`).

## D-202 — Posição dos nós e braço de alavanca (aberta, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: nó superior no topo do bloco (Blévot) ou abaixo dele, e braço z = d (Blévot) ou 0,85·d (Montoya; o MuroCalc usa 0,85·d)?
- Proposta (hipótese conservadora até a resposta): nó superior no topo e o menor braço entre os dois (0,85·d), que dá o maior tirante; o outro valor no quadro de comparação.
- Estado: **DECIDIDA em 28/11/2026 (10h41 Cuiabá)**: o Eng. Rodrigo confirmou a hipótese conservadora acima (cartão do Q.0b; pesquisa no TQS em `docs/blocos/CRITERIOS-TQS-BLOCOS.md`).
- **Substituída em 30/11/2026 pela D-706**: braço do MBT do TQS (z = d − x/2) como padrão; β·d continua como opção.

## D-201 — Majoração da carga admissível com vento (aberta, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: o FundaCalc usa 1,15 sobre a admissível nas combinações com vento ("15 % da NBR 6122"). Em que item da NBR 6122:2022 isso está e em que condições vale?
- Proposta (hipótese conservadora até a resposta): fator 1,0 (sem majoração) até o item ser conferido no texto da norma.
- Estado: **DECIDIDA em 28/11/2026 (10h41 Cuiabá)**: o Eng. Rodrigo confirmou a hipótese conservadora acima (cartão do Q.0b; pesquisa no TQS em `docs/blocos/CRITERIOS-TQS-BLOCOS.md`).

## D-200 — Faixa de ângulos das bielas (aberta, 12/11/2026, Q.0)

- Data: 12/11/2026. Item: Q.0 (proposta em `docs/blocos/PROPOSTA-BLOCOS.md`).
- Pergunta: a 22.3.1 aceita tangente da inclinação entre 0,57 e 2 (cerca de 29,7° a 63,4° da horizontal); Blévot ensaiou 45° a 55°; o TQS usa "ângulo máximo de inclinação da biela" de 34° por padrão. O 34° é medido da vertical (equivale a 56° da horizontal) ou da horizontal? Qual faixa o escritório usa?
- Proposta (hipótese conservadora até a resposta): ligar o nó do pilar a uma estaca só quando a biela respeita a 22.3.1; aviso fora de 45° a 55° no método de Blévot; o 34° do TQS vira critério de paridade depois da resposta.
- Achado (12/11/2026): a documentação do TQS (id 3870) usa θ > 45° no Blévot e θ > 34° no Fusco A e B e no modelo de
  bielas e tirantes do Ibracon. Os 34° são desses métodos.
- Achado (29/11/2026, Q.5j2): o livro que o TQS cita responde a referência. Fusco, *Técnica de armar*, 2ª ed. (2013),
  p. 345 e Fig. 11.1-a: bielas não mais abatidas que arctg 2/3 (≈ 33,7°) **em relação à horizontal**; logo os 34° do
  TQS são medidos da horizontal (o Fusco A e B do Estructo verificam c ≤ 1,5·h, a mesma condição, D-703).
- Estado: **DECIDIDA em 28/11/2026 (10h41 Cuiabá)**: o Eng. Rodrigo confirmou a hipótese conservadora acima (cartão do Q.0b; pesquisa no TQS em `docs/blocos/CRITERIOS-TQS-BLOCOS.md`).

## D-144 — Quando dois ferros são a mesma posição na renumeração (hipótese adotada, 12/11/2026, P.3f)

- Data: 12/11/2026. Item: P.3f. Código: `comandos_documento.proposta_renumeracao`.
- Pergunta: que critério junta ferros na mesma marca e em que ordem as marcas saem (o TQS numera por elemento, por
  bitola, pela ordem do desenho)?
- Adotado: mesma posição = mesmo aço, bitola, uso, fechado ou aberto, comprimento em cm (convenção da D-139) e forma
  (trechos em cm com uma casa e dobras em graus com uma casa e com o sentido de giro, então U e Z diferem;
  espelhado, percorrido ao contrário ou, no fechado, começando em outro vértice é o mesmo ferro). Marcas 1, 2, 3... na ordem em que cada posição aparece no documento.
  Conferir com a numeração de uma prancha do TQS antes da P.3g.
- Estado: aberta (hipótese adotada).

## D-143 — Linha transformada em ferro: uso e ganchos (hipótese adotada, 12/11/2026, P.3e)

- Data: 12/11/2026. Item: P.3e. Código: `comandos_documento.linha_em_ferro`.
- Pergunta: a polilinha fechada transformada é estribo completo (com os ganchos do item 9.4.6.1) ou só o contorno?
  A linha aberta transformada pode ganhar ganchos?
- Adotado: fechada vira estribo sem ganchos (o desenho que o usuário fez, sem acrescentar pontas), aberta vira
  longitudinal sem ganchos; o comprimento e a massa não contam pontas que não estão desenhadas. A conferência
  contínua (P.3g) avisa "estribo sem ganchos"; uma opção de ganchos na conversão (pelo `estribo_generico` e pelo
  `generico` da P.3b) fica para depois.
- Estado: aberta (hipótese adotada).

## D-142 — O ferro no documento e na biblioteca (hipótese adotada, 12/11/2026, P.3d1)

- Data: 12/11/2026. Item: P.3d1. Código: `estructo/desenho/ferro_desenho.py`, `documento.py`, `detalhes_tipicos.py`.
- Pergunta: (1) o detalhe típico com ferros guarda o ferro inteligente ou só o desenho? (2) No detalhe inserido na
  planta, o ferro entra nas tabelas de aço do projeto? (3) Escalar muda a bitola ou o espaçamento?
- Adotado: o detalhe guarda o ferro inteiro (campo `ferros`, depois das anotações no `nivel_objetos`; detalhes
  antigos leem sem ferros). Inserido na planta, aparece pelo eixo e ainda não entra em tabela nenhuma (a tabela
  ligada é a P.3g, que decide o que conta). Escalar muda só a geometria: bitola, pino e espaçamento ficam (a
  quantidade da faixa se recalcula). Qualquer ação que deixe o ferro inválido (volta de 180°, trecho sem
  comprimento) é recusada.
- Estado: aberta (hipótese adotada).

## D-141 — Quantidade na faixa, ferro corrido e ferro variável (hipótese adotada, 12/11/2026, P.3c)

- Data: 12/11/2026. Item: P.3c. Código: `estructo/desenho/distribuicao.py`.
- Pergunta: (1) numa faixa de comprimento L com espaçamento s, quantas barras: teto(L/s)+1 (espaçamento real ≤ s),
  arredondamento ao inteiro mais próximo, ou a regra do TQS? A faixa é medida de eixo a eixo das barras das pontas?
  (2) No corrido, onde ficam as emendas (a última peça curta, ou peças iguais) e qual a barra comercial?
  (3) No ferro variável, a tabela mostra cada comprimento ou o médio?
- Adotado: n = teto(L/s)+1, de eixo a eixo, com o texto no espaçamento nominal (a favor da segurança: nunca afasta
  mais que s); corrido com peças de 12 m e a última com o resto mais a emenda (emenda dada, o traspasse vem do
  dimensionamento); variável com variação linear entre o primeiro e o último, total e médio disponíveis. Conferir
  com uma faixa, um corrido e um variável dos DXFs do TQS antes da P.3g. O corrido pode deixar a última peça muito
  curta (12,0001 m dá peça de 0,5001 m): regra de peça mínima ou de distribuir as emendas a decidir.
- Estado: aberta (hipótese adotada).

## D-145 — Ganchos dos tipos paramétricos do ferro (hipótese adotada, 12/11/2026, P.3b)

- Data: 12/11/2026. Item: P.3b. Código: `estructo/desenho/tipos_ferro.py`.
- Pergunta: (1) as pontas retas mínimas dos ganchos (barras: 2ø, 4ø, 8ø; estribos: 5ø e 5 cm, 10ø e 7 cm) conferem
  com os itens 9.4.2.3 e 9.4.6.1 do texto em vigor? (2) Onde ficam os ganchos do estribo e do grampo no desenho?
- Adotado: os valores acima; o gancho de 90° no estribo não é recusado (a norma restringe o ângulo reto conforme o
  tipo de barra; conferir no texto e virar aviso de `verificar` se for o caso). Estribo: os dois ganchos no canto de
  cima à esquerda, para dentro (o costume do TQS a conferir nos DXFs de exemplo); grampo: ganchos para o mesmo lado.
  A ponta é a mínima da norma; ponta maior fica para a janela do ferro (P.3d). No desenho 2D do estribo, os ganchos
  de 180° se cruzam, os de 90° ficam sobre os lados e os de 135° na mesma diagonal (comprimento certo); a
  representação se resolve na P.3d. Fecho num vértice côncavo pode cruzar outro lado: levar ao `verificar` na P.3d.
- Estado: aberta (hipótese adotada).

## D-186 — Mola G11 ligado (apoio independente da barra de laje no pilar) pela fórmula medida (hipótese medida, 12/11/2026, S.3c-1)

- Fonte: os .GRE do Mod-Padrão na pasta privada (Cobertura e Tipo). Com o G11 ligado, a barra de laje para na face do
  pilar; uma barra RIGID vai da face a um nó dentro do pilar; o nó tem uma mola de "pilar fictício" de largura b igual à
  largura da barra de laje e comprimento d igual a duas vezes a distância da face ao nó. Cinco apoios diferentes (35×14 e
  40×19, barras em X e em Y, b de 0,055 a 0,35 m), três números cada, batem a quatro algarismos com:
  - giro em torno do eixo da barra: 4·E·(d·b³/12)·Σ/4; flexão da barra: 4·E·(b·d³/12)·Σ/4; Z: E·b·d/L/4;
  - Σ = 2/L quando o pilar continua acima, L = lance de baixo: na Cobertura, onde o pilar tem lance de cima de 2,3 m e o
    de baixo de 2,8 m, o .GRE usa 2/2,8 (e o G7 do mesmo pilar usa 1/2,8 + 1/2,3); leitura adotada: o TQS toma o lance de
    cima igual ao de baixo. No topo do pilar (seis apoios G11 na Cobertura, pilares que param ali), Σ = 1/L.
  - Leitura das colunas da RESTRICOES: como no G7, o ângulo do nó (0, 90, 180 ou 270 nos apoios G11) gira os eixos
    locais; a coluna 1 é o giro em torno do eixo da barra de laje (d·b³) e a 2, a flexão dela (b·d³).
  - A linha de laje que atravessa o pilar (as duas faces na mesma reta) tem no .GRE um nó só, ligado às duas faces.
- CT-D1 (TQS V26.8.42; .GRE do Tipo e da Cobertura, 13/11/2026): os quatro apoios G11 (pilares de 0,20, 0,25 e 0,30)
  têm o nó a 0,09 da face e a mola com b = 0,35 e d = 0,18 = 1,5 × 0,12 (altura da laje), não a corda. Revendo o
  Mod-Padrão: num pilar de 0,40 com barra de 0,25 de altura, dois nós a 0,1875 das faces (d = 0,375 = 1,5 × 0,25),
  um por face, sem ligação; nos pilares de 0,14 e 0,19, d = corda (menor que 1,5·h). Regra adotada: d = mín(corda;
  1,5·h). O 1,5 não é o LEPMOL (o Mod-Padrão tem LEPMOL 1). Quando o limite age, cada face tem a sua mola e não há elo.
  Os valores do CT-D1 também confirmam Σ = 2/L no pilar que continua (Tipo) e 1/L no topo (Cobertura).
- Implementado (`grelha.molas_g11`): a mola vai ao nó da face, com o braço rígido até o meio levado para ela
  (K_face = Tᵀ·K_meio·T); na linha que atravessa, um elo rígido entre as faces e uma mola só, com b = média das duas
  larguras (no .GRE eram iguais).
- Não explicado (fica como hipótese): onde o TQS põe o nó. Em três tipos de apoio o nó está no meio do pilar (d = corda
  inteira, a regra adotada); em dois, mais perto da face (d = 0,375 num pilar de 0,40; d = 0,15 num de 0,35, junto de uma
  viga que chega ao pilar); com a corda inteira, a flexão sai até 21 % mais rígida que no .GRE nesses casos. Também sem
  medida: barra fora de X e Y (bloqueia, K3-G11-INCLINADA) e pilar sem lance abaixo (bloqueia, K3-G11-SEM-LANCE; na
  Fundação o .GRE do G7 usa um lance fictício de 1,0 m abaixo, regra ainda não implementada).
- O CT-D1 (roteiro da thread dos testes no TQS) confirma.

## D-185 — Vínculo do pilar: apoio na grelha, base do pórtico e elástico independente (aberta, 12/11/2026, S.2b2b)

- Roteiro de teste no TQS: CT-D1, rodadas D1-2 e D1-3 (`docs/validacao/casos/ROTEIROS-DECISOES-TQS.md`, 2.4).
- Resposta da pergunta 1 (print da janela "Dados de pilares" do TQS V22, aba Grelha/Pavimento, enviado pelo Eng. Rodrigo
  em 12/11/2026 20h27): no "Apoio elástico independente" os campos de mola ficam bloqueados; a ajuda da janela diz que
  cada viga se apoia independentemente e que a rigidez depende da geometria da interseção e dos critérios. Ou seja, é
  o G7 por viga (fórmula medida no CT-D1, D-183), não uma mola digitada repartida. Só o "elástico contínuo" recebe
  molas digitadas. O bloqueio K3-ELASTICO-INDEPENDENTE do Estructo deve virar o G7 por viga.
- Resultado da rodada D1-2 (CT-D1 no TQS V26.8.42, 13/11/2026; números em `privado/CT-D/RESULTADOS-CT-D1-0.md`): "elástico contínuo"
  vira um nó único no centroide com as molas digitadas nos eixos globais (rotação X, rotação Y, translação Z), em
  todas as plantas marcadas; a laje junto do pilar continua com a mola G11. "Articulado independente" vira um nó por
  viga com só Z preso. Pergunta 2: no pórtico, a base e a flexibilização das ligações ficam iguais às da rodada padrão:
  o vínculo da aba Grelha/Pavimento não chega ao pórtico; a base vem dos critérios do pórtico ("coef. padrão de mola",
  0 = restrito). O gerador do pórtico do Estructo deve parar de ler o `Pilar.vinculo` na base.
- Onde fica a base no TQS (print da aba Pórtico de "Dados de pilares", Eng. Rodrigo, 12/11/2026 20h34): por pilar, cada
  um dos seis graus de liberdade da base pode ser Padrão (critério do pórtico), Articulado, Elástico (valor) ou
  Recalque, com gap + e −; e "Articular o pilar" (Padrão, Base e topo, Base, Topo) solta rotações nas pontas da barra.
  Proposta para o Estructo: separar o vínculo da base no pórtico (por pilar, seis graus) do apoio na grelha.
- Estado: respondida pelo TQS em 13/11/2026 (perguntas 1 e 2).

- Pelo print do TQS V22 (D-183), os cinco modelos do vínculo do pilar estão na aba Grelha/Pavimento: são o apoio do
  pilar na grelha da planta. O S.2b2b passou a ler o `Pilar.vinculo` na grelha: "Conforme critérios" segue G7/G11;
  "Articulado contínuo" é um nó no centroide só com UZ (vigas e lajes); "Articulado independente", um apoio só UZ por
  viga e a laje na face; "Elástico contínuo", o nó do centroide com as molas do pilar (UZ = translação, RX e RY =
  rotação, em kN/m e kN·m/rad; a tela converte de tf pela D-17). Folga (gap) bloqueia (não linear, G09).
- Pergunta 1 ao Eng. Rodrigo: no "Elástico independente", a mola digitada vale inteira em cada viga (e em cada barra
  de laje na face), ou se reparte entre elas? Hipótese até a resposta: nenhuma; a grelha bloqueia
  (K3-ELASTICO-INDEPENDENTE).
- Pergunta 2: a base do pilar no pórtico espacial. Hoje o gerador do pórtico também lê o `Pilar.vinculo` na base
  (hipótese da D-51): articulado prende só translações, elástico usa as mesmas molas. Se no TQS a base do pórtico vem
  de outro lugar (critérios do pórtico, fundação), o pórtico deve parar de ler o vínculo da grelha. Até a resposta o
  pórtico não muda (o comportamento já testado fica).
- Hipóteses marcadas (aviso K3-APOIO-INDEPENDENTE): no articulado independente, cada barra de laje que chega à face do
  pilar ganha um apoio próprio só em Z (o print só dá o nome do modo). O vínculo é lido na planta de referência da
  grelha (a ocorrência de baixo, quando o pilar chega de baixo); conferir com o "valer para todas as plantas / só na
  planta atual" do TQS.
- O modelo do Estructo tem uma mola de rotação só (`Pilar.mola_rotacao`), aplicada igual em RX e RY globais; o print
  do TQS mostra rotação em X e em Y. Se os dois valores puderem diferir, falta um campo e o eixo (local do pilar ou
  global) vira pergunta.

- Implementado no S.3d (13/11/2026), pelas rodadas D1-2 e D1-3 do CT-D1 (TQS V26.8.42) e pelo print do V22: a base do
  pórtico não lê mais o `Pilar.vinculo`; vem dos critérios (P18, D-18) e, por pilar, dos campos novos da aba Pórtico
  (`base_articulada_portico`, `mola_base_horizontal`, `mola_base_torcao`). Na grelha, o elástico independente faz o G7
  por viga (sem bloqueio) e o elástico contínuo mantém o G11 da laje. Hipóteses que seguem abertas na D-187.

## D-184 — Carga de outro elemento na barra de viga da grelha, na transferência ao pórtico (respondida pelo CT-D1, 13/11/2026, S.3b)

- Roteiro de teste no TQS: CT-D1, rodada D1-0 (`docs/validacao/casos/ROTEIROS-DECISOES-TQS.md`, 2.5). O `.POR` do
  Mod-Padrão já mostra a carga lançada na viga chegando ao pórtico como carga distribuída (pré-análise, seção 0).
- Resultado (CT-D1 no TQS V26.8.42, rodada D1-0, 12/11/2026 20h14; números só na pasta privada, `privado/CT-D/RESULTADOS-CT-D1-0.md`): a carga lançada na viga, inteira ou parcial, vai ao pórtico como `FUZLL`
  na barra da viga, no trecho exato (distâncias ao início e ao fim da barra), mais o peso próprio; a carga da laje vai
  pela grelha como forças e momentos concentrados nos nós da grelha (`FCZLL`, `MCXLL`, `MCYLL`). A hipótese S3-TRANSFERIDA
  (resultante no meio da barra da grelha) difere do TQS para carga lançada na viga: trocar por carga distribuída
  parcial no pórtico.
- Correção (13/11/2026, captura do Eng. Rodrigo): a ③ foi lançada como carga linear na laje L1 sobre o eixo da V3,
  como pedido. O TQS a passou sozinho para a viga: na listagem de cargas do Tipo ela aparece em "Cargas em vigas"
  (V3, distribuída parcial), e no pórtico vira `FUZLL` na barra da V3, igual à parede lançada na viga. Logo, carga
  linear lançada na laje que cai sobre uma viga é tratada pelo TQS como carga na viga. A K.4d (parede sobre a viga como
  carga na barra de viga) segue o TQS; falta só trocar a resultante no meio por carga distribuída parcial no pórtico.

- **Resposta (CT-D1, TQS V26.8.42, 13/11/2026, aplicada no S.3e):** a carga lançada sobre a viga, inteira ou em parte,
  vai ao pórtico como carga distribuída parcial no trecho exato (FUZLL com a e b), não pela resultante. A carga linear
  da laje que cai sobre o eixo da viga também passa à viga como carga parcial. No Estructo: `CargaBarra.trecho`
  (contrato, versão 6), solver com a carga parcial integrada por Gauss-Legendre de 3 pontos (exata para as forças de
  engastamento da carga concentrada, polinômios de grau ≤ 3), K.4d e escada com o pedaço sobre a viga no trecho exato
  e a transferência projetando o trecho da barra da grelha na barra do pórtico. O que ficar fora de toda barra da viga
  no pórtico segue pela resultante (caso raro, com o momento de transporte se os eixos não coincidem).
- Hipótese que fica: o pedaço da carga linear que não cai sobre viga segue espalhado nas barras de laje (D-111),
  inclusive o que passa da ponta da barra de viga (parede até a face externa do pilar, além do eixo dele) e o pedaço
  atravessado na viga; a resultante fica, a posição desse resto é a da D-111. Pedaço sobre a viga mais curto que
  1 µm também vai ao resto (o trecho é gravado com 9 casas).

- A K.4d põe a parede que corre sobre a viga (e o S.3b trata do mesmo jeito a escada e qualquer carga de outro elemento
  aplicada na barra de viga da grelha) como carga uniforme na barra de viga da grelha. Na transferência, essa carga
  não passa por barra de laje: vai ao pórtico pela resultante, no meio do trecho deformável da barra da grelha, como
  carga concentrada na barra da mesma viga.
- Resultante e momento total ficam exatos (o balanço confere); a distribuição dentro da barra da grelha vira um ponto.
  Com barras de grelha de no máximo `grelha_barra_maxima` (1 m pela D-18), o erro no momento da viga é pequeno, mas não
  é nulo: hipótese marcada no aviso S3-TRANSFERIDA do pórtico.
- Alternativa para depois, se o CT-C mostrar diferença: levar ao pórtico a carga uniforme no intervalo (o contrato só
  tem uniforme na barra inteira; precisaria de carga parcial).
- Pergunta ao Eng. Rodrigo (não urgente): como o TQS leva ao pórtico a parede lançada sobre a viga (carga linear na
  viga do pórtico, ou pela grelha)?

## D-183 — Rigidez das molas de apoio G7, G11 e P1 e agregado do concreto no solver (aberta, 12/11/2026, S.2b1)

- Roteiro de teste no TQS: CT-D1, rodadas D1-0, D1-1 e D1-1b (`docs/validacao/casos/ROTEIROS-DECISOES-TQS.md`, 2.3).
  Pré-análise dos `.GRE` do Mod-Padrão (12/11/2026, números só na pasta privada): todas as molas G7 batem com
  flexão = 4·E·(LEPMOL·bw)·d³/12·Σ(1/Lᵢ)/REDMOL, rotação em torno do eixo da viga = E·I do pilar inteiro·Σ(1/Lᵢ) e
  Z = E·A/L do lance de baixo, com Σ sobre o lance de baixo e o de cima quando o pilar continua. Falta confirmar o
  divisor da torção, o limite de LEPMOL·bw e a P1 do pórtico.
- Resultado (CT-D1 no TQS V26.8.42, rodada D1-0, 12/11/2026 20h14; números só na pasta privada, `privado/CT-D/RESULTADOS-CT-D1-0.md`): o `GREFOR.LST` lista a conta de cada apoio (Leqv, Lapo, Capo, KRX, KRY) e todos
  os oito apoios batem com: KRX (rotação em torno do eixo da viga) = 4·E·Capo·Lapo³/12·Σ(1/Lᵢ)/REDMOL; KRY (flexão da
  viga) = 4·E·Leqv·Capo³/12·Σ(1/Lᵢ)/REDMOL, com **Leqv = mín(LEPMOL·bw; Lapo)** (o limite existe: no pilar em L,
  1,5 × 0,15 > 0,20 dá 0,20); KZ = E·A/L_inferior/REDMOZ. Lapo = largura do pilar no apoio, Capo = comprimento do pilar
  ao longo da viga (no pilar em L, os da aba em que a viga chega). O REDMOL divide também o KRX (o Mod-Padrão, com
  REDMOL 4, dá E·I·Σ). O G7 fica respondido. A P1 do pórtico ainda não fecha: os campos das barras de offset são
  proporcionais ao KRY da grelha, mas a constante falta (rodada D1-1b).
- Resultado da rodada D1-1 (REDMOL 2, LEPMOL 2 na grelha e no pórtico, 13/11/2026): os oito apoios batem de novo,
  inclusive os três em que 2·bw passa da largura do pilar (limite confirmado). P1 do pórtico decifrada: o TQS põe nas
  pontas das vigas um trecho de 0,10 m com inércia I = 0,75·Leqv·Capo³/12·Σ(1/Lᵢ)/REDMOL·(E_grelha/E_pórtico), com
  Leqv = mín(LEPMOV·bw; Lapo); confere em todos os apoios do Tipo e da Cobertura nas duas rodadas. Fica a explicar o
  0,75 (constante empírica medida, não inventada; a D1-1b não é mais necessária para a fórmula).
- Estado: respondida pelo TQS em 13/11/2026 (G7 e P1); G11 com a frente Análise (D-186).

- O snapshot guarda as molas de apoio da grelha (G7: pilar fictício da largura da viga × LEPMOL, divisor REDMOL; G11:
  divisores 4 e 4) e a flexibilização viga–pilar do pórtico (P1/P2, LEPMOL 1,5) só como regra: pela ajuda do V22 a
  mola vale a rigidez 4EI/L de um pilar equivalente, mas a ajuda não diz qual I (que dimensão do pilar fica na direção da viga), qual L (pé-direito
  de cima, de baixo ou os dois lances) nem se as duas pontas do pilar contam engastadas.
- Hipótese até a resposta: nenhuma. O solver bloqueia com S2-MOLA-REGRA ou S2-MOLA-LIGACAO (tabela de capacidades);
  não se inventa a fórmula. Com G7 e G11 desligados (apoio simples no centroide) a grelha resolve.
- Pergunta ao Eng. Rodrigo: a fórmula do TQS (manual da grelha, "Critérios de grelha", apoio elástico) ou um .GRE com as
  molas escritas, para conferir no CT-C1.
- Também: o snapshot leva só o fck do material; o agregado (αE) e o módulo dado pelo usuário ficam fora. O adaptador
  recebe o agregado como argumento, com o padrão do modelo (granito ou gnaisse, αE = 1,0); levar o agregado e o
  módulo do usuário ao contrato no S.2b2.
- Resposta parcial do Eng. Rodrigo (12/11/2026 09h31, print da janela "Dados de pilares", aba Grelha/Pavimento do TQS
  V22): o apoio do pilar na grelha tem cinco modelos (conforme critérios, articulado contínuo, articulado independente,
  elástico contínuo, elástico independente). No elástico, as molas são dadas na própria janela: rotação em X e em Y
  (tf·m/rad) e translação em Z (tf/m), com gap + e − (m), e valem para todas as plantas com a mesma seção ou só na
  planta atual. "Vamos confirmar depois com testes" (CT-C1).
- Consequências, a tratar no S.2b2b: (1) as molas do pilar (`Pilar.mola_rotacao`, `mola_translacao`, folgas) são do
  apoio na grelha, por planta; hoje o gerador do pórtico as usa na base do pilar (hipótese da tabela 6.1, D-51) e o
  da grelha não as lê. Converter tf·m/rad e tf/m para kN pelo fator da D-17. (2) A fórmula do "conforme critérios"
  (pilar fictício do G7 e G11) continua aberta: o solver segue bloqueando esse caso.
- S.2b2b-4 (12/11/2026, hipótese medida): a fórmula do G7 foi deduzida dos .GRE do Mod-Padrão (na pasta privada; a
  thread dos roteiros CT-D a levantou e esta frente a conferiu nos arquivos) e entrou no gerador da grelha:
  flexão da viga 4·E·(LEPMOL·bw)·d³/12·Σ(1/Lᵢ)/REDMOL (d = dimensão do pilar na direção da viga); giro em torno do eixo
  da viga 4·E·I·Σ(1/Lᵢ)/REDMOL (I do pilar inteiro; com REDMOL = 4 igual a E·I·Σ); Z = E·A/L do lance de baixo;
  Σ(1/Lᵢ) com o lance de baixo e o de cima. Com o G11 desligado, o nó da laje no centroide tem os giros do pilar inteiro
  (4·E·I·Σ/4, em X e Y) e Z preso. Abertos, para o CT-D1: se o divisor do giro em torno da viga é o REDMOL ou um 4 fixo;
  se LEPMOL·bw se limita à largura do pilar. Viga inclinada (S.3c-2, hipótese medida): no Mod-Padrão as de 5° e 175°
  têm o giro em torno da viga dividido por cos⁴ φ e a flexão por cos³ φ, com Z igual (φ entre a viga e o lado do pilar);
  leitura adotada: dimensões do pilar / cos φ (as cordas pelo centroide). Vale só para pilar retangular e enquanto as
  cordas saem pelos lados opostos (a·tan φ ≤ lado através, nos dois sentidos); fora disso (ângulo grande, outro
  formato) segue sem regra e o solver bloqueia (K3-G7-INCLINADA). Medido só a 5°: acima de 6° o gerador avisa
  (K3-G7-EXTRAPOLADA); o CT-D1 deve ter uma viga a 30°.
  O G11 ligado tem fórmula medida desde o S.3c-1 (D-186). Fundação (S.3c-3, hipótese medida no .GRE da Fundação, 12
  pilares): na planta em que o pilar nasce (o primeiro lance começa nela ou a atravessa vindo do bloco), o TQS usa um
  lance fictício de 1,0 m abaixo e não soma o de cima (Σ = 1/1,0; Z = E·A/1,0); aviso K3-G7-FUNDACAO. Se o 1,0 m é
  critério do TQS (e qual), o CT-D1 ou o Eng. Rodrigo dizem. Só na planta mais baixa do edifício e só no G7: pilar que
  nasce em planta elevada (sobre outro pilar, desnível) e o G11 na fundação seguem sem fórmula e bloqueiam. Ainda sem
  fórmula: P1.
  Também sem fórmula (o solver bloqueia, com aviso): pilar com seção diferente acima da planta (K3-MOLA-SECAO-VARIA)
  e pilar sem simetria na direção da viga (K3-G7-ASSIMETRICO), porque o Mod-Padrão só tem retângulos de seção
  constante. No centroide com o G11 desligado, o divisor usado é o de rotação do G11 (4); o .GRE não distingue de um 4
  fixo. O termo acoplado RX–RY desse nó (pilar em L) é extensão da fórmula, não medida.

## D-182 — Carga distribuída sobre o trecho rígido do offset (hipótese adotada, 12/11/2026, S.2a)

- O contrato (`CargaBarra`, K.4b2) põe a carga distribuída só no trecho deformável, entre os offsets; o solver segue
  isso. A carga que cairia sobre o trecho rígido (dentro do pilar, por exemplo) não entra na barra. Hoje o gerador
  de cargas reparte o total da viga pelos trechos deformáveis, então o total não se perde; a dúvida é só onde ele
  é aplicado. Conferir na primeira comparação com o TQS se ele carrega o trecho rígido.

## D-181 — Deformação por cortante no elemento de barra do pórtico (respondida pelo CT-D3, 13/11/2026, S.1)

- Roteiro de teste no TQS: CT-D3 (`docs/validacao/casos/ROTEIROS-DECISOES-TQS.md`, seção 4).
- Resultado (CT-D3 no TQS V26.8.42, 13/11/2026; pilar 200 × 20 com 100 tf em x no topo, Visualizador de Pórticos;
  captura e números na pasta privada): o pórtico do TQS **não** considera a deformação por cortante (Euler-Bernoulli).
  No topo ele dá 0,49 cm. A previsão sem cortante é 0,486 cm: flexão com I × 0,8 e E = 1,1·Ecs/10, mais 0,200 cm da mola
  horizontal da base, de 50 000 tf/m, que vem do critério do pórtico. Com cortante (κ = 5/6) seriam 0,559 cm. Os pontos
  intermediários do pilar (0,21, 0,24, 0,29, 0,35 e 0,41 cm a cada 0,5 m) batem com a elástica sem cortante, e não com
  as variantes com cortante nem com I cheia. As colunas 2 e 3 das SECOES são as inércias (no ELU já × 0,8; no ELS
  zeradas, e então a inércia sai das dimensões), e não áreas de cortante.
- Estado: respondida pelo TQS em 13/11/2026. A hipótese atual (sem cortante) dá a paridade; a cortante fica como opção
  física do backend, desligada no perfil TQS.

- O protótipo do ADR-0009 usa Euler-Bernoulli (sem deformação por cortante). Em vigas altas e pilares-parede a
  cortante muda a rigidez; não se sabe se o pórtico e a grelha do TQS a consideram (o significado das colunas 2 e 3
  das SECOES do .GRE, zeradas no Mod-Padrão, não está decifrado).
- Hipótese até a resposta: sem cortante (como o protótipo), declarada nas capacidades do backend. Pergunta ao Eng.
  Rodrigo junto do aceite do ADR-0009; conferir na primeira comparação com o TQS.

## D-180 — Constante de torção de pilar poligonal com lado inclinado (hipótese adotada, 12/11/2026, K.2e5a)

- Roteiro de teste no TQS: CT-D1, rodada D1-0, pilar P1 em L (`docs/validacao/casos/ROTEIROS-DECISOES-TQS.md`, 2.6).
- Resultado (CT-D1 no TQS V26.8.42, rodada D1-0, 12/11/2026 20h14; números só na pasta privada, `privado/CT-D/RESULTADOS-CT-D1-0.md`): no pórtico o TQS põe o pilar poligonal nos eixos principais (inércias
  principais × 0,8) e J = 1·10⁻⁵ m⁴, valor simbólico: despreza a torção. Nenhuma das quatro hipóteses do roteiro.
  Para a paridade, o perfil TQS do Estructo deve usar J desprezível em pilar poligonal (decisão da frente Análise; o J
  de Prandtl continua sendo o valor físico).

- Antes: erro K2-SECAO ("sem regra de torção até a integração numérica"). Agora J sai da função de tensão de Prandtl
  (−∇²φ = 2 na seção, φ = 0 no contorno, J = 2∫φ dA; Timoshenko & Goodier, 3.ª ed., cap. 10) por elementos
  triangulares lineares na própria seção (triangulação do polígono refinada pelos pontos médios, ao menos 4 mil
  triângulos, extrapolação de Richardson entre as duas últimas malhas), resolvido por gradientes conjugados em numpy.
  Não é o solver do G04 nem pede o ADR dele: é propriedade de seção, como a área. Seção marcada com fonte
  "integracao_numerica" (MODELO-ANALITICO 4.2).
- Conferido contra o livro: quadrado (k1 = 0,1406), retângulo 2:1 girado (0,229), triângulo equilátero (√3·a⁴/80),
  com erro abaixo de 0,1 % nesses casos convexos; em polígono côncavo (L, U girados) o canto reentrante baixa a
  convergência e o erro fica em cerca de 0,2 a 0,3 % (revisor, contra malha de 256 mil triângulos); tolerância
  declarada nos testes 0,5 %. Polígono com lados cruzados é recusado (SecaoInvalida, K2-SECAO no pórtico).
- Antecipação consciente: o ROADMAP amarrava a integração numérica ao G04; ela entra antes porque não é solver.
- O polígono ortogonal (L, U, poligonal com lados nos eixos) continua pela soma dos retângulos, aproximação da
  especificação. Trocar esses pelo numérico muda o J dos pilares L e U já aprovados: fica para decisão (proposta:
  trocar no caso comparativo do pórtico com o TQS, que diz qual dos dois o TQS usa).
- Pilar Perfil (K.2e5b) continua erro: falta o catálogo de perfis (fonte, nomes e dimensões), que não se inventa.

- CT-D1 (TQS V26.8.42, rodada D1-0, 13/11/2026): no .POR, o pilar em L tem A, as inércias nos eixos principais e
  J = 1,0·10⁻⁵ (valor simbólico; o TQS despreza a torção do pilar poligonal). Implementado no S.3d: o pórtico usa esse
  J em todo pilar poligonal (critério `portico_j_pilar_poligonal`, 13/11/2026); o J numérico continua como propriedade da seção (testes em
  `test_torcao_numerica`). Ainda não conferido no V22.

## D-160 — Onde guardar o registro de ações da IA (respondida, 12/11/2026, M.1)
- RESPONDIDA pelo aceite do ADR-0008 pelo Eng. Rodrigo em 12/11/2026 ("aprovo o ADR 008"): vale a hipótese (registro dentro do arquivo do projeto, só acrescentando linhas).
- Item: M.1 (ADR-0008, seção 6).
- Pergunta: o registro de cada pedido da IA (cliente, nível, ferramenta, parâmetros, resultado, IDs, revisão) vai
  dentro do arquivo do projeto, junto com o modelo, ou num arquivo à parte ao lado dele?
- Hipótese adotada (conservadora): dentro do arquivo do projeto, só acrescentando linhas, para acompanhar o modelo até
  a trilha de auditoria da emissão (PLANEJAMENTO 7.5). O custo é o arquivo crescer com o uso.
- Resolve com: decisão do Eng. Rodrigo na validação do ADR-0008.

## D-161 — Ações que hoje não passam por comando de domínio (respondida, 12/11/2026, M.1)
- RESPONDIDA pelo aceite do ADR-0008 pelo Eng. Rodrigo em 12/11/2026 ("aprovo o ADR 008"): vale a hipótese (fora do MCP até virarem comando de domínio).
- Item: M.1. Pavimentos, critérios, materiais, seções, unidades, estilos e outras configurações mudam por
  `QUndoCommand` da interface (`SubstituirEdificio`, `SubstituirCriterios`, `SubstituirMateriais`... em
  `estructo_ui/janelas/`, e `AlterarValor`/`TrocarEstado` na janela principal). Têm desfazer, mas não passam pelo
  domínio nem pela validação do `Historico`. Lista completa no ADR-0008 (Evidências).
- Pergunta: essas ações entram na superfície MCP já no M.2, ou só depois de virarem comandos de domínio?
- Hipótese adotada (conservadora): ficam fora do MCP até virarem comando de domínio, cada uma por item próprio no
  ROADMAP (princípio 1 do PLANEJAMENTO 10.1: um caminho só).
- Resolve com: validação do ADR-0008.

## D-162 — Proposta da IA quando o modelo mudou antes do aceite (respondida, 12/11/2026, M.1)
- RESPONDIDA pelo aceite do ADR-0008 pelo Eng. Rodrigo em 12/11/2026 ("aprovo o ADR 008"): vale a hipótese (proposta recusada como obsoleta; a IA planeja de novo).
- Item: M.1 (ADR-0008, seção 4).
- Pergunta: se o engenheiro mexe no modelo enquanto uma proposta da IA espera o aceite, a proposta é recusada como
  obsoleta ou é replanejada sozinha sobre o modelo novo?
- Hipótese adotada (conservadora): recusada como obsoleta pela revisão do projeto; a IA planeja de novo e o engenheiro
  vê a nova prévia.
- Resolve com: validação do ADR-0008.

## D-163 — Unidades na borda MCP (respondida, 12/11/2026, M.1)
- RESPONDIDA pelo aceite do ADR-0008 pelo Eng. Rodrigo em 12/11/2026 ("aprovo o ADR 008"): vale a hipótese (unidades fixas do perfil TQS do ADR-0001, declaradas no esquema).
- Item: M.1 (ADR-0008, seção 5).
- Pergunta: a tela segue um perfil de apresentação configurável por projeto (ADR-0001). A borda MCP segue esse perfil
  em cada chamada, ou usa unidades fixas declaradas em cada parâmetro, independentes do perfil?
- Hipótese adotada: unidades fixas, as do perfil padrão "TQS" do ADR-0001 (comprimentos em m, seções em cm, armadura
  em mm, forças em tf, ângulos em graus), declaradas no esquema de cada ferramenta. Assim o esquema que a IA leu não
  muda quando o engenheiro troca o perfil. Conversão para o núcleo só na borda, com teste dimensional.
- Resolve com: validação do ADR-0008.

## D-140 — Regras da solução de barras de lajes que o TQS aplica (aberta, 12/11/2026, L.1)

- Data: 12/11/2026. Item: L.1 (`docs/desenho/LAJES-REFERENCIA.md`, seções 2, 3 e 9).
- Falta dado: o inventário dos DXFs de exemplo mostra o resultado, mas não a regra. Três pontos ficam em aberto:
  - como o TQS conta as barras numa faixa (19 C/20 em 380 cm; a primeira barra conta? há desconto nas bordas?);
  - qual o comprimento do negativo para cada lado do apoio (fração do vão ou diagrama decalado com ancoragem);
  - o tamanho das dobras nas pontas (4 e 5 cm observados; altura menos cobrimentos?).
- Hipótese até a resposta (conservadora, para a L.7):
  - quantidade por faixa = largura da faixa/espaçamento, arredondado para cima (reproduz 19 e 12 do exemplo);
  - negativo pelo diagrama de momentos decalado mais a ancoragem da NBR 6118, nunca menor que a fração de vão que os
    critérios do TQS indicarem;
  - dobra = h − cobrimento superior − cobrimento inferior.
- Leitura do desenho: o TQS desenha uma barra por faixa, e a mesma posição se repete em várias faixas (a soma vai
  para a tabela). A frase "cada posição desenhada uma vez" do `PADRAO-DESENHO-ARMACAO.md` (seção 6) e do PLANEJAMENTO
  11.6 (item 5) vale como "uma vez por faixa"; nenhum critério aprovado muda.
- Resolve com: critérios de armação de lajes do TQS V22 e geometria dos DXFs `L_3_14` e `L_3_15`, lidos no computador
  do Eng. Rodrigo; pranchas do escritório (D-132).

## D-139 — Pino de dobra e convenção de comprimento do ferro (respondida, 12/11/2026, P.3a)

- Data: 12/11/2026. Item: P.3a. Código: `estructo/desenho/barra.py`.
- Pergunta: (1) os múltiplos de ø do pino mínimo (ganchos 9.4.2.3, estribos 9.4.6.1 da NBR 6118:2023) vieram da
  tabela do SapataCalc; conferem com o texto da norma em vigor? (2) Qual comprimento vai para a tabela de ferros: a
  soma das medidas externas (como o TQS escreve nas cotas do ferro), o eixo com as curvas, ou a poligonal simples?
- Adotado: Tabelas 9.1 e 9.2, com o SapataCalc como conferência cruzada (CA-50: ganchos 5ø/8ø, estribos 3ø/5ø/8ø; CA-60: 6ø e 3ø, sem valor para ø maior,
  o que vira aviso). Toda dobra de barra longitudinal usa o pino de gancho da Tabela 9.1; conferir se barras
  dobradas e cavaletes têm exigência própria. Padrão do comprimento: soma das medidas externas (ø·tan(θ/2) por dobra sobre o eixo), com
  "eixo" e "simples" disponíveis por parâmetro. Conferir os múltiplos no texto da norma da pasta privada e a convenção
  numa tabela de ferros de DXF do TQS antes da P.3g (tabela ligada).
- Estado: RESPONDIDA em 12/11/2026 (Eng. Rodrigo: "D-139: ok"). Ficam valendo os múltiplos das Tabelas 9.1 e 9.2
  acima e o comprimento pela soma das medidas externas como padrão da tabela de ferros.

## D-138 — Como separar uma folha em detalhes e nomeá-los (hipótese adotada, 12/11/2026, P.2d)

- Data: 12/11/2026. Item: P.2d. Código: `estructo/desenho/separar_folha.py`.
- Pergunta: numa folha DXF com vários detalhes lado a lado, o que define onde um detalhe termina e qual é o nome de
  cada um?
- Adotado: dois objetos ficam juntos quando as caixas deles, aumentadas de metade da folga para cada lado, se tocam
  (folga padrão 0,5 m do objeto, que a janela deixa trocar e mostra a prévia de novo). Nome: o texto de maior altura
  do grupo (o título, no costume do escritório); sem texto, "<folha> – k". A ordem é a de leitura (de cima para baixo,
  da esquerda para a direita). O usuário confere, renomeia e desmarca antes de cadastrar. Revisar com as folhas reais
  do escritório (molduras e carimbos juntam tudo num grupo: apagar a moldura antes, ou um filtro por camada depois).
- Estado: aberta (hipótese adotada).

## D-137 — Níveis do detalhe típico na biblioteca (decisão técnica, 12/11/2026, P.2b)

- Data: 12/11/2026. Item: P.2b. Código: `estructo/desenho/detalhes_tipicos.py` (`DetalheTipico.niveis`,
  `nivel_objetos`, `_erros_dos_niveis`) e `estructo/desenho/documento.py` (`de_detalhe`, `para_detalhe`).
- Pergunta: o arquivo da biblioteca (J.20) não tinha níveis, mas a pena impressa sai do nível do objeto (P.1e2). Como
  guardar os níveis de um detalhe editado sem quebrar as bibliotecas já gravadas?
- Adotado: dois campos opcionais no detalhe, a lista de níveis [número, nome] e o nível de cada objeto (primitivas,
  depois anotações). Vazios = tudo no nível 1 "Geral", que é como os detalhes antigos abrem. Visível e travado não vão
  para a biblioteca (são estado do editor). Na inserção na planta o nível ainda não muda a pena: o detalhe inserido
  continua com a camada da planta. Revisar quando a inserção usar as penas do detalhe.
- Níveis e nome no editor (P.2b2): criar, renomear, esconder, travar e apagar níveis e renomear o desenho são
  comandos do documento com desfazer (`criar_nivel`, `renomear_nivel`, `definir_nivel`, `apagar_nivel`,
  `renomear_documento`). Hipótese conservadora: só se apaga nível vazio, e nunca o último.
- Limite conhecido: a biblioteca guarda as primitivas antes das anotações, então a ordem de desenho entre uma linha e
  um texto não se mantém depois de salvar (vem da P.1a).
- Estado: aberta (hipótese adotada).

## D-136 — Números de nível do documento de desenho (decisão técnica, 12/11/2026, P.1e2)

- Data: 12/11/2026. Item: P.1e2. Código: `estructo/desenho/documento.py` (`NIVEL_PADRAO`, `NIVEL_MIN`, `NIVEL_MAX`).
- Pergunta: o nível do documento começava em 0 (P.1a), mas o esquema de plotagem só tem penas e cores de 1 a 255,
  como o índice ACI dos CADs (0 é "ByBlock"). Qual faixa vale?
- Adotado: de 1 a 255, padrão 1, para que todo nível do documento tenha cor de tela e pena impressa pelo mesmo
  arquivo de conversão da planta. Nenhum documento tinha sido gravado ainda (a gravação entra na P.2). Revisar se o
  Eng. Rodrigo quiser outra numeração por tipo de documento.
- Estado: aberta (hipótese adotada).

## D-135 — Cota amarrada num documento de desenho solto (hipótese adotada, 12/11/2026, P.1d1)

- Data: 12/11/2026. Item: P.1d1. Código: `estructo/desenho/comandos_documento.py` (`_sem_ancoras`).
- Pergunta: num documento de desenho (detalhe típico, armadura por elemento), uma cota pode ficar amarrada a um
  vértice de elemento do modelo, como a cota paramétrica da planta?
- Hipótese adotada (conservadora): não. O documento solto não tem os elementos do edifício para resolver a âncora;
  os comandos recusam cota com âncora em vez de mover só a parte solta. Revisar na P.3, quando os ferros e as
  seções existirem como objetos do documento e puderem ser alvo de âncora.
- Estado: aberta.

## D-134 — Tabela de camadas do detalhe típico (hipótese adotada, 12/11/2026, P.1a)

- Data: 12/11/2026. Item: P.1a. Código: `estructo/desenho/documento.py` (`TIPOS_DOCUMENTO`).
- Pergunta: o documento do detalhe típico usa a tabela de conversão de fôrmas ou a de armaduras? A biblioteca do
  escritório mistura os dois (fôrmas, juntas, armaduras de reforço).
- Hipótese adotada: fôrmas, porque os ferros só existem como objeto na P.3 e, quando existirem, vão para os níveis
  de armadura pelo próprio tipo do objeto. Revisar na P.3 ou se o Eng. Rodrigo preferir por categoria.
- Estado: hipótese adotada.

## D-133 — Flecha das lajes: método (decidida, 12/11/2026, L.6)

- Data: 12/11/2026. Item: L.6 (PLANEJAMENTO 11.6).
- Pergunta: como calcular a flecha com fissuração. O TQS usa a grelha não linear; a alternativa simples é a rigidez
  equivalente por faixa (NBR 6118, ELS de deformação, item a conferir na edição vigente) com a flecha diferida pelo
  coeficiente da norma.
- Proposta: começar com a rigidez equivalente por faixa sobre a grelha linear e marcar o resultado como simplificado;
  a grelha não linear entra depois do G04, como capacidade própria, e só ela se compara com a do TQS.
- Estado: decidida em 12/11/2026 (00h51): o Eng. Rodrigo aceitou a proposta.

## D-132 — Padrão de armação de lajes do escritório (aberta, 12/11/2026, L.1)

- Data: 12/11/2026. Item: L.1.
- Falta dado: nenhum app da família detalha lajes. Pedido ao Eng. Rodrigo: duas ou três pranchas de lajes do
  escritório (positivo e negativo; DXF ou PDF, ficam fora do repositório) e as preferências: bitolas usadas,
  espaçamentos (múltiplos de quanto), negativo reto ou com dobra, positivo com ou sem gancho na borda, uso de telas
  soldadas, comprimento comercial das barras.
- Hipótese até a resposta: seguir os DXFs de lajes do TQS (`PADRAO-DESENHO-ARMACAO.md`, seção 6).
- Estado: aberta.

## D-131 — Fonte dos esforços das lajes (decidida, 12/11/2026, L.3)

- Data: 12/11/2026. Item: L.3.
- Proposta: grelha do pavimento (K.3) como padrão, como no TQS; tabelas de lajes isoladas (Czerny, Bares) só como
  oráculo e pré-dimensionamento; antes do solver próprio, esforços importados da listagem da grelha do TQS (o CalcPunc
  já lê a `GREANA01.LST`), marcados como importados.
- Estado: decidida em 12/11/2026 (00h51): o Eng. Rodrigo aceitou a proposta.

## D-130 — Ordem dos tipos e versão do detalhamento de lajes (decidida, 12/11/2026, L.0)

- Data: 12/11/2026. Item: L.0 (PLANEJAMENTO 11.6, gate G10L).
- Proposta: maciça primeiro, no R2, com esforços importados do TQS (precisa do modelador de pavimento, G05A, e das peças
  da Fase P); depois lisa e cogumelo, nervurada e treliçada, no R4 com esforços próprios; protendida no G13 (R5).
- Alternativa: deixar todas as lajes para depois do solver próprio (R4). O desenho e a edição atrasariam e a frente
  maior ficaria concentrada no fim.
- Estado: decidida em 12/11/2026 (00h51): o Eng. Rodrigo aceitou a proposta.

## D-99 — Geometria da laje nervurada e peso próprio pelos vazios (hipóteses adotadas, 12/11/2026, K.3d8a)

- `Laje.nervura` (`NervuraLaje`): fôrma do catálogo (K.3d3a), capa, ângulo, peso do enchimento (kN/m³) e os vazios
  (`VazioLaje`: centro e larguras médias nos eixos da fôrma; 0 = inteiro). O vazio cortado junto da viga (o TQS grava
  `VNERV` com 29 cm) é cortado por um plano vertical: o lado que fica mantém a inclinação
  (`formas_nervura.larguras_cortadas`). Onde não há vazio a laje é maciça (como no TQS, que lista cada vazio no LDF com `VNERV`). Espessura =
  capa + altura da fôrma (erro de validação se não bater).
- Peso próprio: volume de maciça depois do recorte dos encontros menos os vazios com centro dentro do contorno; vazio
  pela fórmula do prismatoide (bases retangulares embaixo e em cima). Hipótese: o vazio não invade a faixa de viga
  nem de pilar: o vazio cuja base invade a planta de uma viga ou de um pilar não é descontado (o recorte já tirou esse
  volume; descontar de novo seria contra a segurança), com aviso; vazio com centro fora do contorno avisa e não
  desconta. Fôrma unidirecional e laje treliçada continuam com o peso de maciça (conservador, aviso) até o K.3d8b.
- A fôrma pode variar por ocorrência (exceção H.3), lida do arquivo como `NervuraLaje`.
- Importação do LDF: NERV dá, por direção, nervura embaixo (LN), vazio médio (DN) e nervura em cima (LS); intereixo
  = DN + (LN + LS)/2, vazio embaixo = intereixo − LN, em cima = intereixo − LS. ENCH lido como tf/m³ (convertido
  com 9,80665), sem caso com enchimento para conferir; no Mod-Padrão ENCH = 0. Cada `VNERV` vai para a nervurada
  que contém o centro (fora de nervurada, aviso); os eixos da fôrma são os do primeiro `VNERV` da laje, e o vazio
  girado de 90° em relação a eles troca ESX e ESY.
- Evidência (Mod-Padrão, só na pasta privada): 129 vazios na Cobertura, 19 cortados; peso próprio de 46,79 para
  25,44 tf; sem os pilares, 20,86 tf contra 20,72 do TQS (+0,7 %; 2 vazios de canto encostam num elemento inclinado e
  não foram descontados). A grelha do TQS parece não levar o peso dos pilares; conferir no K.7c.
- K.3d8b (grelha): linhas nas nervuras, a meio intereixo do centro do primeiro vazio inteiro e a cada intereixo (no
  Mod-Padrão as linhas caem nas mesmas abscissas das nervuras do .GRE do TQS). Barra com vazio logo ao lado da face
  da nervura é nervura: T de `secao_da_nervura` × largura tributária / intereixo (a inércia por nervura confere com a
  do .GRE, 1,80e-4 m⁴); torção pela soma dos retângulos, dividida pelo critério `grelha_divisor_torcao_nervuras`
  (padrão 100, o valor que o .GRE traz nas seções das nervuras; o NERVURA.DAT não tem esse critério). As outras são
  trecho maciço: retângulo largura × espessura, G1. Fôrma só a 0° ou 90° da planta (a malha é ortogonal).
  Ainda não: trecho maciço em 4 nervuras e capitéis (o .GRE tem barras de capitel com divisores 1,6 e 6), treliçada
  e unidirecional (K.3d8c). Cobertura do Mod-Padrão: 591 barras contra 704 do .GRE; PP da grelha 20,86 tf.
- Convenção única das direções (corrigida na revisão do K.3d8b): na `FormaNervura`, `intereixo_x` e `vazio_*_x` são
  das nervuras que correm em x, medidos em y; então a extensão do vazio ao longo de x vem de `vazio_*_y`
  (`formas_nervura.extensoes_do_vazio`). `VazioLaje.medida_x` é a largura ao longo de x (como o ESX do VNERV). No
  NERV do LDF, as medidas X (DNX = ESX) são ao longo de x, então vão para os campos `_y` da fôrma; os eixos da fôrma
  são os da laje (ANG), e o VNERV girado de 90° em relação a ela troca ESX e ESY. No Mod-Padrão a fôrma é quadrada e
  nada muda nos números.
- K.3d8c1 (capitéis): `NervuraLaje.capiteis` (polígonos; o CAPITEL do LDF, sem o ponto repetido que o fecha, vai para
  a nervurada que contém o centroide). Barra de laje com o meio dentro ou na borda do capitel: retângulo, flexão / 1,6
  e torção / 6 (critérios `grelha_capitel_divisor_flexao` e `_torcao`, padrões do NERVURA.DAT, que tem o mesmo 6 para
  barras internas e de bordo). No .GRE do Mod-Padrão as seções do capitel trazem I = retângulo / 1,6 e o 6 na coluna
  da torção, conferido. Diferença que fica: o TQS põe linhas a meio intereixo dentro do capitel (156 barras de
  capitel contra 28 aqui); a regra "trecho maciço em 4 nervuras" ainda não foi entendida (K.3d8c2).
- K.3d8c2, leitura do FOR0004M.GRE (capitel de baixo da L1 da Cobertura, 12/11/2026): na direção x as linhas do
  capitel ficam a cada e/2 (0,325) e a largura das barras é a do capitel dividida pelo número de intervalos (2,02 / 6 =
  0,3367; metade nas linhas de borda). Na direção y as linhas são 0,1782, 0,3564, 0,5364, 0,8614 e 1,1864: a meio
  intereixo só depois da primeira nervura, e entre a viga e ela três intervalos quase iguais (0,1782; 0,1782; 0,18);
  as larguras 0,2691 e 0,1345 não saem da mesma conta. Sem uma regra que explique as duas direções, o K.3d8c2 não
  implementa as linhas do capitel (não inventar); falta outro .GRE com capitel ou a documentação do TQS.
- Estado: aberta até o caso comparativo da grelha nervurada (K.3d8c2, K.7c).

## D-98 — Leitura do LDF do TQS (planta de fôrmas) (hipóteses adotadas, 12/11/2026, K.7a)

- LDF dos quatro pavimentos do Mod-Padrão enviados pelo Eng. Rodrigo em 12/11/2026 (só na pasta privada). O formato
  foi lido nos próprios arquivos, sem o manual da linguagem LDF à mão; `estructo/tqs/ldf.py` descreve o que lê.
- Conferido nos arquivos reais (fora do repositório):
  - BASE do pilar retangular = posição do nó medida do canto inferior esquerdo da seção, b ao longo de x: todos os
    nós de viga com apoio `P` e todos os vértices de laje `P` caem dentro da seção assim calculada (dois nós de viga
    curva da Cobertura ficam 2 mm fora);
  - nervurada: intereixo = DN + (LN + LS)/2 = 65 cm, o mesmo passo dos vazios `VNERV`; espessura = CAPA + HN = 25 cm;
  - AREA da laje = área entre as faces das vigas, não a do polígono pelos eixos (L3 do Tipo: 281 × 301 cm conferem).
  - Conferência com os DXF de fôrmas FOR0002 a FOR0005 (pedido do Eng. Rodrigo em 12/11/2026 01h01): os cantos de
    todos os pilares saem a menos de 0,5 cm do desenho; toda face de trecho de viga tem linha no DXF (as quatro
    sem linha são trechos de 7 cm dentro do pilar); nomes, títulos (VE1, VE2, E1, E2), seções das vigas e dos pilares
    e espessuras das lajes iguais. O ANG 90 anti-horário dos blocos retangulares confere com o desenho.
  - Exceção: os blocos poligonais P8007 e P8009 da Fundação têm no LDF um polígono `G` girado em relação ao que o
    DXF desenha (que coincide com o dos parâmetros `FUNDACAO`, ângulo 270). Blocos ficam fora do modelo analítico
    no K.7b (o pilar nasce apoiado); a geometria do bloco virá da fundação, não do `G` do LDF.
- Hipóteses ainda sem conferência:
  - ANG do pilar anti-horário em graus (no Mod-Padrão só os blocos de fundação são girados);
  - `INC` da escada com 7 números (guardados sem uso); `LANCE` e `INC` marcam a laje como escada;
  - `GRE` na laje = processada pela grelha (a laje da Reserv não tem);
  - `RV<n>`/`AV<n>` no eixo da viga = recebe/apoia na viga V<n>; `NAS AP<x>` = nasce sobre <x>.
- K.7b (montar o edifício, `estructo/tqs/importar_ldf.py`), hipóteses adotadas:
  - a seção do pilar numa planta do TQS é a do lance que CHEGA a ela (a da Fundação, com HFUN, é o trecho sobre o
    bloco); o lance do Estructo, que SAI da planta, usa a seção da planta de cima. Nasce no `NAS`, morre na planta
    abaixo do `MOR`. Blocos (`FUNDACAO`) ficam fora; o pilar nasce "Pilar, bloco, sapata ou tubulão" com HFUN;
    posição e ângulo vêm da seção do primeiro lance (o Estructo tem um ângulo por pilar: aviso se mudar);
  - planta repetida: os n lances dela ficam com a seção da planta de cima (a que chega ao fim da repetição); a da
    própria planta valeria para os lances internos, e a diferença sai como aviso;
  - `PAX n` = elemento num nível auxiliar da planta (no Tipo, o patamar L9 e a viga VE1 que o apoia, na meia altura
    da escada): fica fora, como as escadas (`LANCE`/`INC`) e a carga linear em laje (`DIP` na laje), com aviso;
  - viga de seção variável é dividida onde a seção muda (V2 e V2-2), porque a viga do Estructo tem uma seção só;
  - trecho de eixo com menos de 1 cm (no fim das vigas curvas da Cobertura, dentro do pilar) é descartado;
  - caso 3 = permanentes e caso 4 = variáveis (comentários do próprio LDF); o caso 1 ("carregamentos 1 a 4") é
    conferido contra a soma dos casos 2 (cargas explícitas do peso próprio, como as das escadas), 3 e 4.
  - Cotas do Mod-Padrão pela tela de dados do edifício do TQS (print do Eng. Rodrigo em 12/11/2026 00h59):
    Fundação 0, Tipo 2,8 (×2), Cobertura 8,4, Caixa d'água 10,7.
- Estado: aberta até a conferência do Eng. Rodrigo ou do manual do TQS.

## D-97 — Critérios da grelha do TQS V22 (CRITGRE, LAJEPLAN, NERVURA) e o que muda no gerador (12/11/2026)

- Arquivos de critério enviados pelo Eng. Rodrigo em 12/11/2026 (só na pasta privada). Mapeamento para o Estructo:
  - Confirmados: G11 opção 0 = "laje apoia no CG do pilar" (a hipótese da D-94); modelo de apoio EI (G7), divisor de
    mola 4 (G8), multiplicador da largura do pilar 1 (G9), G2 = 100, espaçamento 35 × 35 com origem (0, 0) e ângulo 0
    (G4, G5), divisores 4 e 4 do apoio elástico independente (G11), G12 ligado com divisor 40.
  - A revisar: G13 (plastificação sobre pilar no meio da laje) e G14 (barras rígidas dentro do pilar) vêm os DOIS
    ligados no padrão do TQS, também com o G11 = 1, e o G13 tem divisor próprio (40). A D-94 trata G13 como
    alternativa ao G14 e diz que, com G11 = 1, G13/G14 não entram: as duas leituras ficam em revisão até um .GRE com
    laje lisa e pilar no meio (pedido ao Eng. Rodrigo), que mostra em que barras o TQS aplica cada um.
  - G1 (torção das lajes 6) confere com o critério existente. Densidade do concreto 2,5 tf/m³ = 24,5 kN/m³ no TQS,
    contra 25 kN/m³ do `peso_especifico_concreto_armado`: cerca de 2 % no peso próprio dos casos comparativos.
  - Ainda sem uso, para avaliar: multiplicador de deformação lenta 2,5, Poisson 0,2, divisor de área axial 10 das
    barras inclinadas, capitéis sem plastificação (divisor 2), "liga pilar isolado a barras próximas" ligado.
  - Novos (K.3d): engaste parcial de vigas 0,9 (G10, CRITGRE); inércia T das vigas na grelha ligada; comprimento
    mínimo de barra de laje 30 cm e máximo 1 m (vigas e lajes); distância mínima de barra ao contorno 5 cm; limite do
    comprimento da barra de laje em apoio elástico independente 1,5 × espessura; fechamento de bordo livre articulado
    com largura relativa 0,05; precisão para igualar nós 2 mm e interseção próxima da ponta 5 cm; engaste parcial de
    lajes no lugar da barra rígida e nos pilares no meio da laje (0); Wood-Armer ligado.
  - K.3d6a (12/11/2026): o máximo de 1 m vira `grelha_barra_maxima`; a barra mais longa é dividida em n = teto(L/1)
    partes iguais, como no FOR0003M.GRE (trecho de 2,15 m em três de 0,717). Os .GRE com laje do Mod-Padrão não têm
    barra acima de 1 m; os FOR000n.GRE sem laje têm vigas de até 4,1 m, que são de outro modelo (só vigas) e não
    contrariam a regra. O mínimo de 30 cm não é corte de barra (o FOR0003M.GRE tem 109 barras menores): fica aberto.
  - Nervuradas (NERVURA.DAT): seção T; trecho maciço discretizado em 4 nervuras; capitel com divisor de torção 6
    (internas e de bordo) e de flexão 1,6; plastificação de extremos desligada; divisor especial 200 na treliçada.
- K.3d7a (12/11/2026): inércia T das vigas na grelha aplicada (critério `grelha_secao_t`, padrão 1). Hipóteses: a mesa
  é a do pórtico (P11, item 14.6.2.2, D-53), gerada com a mesa ligada mesmo que `portico_secao_t` esteja desligado;
  a torção é a da alma retangular, como a barra de viga do .GRE do TQS (J igual ao da seção retangular, conferido nas
  vigas 14 × 35 da FOR0003M); laje ao lado não maciça (nervurada, treliçada) ainda sem mesa (K2-MESA-TIPO, K.3d8).
  No Tipo do Mod-Padrão, a largura colaborante confere com o .GRE em parte das vigas (bf 0,3762 e 0,2690, Iy igual)
  e difere em outras (0,3612, 0,562, 0,984, 0,6125 contra 0,3631, 0,3481, 0,4542, 0,5682…): evidência para o K.7c,
  sem ajuste até o caso comparativo. G10 (engaste parcial 0,9) continua pendente: falta saber em que ligação o TQS
  aplica o fator (K.3d7b).
- Estado: aberta; cada regra vira um subitem do K.3d com teste.

## D-96 — Leitura dos catálogos de lajes do TQS (FABNER.DAT e ENCHTRE.DAT) (hipóteses adotadas, 12/11/2026, K.3d3b)

- Data: 12/11/2026. Item: K.3d3b. Código: `estructo/tqs/catalogo_lajes.py`. Arquivos enviados pelo Eng. Rodrigo
  (instalação do TQS V22), guardados só na pasta privada do projeto; o repositório não leva arquivo do TQS.
- FABNER: colunas lidas como capa, altura da nervura, peso do enchimento (tf/m³), e por direção TM (tamanho médio do
  vazio), EI e ES (nervura embaixo e em cima), inércias (cm⁴) e volume da fôrma (cm³); intereixo = TM + (EI + ES)/2.
  Conferência: a inércia da seção T calculada concorda com a coluna do catálogo (mediana da diferença ≈ 0); 57 de 342
  fôrmas diferem mais de 1 % (Atex 685U, 600U e 900, Ulma, Astra): o Estructo mostra a diferença como aviso e usa a
  geometria. ES = 0 (blocos de concreto) lido como nervura retangular, com aviso.
- ENCHTRE: altura, largura inferior e superior, comprimento, coluna 5 (4,5 nos bidirecionais, sem uso até ser
  entendida) e peso em kgf/m³. Nervura em cima = base da vigota − (largura superior − inferior), conferida com as telas
  Treliçada (B = 13 → bl = 9) e Mista (base 14 → bl = 10) do TQS; intereixo = largura inferior + base da vigota.
- Falta: catálogo de vigotas e perfis de laje mista (não achado em SUPORTE; ARMTRE.DAT tem as armações treliçadas) e as
  regras de grelha das nervuradas (LAJEPLAN.DAT, NERVURA.DAT), pedidos ao Eng. Rodrigo.
- O formato desses arquivos não é documentado pelo TQS: foi inferido das telas e conferido pela inércia. Fica para
  o Eng. Rodrigo dar ciência (CLAUDE.md pede formatos textuais documentados). Os testes usam linhas inventadas no
  mesmo formato, nenhum registro do catálogo do TQS.
- Estado: aberta até o caso comparativo com nervurada.

## D-95 — Catálogo de fôrmas de laje nervurada e treliçada (aberta, 12/11/2026, K.3d3a)

- Data: 12/11/2026. Item: K.3d3a. Código: `estructo/modelo/formas_nervura.py`.
- Decisão do Eng. Rodrigo (12/11/2026): geometria por catálogo de fôrmas, como no TQS.
- Falta dado: as fôrmas do catálogo (fabricante, modelo, altura, vazios embaixo e em cima, intereixos) e os
  enchimentos das treliçadas. Pedidos ao Eng. Rodrigo (arquivo de catálogo do TQS da instalação dele ou lista do
  escritório). Nenhuma dimensão de fabricante foi inventada: o catálogo começa vazio.
- Hipóteses da geometria (a conferir com a NBR 6118 e o TQS): nervura trapezoidal entre dois vazios; mesa colaborante
  da seção T igual ao intereixo; unidirecional só com nervura em x (a laje escolhe a direção quando o campo entrar).
- Estado: aberta, aguardando o catálogo.

## D-94 — Laje sobre pilar sem viga com o G11 desligado; G13 e G14 (hipótese adotada, 12/11/2026, K.3d2)

- Data: 12/11/2026. Item: K.3d2. Código: `estructo/analitico/grelha.py` (`dentro_do_pilar`), critérios
  `grelha_apoio_laje_pilar_independente` (G11), `grelha_plastifica_lajes_pilar` (G13) e `grelha_barras_rigidas_pilar`
  (G14), padrão 1 nos três (TQS V22).
- Pergunta: o mapa de calibração dá os padrões, mas não diz o que a grelha do TQS monta com o G11 desligado, nem como
  G13 e G14 se combinam no mesmo trecho.
- Hipótese adotada (a conferir no CT-C4 e no CT-C5): com o G11 desligado, a barra de laje que chega à face do pilar
  continua até um nó comum no centroide do pilar, apoio simples em Z, sem mola (o mesmo nó do G7 desligado das vigas).
  O trecho da face ao centroide é elo rígido quando o G14 está ligado; sem o G14, é barra de laje com a flexão
  dividida por `grelha_divisor_plastificacao` (G13 ligado) ou integral (G13 desligado). Com o G11 ligado (padrão) nada
  muda: cada barra tem a sua mola na face e G13/G14 não entram.
- Também a conferir: com o G7 ligado e o G11 desligado no mesmo pilar, ficam dois nós no centroide sem ligação entre si
  (o da mola G7 da viga e o apoio simples da laje). Sem o G14, a barra dentro do pilar é barra de laje com largura e
  recebe carga sobre a área do pilar (a resultante se mantém pela correção da D-59, como nos tocos G12).
- Estado: aberta. Atualização em 12/11/2026 (D-97): a opção G11 = 0 do TQS é "laje apoia no CG do pilar"
  (confirma a hipótese); G13 e G14 vêm os dois ligados no TQS, então o G13 como alternativa ao G14 e a frase "com G11 ligado, G13/G14
  não entram" ficam em revisão no K.3d5.
- S.2b2b-4 (12/11/2026): o .GRE do Mod-Padrão mostra o nó do centroide com os giros do pilar inteiro (mola) e Z preso;
  o apoio deixou de ser só simples em Z (D-183).

## D-93 — Importar pasta de detalhes e áreas cheias do DXF (hipóteses adotadas, 12/11/2026, J.20d)

- Importar pasta: cada DXF vira um detalhe com o nome do arquivo; a subpasta de 1º nível dá a categoria (sem o prefixo
  DETALHES-/DET- nem número no fim, em caixa de frase); escala e unidade são as escolhidas na janela, iguais para
  todos (corrigir detalhe a detalhe depois). Arquivo idêntico byte a byte a outro já lido fica de fora como repetido;
  nome que já existe na categoria não é sobrescrito; DXF ilegível vira linha de erro e a leitura segue. DWG não é lido.
- SOLID e TRACE entram como hachura sólida do contorno (cantos na ordem do AutoCAD, 3º e 4º trocados); área cheia sem
  área (cantos alinhados) fica de fora e aparece no relatório, como a HATCH sem área.
- Códigos de texto do CAD: %%c, %%d e %%p viram Ø, ° e ± (pelo texto puro do ezdxf).
- Biblioteca do escritório (WSE_DET-TÍPICOS_V0): fica fora do repositório (material do escritório). Os DXFs do TQS não
  têm $INSUNITS; foram lidos em cm e a 1:50 (as folhas inteiras da biblioteca medem A0 e A1 a 1:50 em cm). A escala de
  confirmada pelo Eng. Rodrigo em 12/11/2026 00h (a maioria ou todos os detalhes estão em cm, configurados para 1:50 no TQS); os
  textos de cerca de 1 mm (ARM-ARRIMO, ARM-PUNCAO) são do próprio desenho.
## D-92 — Vista analítica: eixos locais do pilar e o que ela mostra (hipóteses adotadas, 12/11/2026, K.5)

- Data: 12/11/2026. Item: K.5. Código: `estructo/analitico/vista.py`, `estructo_ui/vista3d/analitico.py`.
- **Achado para o G04**: a seção 2.3 do MODELO-ANALITICO diz que o `v_ref` define o plano x–z local. As vigas e as
  barras da grelha gravam v_ref = Z (z local), como diz o texto; o gerador do pilar grava a direção em que se mede `b`
  (y local, a mesma da 2.3 para o pilar). Para a vista, o v_ref do pilar e do elo vertical é lido como y local
  (z = x × y) e o das demais barras como referência do z local (y = z × x). Antes do solver, o contrato precisa de uma
  regra só (ou um campo que diga qual eixo o v_ref dá). Fica para o Eng. Rodrigo confirmar no ADR do solver.
- A grelha mostrada é a da 1ª ocorrência de cada planta (as repetições sem exceção compartilham a grelha, seção 7).
- Setas: uma por barra carregada, no meio do trecho deformável, com a ponta na barra e comprimento proporcional a |q|
  (a maior do caso mede 0,6 m vezes o tamanho dos símbolos). Sem valores numéricos nas setas até o K.7.
- Esforços, diagramas, escala de cores por direção (Fx, Fy, Fz, Mx, My, Mz), isocurvas e discretização ficam no K.5b,
  depois do solver (G04): nenhuma tela mostra esforço sem cálculo validado.
- Estado: **decidida** em 12/11/2026 11h42 (ADR-0009 aprovado, seção D): v_ref sempre como referência do z local; o
  gerador do pilar e do elo vertical passa a gravar (−sen a, cos a, 0) no S.2. A conferência com a convenção do TQS
  fica para a primeira comparação. Aplicado em 12/11/2026 (S.2b2b-1): `portico.py` grava a direção de h no pilar e
  (0, 1, 0) no elo vertical; `vista.eixos_locais` usa uma regra só.

## D-91 — Malha da laje sobre a face do pilar e tocos G12 (hipóteses adotadas, 12/11/2026, K.3d1)

- Data: 12/11/2026. Item: K.3d1. Código: `grelha.apoio_no_pilar` e `linha_de_laje`.
- Linha da malha que corre sobre a face de um pilar dentro da laje: quando outra linha da mesma laje chega à face
  naquele ponto (apoio G11), o nó comum da laje ali passa a ser o próprio nó do apoio (`unir_nos_nos_apoios_g11`).
  Antes ficavam dois nós no mesmo ponto sem ligação (achado do K.6). Só esse caso: o canto do pilar por onde as
  linhas só passam (nenhuma chega à face) não vira apoio, e o nó da face no toco G12 de pilar com viga continua nó
  comum (a ponta já apoia na viga, mola G7). A barra que muda de nó ganha o ID refeito pelos nós novos.
- Viga inclinada: o toco G12 vai da face ao eixo ao longo da linha da malha, com comprimento (b/2)/sen θ (fixado em
  teste com a viga a 45°).
- Linha que chega à viga dentro de um pilar: o toco termina no nó G7 da viga naquele pilar. Se o pilar é mais largo
  que a viga, a linha para antes, na face do pilar (apoio G11), sem toco. A conferir no CT-C4 se o TQS faz o mesmo.
- Estado: aberta para conferência no CT-C4.

## D-90 — Checagem do modelo analítico sem solver (hipóteses adotadas, 12/11/2026, K.6)

- Data: 12/11/2026. Item: K.6. Código: `estructo/analitico/checagem.py`.
- A checagem lê só o contrato do snapshot e roda no fim dos dois geradores (pórtico e grelha). Nó solto e grupo sem
  apoio continuam com a mensagem do gerador (K2-/K3-, com os nomes dos elementos); os demais achados saem com o
  código K6-.
- Mecanismo previsível sem solver = nó em que todas as barras liberam as três rotações locais, sem mola, e nenhum
  vínculo prende as rotações ativas do nó. Liberações parciais (por exemplo só RY e RZ, ou barras colineares rotuladas
  que formam mecanismo geométrico) e mau condicionamento só aparecem com a matriz de rigidez, no G04. Hipótese
  conservadora: o que a topologia não prova fica para o solver, que bloqueia matriz singular (nunca mola artificial).
- Vários grupos conexos, todos apoiados, são aviso (pode ser intencional), não erro. Grupo sem apoio é erro.
- Nós no mesmo ponto sem barra entre eles são aviso; não avisa quando os dois têm vínculo vindo do mesmo elemento,
  porque na grelha com G7 cada viga tem nó e vínculo próprios no pilar (D-52). Achado da revisão: quando uma linha
  da malha corre sobre a face de um pilar dentro da laje, a barra que chega à face termina no nó de apoio G11 e a
  barra que passa ao longo da face tem nó próprio no mesmo ponto, sem ligação; o aviso aparece e fica até a pendência
  "malha sobre a face do pilar" do K.3d (corrigido no K.3d1, D-91).
- Apoio só pelas barras: o diafragma liga os grupos (não são desconexos), mas não leva apoio, porque prende só o
  plano (UX, UY, RZ), não o UZ nem a flexão vertical. Grupo ligado ao resto só pelo diafragma e sem vínculo é erro.
- O elo rígido pode ter comprimento nulo (só une os nós); barra deformável com trecho entre offsets ≤ 1e-6 m ou com
  os offsets cruzados é erro.
- Mola num GL que o mesmo vínculo já prende, restrição em GL inativo do nó e vínculo vazio são aviso; dois vínculos
  no mesmo nó, escravo de diafragma preso num GL do diafragma, escravo em dois diafragmas, escravo de outro corpo e
  mestre com barra ou vínculo são erro (PLANEJAMENTO: impedir vínculos redundantes e mestres unindo torres).
- Estado: aberta para conferência do Eng. Rodrigo. Edifício-exemplo: nenhum achado K6 (teste de integração).

## D-01 — Itens de materiais na NBR 6118:2026 (resolvida)
- Data: 05/11/2026. Item: C.4.
- Pergunta: as fórmulas de Eci, Ecs (8.2.8) e fct (8.2.5), o Es do aço (8.3.5) e os pesos específicos (8.2.2) mudaram na edição 2026? O agente não tem o texto da 2026.
- Hipótese adotada: usar as fórmulas da NBR 6118:2014 também no perfil 2023 + Emenda 2026. Cada valor calculado mostra a origem "NBR 6118:2014 <item> (perfil NBR 6118:2023 + Emenda 2026: a conferir, DUVIDAS D-01)" na janela de materiais e no arquivo (`estructo/normas/materiais_6118.py`).
- Resolve com: o Eng. Rodrigo confere os itens na 2026 (vale entrar na lista do E.4, delta 2014→2026).
- RESOLVIDA em 07/11/2026 com o texto da NBR 6118:2023 com a Emenda 1:2026 que o Eng. Rodrigo enviou em 07/11/2026 (cópia fora do repositório, na pasta privada do projeto; aqui só itens e números). 8.2.2 (25 kN/m³), 8.2.8 (Eci, αE, αi, Ecs) e 8.3.5 (Es = 210 GPa) são iguais aos da 2014, e a Emenda 1:2026 não altera esses itens (só a definição de Eci no 8.1, que passa a citar o módulo cordal da NBR 8522-1, e a retirada do símbolo Ec28). **Mudou o 8.2.5**: acima de 50 MPa a 2023 usa fct,m = 2,12 · ln[1 + 0,1 · (fck + 8)] (a 2014 usava 0,11 · fck). Implementado por perfil em `estructo/normas/materiais_6118.py`, com teste em `tests/test_materiais_6118.py`.

## D-02 — Cobrimentos e classes mínimas na NBR 6118:2026 (resolvida, com hipóteses que continuam)

> Atualização 21/11/2026: substituída pela decisão do Eng. Rodrigo registrada na D-432 (Δc liberado também no perfil 2023).
- Data: 05/11/2026. Item: C.6.
- Pergunta: as tabelas 7.1 (classe mínima de concreto) e 7.2 (cobrimento nominal) e o item 7.4.7.4 (Δc com controle rigoroso) mudaram na edição 2026?
- Hipótese adotada: valores da NBR 6118:2014 também no perfil 2023 + Emenda 2026; origem mostrada como "NBR 6118:2014 tabela 7.2 (perfil NBR 6118:2023 + Emenda 2026: a conferir, DUVIDAS D-02)" (`estructo/normas/durabilidade_6118.py`).
- Hipótese extra: para concreto protendido em contato com o solo, usa-se o maior entre a linha "em contato com o solo" e viga/pilar protendido (30, 35, 45, 55 mm), marcada como hipótese conservadora na origem.
- Resolve com: conferência do Eng. Rodrigo (entra no E.4), inclusive da transcrição dos números das tabelas 7.1 e 7.2 nos testes.
- RESOLVIDA em 07/11/2026 com o texto da NBR 6118:2023 com a Emenda 1:2026 que o Eng. Rodrigo enviou em 07/11/2026 (cópia fora do repositório, na pasta privada do projeto; aqui só itens e números). As tabelas 7.1 e 7.2 da 2023 têm os mesmos números da 2014, e a Emenda 1:2026 não altera a seção 7.
- **Mudou o 7.4.7.4**: na 2023 o Δc = 5 mm só vale para estruturas projetadas pela NBR 9062 (pré-moldados). Como o Estructo ainda não trata pré-moldados, no perfil 2023 a opção "controle rigoroso" não reduz o cobrimento e a origem diz isso (`estructo/normas/durabilidade_6118.py`). No perfil 2014 a redução continua.
- **Na 2023** (parágrafo depois da tabela 7.2; conferir se é novo em relação à 2014): com concreto de classe acima da mínima exigida, os cobrimentos podem ser reduzidos em até 5 mm. É uma permissão, não uma obrigação, e **não é aplicada** automaticamente (hipótese conservadora). Se o escritório quiser usar, vira uma opção explícita por edifício (decisão do Eng. Rodrigo).
- Continua como hipótese conservadora: a linha "em contato com o solo" existe só para concreto armado; para protendido usa-se o maior entre ela e viga/pilar protendido.

## D-03 — fck entre 50 e 55 MPa (resolvida no perfil 2023)
- Data: 05/11/2026. Item: C.4 (achado da revisão independente).
- Pergunta: os itens 8.2.5 (fct,m) e 8.2.8 (Eci) da NBR 6118:2014 dão uma expressão até C50 e outra de C55 a C90. Para 50 < fck < 55 a norma não diz qual usar, e a NBR 8953 só tem classes de 5 em 5 MPa. Vale aceitar fck fora das classes padronizadas?
- Hipótese adotada: rejeitar 50 < fck < 55 como erro de validação ("use C50 ou C55"), em `estructo/modelo/__init__.py` (validar) e `estructo/normas/materiais_6118.py` (FAIXA_INDEFINIDA). Valores intermediários fora dessa faixa (ex.: 32 MPa) continuam aceitos, com a expressão da faixa a que pertencem.
- Resolve com: decisão do Eng. Rodrigo (aceitar só classes da NBR 8953, ou definir um critério para a faixa).
- RESOLVIDA em 07/11/2026 para o perfil padrão: na NBR 6118:2023 os itens 8.2.5 e 8.2.8 dividem as faixas em fck ≤ 50 MPa e fck > 50 MPa, sem intervalo sem expressão. No perfil 2023 o fck entre 50 e 55 é aceito; a rejeição continua só no perfil 2014 (`fck_em_faixa_indefinida(fck, norma)`).

## D-04 — Padrões dos critérios na NBR 6118:2026 (resolvida)
- Data: 05/11/2026. Item: C.7.
- Pergunta: os padrões do catálogo de critérios mudaram na edição 2026? São eles: γc e γs (tabela 12.1), γf (tabela 11.1), redução de rigidez 0,8/0,4/0,3 (15.7.3), limite γz ≤ 1,1 para nós fixos (15.5.3) e flecha visual l/250 (tabela 13.3).
- Hipótese adotada: valores da NBR 6118:2014 também no perfil 2023 + Emenda 2026. A origem mostra "padrão, NBR 6118:2014 <item> (perfil NBR 6118:2023 + Emenda 2026: a conferir, DUVIDAS D-04)" (`estructo/criterios.py`). Para vigas usa-se 0,4, o caso As' ≠ As de 15.7.3 (o menor valor, conservador para a rigidez).
- Resolve com: conferência do Eng. Rodrigo (entra no E.4, delta 2014→2026).
- RESOLVIDA em 07/11/2026 com o texto da NBR 6118:2023 com a Emenda 1:2026 que o Eng. Rodrigo enviou em 07/11/2026 (cópia fora do repositório, na pasta privada do projeto; aqui só itens e números). Todos os padrões são os mesmos na 2023: γc 1,4 e γs 1,15 (tabela 12.1), γf 1,4 (tabela 11.1), 0,8/0,4/0,3 com 0,5 para vigas com As' = As (15.7.3), γz ≤ 1,1 (15.5.3) e ℓ/250 (tabela 13.3). A Emenda 1:2026 só reescreve o último parágrafo do 15.7.3 (edificações com menos de quatro pavimentos), retira a rotação limite de 0,0017 rad da linha de alvenaria da tabela 13.3, acrescenta uma nota sobre deslocamento total e acrescenta ao 12.4.1 que outras seções podem pedir outros γc. A origem agora cita "NBR 6118:2023" (`estructo/criterios.py`).

## D-05 — Remapeamento de níveis do TQS para a prancha (resolvida)
- Data: 05/11/2026. Item: padrão de desenho de armação (seção 3).
- Pergunta: nos DXFs de exemplo, o desenho de elemento usa níveis 200–255 e a prancha usa 1–14 (os números do `LAYERST-armaduras.DAT`). Qual é a regra exata de 2xx → 1..14? Ela é configurável no TQS (tabela de plotagem)? E o campo 3 do `LAYERST` é tipo de linha?
- Hipótese adotada: aplicar a tabela de armaduras só à prancha; no desenho de elemento, manter os níveis observados (tabela da seção 3.2, editável).
- Resolve com: o Eng. Rodrigo indica onde o TQS guarda esse remapeamento, ou um par de DXFs (elemento e prancha) do mesmo desenho.
- Andamento (05/11/2026): os níveis do desenho de elemento foram confirmados no `DESARM.DAT` da instalação; o remapeamento deve estar nas tabelas de plotagem (`SUPORTE\NGE\TABPLT.rar`), ainda não aberto (`docs/inventario/TQSW.md` 2.5).
- RESPONDIDA pelo Eng. Rodrigo em 08/11/2026: o Estructo **não** copia o esquema de remapeamento de camadas do TQS. Os elementos recebem níveis pré-definidos (como no TQS), tanto no modelador (planta de fôrmas) quanto nos detalhes de armadura. Na geração da planta e na emissão em PDF e DXF, **um único arquivo de configuração** converte cada nível na cor (ou pena) impressa e na camada do DXF. A regra 2xx → 1..14 deixa de ser necessária; a leitura do `LAYERST.DAT` (`estructo/desenho/camadas.py`) fica só como importação opcional para montar esse arquivo, e o campo 3 continua sem uso. ROADMAP F.5.

## D-06 — Perdas no peso do resumo de aço (resolvida)
- Data: 05/11/2026. Item: padrão de desenho de armação (seção 7.2).
- Pergunta: o resumo do exemplo bate com a massa nominal sem perdas. O escritório soma perdas (ex.: 10%) no resumo da prancha?
- Hipótese adotada: campo de perdas explícito, zero por padrão, sempre mostrado no resumo.
- Andamento (05/11/2026): a instalação do TQS traz 7,5% de perda no peso da tabela como padrão (`DESARM.DAT`); o exemplo estudado usava outra configuração. Falta saber qual valor o escritório usa.
- RESPONDIDA pelo Eng. Rodrigo em 08/11/2026: 7,5 % de perdas como padrão (`PERDAS_PADRAO` em `estructo/desenho/ferros.py`), editável e sempre mostrado no resumo.

## D-07 — Significado de `RD=` na lista de ferros desenhada (resolvida)
- Data: 05/11/2026. Item: padrão de desenho de armação (seção 7.3).
- Pergunta: `RD=8` aparece em barras ø10 e `RD=1` em estribos ø5. Não bate com raio de dobra em cm pela NBR 6118. É um código de tipo de dobra, de raio ou outra coisa?
- Hipótese adotada: não reproduzir o campo; raio de dobra sai do diâmetro do pino da NBR 6118 por bitola e aço (PLANEJAMENTO 11.2).
- Resolve com: o Eng. Rodrigo confere no TQS.
- RESPONDIDA pelo Eng. Rodrigo em 08/11/2026: vale a hipótese adotada. O Estructo não reproduz o campo `RD=`; o raio de dobra vem do diâmetro mínimo do pino da NBR 6118 por bitola e por aço (PLANEJAMENTO 11.2), a implementar com teste quando a geometria da barra entrar (G03).

## D-08 — Escala do desenho de pilar (resolvida em 12/11/2026 pela D-231: seção 1:25 e elevação 1:50, como nas pranchas do escritório)
- Data: 05/11/2026. Item: padrão de desenho de armação (seção 6).
- Pergunta: no exemplo do TQS a seção do pilar sai em 1:20 e a elevação em 1:35. O pilar do Estructo segue a referência Eberick: qual escala ela usa para seção e elevações?
- Hipótese adotada: escala por vista, escrita junto de cada vista; padrão a definir pela referência Eberick.
- Resolve com: conferência na referência Eberick.

## D-09 — Tabela de cargas da NBR 6120 no repositório (resolvida)
- Data: 05/11/2026. Item: D.2C.
- Pergunta: o `NBR-6120-2018.DAT` do TQS transcreve valores e descrições das tabelas da NBR 6120 (edição publicada em 2019). Pode ser distribuído junto com o Estructo (código aberto), ou cada usuário carrega o seu?
- Hipótese adotada (conservadora): o arquivo fica fora do repositório; o Estructo traz o importador e uma tabela vazia de exemplo, e o escritório aponta para o seu arquivo. Também a confirmar: se os valores conferem com a NBR 6120:2019 em vigor.
- Resolve com: decisão do Eng. Rodrigo.
- Resolvida em 07/11/2026: o Eng. Rodrigo autorizou o arquivo no repositório (privado; Estructo de uso comercial). Está em `estructo/cargas/dados/NBR-6120-2018.DAT`. Continua a confirmar se os valores conferem com a NBR 6120:2019 em vigor.

## D-10 — Edição da NBR 6118 do perfil padrão (resolvida)
- Data: 05/11/2026. Item: inventário da instalação do TQS.
- Pergunta: a instalação do TQS V22 traz perfis NBR 6118:2014 e **NBR 6118:2023**; o PLANEJAMENTO adota a 2026 como padrão. A edição vigente é a 2023 (com emendas) ou existe uma 2026 publicada?
- Hipótese adotada: manter "2026" como rótulo do perfil padrão até a conferência; os valores do perfil TQS 2023 servem de candidatos para o E.4.
- Resolve com: o Eng. Rodrigo confirma a edição no catálogo da ABNT.
- RESPONDIDA pelo Eng. Rodrigo em 05/11/2026: a edição é a **2023**; a de 2026 é apenas uma emenda. O perfil padrão passa a ser "NBR 6118:2023 + Emenda 2026" (renomear no código: ROADMAP D.0). As dúvidas D-01, D-02 e D-04 continuam, agora como "mudou entre a 2014 e a 2023 com a emenda?"; os valores do perfil 2023 da instalação do TQS servem de ponto de partida.


## D-11 — Pilar em contato com o solo junto à fundação (resolvida no perfil 2023)
- Data: 05/11/2026. Item: C.6 (achado da revisão independente).
- Pergunta: a nota da tabela 7.2 da NBR 6118:2014 pede cobrimento nominal ≥ 45 mm no trecho de pilar em contato com o solo junto aos elementos de fundação. O redutor Δc = 5 mm (7.4.7.4) vale para esse trecho? E a edição 2023 com a emenda de 2026 mudou a nota?
- Hipótese adotada: elemento próprio "pilar junto à fundação" com o maior entre 45 mm e a linha viga/pilar; o mínimo de 45 mm não é reduzido com controle rigoroso (`estructo/normas/durabilidade_6118.py`, origem marca D-11).
- Resolve com: conferência do Eng. Rodrigo.
- 07/11/2026: a nota d da tabela 7.2 da 2023 é a mesma da 2014, e a Emenda não a altera. No perfil 2023 a dúvida sobre o Δc deixa de existir, porque o 7.4.7.4 só vale para a NBR 9062. No perfil 2014 continua a hipótese conservadora (45 mm sem redução).

## D-12 — Cobrimento de elementos em contato com a água (resolvida pela nota c da tabela 7.2)
- Pedido do Eng. Rodrigo (07/11/2026): cobrimento diferenciado para elementos em contato com a água.
- A NBR 6118 (tabela 7.2 e notas) trata reservatórios e superfícies expostas a ambientes agressivos
  pela classe de agressividade, sem uma linha própria para "contato com a água".
- Hipótese conservadora adotada: linha viga/pilar da tabela 7.2 na CAA IV (50 mm em concreto armado,
  55 mm em protendido; menos 5 mm com controle rigoroso). O usuário pode substituir com justificativa.
- A decidir pelo Eng. Rodrigo: manter, usar a CAA do edifício + 1 classe, ou outro critério.
- 07/11/2026: a nota c da tabela 7.2 (igual na 2014 e na 2023) cita reservatórios, estações de tratamento de água e esgoto e condutos de esgoto entre as superfícies que devem seguir os cobrimentos da **CAA IV**. O critério fica CAA IV, independente da CAA do edifício. Como o edifício tem um único cobrimento "em contato com a água", usa-se a linha viga/pilar (50 mm em CA, 55 mm em CP); lajes poderiam usar a linha laje (45 mm), então o valor é conservador para elas. No perfil 2023 não há redução por controle rigoroso (7.4.7.4). Se o Eng. Rodrigo quiser separar laje de viga/pilar em contato com a água, vira um elemento a mais na aba Cobrimentos.

## D-13 — Mapa de isopletas do vento no repositório (resolvida)
- 07/11/2026: o Eng. Rodrigo enviou `ISOPLETA.DXF` (contorno do Brasil, divisas dos estados e isopletas de 30 a 50 m/s, layers 54, 55 e 56) como referência da aba de vento. O mapa de isopletas é figura da NBR 6123, e a origem do arquivo (TQS ou digitalização própria) não está confirmada.
- Hipótese inicial (substituída): fora do repositório, como na D-09. Mantido: o clique no mapa mostra as duas isopletas vizinhas e sugere a **maior** velocidade; o V0 só entra no edifício quando o usuário confirma.
- 07/11/2026: o Eng. Rodrigo confirmou que o DXF foi digitalizado pelo escritório (não vem do TQS) e decidiu que ele **entra no repositório** (no mesmo dia o Estructo passou a ser de uso comercial). Arquivo em `estructo/normas/dados/isopletas-nbr6123.dxf`.
- 07/11/2026 (D.2Q), observações da leitura do arquivo: o contorno fechado (camada 55) não cobre o Sul; SC e RS só
  aparecem nas divisas (camada 54). Para saber se o clique está "dentro do Brasil" vale a envoltória convexa do
  contorno e das divisas; perto da costa, um clique no mar ainda recebe sugestão, que o usuário só confirma se quiser.
  Vizinhas: a isopleta mais próxima do ponto e, das velocidades logo acima e logo abaixo dela, a mais próxima;
  sugerida a maior das duas (hipótese conservadora). Além da isopleta extrema (ex.: litoral do Norte e do Nordeste, fora da linha de 30 m/s) a regra ainda sugere a próxima velocidade (35 m/s), mais conservadora que a figura; o usuário confirma ou digita outro valor. Cada rótulo de texto vale para uma só ponta (atribuição de
  menor soma de distâncias); se as duas pontas de uma isopleta discordam, o arquivo é recusado.
- 09/11/2026 (VEN-01, pedido do Eng. Rodrigo): um ponto entre duas isopletas de 30 m/s (centro do Brasil) recebia
  30 e 35 como vizinhas. Correção: as vizinhas são as isopletas que **cercam** o ponto, achadas por raios a cada 5°
  em volta dele (a mais próxima e, do lado oposto, a mais próxima que seja **outra** isopleta, primeiro num cone de
  ±45° em volta da direção contrária e depois até 90°, com velocidade igual ou vizinha na escala do mapa). Entre duas
  de 30, sugere 30. Na concavidade de uma isopleta curva, a própria curva não conta como lado oposto. A regra da
  maior das duas e a da isopleta extrema ficam como estavam.

## D-14 — Valores iniciais dos critérios de distribuição de pranchas
- Data: 07/11/2026. Item: D.2O.3 (DOC-05).
- Pergunta: quais são os valores do escritório para selo (largura e altura), margens, espaçamento entre detalhes,
  acréscimo no peso do aço (passivo e de protensão) e as opções da relação e do resumo do aço?
- Hipótese adotada (valores iniciais do Estructo, editáveis por projeto, sem efeito até o G11A): folha A1, selo
  175 × 60 mm, margem esquerda 25 mm e demais 10 mm (formato usual de folhas A0 e A1; conferir na NBR 10068 os
  valores das folhas menores), espaçamento 20 mm, acréscimo de 10 % no aço passivo e 0 % no de protensão, relação
  completa por prancha a partir de N1 com o comprimento total, curvatura representada.
- Resolve com: o Eng. Rodrigo informa o padrão do escritório (ou envia um projeto do TQS para tirar os valores), antes
  do G11A.
- Resposta parcial do Eng. Rodrigo em 08/11/2026: por enquanto, carimbo de 180 × 120 mm (largura × altura) com o campo
  "Peças detalhadas" de 160 mm, tirados dos critérios de plotagem do TQS do escritório (print enviado, fora do repositório
  por trazer nome de obra). Acréscimo no peso do aço passivo passa a 7,5 % (D-06). Ele enviará depois um modelo padrão de
  folha e carimbo, que substitui estes valores. Margens, espaçamentos e as chaves "Plotagem automática de moldura" e
  "Preenchimento de carimbo" continuam como hipótese. Segue aberta até o modelo de folha chegar.

## D-15 — Edição da NBR 6123 para os fatores S1, S2 e S3 (resolvida)
- Data: 07/11/2026. Item: D.2Q (aba Vento).
- Pergunta: o Estructo segue a NBR 6123:1988 (a que o TQS V22 usa) ou a edição revisada, quando publicada? A tabela
  de S2 (parâmetros b, p e Fr por categoria e classe) e os valores de S3 por grupo podem mudar entre edições.
- Hipótese adotada: a aba Vento só registra o V0, o S1, a categoria de rugosidade (I a V), a classe da edificação
  (A a C) e o S3 informados pelo usuário, com a nomenclatura comum às edições; nenhum fator é calculado e nenhuma
  força sai antes do G05.
- Resolve com: o Eng. Rodrigo fixa a edição antes do G05 (cálculo de S2 e das forças de vento), e o perfil de norma
  do projeto passa a guardá-la.
- RESPONDIDA pelo Eng. Rodrigo em 08/11/2026: as forças devidas ao vento seguem a **NBR 6123:2023** (segunda edição).
  Ele enviou o texto da norma, guardado na pasta privada do projeto (`privado/NBR_6123_2023.txt`), nunca no
  repositório. O G05 usa os itens e tabelas dessa edição, citados por número. A comparação com o TQS V22 (que usa a
  edição de 1988) registra as diferenças como limitação ou perfil de validação, como na NBR 6118 (19.1A).

## D-16 — O que conta como "planta de fôrmas alterada" (PRC-03) (resolvida)
- Data: 08/11/2026. Item: D.2P.
- Pergunta: o PRC-03 obriga o global quando a planta de fôrmas muda. Mudanças de vínculo (engaste de viga, vínculo e
  molas de pilar), de mesa colaborante, de material (fck), do modelo estrutural ou do vento também vencem os esforços
  do global (PLANEJAMENTO 8.3), mas não são "forma" no sentido estrito. Devem bloquear o processamento do pavimento?
- Hipótese adotada (conservadora): sim. Entra na comparação tudo da planta, das vigas, dos pilares e do edifício,
  exceto o que comprovadamente não muda esforço: nomes, ids, anotações, folhas, a opção "detalhar" e a justificativa
  de cobrimento. Cargas e critérios ainda não entram (não há lançamento de cargas por elemento; os critérios ficam no
  projeto) e passam a entrar com o rastreio de dependências do G01, junto com os dados do projeto que entram nos
  esforços (cadastro de materiais: módulo, peso específico; seções; regiões).
- Resolve com: o Eng. Rodrigo confirma, ou indica o que pode mudar sem exigir o global (ex.: armadura editada, G11).
- RESPONDIDA pelo Eng. Rodrigo em 08/11/2026: sim, e mais amplo. Qualquer alteração que implique mudança nas
  considerações dos esforços obriga o global, até a mudança do nome do edifício, pavimentos novos, pilares novos e
  mudança de critérios. `estructo/processamento.py` passou a incluir nomes, a opção "detalhar", a justificativa de
  cobrimento, os textos do vento e os critérios do projeto na comparação; fica de fora só a documentação (anotações,
  folhas) e o registro do próprio processamento.


## D-17 — Fator tf → kN na leitura de arquivos do TQS (resolvida)
- Data: 08/11/2026. Item: E.1 (inventário dos projetos da família).
- Pergunta: o Estructo converte 1 tf = 9,80665 kN (`estructo/unidades.py`, ADR-0001), mas os apps da família usam
  outros fatores:
  - o VigaCalc e o CalcPunc usam 10 kN (`kn_por_tf`, editável);
  - o SapataCalc oferece 9,80665, 10 ("cargas da NBR 6120 lançadas no TQS em kN/10, prática usual") ou 1 (arquivo
    já em kN), com 10 como padrão da tela;
  - o `blocos/` do FundaCalc (antigo Nokkentved) fica em tf e não converte.
  - o MuroCalc usa 9,80665, como o Estructo.

  Ao ler um `PORLID.TXT`, `ESFORCOS-ATUANTES.TXT` ou `GREANA01.LST` de um edifício em que as cargas foram lançadas
  como kN/10, qual fator usar?
- Hipótese adotada: no núcleo, 1 tf = 9,80665 kN, como no ADR-0001. Nos extratores do TQS (E.9), o fator é parâmetro
  obrigatório do caso (manifesto E.5), sem valor escondido. A comparação com o TQS usa o fator com que as cargas foram
  lançadas. Não é escolha conservadora nem não conservadora: só a errada distorce todos os esforços em cerca de 2 %.
- Resolve com: o Eng. Rodrigo diz como o escritório lança as cargas no TQS (em tf com g normal, ou em kN/10) e se o
  padrão do extrator deve ser 10.
- **Resolvida em 08/11/2026:** o escritório lança as cargas em tf. Nos casos de validação, o fator é 9,80665, o mesmo
  do ADR-0001, registrado no manifesto e conferido no primeiro caso pelo somatório de cargas.


## D-18 — Valores de posição fixa nos arquivos de critério do TQS
- Data: 08/11/2026. Item: E.6 (mapa dos parâmetros de calibração).
- Pergunta: os arquivos de critério do TQS (`CRITPOR.DAT`, `CRITGRE.DAT`, `LAJEPLAN.DAT`) não dão o nome da
  chave em cada linha. Dois valores do mapa não estão certos:
  - o espaçamento da malha das lajes (`GRE_ESPACHORJP` e `GRE_ESPACVERJP`) aparece duas vezes no `LAJEPLAN.DAT`,
    uma com 0 e outra com 35 cm;
  - não está confirmado que o fator 1,0 da linha 3 do `CRITGRE.DAT` é o `GRE_redtor`.
- Hipótese adotada: nenhuma. O caso calibrador CT-C3 mostra o valor efetivo no gerenciador de critérios do TQS, e o
  manifesto do caso registra o valor usado. Não há escolha conservadora, porque o valor só serve para reproduzir o
  modelo do TQS.
- Resolve com: o Eng. Rodrigo abre os critérios de grelha de um edifício novo no TQS V22 e informa os dois valores,
  ou o CT-C3 os registra.
- Resposta parcial do Eng. Rodrigo em 08/11/2026: o espaçamento padrão da grelha no TQS é 35 cm, editável, e muda nas
  lajes nervuradas. Os critérios têm valor pré-definido por tipo de laje, configurável no arquivo de critérios.
  Entrou o critério `grelha_espacamento_macica` = 0,35 m em `estructo/criterios.py`. O padrão das nervuradas e
  treliçadas entra com esses tipos de laje (sem valor inventado agora). O `GRE_redtor` continua a confirmar no CT-C3.

- Resposta pelo CT-D1 (TQS V26.8.42, 13/11/2026; números na pasta privada): o .POR é gravado em TF M e as molas
  padrão da base valem 50 000 tf/m e tf·m/rad (0 = restrito). Como o modelo do TQS tem E = Ecs/10 em tf/m² (D-260,
  no DUVIDAS do PR #296), a mola equivalente no Estructo é 500 000 kN/m e kN·m/rad (S.3d). P18 deixou de ser "a
  conferir". O Mod-Padrão (V22) tem os mesmos 50 000 nas bases "Conforme critérios".

## D-19 — Unidade e medidas dos tipos de linha do desenho de armação (resolvida)
- Data: 08/11/2026. Item: F.2 (catálogo de estilos), achado do revisor.
- Pergunta: a seção 3.3 do PADRAO-DESENHO-ARMACAO dá o padrão da tracejada como "traço 1,0, espaço 0,3" em unidades
  de papel × `$LTSCALE`. No DXF do TQS a unidade de desenho é o cm, então o traço seria de 1,0 cm de papel. Também
  não há medidas para o traço-ponto e o traço-dois-pontos.
- Hipótese adotada: unidade de papel do DXF = cm, convertida para mm no catálogo (tracejada 10/−3 mm, pontilhada
  4/−3 mm). Os eixos usam as medidas da tracejada, marcadas como hipótese no `armacao-padrao.json`.
- Resolve com: conferir o `$LTSCALE` e a definição de `ESTILO_TQS_0001` a `0004` num DXF de armação do TQS
  (F.4), ou o Eng. Rodrigo informar o padrão do escritório.
- RESPONDIDA pelo Eng. Rodrigo em 08/11/2026: seguir a hipótese adotada (unidade de papel = cm, tracejada 10/−3 mm,
  pontilhada 4/−3 mm, eixos com as medidas da tracejada).

## D-20 — Pilar como apoio de viga na planta em que nasce (aberta)
- Data: 08/11/2026. Item: H.1 (relações por ID), achado do revisor.
- Pergunta: na planta em que o pilar nasce, ele pode ser apoio de uma viga dessa planta? Para pilar que nasce na
  fundação (viga baldrame) parece que sim; para pilar que nasce em viga (transição), a viga carrega o pilar e não é
  apoiada por ele.
- Hipótese conservadora adotada (`pilar_alcanca` em `estructo/modelo/elementos.py`): na planta da base, o pilar só
  apoia viga se não nascer em "Viga" nem em "Laje". Nas demais plantas entre a base e o topo do último lance, apoia.
- Resolve com: o Eng. Rodrigo confirma a regra do TQS (critério de apoio de viga baldrame e de transição) ou o CT-C2
  mostra o caso.

## D-21 — Desfazer e o estado das pranchas emitidas (hipótese adotada)
- Data: 09/11/2026. Item: H.4b (invalidação), achado do revisor.
- Pergunta: depois de alterar a forma (a prancha emitida passa a "Atualizar") e desfazer a alteração, a prancha volta
  a "Emitida"?
- Hipótese conservadora adotada (`estructo/modelo/invalidacao.py`): não volta. Desfazer também marca as pranchas
  emitidas como "Atualizar", porque a emissão registrada não guarda o conteúdo para comparar. O processamento segue
  a equivalência da 8.3: se o conteúdo voltou ao do último global (assinaturas iguais), o processamento do pavimento
  volta a ser permitido. As pranchas não emitidas não mudam de estado; só entram na contagem de desatualizadas.
- Resolve com: o Eng. Rodrigo confirma, ou a emissão (G11A) passa a guardar o hash do conteúdo emitido, e aí a
  prancha pode voltar a "Emitida" quando o hash bater.

## D-22 — Cota do eixo da viga no pórtico espacial (resolvida)
- Data: 09/11/2026. Item: H.4c (especificação do modelo analítico, `docs/analise/MODELO-ANALITICO.md`, pergunta Q2).
- Pergunta: no pórtico do Modelo IV, a barra de viga fica na cota do piso (como na grelha) ou no centroide da seção
  (cota − DFS − h/2), ligada ao nó do pilar por offset vertical?
- Proposta da especificação (não é hipótese "a favor da segurança"; é a fiel à geometria, a confirmar): no
  centroide, ligada ao nó do pilar na cota da planta por offset rígido vertical, sem nó a mais no pilar. A cota
  do piso seria uma simplificação a declarar. A escolha muda a rigidez do pórtico.
- Resolve com: o Eng. Rodrigo decide, ou o CT-C5 mostra o que o TQS V22 faz (posição das barras de viga no pórtico).
- Resposta (09/11/2026): o Eng. Rodrigo aprovou a proposta (centroide com offset rígido vertical). O CT-C5 ainda
  compara com o TQS, e a diferença, se houver, vira perfil de validação.

## D-23 — Pavimentos acima do ático e siglas sem código no padrão de nomenclatura (hipótese adotada)
- Data: 09/11/2026. Item: D.2S (PAV-02, COR-03), pedidos do Eng. Rodrigo.
- O pedido diz que o ático é sempre o último pavimento. Hipótese: acima dele só podem ficar barrilete, casa de
  máquinas, reservatório e cobertura (`ACIMA_DO_ATICO`); qualquer outro tipo acima do ático é erro.
- Siglas de três letras: a tabela de localização do padrão de nomenclatura não tem código para fundação, garagem,
  penthouse e casa de máquinas. Adotados FUN, GAR, PEN e CMQ; "Primeiro", "Tipo" e "Outro" contam como 01P, 02P...
  acima do térreo, e o mezanino não conta. Ficam editáveis quando a nomenclatura virar configuração do escritório.
- Projetos já gravados com subsolo fora de posição, mezanino abaixo do térreo ou ático abaixo de outro pavimento
  passam a mostrar erro na auditoria (coerente com o pedido).

## D-24 — Excentricidade padrão dos casos de vento (hipótese adotada)
- Data: 09/11/2026. Item: D.2T (VEN-02), pedido do Eng. Rodrigo com a captura da tabela do TQS.
- A NBR 6123 traz dois valores de excentricidade da força de arrasto, um sem e outro com efeitos de vizinhança
  (conferir o item na edição 2023). Padrão adotado: 15 % em todos os casos, o maior dos dois e o mesmo do TQS
  (hipótese conservadora). Editável por edifício; o uso no cálculo entra no G05.
- O Ca é digitado pelo usuário; a faixa 0,5 a 2,5 é só de digitação. A cota inicial ainda não é conferida contra as
  cotas dos pavimentos (entra com as forças no G05).

## D-25 — Canto de inserção do pilar e face de alinhamento da viga (hipótese adotada)
- Data: 09/11/2026. Item: I.1 (sólidos por extrusão).
- O modelo guarda `Pilar.insercao` (Centro, Canto 1 a 4) e `Viga.alinhamento` (Eixo, Face superior, Face inferior),
  mas a numeração dos cantos e o lado de cada face não estavam escritos.
- Hipótese adotada (`estructo/geometria/solidos.py`): Canto 1 = canto de x e y locais mínimos, os demais em sentido
  anti-horário (2 = x máx, y mín; 3 = x e y máx; 4 = x mín, y máx), antes do giro `angulo`. Na viga, "Face superior"
  = a linha lançada é a face à esquerda do sentido do eixo (a viga fica à direita), "Face inferior" = à direita;
  `excentricidade` positiva desloca para a esquerda.
- Resolve com: o Eng. Rodrigo confirma a convenção do TQS (cantos do pilar e faces da viga em planta) ou o CT-C2 mostra.


## D-26 — Quem são os "vizinhos esmaecidos" no 3D (hipótese adotada)
- Data: 09/11/2026. Item: I.3 (modos do 3D, PLANEJAMENTO 5.1).
- O planejamento pede três modos: pavimento ativo isolado, pavimento ativo com vizinhos esmaecidos (padrão ao lado
  da planta) e edifício inteiro, sem dizer quantos vizinhos.
- Hipótese adotada (`estructo/cena3d.py`): vizinhos = o pavimento logo abaixo e o logo acima, pela cota; os outros
  ficam ocultos. Pavimento tipo com repetições conta como um pavimento só (todas as ocorrências juntas). Sem
  pavimento ativo, qualquer modo mostra o edifício inteiro.
- Pilares: o lance mora no pavimento de onde nasce (vai da cota do pavimento até cota + altura, MODELO-ANALITICO).
  No modo isolado o pavimento X mostra a laje e as vigas de X com os pilares que sobem dele, e não os que chegam por
  baixo (na planta de formas do TQS aparecem os que chegam ao piso). Mantido assim até a decisão. O destaque da
  seleção aparece opaco mesmo num pavimento esmaecido; no oculto, some.
- Resolve com: o Eng. Rodrigo diz se prefere todos os outros esmaecidos (em vez de ocultos), mais de um vizinho, e
  se o isolado deve mostrar os pilares que chegam ao piso.

## D-27 — O que o clique no 3D escolhe e como ocultar, isolar e transparência se combinam (hipótese adotada)
- Data: 09/11/2026. Item: I.4 (seleção por buffer de IDs, ocultar, isolar, transparência).
- O planejamento pede seleção por buffer de IDs, ocultar, isolar e transparência, sem dizer como se combinam.
- Hipótese adotada (`estructo/cena3d.py`, `estructo_ui/vista3d/renderer_vtk.py`):
  - o clique passa pelos pavimentos esmaecidos (são contexto) e escolhe o elemento normal que está atrás; elemento
    transparente num pavimento normal continua escolhível (como no Revit);
  - sem acerto no pixel, vale o elemento mais perto num raio de 5 px; acerto no próprio pixel sempre vence;
  - ocultar e isolar tiram o elemento da seleção; isolar não mostra o que estava oculto; "mostrar tudo" desfaz o
    ocultar e o isolar e mantém a transparência;
  - elemento criado durante um isolamento fica escondido até "mostrar tudo"; elemento que volta pelo desfazer volta
    oculto se estava oculto;
  - num pavimento esmaecido a transparência não muda nada (já está translúcido);
  - elemento escondido não entra na seleção, nem vindo da árvore (hipótese conservadora: nada selecionado fica
    invisível); trocar de edifício zera ocultar, isolar e transparência; apagar o último isolado desfaz o isolamento.
  - ocultar e isolar são de cada vista 3D (como as vistas temporárias do Revit): a seleção do projeto (árvore,
    inspector, outras vistas) não muda; a vista que escondeu só deixa de destacar e volta a destacar no "Mostrar tudo";
  - cor por elemento (I.6, VIS-05) também é de cada vista, como o ocultar; trocar de edifício volta às cores do tipo;
  - plano de corte da barra: horizontal, 1 cm acima do topo das vigas e lajes do pavimento ativo (1ª ocorrência),
    mantendo o de baixo, como a planta de formas (os pilares que chegam de baixo aparecem cortados); acompanha a troca
    de pavimento. A caixa de corte nasce em volta do que aparece, com 5 % de folga, e não se ajusta sozinha depois.
- Resolve com: o Eng. Rodrigo diz se o clique deve escolher também o esmaecido e se o elemento novo deve aparecer
  mesmo com isolamento.

## D-28 — Limite de latência do pavimento inteiro editado no 3D (hipótese adotada)
- Data: 09/11/2026. Item: I.5 (ensaio de latências, O2).
- O O2 fixa ≤ 100 ms por elemento e ≤ 500 ms por replicação de pavimento tipo, mas não diz nada sobre editar o
  pavimento inteiro de uma vez (mover ou copiar todas as vigas, lajes e pilares de uma planta).
- Hipótese adotada (`tools/ensaio_vista3d/latencias.py`): o mesmo limite provisório da replicação, 500 ms pelo p95,
  com as duas vistas 3D abertas.
- Resolve com: o Eng. Rodrigo confirma o limite ou dá outro no aceite do G02 (I.6).

## D-29 — Seção cortada e estilos de visualização no 3D (hipótese adotada)
- Data: 09/11/2026. Itens: I.6c e I.6d (pedidos VIS-06 e VIS-07).
- O pedido diz que a seção cortada fica preenchida, com hachura e cor configuráveis, e que a caixa de estilos aplica
  cor e transparência aos selecionados ou a todo o modelo. Não diz onde o estilo fica guardado nem como a hachura
  escala.
- Hipótese adotada (`estructo/estilo3d.py`, `estructo_ui/vista3d/renderer_vtk.py`):
  - o estilo por tipo (cor e transparência de pilar, viga e laje) e o da seção ficam no projeto e valem para todas as
    vistas 3D, inclusive para os elementos lançados depois; "aplicar a todos" copia a mesma cor e transparência
    para os três tipos;
  - a cor e a transparência dos selecionados continuam sendo só da vista e não são gravadas (como o Cor e o
    Transparência da barra, D-27);
  - o espaçamento da hachura é medido no modelo (padrão de 5 cm), como o padrão de modelo do Revit: as linhas
    acompanham o zoom;
  - só os elementos opacos dos pavimentos normais ganham seção cheia; transparente (pelo elemento ou pelo tipo) e
    esmaecido mostram só o corte; plano exatamente sobre uma face (ex.: no topo da laje) não corta o elemento, que
    fica inteiro do lado mantido;
  - mudar o estilo é configuração (MOD-21): marca o projeto como alterado, não entra no Ctrl+Z do modelo e não
    muda a revisão nem invalida o processamento.
- Resolve com: o Eng. Rodrigo diz se o estilo deve ser por vista (como no Revit, por modelo de vista) e se a
  hachura deve ter tamanho fixo na tela.

## D-30 — O que a planta de lançamento mostra (hipótese adotada)
- Data: 09/11/2026. Item: J.1 (ADR-0006).
- O ROADMAP pede a planta com o pavimento ativo e os vizinhos esmaecidos, eixos e grade, zoom e pan e os snaps. Não
  diz quais pilares aparecem nem como, quais vizinhos, nem o que são os "eixos" enquanto o modelo não tem eixos de
  locação.
- Hipótese adotada (`estructo/planta.py`, `estructo_ui/planta/vista.py`):
  - pilares que tocam o nível da planta, com a legenda do TQS enviada pelo Eng. Rodrigo em 09/11/2026 (respondido):
    o que morre em cinza cheio, o que continua com hachura a 45°, o que nasce vazio com um traço em cada canto;
    contorno grosso e ponto no centro; o que morre mostra a seção do lance que chega;
  - vizinhos: o pavimento de baixo esmaecido por padrão (vigas, lajes e aberturas, só contorno), trocável na barra para
    nenhum, o de cima ou os dois; esmaecido não pega clique nem snap (como D-27 no 3D);
  - "eixos" = os eixos x e y da origem e o eixo de cada viga (traço e ponto), que o snap pega; eixos de locação
    nomeados (A, B, 1, 2…) ficam para quando entrarem no modelo;
  - grade de fundo com passo 1, 2 ou 5 × 10ⁿ m, com pelo menos 24 px entre linhas e uma linha forte a cada 5;
  - snaps: ponto (vértices, pontos de inserção e pontas de eixo), interseção, perpendicular e ortogonal (F8), na ordem
    do AutoCAD; os da barra de estado (Capturas) valem para a planta, com "Ponto" e "Extrem." ligando o mesmo snap;
  - distância digitada com um ponto base: comprimento na direção do cursor, "@dx;dy", "x;y" ou "r<ângulo" (graus),
    na unidade de comprimento da tela; por enquanto só o Medir usa ponto base (os lançamentos vêm no J.2);
  - "r<ângulo" é sempre relativo ao ponto base (com ou sem "@"), ao contrário do AutoCAD, em que a polar sem "@" é
    absoluta; "x;y" sem "@" era absoluto (até 11/11/2026: no J.15f passou a contar do ponto de referência, como no
    TQS, e "#x;y" é a absoluta);
  - no pilar que passa, a planta mostra a seção do lance que sobe; se a seção muda nesse nível, o lance de baixo não
    aparece (o TQS mostra os dois): fica para quando a planta tiver a fôrma completa;
  - rótulos pelos exemplos do Eng. Rodrigo (09/11/2026, respondido): viga "V304 19/60" no início dela (lançamento da
    esquerda para a direita e de cima para baixo), acima e paralela; pilar "P1" com "25/100" em azul na linha de
    baixo; laje "L1", "h=20" e o símbolo de nível com o nível do topo em relação ao +0,00 (cota da planta menos o
    rebaixo, ocorrência 1 do tipo); dfs da viga ao lado da seção; sem desvio de colisão entre rótulos.
  - pilar com variação de seção (exemplo de 09/11/2026): a seção de baixo em cinza cheio atrás, a de cima hachurada
    por cima; a imagem tem uma terceira cor (marrom) numa parte do pilar que não sabemos ler: fica sem cor própria;
  - apoio das vigas (exemplo de 09/11/2026): triângulo no pilar e barra ao longo da viga que recebe; enquanto as
    vigas não guardam os apoios (o lançamento do J.2 vai guardar), sai da geometria: vértice do eixo dentro de pilar
    é apoio no pilar; ponta do eixo no meio do eixo de outra viga (T) é apoio nessa viga; canto em L sem pilar e
    cruzamento sem ponta ficam sem símbolo.
- Respondido pelo Eng. Rodrigo em 09/11/2026 (15h32): a parte marrom é a hachura de viga com desnível; o Estructo
  usa uma hachura cinza-claro em vigas com desnível e em pilares com variação de seção (na seção de baixo), ligada
  e desligada no modelo de vista e no rodapé da planta (feito no J.1d). Canto em L sem pilar e cruzamento de duas
  vigas retas levam símbolo de apoio, dizendo qual viga apoia em qual, e **o apoio é definido pelo usuário** (não
  deduzido): entra no lançamento de vigas (J.2c no ROADMAP); até lá vale a dedução pela geometria acima.
- Ainda abertos: outro vizinho padrão e quando os eixos de locação devem entrar.

## D-31 — O que é um vazio na planta (hipótese adotada)
- Data: 09/11/2026. Item: J.1e (pedido do Eng. Rodrigo, exemplo do TQS: X azul de canto a canto no trecho sem laje).
- Hipótese adotada (`estructo.planta.paineis`, `vazios`, `diagonais_do_vazio`):
  - painel = região fechada pelos **eixos** das vigas do pavimento (pontas e cruzamentos viram nós; balanços e vigas
    soltas não fecham painel); é vazio se um ponto do interior não cai em nenhuma laje lançada;
  - o X vai de canto a canto dos eixos (no exemplo do TQS parece ir aos cantos internos das faces; com os eixos a
    diferença é de meia largura de viga);
  - painel com quatro cantos: as duas diagonais; com outro número de cantos: os cantos mais perto dos da caixa;
  - painel com alguma área coberta por laje (laje pelas faces internas das vigas, laje menor no meio) não é vazio;
    laje do painel vizinho que só encosta no lado não conta; abertura dentro de laje continua com
    o símbolo de abertura;
  - o vazio é só desenho: não é elemento, não pega clique nem snap;
  - limites conhecidos: anel de vigas solto dentro de outro não vira furo do painel de fora; viga-ponte entre dois
    anéis entra no contorno como ida e volta (área certa, cantos do X podem cair na ponte).
- Resolve com: o Eng. Rodrigo confirma se o X vai aos eixos ou às faces internas e o que fazer com painel parcialmente
  coberto por laje.

## D-32 — Tamanho das anotações pela escala da vista (hipótese adotada)
- Data: 09/11/2026. Item: J.1f (pedido do Eng. Rodrigo: a escala da vista é a do desenho impresso e só afeta textos,
  títulos e cotas; a folha pode trocá-la depois).
- Respondido em parte (09/11/2026, 15h57): o Eng. Rodrigo enviou uma planta de fôrmas 1:50 do TQS como referência.
  Alturas medidas (desenho em cm ÷ 50): título do elemento 3,2 mm; seção e espessura 2,4 mm; nível 2,5 mm; cotas
  2,0 mm; títulos de eixo 4,0 mm. O arquivo é de projeto de cliente e não entra no repositório (só os números).
- Hipótese adotada: escala padrão 1:50; alturas acima como altura das maiúsculas (como no CAD); símbolos (apoio,
  nível, desnível, ponto do pilar) na mesma proporção do texto; espessura das linhas das anotações acompanha.
  A escala fica na planta aberta (não grava no projeto) até existirem as folhas, onde cada vista terá a sua.
- Resolve com: o Eng. Rodrigo diz as alturas de texto do escritório (ou o arquivo de critérios de desenho) e a escala
  padrão das plantas de fôrma.
- Confirmação parcial (09/11/2026, 16h30): as plantas de locação de pilares e estacas que o Eng. Rodrigo enviou são
  1:75 (o 1/50 do título estava desatualizado). Nelas os textos no modelo são 1,5 vez os da fôrma 1:50, ou seja, as
  mesmas alturas no papel: confirma que as alturas acima valem no papel, para qualquer escala, e que só a escala da
  vista muda o tamanho no modelo. Falta só a escala padrão das fôrmas (hoje 1:50).
- Complemento (09/11/2026, conferência no notebook): nas três plantas do escritório o nome do bloco sobre estacas tem
  4,0 mm e o texto de cota de nível (camada COTEXTOS) 1,8 mm no papel; entram na tabela quando a planta tiver blocos
  e cotas de nível.

## D-33 — Corte rebatido: trecho da laje e lado da vista (hipóteses adotadas)
- Data: 09/11/2026. Item: J.1c (pedidos PLA-22 a PLA-25 do Eng. Rodrigo).
- Trecho da laje: o pedido fala em "aproximadamente 40 ou 50 cm"; adotado 0,50 m além de cada face da viga
  (`corte_rebatido.TRECHO_LAJE`), com o símbolo de interrupção na ponta. Trechos de vigas próximas se juntam.
- Corte que não cruza nenhuma viga: a laje aparece inteira (não há viga para ancorar o trecho).
- Lado da vista dos cortes com profundidade: o terceiro clique diz o lado; o corte é gravado com a vista à esquerda
  de a → b (as pontas trocam se preciso), e as marcas das pontas apontam para esse lado. O corte do pavimento inteiro
  (PLA-28) é a seção rebatida transladada na normal da linha para o lado oposto ao da vista, além da planta: fica
  paralelo à linha e alinhado ponto a ponto com a planta, com o topo voltado para ela. Vista para cima → corte abaixo.
- Pendente: o corte do pavimento inteiro mostra só vigas e lajes; pilares cortados e os elementos além do plano (dentro
  da profundidade) entram no J.1h.
- Resolve com: o Eng. Rodrigo confirma o trecho (0,40 ou 0,50 m, ou um campo nos critérios de desenho) e a convenção
  do lado da vista.

## D-34 — Título movido e linha de chamada (hipóteses adotadas)
- Data: 09/11/2026. Item: J.1j (pedido PLA-37 do Eng. Rodrigo).
- Distância a partir da qual o título "foi para longe": 5 mm de papel na escala da vista
  (`planta.DISTANCIA_CHAMADA_MM`), medidos do ponto do título ao contorno do elemento; título dentro do elemento nunca
  tem linha. Seta cheia de 1,5 mm de papel na ponta do elemento.
- Pilar: o deslocamento do título fica no pilar (vale em todas as plantas por onde ele passa). O TQS guarda a posição
  do título por planta; se for preciso, passa a ser por pavimento (pavimento → deslocamento).
- RESPONDIDO pelo Eng. Rodrigo em 09/11/2026 (17h41): o título do pilar é sempre o mesmo em todas as plantas (fica
  como está).
- Ponto fixo (PLA-42, J.1k): o canto fixo é o ponto de inserção do pilar, um só para todas as plantas; com seções
  diferentes por planta, fixar o canto alinha todos os lances por ele (como no TQS) e as plantas com outra seção mudam
  de posição em relação a antes. A barra avisa ao fixar.
- Copiar propriedades (PLA-38, J.1k): não leva posição, ângulo, ponto fixo, alinhamento e excentricidade da viga
  (geometria em planta) nem o nome.
- Resolve com: o Eng. Rodrigo confirma a distância de 5 mm (ou um campo nos critérios de desenho, com o "linha de
  chamada do título" que já aparece nas caixas).

## D-35 — Renumerar pelo CG: linha, coluna e CG do pilar (hipóteses adotadas)
- Data: 09/11/2026. Item: J.1o (pedido PLA-45 do Eng. Rodrigo).
- CGs a até 10 cm um do outro na direção da linha (ou da coluna, nas vigas verticais) contam como alinhados
  (`numeracao.TOLERANCIA`); fora disso, o mais alto (ou o mais à esquerda) vem antes.
- CG do pilar: centro da seção do primeiro lance (o pilar tem um título só para todas as plantas). CG da viga:
  centroide da polilinha do eixo. Viga horizontal: direção geral com |dx| ≥ |dy| (viga a 45° conta como horizontal).
- Vigas sem eixo e lajes sem contorno (lançadas pelo painel) ficam no fim, na ordem atual.
- Unicidade: pilares sem repetir no edifício inteiro; vigas e lajes sem repetir dentro do pavimento (V1 existe em cada
  planta, como no TQS). Nome repetido de viga ou laje por edição manual ainda não é avisado (só o de pilar).
- Resolve com: o Eng. Rodrigo confirma a tolerância (ou um campo nos critérios), o CG do pilar com variação de seção
  e o escopo da unicidade de vigas e lajes (por pavimento).
- RESPONDIDO pelo Eng. Rodrigo em 09/11/2026 (17h58): tolerância de 10 cm aceita; vigas e lajes podem repetir número
  em pavimentos diferentes, nunca no mesmo; pilares únicos no edifício. Fica aberto só o CG do pilar com seção
  variável.

## D-36 — Lançamento de pilar e viga por cliques (hipóteses adotadas)
- Data: 09/11/2026. Item: J.2 (PLA-39, PLA-46).
- "Critério definido" da captura magnética: opção na barra da viga (Vértice, Meio da face, Desligada), lembrada por
  comando; ainda não está nos critérios do edifício. Raio de 14 px na tela, independente da escala.
- O pilar lançado nasce na planta mais baixa e morre na penúltima (o mesmo do Inserir pelos dados); a seção, sem
  seção retangular escolhida, é a padrão do modelo (20×40 no pilar, 14×40 na viga).
- O ponto clicado da viga é o da referência escolhida (eixo ou face), como o alinhamento da viga no modelo.
- F4 tem dois sentidos por contexto: no lançamento do pilar gira 90° (MOD-19); com seleção, Mover (J.2d).
- Trocar de pavimento no meio da viga larga os vértices e segue no comando (lança no pavimento novo).
- Resolve com: o Eng. Rodrigo confirma se a captura vai para os critérios e se o pilar lançado deve nascer e morrer
  no pavimento ativo.

## D-37 — Copiar e colar com ponto base (hipóteses adotadas)
- Data: 09/11/2026. Item: J.2d (PLA-41).
- Coordenadas digitadas: x;y (ponto e vírgula entre as coordenadas, vírgula decimal), como na entrada da planta; "0,0"
  seria lido como o número 0,0.
- A cópia vai para os mesmos pavimentos dos originais (colar em outro pavimento fica para depois, com a cópia de
  planta). Títulos das cópias: os próximos livres do padrão do projeto (P13, V9…), não o nome com apóstrofo.
- Viga copiada sem os pilares de apoio mantém os apoios nos pilares originais (`cm.copiar`); a revisão dos apoios
  entra com o J.2c.
- Colar uma vez por Ctrl+V; a área de cópia vale enquanto o programa está aberto e no mesmo edifício.
- Laje pelo vazio (J.2e): o título só vale estritamente dentro do painel escolhido; um anel de vigas solto dentro do
  painel (B1 do D-31) ou uma abertura nele ainda não barram o título (raro: a abertura mora numa laje).
- Resolve com: o Eng. Rodrigo confirma o pavimento de destino da cópia e se o Ctrl+V deve seguir colando até o Esc.

## D-38 — Janela de inserção e catálogo de seções (hipóteses adotadas)
- Data: 09/11/2026. Item: J.2g (MOD-17).
- Seção igual = forma retangular com b e h a menos de 0,1 mm; o nome da seção nova é "P 20x40" ou "V 19x55" (tipo do
  primeiro uso, dimensões em cm). A mesma seção serve a pilar e viga sem duplicar.
- A espessura da laje ainda não entra no catálogo: o catálogo de Seções (C.5) não tem forma de laje. Entra quando o
  catálogo ganhar a forma "laje" (ou uma lista de espessuras), sem mudar o lançamento.
- Sem valores lembrados, a janela começa com a primeira seção retangular do catálogo; catálogo vazio, com as
  dimensões padrão do modelo (pilar 20 × 40, viga do modelo). Nada disso é critério de norma.
- Sapata e bloco: o comando Fundação segue avisando "em construção" até a fase das fundações.
- A janela abre a cada início de comando (pedido "ao clicar em inserir"); se ficar repetitiva, pode virar opção nas
  Preferências.
- Resolve com: o Eng. Rodrigo confirma o nome das seções novas e se a janela deve abrir sempre.
- RESPONDIDA pelo Eng. Rodrigo em 09/11/2026 (19h17–19h20): nome "P01 20x40", "V01 19x55" (tipo, número de dois
  dígitos, dimensões em cm); a janela abre quando o tipo ainda não tem seção definida.

## D-39 — Pilares segmentados na vista do corte (hipóteses adotadas)
- Data: 09/11/2026. Item: J.1p (pedido do Eng. Rodrigo, exemplo de corte do TQS).
- O pilar além do plano aparece de (fundo da viga mais baixa do pavimento − 0,60 m) até (nível + 0,60 m); sem viga, o
  fundo é o próprio nível. O 0,60 m (`corte_rebatido.TRECHO_PILAR`) foi estimado pelo exemplo; não é critério de
  norma. Onde o pilar continua além desse trecho, a aresta leva o símbolo de interrupção; onde nasce ou acaba dentro
  dele, a aresta fica reta.
- Os elementos em vista não escondem as linhas uns dos outros (sem remoção de linhas ocultas); a seção cortada,
  cheia, fica por cima.
- A cota do nível vai na ponta da direita do desenho, com o formato da planta (+3,00 m), uma por nível distinto de
  laje cortada (laje rebaixada ganha a sua).
- Resolve com: o Eng. Rodrigo confirma o trecho (ou o dá em mm de papel) e o formato da cota.
- RESPONDIDA pelo Eng. Rodrigo em 09/11/2026 (20h22): o trecho de 0,60 m serve (em unidades do modelo); as lajes além
  do plano aparecem em vista, só as que estão dentro da caixa de escopo da profundidade. No mesmo momento: o corte fica
  sempre de pé no sentido de leitura da planta.

## D-40 — O que é o corte "renderizado" (hipótese adotada)
- Data: 09/11/2026. Item: J.1q (PLA-10: "renderizado, mostrar o plano no 3D").
- Hipótese: o corte renderizado é o próprio corte da planta levado à vista 3D. Fica só o que está entre o plano do
  corte e o fundo da caixa de escopo, no trecho a → b (planos laterais nas pontas), com a seção cortada cheia e
  hachurada do estilo do 3D; a câmera vai ortogonal, de frente para o plano, olhando para o lado da profundidade, e as
  faces ficam iluminadas. Não há um quarto tipo de corte gravado no projeto: o botão direito no corte oferece "Mostrar
  no 3D", e o menu Corte do 3D mostra a letra (desmarcar tira).
- Os pavimentos que aparecem seguem o modo do 3D (isolado, vizinhos, edifício); o corte não limita a altura.
- Resolve com: o Eng. Rodrigo confirma, ou descreve o renderizado do TQS que quer (imagem gerada, folha, outro tipo).

## D-41 — Corte "de pé" com sinal de leitura −1: vista espelhada (revisão J.1q)
- Data: 09/11/2026. Item: J.1q (achado do revisor; vem do pedido das 20h22, PR #117).
- Quando a linha do corte vai no sentido em que a vista olha para −y (ou para +x, no vertical), o desenho é virado para
  ficar de pé no sentido de leitura (`sinal_de_leitura` = −1) por reflexão em torno da linha: fica alinhado ponto a
  ponto com a planta, mas mostra a seção vista do lado de trás (as pontas trocadas em relação às setas e ao 3D).
- Opções: (a) girar 180° (desenho a partir de b): vista verdadeira no sentido das setas, mas sem o alinhamento ponto a
  ponto com a planta; (b) manter o alinhamento e assumir que, nesses cortes, se olha para o outro lado (setas, caixa de
  escopo e vista além do plano do lado oposto).
- Enquanto isso fica como está (b parcial: só o desenho; setas e caixa continuam do lado da profundidade).
- Resolve com: escolha do Eng. Rodrigo.
- RESPONDIDA pelo Eng. Rodrigo em 09/11/2026 (21h09, com as capturas das duas opções): (a) vista verdadeira, girar
  180°. Feito: `corte_rebatido.rebater(..., girar=True)` nos cortes desenhados fora da planta; o corte local, sobre a
  planta, segue refletido no lugar.

## D-42 — Pilar poligonal pelo grip do vértice (hipóteses adotadas)
- Data: 09/11/2026. Pedido das 22h18 (arrastar o vértice do pilar o torna poligonal).
- O polígono fica em cada lance, em m relativos ao ponto de inserção (x; y), nos eixos globais; o arrasto altera a
  seção da planta e todos os lances com a mesma seção (b, h, polígono), como o escopo padrão do painel Propriedades.
- b e h continuam guardados (a seção retangular de origem) e não valem enquanto houver polígono. Digitar b ou h no
  painel volta a seção a retangular (nos lances do escopo); "Aplicar propriedades" leva o polígono junto; o ponto fixo
  (PLA-42) é recusado no pilar poligonal; o ângulo e o F4 não agem no polígono. A planta escreve a área
  ("A=1200 cm²") no lugar de b/h. A viga cuja ponta fica num pilar não é puxada para a viga perpendicular (D-43).
- Ainda sem modelo analítico nem dimensionamento de pilar; quando entrarem, o pilar poligonal pede as propriedades
  da seção pelo polígono (área, inércias, centroide), não por b × h. Hipótese conservadora até lá: nenhuma tela mostra
  resultado de pilar poligonal.
- Resolve com: o Eng. Rodrigo confirma o escopo do arrasto (só a planta ou todos os lances iguais) e o rótulo.

## D-43 — Conexão automática da ponta da viga (hipóteses adotadas)
- Data: 09/11/2026. Pedido das 22h19 (ao criar a viga, a ponta final perto de uma viga perpendicular conecta sozinha).
- "Perto": o último clique a até b/2 + 0,20 m do eixo da outra viga. "Perpendicular": eixos a até 30° de 90°. Em 10/11/2026 Rodrigo pediu que a viga inclinada também ligue: passa a valer qualquer viga a 15° ou mais da paralela (75° em torno de 90°), e entra o snap "No eixo" (ponto mais perto do eixo de qualquer viga).
- A ponta vai para a interseção do último trecho com o eixo da outra viga (mantém a direção do trecho, estica ou
  encurta); só dentro do trecho da outra viga (não liga no prolongamento; perto da ponta valem os snaps). Com mais de
  uma candidata, a de eixo mais perto do clique. Só a ponta final; o primeiro ponto segue os snaps.
- Resolve com: o Eng. Rodrigo ajusta a folga e o ângulo, ou pede a ligação também no primeiro ponto.

## D-44 — Laje sem contorno fechado (hipóteses adotadas)
- Data: 09/11/2026. Pedidos das 22h21 e 22h22 (apagar a viga deixa a laje com o título vermelho; a geometria some na
  planta e no 3D até outra viga ou um fechamento de bordo fechar o contorno).
- A laje abre quando todos os lados do contorno estavam sobre eixos de viga ou bordo antes do comando e algum deixa de
  estar depois (apagar ou mover a viga daquele lado). A laje desenhada à mão sem vigas em volta não é afetada.
- Fica só o título, no mesmo lugar (`Laje.ponto_titulo`), em vermelho, com h e nível; aviso na consistência ("sem
  contorno fechado"), sem bloquear o comando. Os furos ficam guardados e voltam se couberem no contorno novo; as
  aberturas hospedadas ficam como estão.
- Fecha quando o título cai dentro de um painel das vigas e bordos em que não há outra laje nem outro título aberto;
  o contorno é o do painel e o título volta à posição automática. Dois títulos no mesmo painel (viga do meio apagada)
  ficam abertos até separar os painéis.
- Tudo na mesma ação do comando (um Ctrl+Z desfaz a viga e as lajes juntas).
- Mover a viga sem abrir o painel só ajusta as lajes ao painel novo (abre e fecha no mesmo comando); a laje movida
  sozinha fica onde foi posta (sai da regra, como a desenhada à mão).
- Pavimento-tipo: a regra olha a geometria base da planta (vigas e lajes da lista), não as exceções por ocorrência.
- Resolve com: o Eng. Rodrigo confirma (em especial mover a viga do contorno, que também abre a laje).

## D-45 — Converter elementos (hipóteses adotadas)
- Data: 09/11/2026. Pedido das 22h45 ("array inteligente", com telas de outro programa como referência das funções).
- Copiar/matriz: "número de cópias" é o número de cópias além do original em cada direção; com X e Y, a grade
  completa (i·dx; j·dy), i = 0..nx, j = 0..ny, sem a (0; 0). Distância 0 numa direção: nenhuma cópia nela.
- Matriz polar: o número de itens conta o original; cópia k girada k·Δθ em volta do centro; "Girar os elementos"
  desligado mantém a seção do pilar e o deslocamento do título como estavam.
- Girar: com "Apagar os originais" (padrão), os elementos giram; sem, cópias giradas.
- Centro padrão: o centro da caixa da seleção. Os valores são digitados na janela (pegar o ponto na tela fica para
  depois).
- Ficam para depois: cópia para outros pavimentos (o Z / "anexar ao nível" da referência), alinhamento e adaptação.
- A aba Desenho pedida às 22h38 não cabe na etapa Modelo (limite de 7 abas do ADR-0003); a Linha ficou no grupo
  Eixos. Resolve com: o Eng. Rodrigo escolhe onde entra a aba Desenho (ou se o limite muda).
- **Respondido em 09/11/2026 (Eng. Rodrigo):** aba Desenho nova na etapa Modelo; o limite do ADR-0003 vai a 8 abas.
  A Linha saiu do grupo Eixos para a aba Desenho (J.3g).

## D-46 — Anotações da aba Desenho (hipóteses adotadas)
- Data: 09/11/2026. Pedidos das 22h39 a 22h52 (texto, símbolo de nível em planta e em vista, símbolo de inclinação,
  caixa de nota).
- "Nível em vista" é o estilo do símbolo (triângulo com a ponta no nível, haste e linha de chamada, como o bloco dos
  cortes); hoje ele se insere na planta. Inserir dentro das vistas de corte fica para quando as vistas forem editáveis.
- A seta da inclinação aponta do primeiro para o segundo clique (sentido da descida); os textos ficam sempre legíveis
  (da esquerda para a direita), o digitado em cima e "i = x%" embaixo, com até duas casas.
- Nível com texto vazio mostra a cota da planta (a da primeira ocorrência no pavimento-tipo).
- Nota: o ponto clicado é o canto de baixo à esquerda da caixa; largura em mm de papel (o texto quebra nela); cores
  do painel numa lista (amarelo, laranja, verde, azul, rosa, lilás, cinza) e opacidade de 0 a 1.
- Espelhar texto e nota: o ponto de inserção é refletido e fica sendo o canto de baixo à esquerda; a direção do
  texto vira 2θ − α e, se ficasse de cabeça para baixo, gira 180° (o texto continua legível; a caixa não vira imagem
  exata do original).
- Nível em planta: sem bloco de referência do escritório para este símbolo; adotado o círculo com dois quadrantes
  opostos cheios (de cima à esquerda e de baixo à direita na planta). Trocar quando houver o bloco.
- Cor da nota: lista de sete cores no painel; uma cor #RRGGBB fora da lista (arquivo editado à mão) é aceita, mas o
  painel não a mostra.
- Resolve com: o Eng. Rodrigo confirma ou ajusta ao usar.

## D-47 — Malha de eixos (hipóteses adotadas)
- Data: 09/11/2026. Pedido das 22h42 ("malha de eixos" na aba Desenho).
- Os eixos são do edifício (valem em todas as plantas), como no TQS e no Revit; são desenho (fora das assinaturas).
- Eixos verticais (espaçados ao longo de X) recebem números 1, 2, 3…; horizontais, letras A, B, C… O primeiro nome
  de cada direção é escolhido na janela. A extensão padrão além dos eixos extremos é 1 m.
- Bolha do nome com raio de 4 mm e texto de 3 mm no papel, nas duas pontas, sem bloco de referência do escritório.
- Cópias (Copiar, Converter, Espelhar) recebem o próximo nome livre (1 → 2, B → C). Mudar eixos não marca folhas
  emitidas para atualizar (o eixo é do edifício, sem planta); rever quando as pranchas de fôrma existirem.
- Resolve com: o Eng. Rodrigo confirma ou manda o bloco da bolha de eixo.

## D-48 — Consistência geométrica da planta (hipóteses adotadas)
- Data: 10/11/2026. Pedidos das 00h05 e 00h07 (pilar encostado, vigas no mesmo alinhamento, laje sem apoio, viga
  solta). Regras C-01 a C-04 em `estructo/modelo/consistencia_planta.py`, como erros da auditoria: o comando que cria
  um desses erros é recusado.
- Contato: distância de até 1 mm (TOL_CONTATO) conta como encostado ou apoiado.
- Vigas no mesmo alinhamento: só trechos colineares com comprimento em comum; vigas que se tocam só pela ponta, na
  mesma reta, são aceitas (continuidade por duas vigas).
- Apoio da viga: ponta a até b/2 do eixo de outra viga (viga apoiada em viga vale, resposta dada ao Eng. Rodrigo às
  00h08); o eixo passando por um pilar em qualquer trecho (vale o pilar no meio com balanço nas duas pontas); ou o
  eixo cruzando o de outra viga (grelha). Limitação: o apoio não é seguido até um pilar, então duas vigas que só se
  apoiam uma na outra passam.
- Apoio da laje: viga do contorno, viga sobre um lado do contorno (eixo no lado ou paralelo a ele a até b/2: laje
  desenhada pela face da viga), ou pilar dentro da laje (laje cogumelo). O fechamento de bordo não apoia.
- A recusa do comando compara os erros pelos IDs (chave), não pelo texto: renomear ou renumerar num projeto que já
  tem uma dessas inconsistências é aceito.
- Resolve com: o Eng. Rodrigo confirma a tolerância e se a viga apoiada só em viga basta.
- 10/11/2026 09h17 (Eng. Rodrigo): a viga que encosta na face do pilar está apoiada nele. Regra: a seção
  transversal da ponta (de face a face, com alinhamento e excentricidade) tocando o pilar a até 1 mm apoia, mesmo com
  o eixo fora da seção; o símbolo de apoio fica no meio do trecho de contato.

## D-49 — Furo em viga (hipóteses adotadas)
- Data: 10/11/2026. Item: J.3b (PLA-09).
- Pergunta: no TQS, o "H" do título do furo ("Furo 20×20 H25") e a distância da janela "Dados de furos em vigas" são
  medidos até o topo, o centro ou o fundo do furo? E a verificação do furo pela NBR 6118:2023, 13.2.5, entra onde?
- Hipótese adotada (`estructo/modelo/elementos.py`, `FuroViga`): Topo, do topo da viga ao topo do furo; Base, do
  fundo da viga ao fundo do furo; Eixo, do meio da altura da viga ao centro do furo, positiva para cima. A validação
  só confere a geometria (o furo dentro do comprimento e da altura da viga, erro); a verificação normativa e o efeito
  no dimensionamento entram com o motor de vigas (F/G), sem resultado até lá.
- Resolve com: o Eng. Rodrigo confere um furo lançado no TQS (título e posição no corte da viga).
- RESOLVIDA em 10/11/2026 08h47 (Eng. Rodrigo: "ok"): o H vale como adotado (Topo: topo da viga ao topo do furo;
  Base: fundo da viga ao fundo do furo; Eixo: meio da altura da viga ao centro do furo). A verificação normativa
  continua para o motor de vigas.

## D-50 — Consistência do lançamento: pilar sem apoio e nós quase coincidentes (hipóteses adotadas)
- Data: 10/11/2026. Item: J.6 (5.1, MOD-04). Regras C-05 a C-07 em `estructo/modelo/consistencia_planta.py`.
- C-05 pilar sem apoio (erro grave, mas o comando não é recusado, como a C-04): o apoio é o que o pilar declara em
  "Nasce em", conferido pelo centro da seção na planta em que nasce. Fundação ou solo: só na planta mais baixa ou numa
  planta de fundação. Viga: centro a até b/2 do eixo de uma viga da planta. Laje: centro dentro de uma laje da planta.
  Pilar, bloco, sapata ou tubulão: planta mais baixa ou de fundação, ou centro dentro da seção de outro pilar na planta
  logo abaixo. Limitação: não confere se a viga de transição está ela mesma apoiada.
- C-06 nós quase coincidentes (aviso): vértices de vigas diferentes a mais de 1 mm e até 2 cm um do outro, sem um nó
  comum entre as duas. 2 cm é hipótese: acima disso tratamos como distância de projeto.
- C-07 laje aberta: a laje sem contorno fechado (J.3c), já aviso da própria laje, ganha o marcador no 3D (onde a laje
  some); na planta o próprio título vermelho é o marcador, para o "!" não cobrir o título que se clica.
- Marcador: no meio da viga (C-04), no meio do trecho em comum (C-02), entre os centros dos pilares (C-01), no
  centroide da laje (C-03), no centro do pilar (C-05), no meio do par de nós (C-06). No 3D, 10 cm acima da cota do
  pavimento, na primeira ocorrência.
- Resolve com: o Eng. Rodrigo confirma a tolerância de 2 cm e se o "Fundação ou solo" acima da fundação é erro.

## D-51 — Gerador do pórtico espacial (hipóteses adotadas)
- Data: 10/11/2026. Item: K.2 (`estructo/analitico/portico.py`, docs/analise/MODELO-ANALITICO.md).
- `Viga.engaste_inicio` e `engaste_fim` ("Engastar o início/o fim", padrão não): lidos como o engaste da ponta que
  apoia em outra viga. Sem engaste, a ponta apoiada em viga fica rotulada no giro em torno do y local (flexão
  vertical); a ponta no pilar é contínua (P12 = 1,0, engaste pleno). Encontro em L ou cruzamento sem escolha de apoio:
  contínuo.
- Vínculo elástico da base: `mola_translacao` nas três translações e `mola_rotacao` nas três rotações; campo vazio
  prende o GL. O rótulo do campo na tela é "Vínculo na grelha": a especificação aprovada (6.1) usa o mesmo campo para a
  base do pórtico; a diferença entre "contínuo" e "independente" fica para a grelha (K.3).
- P18 ("Conforme critérios"): RX, RY e UZ presos; UX, UY e RZ em mola de 50 000 na unidade do TQS, marcada "a
  conferir" no snapshot (D-18, CT-C5).
- Mudança de centroide entre lances: as vigas da planta ligam no nó do lance de cima (o que começa na planta); o nó do
  topo do lance de baixo liga a ele por elo rígido.
- Ponta da viga encostada na face do pilar (eixo fora da seção, até b/2 + 1 mm): liga no nó do pilar, com o trecho
  rígido nulo e o offset da excentricidade.
- O trecho rígido nunca passa da metade da distância ao nó vizinho da viga.
- Viga de transição: no nó da base de um pilar que nasce nela, a viga segue contínua (sem mola de flexibilização e
  sem trecho rígido horizontal; fica só o offset vertical e o da excentricidade).
- Base do pilar: com `altura_fundacao` e `rebaixo_base` preenchidos, vale a altura da fundação (hipótese da
  especificação, 3), com aviso; ajuste negativo é ignorado, com aviso.
- Encontro de vigas: a ponta a até meia largura do eixo da outra viga conta como encontro em T (viga desenhada até a
  face da outra); o nó da que recebe fica na projeção da ponta, ligado à ponta da outra por elo rígido. Apoio
  declarado (`Viga.apoios`) sem encontro geométrico é erro.
- Resolve com: o Eng. Rodrigo confirma a leitura do engaste e do vínculo, e o CT-C1/CT-C5 confere contra o TQS.

## D-52 — Gerador da grelha do pavimento (hipóteses adotadas)
- Data: 10/11/2026. Item: K.3 (`estructo/analitico/grelha.py`, docs/analise/MODELO-ANALITICO.md, seção 7).
- Grelha plana na cota da ocorrência (rebaixo da laje e DFS da viga não mudam a cota dos nós), com os GL UZ, RX e RY.
- Malha (G4, G5): linhas em x = k·e e y = k·e, origem (0, 0) e ângulo 0, o padrão do TQS; a linha que cai dentro da
  faixa de uma viga (eixo analítico ± b/2) ou de um pilar sai naquele trecho. A linha sobre o contorno de uma laje sem
  viga entra (bordo livre).
- Linhas a mais (revisão do K.3): pilar sem viga dentro da laje que nenhuma linha atravessa ganha uma linha pelo
  centroide em cada direção; laje em que nenhuma linha de uma direção cabe ganha uma pelo centroide dela. Laje sem
  barra nenhuma é erro (a carga se perderia).
- Ponta da barra de laje: a até b/2 + 2 cm do eixo de uma viga (desde o K.3d4, os 2 cm são o padrão do critério
  `grelha_folga_laje_viga`) (na perpendicular ao eixo), prolonga até o eixo (nó da
  viga); com a viga inclinada, o prolongamento ao longo da linha vai até (b/2 + 2 cm)/sen θ; abaixo de 10° entre a
  linha e a viga, não prolonga. Na face de um pilar sem viga, apoio próprio (G11: UZ preso e mola de rotação; o divisor
  4 em Z fica só no texto da regra até o G04 ter o campo); no contorno sem viga, num furo ou numa abertura, livre.
- Largura tributária: metade da distância à linha paralela vizinha de cada lado, ou a distância ao bordo (contorno,
  furo, face de viga ou de pilar) quando ele vem antes dessa linha, medida na perpendicular pelo meio da parte da barra
  dentro da laje (aproximação perto de bordo inclinado ou abertura). A faixa entre a face e o eixo da viga não entra
  na rigidez da laje.
- Viga com excentricidade que tira o eixo analítico do pilar: se a linha desenhada chega ao pilar (até b/2 + 1 mm), a
  ponta apoia nele mesmo assim.
- Torção da barra de laje: J de Saint-Venant da seção retangular (largura × espessura) dividido por G1. Se o TQS parte
  de outra base (por exemplo b·h³/6 da placa) fica a conferir no CT-C3.
- Apoio das vigas no pilar (G7, critério ligado): cada viga tem nó e vínculo próprios no pilar, na projeção do
  centroide do pilar sobre o eixo dela; o trecho da viga dentro do pilar não tem barra. Vínculo: UZ preso; giros pela
  mola do pilar fictício (largura da viga × LEPMOL, divisor REDMOL), rigidez no G04. Critério desligado: um nó comum no
  centroide do pilar, UZ preso e giros livres (simplificação nossa, fora do mapa do TQS). Os vínculos "contínuo" e "independente" do pilar não mudam a grelha por
  enquanto (6.1 da especificação deixa a diferença como hipótese).
- Pilares que apoiam a planta: os que chegam de baixo (lance na ocorrência de baixo) e os que nascem nela fora de viga e
  de laje (fundação, bloco...). O que nasce em viga ganha nó na viga; o que nasce em laje só tem aviso; a carga dos
  dois entra no K.4.
- Viga apoiada em viga sem engaste: rótula do giro em torno do y local, como no pórtico (D-51).
- Pendências declaradas no snapshot: G10 (engaste parcial), G12 e G13 (plastificação), G14 (barras rígidas no pilar),
  seção T, lajes nervuradas e treliçadas (erro K3-TIPO-LAJE até haver a regra).
- Resolve com: CT-C1, CT-C3 e CT-C4 contra o TQS, e o Eng. Rodrigo confirma o tratamento das lajes nervuradas.

## D-53 — Seção T e diafragma no pórtico (hipóteses adotadas)
- Data: 10/11/2026. Item: K.2b (`estructo/analitico/portico.py`, `estructo/geometria/secoes.viga_com_mesas`).
- Mesa colaborante (P11, NBR 6118, item 14.6.2.2, só citado): por barra de viga, de cada lado, a laje maciça que
  encosta na face (a 1 cm dela). A distância na perpendicular pelo meio da barra até o fim da laje dá b2 (até a face da
  viga vizinha, b1 ≤ 0,5·b2) ou b4 (bordo livre, b3 ≤ b4); os dois com o limite 0,1·a.
- Distância a entre pontos de momento nulo: pelo vão ℓ entre os apoios da própria viga (pilares e vigas em que ela se
  apoia): ℓ sem continuidade, 0,75·ℓ com um apoio contínuo (a viga segue além dele), 0,60·ℓ com os dois, 2·ℓ no
  balanço (do apoio à ponta livre). Vértices e encontros em que outra viga se apoia nesta não partem o vão. Cruzamento
  em X sem apoio declarado também não parte o vão (nenhuma das duas se apoia): a confirmar com o Eng. Rodrigo.
- A laje do lado é procurada na perpendicular pelo meio da barra (laje em L ou abertura fora do meio não mudam a aba;
  abertura no meio tira a aba da barra toda). Laje que não encosta na viga (desnível dos topos ≥ espessura): sem aba,
  com aviso. Espessura ≥ h: sem aba, com aviso.
- "Máxima": sem o limite 0,1·a (no padrão do TQS, sem o limite pela laje, é 0,1·a: D-3950). "Fixa": `mesa_largura` total, a sobra sobre bw repartida igualmente entre os lados com
  laje.
- Espessura da aba: a da laje do lado, com o topo da aba no topo da viga (DFS e rebaixo da laje não deslocam a aba).
  Laje nervurada ou treliçada ao lado: sem aba, com aviso.
- Posição da barra: os nós da viga ficam no meio da alma (cota − DFS − h/2) e cada barra no centroide da sua seção,
  ligada aos nós por offset rígido vertical (no pilar, o offset da ligação já leva a nova cota). O deslocamento lateral
  do centroide da seção assimétrica é desprezado (a barra fica no eixo da alma), e o ângulo principal fica 0 com o Iyz
  registrado na seção.
- Diafragma (P16, opção (b) da Q3): "inércia lateral fixa = 10" lido como multiplicador da inércia lateral (fIz) das
  barras de viga com laje ao lado (de qualquer tipo, procurada em cinco pontos da barra, independente da mesa), em
  todos os conjuntos de rigidez (substitui o redutor do conjunto). Valor 1 desliga.
  Se o TQS usa valor fixo (e em que unidade) fica a conferir no CT-C (D-18).
- Resolve com: CT-C5 (P11) e CT-C contra o TQS (P16).
- CONFIRMADO pelo Eng. Rodrigo em 10/11/2026 17h50 ("concordo"): o "inércia lateral fixa = 10" do P16 lido como
  multiplicador, e o cruzamento de vigas sem apoio declarado não parte o vão da mesa. O CT-C ainda confere contra o
  TQS.

## D-54 — Pilar poligonal e canto em L no pórtico (hipóteses adotadas)
- Data: 10/11/2026. Item: K.2c (`estructo/analitico/portico.py`, `estructo/geometria/secoes.propriedades_poligono`).
- Pilar com polígono no lance (`LancePilar.poligono`): área, centroide e inércias exatas pelo polígono, nos eixos
  locais do pilar (y local na direção do ângulo do pilar, z local perpendicular em planta), com Iyz e o ângulo dos
  eixos principais registrados na seção. Convenção do ângulo: o eixo principal mais próximo do y local
  (|θ| ≤ 45°, θ = ½·atan(−2·Iyz/(Iy − Iz)); ±45° quando Iy ≈ Iz, com o sinal de −Iyz). O nó fica no centroide.
- Torção (especificação 4.2): polígono de lados ortogonais decomposto em retângulos por faixas nas duas direções;
  J = soma dos J de retângulo de cada faixa, adotada a menor das duas decomposições (a favor da segurança, menor
  rigidez à torção). Marcado aproximado quando há mais de um retângulo. Polígono com lado inclinado é erro
  (K2-SECAO) até a integração numérica do G04.
- Pilar com forma "Em L", "Em U", "Circular" ou "Perfil" sem polígono em todos os lances continua erro (K2-SECAO).
- Canto em L de vigas desenhado face a face, sem pilar: quando as retas dos trechos das pontas se cortam com ângulo
  de pelo menos 30° e a até meia largura da outra viga de cada ponta, há encontro em L no ponto de corte (mesmo que
  o par já tenha outro encontro, desde que distante); cada viga tem nó na sua ponta e um elo rígido liga os dois
  nós. Vigas quase colineares com folga não viram canto. Sem escolha de apoio, contínuo (D-51).
- Limite conhecido: a tolerância de meia largura só cobre o canto a 90°; canto oblíquo desenhado até a face fica a
  b/(2·sen α) do corte e não é detectado (K.2d).
- Resolve com: CT-C contra o TQS (pilar poligonal) e o Eng. Rodrigo confirma o canto em L.

## D-55 — Plastificação das barras de laje sobre as vigas na grelha, G12 (hipóteses adotadas)
- Data: 10/11/2026. Item: K.3b (`estructo/analitico/grelha.py`).
- O mapa de calibração dá o padrão do TQS V22 (plastifica, divisor 40 no trecho de ponta), sem dizer o comprimento do
  trecho nem quais inércias se dividem. Hipótese adotada: o trecho plastificado é o que fica sobre a viga, do eixo
  dela até a face (nó novo na face), com fIy e fIz divididos (na grelha só fIy pesa; fIz não tem GL); área e torção
  (G1) não mudam. A largura tributária é a da barra vizinha. Vale em toda viga em que a barra termina.
- Por que esta e não "a barra de ponta inteira": o comprimento não depende da malha. Na primeira versão (barra de
  ponta até o primeiro cruzamento) a fração plastificada ia de 22% (malha de 35 cm) a 55% (malha de 1 m) na mesma laje,
  e a laje pequena ficava inteira com I/40. O trecho sobre a viga é o sentido físico de "sobre vigas".
- Efeito nos dois sentidos (nenhuma escolha é conservadora em tudo): plastificar reduz o negativo sobre a viga e
  aumenta o positivo e a flecha da laje; não plastificar faz o contrário. Seguimos o padrão do TQS (ligado), marcado
  no aviso K3-PARAMETRO como a conferir no CT-C4; o critério `grelha_plastifica_lajes_vigas` = 0 desliga.
- G13 (pilar dentro da laje) não foi aplicado: a barra para na face do pilar (apoio G11), sem trecho sobre ele; fica
  para o K.3c, junto com as barras rígidas dentro do pilar (G14).
- Critérios novos: `grelha_plastifica_lajes_vigas` (1), `grelha_divisor_plastificacao` (40).
- Resolve com: CT-C4 contra o TQS (negativos das lajes sobre vigas, com e sem plastificação).

## D-56 — Pendências pequenas da grelha, K.3c (hipóteses adotadas)
- Data: 10/11/2026. Item: K.3c (`estructo/analitico/grelha.py`, `contrato.MolaLigacao`).
- Trecho de linha da malha sem laje de nenhum lado (corre colado na testa ou na face de uma viga, de um pilar ou de
  uma abertura, no bordo da laje): não é barra. O trecho é partido nos vértices do contorno e dos obstáculos que caem
  sobre a reta; cada pedaço fica se um ponto a 0,1 mm de um dos lados do meio dele estiver na laje e fora dos
  obstáculos, e os pedaços contíguos que ficam se juntam. Casos: canto em L desenhado face a face (saía uma barra de
  0,1 m com largura de 1,0 m sobre o elo), pilar de fachada e viga de bordo faceando o bordo livre, abertura no bordo
  (saía uma barra sobre o vazio).
- G11: o mapa de calibração dá dois divisores (4,0 na rotação e 4,0 em Z). O contrato ganha `MolaLigacao.redmol_z`;
  o snapshot continua com Z preso na restrição e a regra diz que o G04 troca a restrição pela mola. Sem solver, nada
  muda nos números.
- Laje rebaixada: continua no plano da grelha (a grelha é plana), com aviso K3-REBAIXO; a excentricidade em relação
  às vigas fica para o K.3d.
- Resolve com: CT-C4 (apoio da laje no pilar) e o caso do canto em L no G05.

## D-57 — Peso próprio e somatório de cargas por pavimento, K.4a (hipóteses adotadas)
- Data: 10/11/2026. Item: K.4a (`estructo/cargas/somatorios.py`).
- γ do concreto armado = 25 kN/m³ (NBR 6120:2019, tabela 1), critério `peso_especifico_concreto_armado` (edição da
  NBR 6120 a fixar por projeto, PLANEJAMENTO 4).
- Laje medida pelo contorno desenhado (até o eixo das vigas), menos furos e aberturas; viga pelo comprimento do eixo
  com b·h cheio. Conservadora: o trecho de laje sobre a viga, o trecho de viga dentro do pilar e o b×b do cruzamento
  de vigas contam duas vezes (carga a mais). Diverge da leitura literal do CAR-01 (peso gerado uma única vez) e, no
  caso do teste, dá cerca de 13 % a mais no PP da laje, acima da tolerância de 0,1 % (TOLERANCIAS item 3): a
  convenção (contar uma vez, como o balanço de volumes, ou nas duas) vai ao Eng. Rodrigo antes do K.4b.
- DECIDIDO pelo Eng. Rodrigo em 10/11/2026 22h52: **contar uma vez só** (a laje desconta a faixa das vigas, a viga
  desconta o trecho dentro do pilar, o cruzamento conta uma vez). Aplicar no K.4b, junto com o peso dos pilares.
- Laje nervurada ou treliçada: peso de maciça com a espessura total (limite superior). Conservadora, com aviso e a
  parcela marcada, até os campos de nervura (K.3d).
- Pilares fora do somatório do K.4a: entraram no K.4b (D-58).
- Carga negativa (para cima) é aceita com aviso (entrada do usuário); carga da biblioteca por faixa ("peso próprio
  < 1,0") não entra direto; carga inválida (também numa exceção gravada) faz o somatório recusar com o nome.
- Resolve com: decisão da convenção pelo Eng. Rodrigo e CT de somatório de cargas contra o TQS (G05/K.7).

## D-58 — Peso próprio contado uma vez e peso dos pilares por planta, K.4b (hipóteses adotadas)
- Data: 10/11/2026. Item: K.4b (`estructo/cargas/somatorios.py`), aplicando a decisão do Eng. Rodrigo na D-57.
- Volume de cada elemento depois do recorte dos encontros de `geometria.encontros` (pilar > viga > laje; entre vigas
  de mesma faixa de cotas, a de ID menor fica com o canto; cantos em L fechados). É a geometria simplificada do
  ADR-0006 (encontros só em planta; viga invertida e laje rebaixada abaixo do fundo da viga não se recortam) e não é
  quantitativo oficial até o G03: o somatório continua marcado "não comparado com o TQS" até o K.7.
- Lance de pilar: pesa na planta de cota mais próxima do topo dele entre as que ficam acima da base (a planta que o
  lance sustenta); o lance acima da planta mais alta pesa nela. O total do edifício não depende dessa escolha; a
  divisão por pavimento fica a conferir com o somatório do TQS.
- Viga com `sem_peso_proprio` (fictícia) não pesa e fica fora do recorte: a laje sob ela e os cantos das vizinhas
  continuam pesando. Conservadora (nenhum concreto real se perde por causa de uma viga sem peso).
- Contagem dupla que sobra, a favor da segurança, pela regra do ADR-0006 (só recorta quem contém a faixa de cotas do
  outro): pilar com desnível de topo acima da viga, viga invertida entre lances de pilar e laje rebaixada que corta só
  parte da altura da viga.
- Cargas lançadas na laje continuam na área do contorno desenhado (até o eixo das vigas): o revestimento e o uso
  existem também sobre a viga.
- Resolve com: CT de somatório de cargas contra o TQS (K.7) e o kernel geométrico do G03.

## D-59 — Cargas nas barras da grelha e do pórtico, K.4b2 (hipóteses adotadas)
- Data: 10/11/2026. Item: K.4b2 (`estructo/analitico/cargas.py`; contrato: `CasoAnalise`, `CargaBarra`, esquema 2).
- Casos: os do somatório (PP, Permanente, Variável), cada carga uniforme no trecho deformável da barra (entre os
  offsets), em kN/m, vetor global. Na grelha, o conjunto "grelha"; no pórtico, "ELU_vertical" (o ELS usa os mesmos
  casos com o conjunto ELS, no G04).
- Laje na grelha (MODELO-ANALITICO 7: área tributária, preservando resultante e momento): cada barra de laje pesa
  largura tributária × comprimento / 2 (as duas direções da malha cobrem a mesma área e dividem a carga ao meio). Nos
  bordos irregulares, nos furos, nos pilares e nas faixas das vigas a soma desses pesos não é a área da laje; um fator
  linear em planta, f = a + b·x + c·y no meio de cada barra, corrige os pesos para que a resultante e os dois momentos
  sejam exatamente os da carga uniforme na área da laje (contorno menos furos e aberturas). Correção grande
  (|f − 1| > 0,5) dá aviso K4-CORRECAO; barras alinhadas (só resultante) dá K4-MOMENTO. Se o TQS reparte de outro jeito
  (outra fração por direção, carga nos nós), aparece no CT-C3.
- Se preservar o momento pedir fator negativo numa barra (malha que cobre mal a laje, como pilar grande numa laje
  estreita), a barra seria carregada para cima, o que não é conservador: a carga da laje fica só com a resultante
  (fator único), com o aviso K4-FATOR-NEGATIVO. Nos casos reais sondados o fator fica entre 0,99 e 1,04.
- Peso próprio da laje: γ × volume recortado (D-58) como carga uniforme equivalente na mesma área; o momento
  preservado é o da área do contorno, não o do sólido recortado (viga larga de um lado só desloca o centroide do
  sólido; com b = 0,6 m na V1 do caso base, cerca de 2,4 kN·m).
- Viga: o total do somatório (carga lançada × comprimento do eixo; peso próprio recortado) se reparte pelas barras
  da viga na proporção do trecho do eixo físico que cada uma cobre. No pórtico, o trecho dentro do pilar não tem barra
  e o trecho rígido (offset) não recebe carga: o que cai neles vai para o trecho deformável (resultante exata, momento
  e cortante na face aproximados; com pilares diferentes nas pontas o centro da carga se desloca, teste com 36,5
  contra 40 kN·m). A favor da segurança no vão; a conferir no CT-C1.
- Pilar (pórtico): γ × volume de cada lance (o sólido inteiro, como no somatório) nas barras do lance, pela altura.
- Lajes no pórtico: chegam pela transferência da grelha (ANA-02, K.3d); até lá o pórtico só leva vigas e pilares, com
  o aviso K4-LAJES-PORTICO.
- Resolve com: CT-C1 e CT-C3 (cargas nas barras da grelha e do pórtico do TQS) no K.7.

## D-60 — Cargas na tela, K.4c (hipóteses adotadas)
- Data: 10/11/2026. Item: K.4c (`estructo_ui/janelas/cargas_elemento.py`, `somatorio_cargas.py`).
- A "carga" da barra de opções ao lançar a viga (linear) ou a laje (por área) entra como **permanente** (hipótese
  conservadora: a permanente não é reduzida por ψ nas combinações). O rótulo diz "permanente"; a variável se lança na
  janela de cargas do elemento (Lajes › Carregamentos ou Cargas › Carga distribuída).
- A janela de cargas edita o elemento base; a carga só de uma ocorrência continua pela exceção de ocorrência (J.9) no
  arquivo, sem tela própria ainda (a janela avisa quantas ocorrências têm cargas próprias).
- O valor aparece arredondado na unidade do perfil (3 casas); sem edição, a carga guarda o valor exato (não relê o
  texto arredondado). A carga da biblioteca entra travada, com a origem; para outro valor, remover e digitar.
- O somatório da tela é o do K.4a/K.4b, marcado "não comparado com o TQS" até o K.7.
- Com alguma planta sem somatório (carga inválida), o total do edifício não aparece (seria parcial).
- "Cargas › Carga distribuída" abre, por ora, as cargas da laje ou da viga selecionada; a carga livre desenhada na
  planta (fora de um elemento, como no TQS) fica para depois, com as cargas concentradas.
- Resolve com: uso pelo Eng. Rodrigo e comparação com o TQS no K.7.

## D-61 — Canto em L oblíquo e diafragma mestre–escravo no pórtico, K.2d (hipóteses adotadas)
- Data: 10/11/2026. Item: K.2d (`estructo/analitico/portico.py`, contrato `DiafragmaRigido`).
- Canto em L desenhado até a face da outra viga, com ângulo α entre os eixos (α ≥ 30°, como no K.2c): a ponta fica a
  b/(2·sen α) do corte dos eixos, e essa passa a ser a tolerância (era b/2, só o canto a 90°). Abaixo de 30° continua
  sem canto (sequência quase colinear). Também vale para a grelha, que usa a mesma detecção de encontros.
- Diafragma por restrição cinemática (Q3 (a)), pelo critério `portico_diafragma_mestre_escravo` (padrão 0: vale o
  P16, como o TQS). Ligado: por ocorrência de planta com laje, um nó mestre no centroide das lajes (contorno menos
  furos; as aberturas não descontam, hipótese a rever), na cota da planta, sem barra, massa nem rigidez; escravos em
  UX, UY e RZ: os nós das barras de viga da ocorrência e os nós dos pilares na cota dela. Um escravo nunca entra em
  dois mestres (fica no da ocorrência de menor cota, com aviso). Com o mestre ligado, o multiplicador do P16 sai.
- Nó com vínculo rígido em UX, UY ou RZ (base articulada, engaste) fica fora do diafragma, com aviso (restrição
  contraditória com o mestre); mola nesses graus não conflita e o nó entra. Canto obtuso: a mesma tolerância
  b/(2·sen α) vale com α o ângulo entre as retas dos eixos (agudo ou obtuso).
- Efeitos declarados no aviso K2-DIAFRAGMA: axial das vigas no plano do piso nulo (afeta P13); restrição linear, a
  rever com P-Δ (G09); planta com aberturas fica com aviso de diafragma rígido por hipótese (semirrígido sem decisão
  automática). O mestre não conta como apoio vertical na conferência de mecanismo.
- Um corpo só, até as juntas (K.2e).
- Resolve com: CT-C contra o TQS (que usa o P16) e o Eng. Rodrigo confirma o uso da alternativa.

## D-62 — Tabela de penas da visualização de plotagem, J.11 (hipótese adotada)
- Data: 11/11/2026. Item: J.11 (`estructo/desenho/penas.py`, `estructo/desenho/dados/penas-plotagem-padrao.json`).
- O Eng. Rodrigo pediu que as cores da plotagem venham de um arquivo específico, com a pena de cada elemento do desenho.
  Esse arquivo do escritório ainda não chegou. Hipótese: JSON próprio, uma pena (cor #RRGGBB e espessura em mm) por
  elemento da planta (pilar, viga, laje, bordo, abertura, vizinho, eixo, textos, hachuras, nível, furo); a tabela padrão
  é monocromática (preto, cinza nos vizinhos, na hachura clara e no pilar que morre). O arquivo do usuário vem da
  configuração `plotagem/penas` e sobrepõe a padrão; com erro, vale a padrão e a barra de estado avisa.
- A visualização usa só a cor; a espessura fica guardada para a emissão em PDF/DWG (G11A).
- Resolve com: o arquivo de penas do escritório (formato e chaves); se for uma tabela por cor do AutoCAD (CTB), ligar
  pela tabela de camadas do LAYERST (D-05).
- Substituída em 11/11/2026 (J.14b) pelo esquema de plotagem (D-64): o Ctrl+P usa a conversão nível → pena impressa.
  `penas.py` fica só como leitor do formato antigo, sem uso na tela.

## D-63 — Cotas da planta e cota paramétrica, J.12 (hipóteses adotadas)
- Data: 11/11/2026. Item: J.12 (`estructo/desenho/cotas.py`, `estructo_ui/janelas/estilo_cota.py`).
- **Cota linear horizontal ou vertical:** decidida pela posição, como nos CADs.
  - Acima ou abaixo do vão em x dá horizontal; ao lado do vão em y dá vertical.
  - Nos cantos vale a maior distância entre os pontos.
  - A direção fica gravada e troca no painel.
- **Cota paramétrica:** amarra só aos vértices da seção dos pilares que aparecem na planta, aos vértices das faixas
  das vigas e aos pontos do eixo das vigas.
  - A âncora é o número do vértice e quantos vértices o elemento tem, por isso acompanha mudança de seção e movimento.
  - Se o número de vértices muda (pilar retangular que vira poligonal, viga com outro número de trechos), a âncora
    não acha mais o vértice. A cota fica perdida, em vez de pular para outro ponto (hipótese conservadora, revisor).
  - Elemento apagado: a cota fica nos pontos gravados e aparece perdida, em vermelho, tracejada e com "?".
  - Copiar: com o elemento junto, a cópia amarra na cópia; sozinha, solta-se onde o elemento está.
  - Girar ou espelhar uma linear: a 90° troca horizontal e vertical; em outro ângulo a direção volta a ser decidida
    pela posição, e a linear mede a projeção, como nos CADs (a aresta de 20 cm girada 37° mede 16).
  - Girar ou espelhar o elemento refaz a âncora pela geometria. O ponto vai pela transformação e a cota amarra no
    vértice que está lá depois. Isso vale também para a cota que ficou medindo o elemento girado ou espelhado; o
    espelho inverte a numeração dos vértices.
  - A cota girada, espelhada ou movida sozinha mantém os pontos no elemento; só a linha de cota sai do lugar.
  - A posição da linha de cota não acompanha o elemento: ela fica onde foi clicada e as linhas de chamada esticam.
- **Valores iniciais do estilo:** os usuais em planta de fôrma, não tirados de norma.
  - Texto: 2 mm, Arial.
  - Símbolo: tick de 1,5 mm.
  - Chamada: passa 1,5 mm e tem folga de 1 mm.
  - Unidade: cm sem casas, vírgula decimal.
  - Espessura de 0,18 mm, guardada para a emissão.
- Resolve com: o padrão de cotagem do escritório (o LAYERST e os DXF de referência).
- **Resposta (11/11/2026 19h00, J.17):** a cota perdida (vértices mudaram ou elemento apagado) volta a ter âncora quando o
  usuário arrasta o ponto dela para um vértice novo (teste em `tests/test_respostas_11_11_noite.py`).

## D-64 — Esquema de plotagem e arquivo .LAYER, J.14 (hipóteses adotadas)
- Data: 11/11/2026. Item: J.14a (`estructo/desenho/esquema_plotagem.py`,
  `estructo/desenho/dados/esquema-plotagem-padrao.LAYER`). Pedido de 00h57 e respostas do Eng. Rodrigo de 01h06.
- **Decidido por ele:**
  - nível = cor na tela de 1 a 255;
  - cada parte do objeto tem as 4 propriedades;
  - formato próprio e configurável;
  - padrão do programa sobreposto pelo arquivo do edifício, que fica no modelo e pode ser exportado e importado;
  - 3 estados na mesma janela (verificação no Ctrl+Shift+V);
  - fôrmas sem edição;
  - traço em mm de papel;
  - DWG num segundo arquivo.
- **Hipóteses minhas:**
  - **Paleta:** a ACI dos CADs. As cores de 1 a 7 seguem a tabela dos CADs; os cinzas
    (8, 9 e 250 a 254) variam entre as tabelas publicadas, e os valores adotados também são aproximação. As de 10 a 249 são
    construídas pela regra: matiz a cada 15°, cinco brilhos, versão cheia e esbatida. É uma aproximação: os tons
    esbatidos podem diferir alguns pontos do AutoCAD. A cor 7 é branca no fundo escuro e preta no claro.
  - **Formato .LAYER:** JSON com `formato`, `versao`, `partes` (objeto → parte → estado → propriedades) e `conversao`
    (nível → cor e espessura impressas, só no estado fôrmas, como um CTB).
    - O edifício grava só o que difere do padrão (`Edificio.esquema_plotagem`).
    - Exportar grava o esquema completo; importar guarda só a diferença.
  - **Propriedades de cada parte, em cada estado:**
    - visível;
    - nível;
    - hachura (nível, 0 = sem hachura, e transparência de 0 a 100 %);
    - estilo de linha (`TIPOS_LINHA`);
    - espessura na tela, em pixels (1 a 10).
  - **Lista de partes:** a do `PARTES`, tirada do que a planta desenha hoje (pilar, viga, laje, abertura, bordo, furo
    de viga, vizinho, eixo, corte, cota e anotações).
  - **Níveis iniciais do estado fôrmas, com a conversão:**
    - 1 = 0,50 mm (pilar);
    - 2 = 0,35 mm (viga, bordo, corte);
    - 3 = 0,25 mm (laje, títulos);
    - 4 = 0,18 mm (textos, dimensões, abertura, furo);
    - 5 = 0,13 mm (eixos);
    - 6 = 0,09 mm (cotas);
    - 8 e 9 = cinza 0,13 e 0,09 mm (pilar que morre e vizinhos);
    - os demais níveis saem pretos com 0,18 mm.
    - Monocromático, como a tabela de penas da D-62, que o esquema substitui.
- Resolve com: o esquema do escritório, quando o Eng. Rodrigo configurar na janela (J.14c).

## D-65 — Prioridade do clique com anotações sobre elementos, J.15d (hipótese adotada)
- Data: 11/11/2026. Item: J.15d (`estructo_ui/planta/vista.py`, `elemento_em`). Pedido de 01h45: pilar > viga >
  fundação > laje > cotas > outros.
- **Dúvida:** ao pé da letra, um texto, cota, seta, corte, abertura ou marca de nível desenhado sobre uma laje nunca
  se escolheria pelo clique (a laje responde em todo o interior e tem prioridade maior).
- **Hipótese adotada:** no clique sobre um item, se o de cima é anotação (prioridade > laje), ele vence; entre
  elementos estruturais sobrepostos vale a ordem do pedido. No raio de 5 px (clique fora de tudo), a ordem do pedido
  vem primeiro. Fundação (sapata, bloco, estaca) já tem prioridade 2 reservada, mas ainda não há figura de fundação
  na planta.
- Resolve com: confirmação do Eng. Rodrigo.
- **RESOLVIDA (11/11/2026 19h03, J.17):** o Eng. Rodrigo eliminou a prioridade por tipo. O clique pega o item de cima no
  pixel (o mesmo que o brilho mostra); fora de tudo, o mais perto no raio de 5 px.

## D-66 — Cadeado da cota em cadeia (hipótese adotada, J.15g1, 11/11/2026)

- Pedido de 01h56: a vinculação é individual, mas a cadeia criada junta recebe a mesma propriedade.
- Hipótese: os elos da cota contínua nascem com a escolha do botão Cota paramétrica. Um elo sem nenhum ponto num vértice
  fica comum (cadeado aberto), porque a paramétrica precisa estar presa a um vértice. O clique no cadeado alterna só a
  cota clicada.
- RESPONDIDO pelo Eng. Rodrigo em 11/11/2026 00h04: o clique troca a cadeia inteira quando ela foi criada pela cota
  contínua. Os elos gravam o mesmo `cadeia`; o estado da cota clicada decide; ao amarrar, o elo sem vértice continua
  comum.


## D-67 — Configuração do DWG, J.14d (hipótese adotada, 11/11/2026)

- Pedido de 01h06 (resposta 8): um segundo arquivo de configuração, para o DWG, com nome da layer, cor e propriedades,
  iniciado pelas layers da fôrma.
- Hipóteses: o padrão vem do estado fôrmas do esquema de plotagem do edifício (cor = nível da parte, tipo de linha =
  estilo, espessura = pena impressa do nível); o nome padrão da layer é OBJETO-PARTE em maiúsculas, sem acento; os tipos
  de linha usam os nomes do acad.lin (CONTINUOUS, DASHED, DASHDOT, DOT, DIVIDE, CENTER); a espessura é arredondada para
  o lineweight padrão do DWG mais próximo (empate: o mais fino) só na gravação; cor 256 = BYLAYER. Quando o
  `LAYERST.DAT` do escritório for liberado, os nomes padrão podem passar a vir dele.

## D-68 — Tolerância de paralelismo do Ajustar face, J.15k (hipótese adotada, 11/11/2026)

- O Ajustar face só alinha faces paralelas. Hipótese: paralelas quando o ângulo entre elas é de até 1°
  (`ANGULO_PARALELO` em `estructo/modelo/comandos.py`); acima disso o comando recusa. No Viga × viga (J.15o) o canto é
  o cruzamento das linhas de inserção das vigas (`pontos`), não do eixo do centroide, como no TQS, onde só os nós mudam.

## D-69 — Título da laje sobre abertura ou furo, J.15p (hipótese adotada, 11/11/2026)

- Pedido de 01h09: o título é o ponto de inserção que faz a laje existir; sobre vazio ou shaft dá erro, fica vermelho
  e não fecha a laje.
- Hipóteses: "vazio" é um furo da própria laje ou uma abertura (shaft) da planta, qualquer que seja a laje que a
  hospeda; o ponto na borda do vazio também conta (conservador). O lançamento da laje recusa na tela. Quando o estado
  aparece depois (abertura desenhada sobre o título, título movido pelo grip), o comando não é recusado: o título fica
  vermelho e a regra C-08 é erro, que impede o processamento (como a C-04). O exemplo `tools/exemplo_3d.py` tinha o
  título da L6 dentro do shaft; o título foi levado para (7,0; 1,25).

## D-70 — Tipos de eixo e hachura de desnível (hipóteses adotadas, 11/11/2026 09h04–09h12)

- Eixo horizontal e vertical: o grip das pontas só muda o comprimento (anda na direção do eixo); para deslocar o eixo
  usa-se o Mover. Um eixo horizontal ou vertical girado pelo Rodar passa a valer como inclinado.
- Hachura de desnível: valores iniciais cinza-claro (nível 254 na tela, 9 nas fôrmas), 55 % de transparência na tela
  e 50 % nas fôrmas; desnível − (rebaixo) sólido e desnível + cruzado na diagonal, para se distinguirem. Fundação com
  rebaixo entra quando a fundação for desenhada na planta.
- Eixos de arquivos antigos (sem `orientacao`) que por acaso estão na horizontal ou na vertical passam a ter o grip
  restrito à direção deles, como os novos; para mudar a direção, o Rodar. O padrão da hachura só vale, por ora, nas
  partes de desnível (a coluna fica inativa nas outras).
- Nível em planta (09h16–09h17): sem texto digitado, mostra a cota da planta mais o desnível do elemento sob o símbolo
  (viga: −DFS; laje: −rebaixo; a viga vale sobre a laje; fora deles, a cota da planta). O grip do texto grava um
  segundo ponto, o começo do traço sob o texto; a chamada sai da borda do círculo até ele, e o traço vai para o lado
  em que o texto foi. Largar o texto sobre o símbolo tira a chamada.

## D-89 — Detalhes típicos (hipóteses adotadas, 12/11/2026 01h10, J.20)

- O detalhe inserido é um bloco: um desenho "Detalhe" com o ponto de inserção, o ângulo e uma cópia do conteúdo. O
  projeto abre igual sem a biblioteca; mudar o detalhe na biblioteca não muda os já inseridos (como bloco de CAD
  sem redefinir). Espelhar o detalhe leva o ponto e o ângulo, sem espelhar o desenho (como o texto, D-46); Escalar só
  move o ponto (o tamanho do detalhe segue a escala da planta). Dentro do detalhe, só Texto e Nota giram com ele;
  título, tag, nível e chamada ficam na horizontal, como na planta. Ainda sem grip no ponto de inserção (Mover serve).
- Conteúdo: geometria (linhas, polilinhas, círculos e arcos) em metros do objeto, desenhada na escala do detalhe
  (padrão 1:20), e anotações em mm de papel. Na planta a 1:N a geometria cresce N/escala; textos e cotas acompanham a
  escala da vista; a cota mostra a medida do objeto detalhado.
- Só no modo fôrmas (Ctrl+P), como a hachura; Ferramentas › Blocos de detalhes abre a mesma biblioteca para cadastrar
  fora da planta. A biblioteca é `detalhes-tipicos.estructo-detalhes.json` na pasta das bibliotecas (Configurações) ou,
  sem ela, na pasta de recuperação. Categorias próprias; só se apaga categoria vazia.
- Importar DXF: unidade do arquivo ($INSUNITS mm, cm ou m) ou a escolhida (sem nenhuma, cm); origem no canto de baixo à
  esquerda da geometria; texto de altura h vira h·u·1000/escala mm de papel. Entram LINE, LWPOLYLINE/POLYLINE (bulges
  viram arcos), CIRCLE, ARC, ELLIPSE e SPLINE (polilinha com erro de 2 mm), TEXT, MTEXT, DIMENSION linear (girada vira
  alinhada) e alinhada, HATCH de contorno poligonal (polilinha ou arestas retas) e INSERT explodido; o resto fica de
  fora e aparece no relatório. Entidades com extrusão −Z (as do MIRROR do AutoCAD) entram convertidas para o sistema
  global; extrusão inclinada fica de fora. TEXT e MTEXT entram pelo ponto de inserção, sem o alinhamento (texto
  centralizado fica deslocado meia largura; corrigir na planta).
- Criar da seleção: as linhas e formas de construção à vista (curvas já em segmentos) e as anotações selecionadas, com
  a base no canto de baixo à esquerda; cotas paramétricas viram soltas. A prévia da janela é simplificada (traços,
  textos, linhas das cotas e contorno das hachuras).

## D-88 — Barras e botões que se abrem ao passar o mouse (hipóteses adotadas, 12/11/2026 00h20, J.24 e J.25)

- Barra flutuante do 3D: os grupos (Vista, Visibilidade, Corte, Medir, Enquadrar) ficam sempre; ao parar o mouse
  150 ms sobre a barra aparecem as funções rápidas (vistas superior, frontal e isométrica, projeção ortogonal,
  ocultar, isolar, mostrar tudo, transparência, estilos, medir distância, limpar medições), crescendo para a direita
  sem mover os botões já sob o mouse; recolhe 600 ms depois de o mouse sair, e não recolhe com uma lista aberta.
- Botões com lista (seta de Cota linear no ribbon, grupos recolhidos do ribbon, grupos da barra do 3D, Corte e Exibir
  da planta): a lista abre depois de o mouse parar 350 ms no botão, embaixo dele, e fecha quando o mouse fica 450 ms
  fora do botão e da lista (e dos submenus). Passar por cima sem parar não abre. Os tempos são hipótese; ajustáveis
  se o Eng. Rodrigo achar lento ou rápido. Ainda sem opção para desligar nas Configurações. Enquanto uma lista aberta
  pelo mouse está à vista, ela recebe o teclado (como qualquer menu do Qt); conferir no Windows se isso atrapalha
  quem digita comandos com o mouse parado no ribbon, e se um clique na parte principal de Cota linear com a lista
  aberta aciona o comando de primeira.

## D-87 — Salvamento automático incremental (hipóteses adotadas, 12/11/2026 00h10, J.23)

- Versões no estilo do Revit: antes de cada gravação automática o arquivo anterior é copiado para `Obra.0001.estr`,
  `Obra.0002.estr`... na pasta `Obra_versoes`, ao lado do projeto (número sempre crescente), e só as N mais novas
  ficam (padrão 5; opções 1, 3, 5, 10, 20). A pasta própria impede a poda de apagar um arquivo do usuário com nome
  parecido (`Obra.2025.estr`, uma cópia manual `Obra.0001.estr`), achado da revisão. As versões são cópias de
  segurança, não arquivos de trabalho: para voltar a uma, copie-a para fora da pasta antes de editar.
- Padrão ligado, a cada 10 min (opções 1, 2, 5, 10, 15, 30, 60 min), em Configurações › Geral.
- Projeto sem arquivo (nunca salvo) não é gravado sozinho: não há onde gravar sem perguntar. A recuperação de
  sessão continua cobrindo esse caso.
- Não grava no meio de um comando (lançamento do ribbon ou comando da planta, como cota e medir); tenta de novo no
  próximo intervalo. Sem alterações, não grava. Erro de gravação vai à barra de estado, sem caixa a cada intervalo.
- Ao fechar o modelador com alterações: caixa com Salvar, Fechar sem salvar e Cancelar (o pedido citou salvar ou
  cancelar; o "Fechar sem salvar" é hipótese, para não obrigar a gravar um teste).

## D-86 — Primeiro número dos títulos e renumerar a seleção (hipóteses adotadas, 11/11/2026 23h20, J.26)

- Pedido (22h42): o padrão de títulos ganha o "Primeiro nº" (1 a 99999; padrão 1). Renumerar e o próximo título
  seguem a partir dele (101 → V101, V102…; PC526 → PC526, PC527…). Títulos abaixo do início não contam como ocupados no
  próximo título.
- Pedido (22h46): Renumerar (pilares, vigas ou lajes) com elementos daquele tipo selecionados mexe só neles (o menor
  número livre a partir do início, sem repetir os de fora); sem seleção daquele tipo, renumera todos (edifício para
  pilares, pavimento para vigas e lajes). Leitura adotada: a seleção de outro tipo não impede renumerar o tipo pedido.
- A numeração por pavimento (V101 no 1º, V201 no 2º) fica pelo próprio padrão: o usuário troca o primeiro número antes
  de renumerar cada pavimento. Um primeiro número automático por pavimento fica para depois, se pedido.

## D-85 — Desfazer por pavimento (hipóteses adotadas, 11/11/2026 23h00, J.22)

- Pedido (22h31): Desfazer só desfaz as ações feitas no pavimento ativo. Cada ação do modelo entra na pilha do
  pavimento de trabalho em que foi feita (edifício + pavimento); trocar o pavimento troca a pilha e os botões.
- Ações sem pavimento próprio (corte do edifício, propriedades de um pilar que atravessa várias plantas) ficam com o
  pavimento que estava ativo quando foram feitas.
- Fora de ordem (outro pavimento fez ações depois), a ação só é desfeita (ou refeita) se os elementos dela estão
  exatamente como ela os deixou e se voltar não cria erro novo na validação; senão, recusa e a barra de status diz
  por quê ("desfaça lá primeiro"). Hipótese conservadora: nunca restaura um estado velho por cima de uma mudança feita
  em outro pavimento (ex.: pilar comum às plantas alterado no Tipo e depois na Cobertura).
- Ação nova num pavimento descarta só o refazer daquele pavimento. Por isso o refazer, depois de qualquer ação nova
  (em qualquer pavimento), também passa pela conferência de estado e pela validação.
- Ação feita sem pavimento de trabalho (nenhuma planta no seletor) fica numa pilha do edifício, que só volta com o
  seletor vazio; caso raro, registrado.
- As configurações (seções, materiais, critérios, dados do edifício) continuam fora do Desfazer (MOD-21).

## D-100 — Objetos de volumetria no domínio (hipóteses adotadas, 12/11/2026, N.1)

- Pedido de 10/11/2026 15h06 (PLANEJAMENTO 15.4); a referência é a Modelagem 3D do EAG do TQS, ainda sem
  conferência. Sólidos: caixa, cilindro, cone (tronco quando o raio do topo é maior que zero), extrusão de contorno e
  revolução de perfil. A extrusão ao longo de um caminho fica para depois.
- Convenções: o ponto de inserção é o centro da base na caixa, no cilindro e no cone, a origem do contorno local na
  extrusão e o ponto do eixo de giro na revolução. O ângulo gira o sistema local em volta da vertical que passa nele.
  A cota da base é medida a partir do piso estrutural da planta (cota do pavimento), positiva para cima. O perfil da
  revolução é (r, z) com r ≥ 0, girado de 0 até o ângulo de revolução a partir do x local.
- Pavimento-tipo: o sólido se repete em cada ocorrência da planta, como os elementos dela (no 3D, um sólido por
  ocorrência). No IFC (N.6) o andar de referência é a própria planta.
- Classe IFC: `IfcBuildingElementProxy` de fábrica (D-09 do PLANEJAMENTO, em proposta). Classes aceitas até o ADR do
  perfil IFC: `IfcBuildingElementProxy`, `IfcFurnishingElement`, `IfcCovering`, `IfcRailing`,
  `IfcDistributionElement`, `IfcGeographicElement`, `IfcTransportElement`. As estruturais (`IfcBeam`, `IfcColumn`,
  `IfcSlab`, `IfcWall`, `IfcFooting`, `IfcPile`, `IfcMember`, `IfcPlate`, `IfcRamp`, `IfcRoof`, `IfcStair`) são
  recusadas com o motivo.
- Material de aparência: lista fechada (Genérico, Concreto, Alvenaria, Vidro, Metal, Madeira, Solo, Água, Vegetação),
  cada um com uma cor; a cor própria (#RRGGBB) troca a do material. Opacidade de 0 a 1. Sem peso e sem propriedade
  mecânica.
- Fora do cálculo: a lista `volumetria` da planta fica fora da assinatura das fôrmas (D-16) e do hash das revisões
  (H.4); o sólido não entra nos prismas estruturais, nos encontros, no modelo analítico nem nos quantitativos.
  Criar ou alterar um sólido marca as folhas da planta como desatualizadas (a planta mostra a projeção), como um
  texto da planta, mas não obriga o processamento global.
- Nome: VOL1, VOL2... por planta; nome repetido na mesma planta é erro.

## D-101 — Transformar sólidos de volumetria (hipóteses adotadas, 12/11/2026, N.3)

- Mover, Copiar, Rodar, Espelhar e Escalar são os da aba Modelo, os mesmos dos elementos estruturais.
- Escalar: homotetia em volta do ponto base, em planta e na altura; a base continua na mesma cota (a cota da base não
  muda; na revolução, o z do perfil escala em volta do seu ponto mais baixo). O Escalar segue recusando pilar, viga
  e laje (J.13); o sólido de volumetria é a exceção, porque não é
  estrutural.
- Espelhar: a caixa, o cilindro e o cone são simétricos no y local, então só a inserção e o ângulo mudam; a extrusão
  espelha o contorno local; a revolução troca o arco de 0 a Θ pelo arco que começa em 2θ − α − Θ (o mesmo sólido,
  sem espelhar o perfil).

## D-102 — Volumetria na tela (hipóteses adotadas, 12/11/2026, N.2)

- Lugar no ribbon: etapa BIM, aba Volumetria (grupo Sólidos). A aba Modelo já está cheia; o PLANEJAMENTO deixava
  "Modelo (ou BIM)".
- Criação pela planta: caixa por dois cantos opostos (lados nos eixos x e y; o ângulo muda no painel), cilindro e
  cone pelo centro e um ponto da borda, extrusão pelos vértices e Enter (dois cantos e Enter dão um retângulo),
  revolução pelo ponto do eixo com o perfil padrão (cilindro Ø100 × 100 cm). Altura padrão de 1 m; tudo muda no
  painel. A criação pelo 3D (clicar numa face) fica para um pedido próprio; a prévia aparece na planta e no 3D.
- Projeção na planta: tracejada, na parte Volumetria › Projeção do esquema de plotagem (nível 8 na tela); ligada no
  modelador e na verificação e desligada nas fôrmas de fábrica (não é elemento estrutural). Liga e desliga em
  Parâmetros de visualização › Outros › Volumetria (projeção).
- Painel: dimensões em cm, inserção e cota da base em m, ângulos em graus; contorno e perfil como texto "x;y | x;y"
  em cm; atributos como "nome=valor | nome=valor". O painel altera pelo comando de domínio `alterar_volumetria`.
- 3D: malha com 48 lados no círculo (só desenho; volume e caixa são exatos), arestas só nas dobras de mais de 30°, cor
  do material e transparência própria quando a opacidade é menor que 1.


## D-103 — Criar volumetria clicando no 3D (hipóteses adotadas, 12/11/2026, N.2b)

- O mesmo comando do ribbon (BIM › Volumetria) corre ao mesmo tempo na planta e nas vistas 3D abertas; o primeiro que
  concluir cria o sólido e os dois voltam ao Selecionar. Esc no 3D cancela só no 3D; Esc na planta encerra nos dois.
  Sem modelador aberto, o comando corre só no 3D.
- O 1º clique precisa cair numa face (com o ímã de vértice da medição, J.21; Shift tira o ímã). A cota desse ponto é a
  base do sólido. Os cliques seguintes valem só em planta: o raio de visão corta o plano horizontal da base; um vértice
  capturado é levado na vertical para esse plano. Assim a caixa nunca sai torta.
- Pavimento: a ocorrência mais alta com o piso até a cota clicada (tolerância de 1 µm); abaixo do edifício, o pavimento
  mais baixo (base negativa). A cota da base é a cota clicada menos o piso dessa ocorrência. Clique numa ocorrência do
  pavimento-tipo cria o sólido no tipo, que aparece em todas as ocorrências (como os elementos do tipo).
- Hipótese a confirmar com o Eng. Rodrigo: se o sólido feito numa ocorrência intermediária do tipo deveria ficar só
  nela. Hoje o domínio não guarda exceção por ocorrência para a volumetria.



## D-104 — Objetos paramétricos de volumetria (hipóteses adotadas, 12/11/2026, N.4a)

- O objeto paramétrico é uma definição (nome, parâmetros com padrão e limites, partes); inserir cria sólidos de
  volumetria comuns, ligados por `grupo` e com o nome da definição em `objeto_parametrico`. Depois de inserido, cada
  sólido se edita como avulso; mudar os parâmetros de um grupo já inserido (reinserir) fica para o N.4c.
- Partes: caixa, cilindro, cone, revolução e seção extrudada na vertical (retangular com chanfro de catetos iguais, I,
  T com a mesa em cima, L com abas de mesma espessura), com o ponto de inserção da seção no centro da caixa
  envolvente. Extrusão na horizontal ou ao longo de caminho espera o item próprio (sólido ainda só vertical).
- Expressões: números, parâmetros, + − × ÷ ** %, parênteses, min, max, abs, sqrt, sin, cos, tan, radians, degrees e
  pi; vírgula ou ponto decimal ("1,5"), ponto e vírgula entre argumentos ("max(a; 2,5)"), como nas planilhas em
  português; até 300 caracteres. Nada mais é avaliado (sem eval). Ângulo da parte em graus; ângulo de inserção em rad, como o resto do domínio.
- Replicação: até duas direções lineares (n e passo em x, y, z locais), no máximo 500 sólidos por inserção.
- Nomes: cada sólido recebe o próximo VOLn livre da planta (o nome da parte não vira nome do sólido, para não repetir
  nome na planta).


## D-105 — Biblioteca de objetos paramétricos (hipóteses adotadas, 12/11/2026, N.4b)

- Formato próprio `*.estructo-parametricos.json` (categorias e itens com a definição do N.4a), gravação atômica, no
  molde da biblioteca de detalhes típicos (J.20). Fica na pasta de bibliotecas das Preferências.
- O projeto não depende da biblioteca para abrir: inserir cria sólidos comuns (N.4a). Por isso, nesta etapa, a
  "biblioteca do projeto" é um arquivo de biblioteca como o do escritório, escolhido pelo usuário.
- Pergunta ao Eng. Rodrigo: quer também uma biblioteca guardada dentro do arquivo do projeto (viaja junto com o .estr)?
  Exige um comando de domínio no nível do projeto (hoje os comandos são por edifício) e fica para depois da resposta.
  Adotado em 23/12/2026 (N.4e), por ordem do Eng. Rodrigo de seguir as recomendações: sim. Ficam em
  `Projeto.objetos_parametricos`, como configuração do projeto (fora do Ctrl+Z do modelo, como os títulos).
- Nome repetido ao adicionar ou importar ganha sufixo " (2)", " (3)"…; definição que não monta com os valores padrão é
  recusada ao gravar. Quatro exemplos de fábrica: mesa, reservatório cilíndrico com tampa cônica, pilar metálico I com
  placa de base e guarda-corpo.

## D-114 — Escada antes do solver: na grelha ou só como carga nos apoios? (12/11/2026, K.9b)

- Data: 12/11/2026. Item: K.9b (proposto). Origem: lances do Tipo do Mod-Padrão, que o TQS processa na grelha (GRE).
- Pergunta ao Eng. Rodrigo: enquanto a grelha não tiver barras fora do plano (K.3d) e não houver solver (G04), o lance
  entra na grelha como barras inclinadas ou só como reação nas vigas e no patamar de apoio?
- Recomendação: só como carga nos apoios, com aviso, até o K.3d; depois, barras inclinadas como no TQS. Afeta a
  comparação do K.7c (contagem de barras e somatórios do Tipo).
- Estado: respondida em 12/11/2026 pelo Eng. Rodrigo: só como carga nos apoios por ora, com aviso; barras
  inclinadas na grelha depois do K.3d.
- Como ficou no K.9b2 (hipóteses): o lance é lido como biapoiado em projeção horizontal com carga uniforme; metade do
  total de cada caso (peso próprio e cargas lançadas) em cada ponta, como carga linear na largura do lance. Cada ponta
  vai à grelha cuja cota é a dela (planta ou nível auxiliar de qualquer planta e ocorrência; no Mod-Padrão o pé do
  lance de baixo cai na planta de baixo) e se reparte como a carga linear na laje (D-111): sobre viga, às barras dela.
  Ponta sem grelha na cota: aviso K9-ESCADA-SEM-APOIO, a metade fica fora. No pórtico a escada chega pela
  transferência da grelha (K.3d), como as lajes. O balanço da grelha de uma planta com escada difere do somatório
  dela pelas metades que vão a outras grelhas.
- Ponta que não fica sobre viga (meia largura + 1 cm) nem dentro de laje da grelha: vai às barras mais próximas
  (resultante e momentos preservados, D-111) com o aviso K9-ESCADA-LONGE. Duas grelhas na mesma cota: fica a de menor
  diferença de cota e, no empate, a de menor ID de planta, ocorrência e nível (ordem determinística, sem sentido físico).
- A conferir no K.7 com o TQS: se a carga ADI do LANCE vale em projeção horizontal (hipótese adotada) ou na área
  inclinada, e se a espessura do LANCE em DIMENSOES é perpendicular à rampa (adotado) ou vertical. A largura pelo lado
  do pé supõe contorno retangular.
- Importação (K.9b2): o `LANCE` com quatro cantos com DFS vira `Escada` (pé no lado de maior DFS, topo no de menor,
  largura pelo lado do pé, espelho e piso pelo `LANCE`); o `INC` não é lido. No Mod-Padrão, L8001 vai do patamar (1,40)
  ao Tipo e L8002 do piso de baixo (2,80) ao patamar, 8 × 17,5 cm e 7 × 25 cm, largura 1,005 m.

## D-113 — Escada: elemento próprio ou laje inclinada? (12/11/2026, K.9b)

- Data: 12/11/2026. Item: K.9b (proposto). PLANEJAMENTO 11.6: escadas usam o motor de laje.
- Pergunta ao Eng. Rodrigo: a escada é um elemento próprio (lance: planta, cota inicial e final, degraus, espessura,
  cargas) ou uma laje com inclinação e atributo de degraus?
- Recomendação: elemento próprio que usa o motor de laje no cálculo; a tela, o 3D, o somatório (peso próprio do lance
  inclinado mais degraus) e o detalhamento (G10A) ficam específicos, e a importação do LANCE do TQS é direta.
- Estado: respondida em 12/11/2026 pelo Eng. Rodrigo: elemento próprio (lance), com o motor de laje no cálculo.

## D-116 — Escada: degraus acabados, camadas e tipo estrutural (12/11/2026, K.9b4 e K.9b5)

- Data: 12/11/2026. Itens: K.9b4 e K.9b5. Pedidos do Eng. Rodrigo de 12/11/2026 (09h37 e 09h38, Cuiabá): ajustar a altura
  do espelho, a largura do piso e o primeiro e o último degrau descontando as camadas de regularização; escolher o modelo
  da escada (lisa, plissada, espinha de peixe, em balanço).
- Hipóteses adotadas (K.9b4):
  - as cotas da planta e os desníveis do pé e do topo continuam estruturais (osso), como o resto do modelo;
  - o espelho e o piso informados são os do degrau acabado, iguais em todo o lance; camadas (espessura): sobre os
    degraus (c_d), no piso de partida (c_pé) e no de chegada (c_topo), padrão 0;
  - desnível acabado = desnível estrutural + c_topo − c_pé = n × espelho (fecha a 5 mm, como na D-115);
  - espelhos de concreto: primeiro = espelho + c_pé − c_d; do meio = espelho; último = espelho + c_d − c_topo (conta à
    mão: piso acabado de partida S0 + c_pé, degrau acabado k em S0 + c_pé + k·e, concreto em − c_d);
  - o perfil de concreto dos degraus é o acabado descido de c_d e deslocado de c_pé − c_d em relação ao pé estrutural:
    a espessura média em projeção (h/cos α + e/2, D-115) não muda e o peso próprio também não (as pontas ficam fora,
    como na D-115); só o 3D sobe ou desce os degraus;
  - as camadas não viram carga sozinhas: o revestimento continua como carga lançada da escada (sem γ inventado).
- Resposta do Eng. Rodrigo em 12/11/2026 09h41 (cartão de decisão): na escada em balanço, até o K.3d a viga lateral
  recebe a carga linear dos degraus e o momento torçor distribuído (carga × braço até o centro do balanço), com aviso.
- Hipóteses adotadas (K.9b5, tipo da escada):
  - Lisa: volume = (h/cos α + e/2)·L·b, como na D-115. Plissada: placa dobrada de espessura h constante, volume =
    h·(e + p)/p·L·b (comprimento da dobra por piso em projeção = e + p).
  - Espinha de peixe e balanço: placa dos degraus de espessura h sobre a viga, volume = h·L·b + b_v·h_v·L/cos α (viga
    inclinada de b_v × h_v, h_v perpendicular à rampa); a placa não desconta o cruzamento com a viga (a favor da carga).
  - Espinha de peixe: viga no eixo da escada. Balanço: viga encostada do lado escolhido, fora da largura dos degraus
    (a largura informada é a do balanço). Os apoios das pontas recebem a carga só na faixa da viga.
  - Balanço: além da carga linear, momento torçor Q/2 · t em cada ponta (Q = carga do lance, t = distância do centro
    da largura ao eixo da viga), aplicado como momento concentrado na barra de apoio mais carregada, com o aviso
    K9-ESCADA-TORCAO. É a leitura conservadora da resposta de 09h41 até o K.3d trazer a escada no modelo.
  - 3D: os degraus da plissada são dobras (placa e espelho); a viga da espinha e do balanço é desenhada em degraus
    seguindo a rampa, só para a vista; o somatório usa as fórmulas acima, não os prismas.
- Respondida pelo Eng. Rodrigo em 12/11/2026 14h59 e 15h01 (Cuiabá): conforto pela fórmula de Blondel, 2e + p, no degrau
  acabado, como aviso, na faixa de 63 a 65 cm (a da NBR 9050). Faixas próprias de espelho e piso não foram pedidas.
- Respondida pelo Eng. Rodrigo em 12/11/2026 14h58 (Cuiabá): na espinha de peixe os degraus entram como maciço.
  Adotado: cada degrau é um bloco cheio de espelho × piso × largura sobre a viga (volume e × L × b mais a viga); a
  espessura h não entra. No balanço os degraus seguem como placa de espessura h (confirmado em 12/11/2026 15h41).
- Respondida pelo Eng. Rodrigo em 12/11/2026 14h58 (Cuiabá): espessura mínima da plissada de 12 cm (erro abaixo disso).
- Respondida pelo Eng. Rodrigo em 12/11/2026 15h41 (Cuiabá): a viga central da espinha de peixe não entra no pórtico;
  a escada só passa as reações aos apoios, como as demais (D-114). No balanço o degrau continua como placa de
  espessura h. Sem mudança de código: é o que o modelo já faz. D-116 fechada.

## D-115 — Escada (lance): geometria e peso próprio (hipóteses adotadas, 12/11/2026, K.9b1)

- Data: 12/11/2026. Item: K.9b1. Decorre da D-113 (escada como elemento próprio) e da D-114 (só carga nos apoios até o
  K.3d).
- Entrada: linha de subida em planta (do pé ao topo, no meio da largura), largura, espessura da laje (perpendicular à
  rampa), espelho, piso e os desníveis do pé e do topo em relação à cota da planta (positivos para baixo, como o DFS).
- Número de espelhos n = desnível / espelho, que tem de fechar a 5 mm (erro se não fecha). O lance tem n − 1 pisos em
  planta, porque o último espelho sobe para o piso de chegada; linha de subida diferente de (n − 1) pisos a mais de
  1 cm é só aviso (piso de chegada maior, por exemplo).
- Peso próprio por m² em projeção horizontal: γ · (h / cos α + e / 2), com tg α = espelho / piso (laje inclinada mais
  o triângulo médio dos degraus; Araújo, Curso de Concreto Armado, v. 4, escadas). Volume = esse valor × comprimento da
  linha de subida × largura. As pontas da laje (corte vertical ou perpendicular) ficam fora, diferença de ordem h².
  Sem recorte de encontros: a escada encosta nas vigas de apoio, não as atravessa.
- Cargas lançadas (revestimento, uso) valem na área em projeção horizontal.
- 3D: um prisma reto por degrau, só para a vista (topo do degrau e fundo da laje no começo dele); o somatório não usa
  o volume dos prismas.
- Exceção por ocorrência vale como nos outros elementos (a escada da ocorrência é validada inteira); volume não
  positivo fica fora do somatório, com aviso.
- A lista `escadas` (vazia) passa a fazer parte da assinatura das fôrmas da planta, como os furos em viga: um registro
  de processamento gravado antes do K.9b1 mostraria as plantas como alteradas (hoje nenhum é gravado antes do G05).
- Referência do peso próprio: ARAÚJO, J. M. Curso de Concreto Armado, v. 4, cap. de escadas (carga por m² em projeção
  horizontal); o oráculo do teste é o cálculo à mão, conferido pela soma dos degraus e da laje inclinada.
- A conferir com o TQS no K.7 (somatório do Mod-Padrão com as escadas L8001 e L8002).

## D-112 — Nível auxiliar da planta: como no TQS ou desnível por elemento? (12/11/2026, K.9a)

- Data: 12/11/2026. Item: K.9a (proposto). PLANEJAMENTO ENT-03 (níveis intermediários). Origem: patamar e viga de
  apoio dele a meia altura no Tipo do Mod-Padrão (PAX do TQS), hoje descartados na importação (D-98).
- Pergunta ao Eng. Rodrigo: o pavimento ganha níveis auxiliares (número e cota relativa) e a laje ou viga aponta o
  nível, como o PAX do TQS, ou basta o desnível por elemento que já existe (rebaixo da laje, DFS da viga)?
- Recomendação: níveis auxiliares como no TQS. Só com o desnível, o pórtico liga a viga ao nó do pilar no nível do
  pavimento por um trecho rígido do tamanho do desnível (errado); com o nível, o pilar ganha nó na cota certa e a
  importação fica direta.
- Estado: respondida em 12/11/2026 pelo Eng. Rodrigo: níveis auxiliares como no TQS.
- Como ficou no K.9a1 (hipóteses): o desnível do nível é por planta (vale para todas as ocorrências), positivo para
  baixo como o DFS; a cota do elemento soma os dois (topo da viga = cota − desnível do nível − DFS). O LDF do
  Mod-Padrão não traz o desnível do PAX (o TQS o guarda nos dados do edifício); o pórtico do TQS tem nós na meia
  altura do Tipo, o que bate com o desnível igual ao dos lances que chegam ao patamar (K.9a3). Até nove níveis por
  planta no painel (número 1 a 9).
- K.9a2 (hipóteses): no pórtico, o lance do pilar ganha nó na cota do nível só se uma viga daquele nível chega a ele
  (mesma regra de estação no pilar das vigas da planta); os outros lances seguem com uma barra. Vigas de níveis
  diferentes não se encontram (sem elo), e a mesa colaborante só vem das lajes do mesmo nível. O patamar e a viga do
  nível ficam fora do diafragma da planta. A grelha é uma por nível (a do nível 0 deixa de fora os elementos dos
  níveis auxiliares; a de cada nível tem só os dele, na cota do nível), cada uma com as suas cargas. A ligação entre a
  grelha do nível e a da planta vem com a transferência ao pórtico (K.3d), como a das plantas entre si.
- K.9a3 (hipóteses): o LDF não traz o desnível do PAX. Sem ele informado (`--pax`), a importação usa a altura dos
  lances de escada da planta, lida dos três números depois de `LANCE` como piso, espelho e número de espelhos (no
  Mod-Padrão, 8 × 17,5 cm = 1,40 m, igual aos nós do pórtico do TQS), quando a planta tem um só nível e lances
  iguais; senão, a meia altura da planta de baixo. Sempre com aviso para conferir nos dados do edifício do TQS. Na
  consistência da planta, vigas de níveis diferentes não se encontram (C-02, C-04, C-06), e a viga do nível se apoia
  nos pilares cujo lance contém a cota do nível.

## D-111 — Carga linear na laje (hipóteses adotadas, 12/11/2026, K.4d)

- Data: 12/11/2026. Item: K.4d (PLANEJAMENTO 4.4, CAR-02; parede sobre laje).
- A carga linear pertence à laje (lista `cargas_lineares`), com a polilinha em coordenadas da planta. Ela anda,
  gira e espelha com a laje, e não passa para outra laje pelo "copiar propriedades".
- Validação (conservadora): a polilinha fica inteira dentro do contorno ou na borda e fora dos furos. Parede que sai
  da laje é erro, porque a parte de fora não teria onde apoiar no modelo da laje.
- Somatório: total = valor × comprimento da polilinha, numa parcela própria por linha.
- Entrega à grelha (Modelo IV), feita para o balanço do somatório, não para a forma do diagrama:
  - a linha é cortada em pedaços de até 5 cm;
  - o peso de cada pedaço vai às barras da laje a menos de um passo de malha R (comprimento mediano das barras da
    laje), com peso (1 − d/R);
  - o pedaço que fica sobre uma viga (dentro da meia largura dela) vai às barras da viga, porque é ela que apoia a
    parede;
  - um fator linear f(x, y) preserva a resultante e os momentos em torno dos dois eixos, como na D-59. Com malha
    alinhada, só o momento possível é corrigido; com fator negativo, fica só a resultante, com o aviso
    K4-LINHA-MOMENTO.
- Laje sem barra própria na grelha (revisão de 12/11/2026): a parede vai inteira às barras de viga mais próximas,
  com o aviso K4-LINHA-NA-VIGA, em vez de sair do balanço. Hipótese conservadora quanto ao equilíbrio (a carga não
  some); a distribuição entre as vigas é só a que preserva resultante e momentos. Sem barra nenhuma: K4-SEM-BARRA.
- Diferença conhecida do TQS: ele aplica a carga linear da laje como cargas concentradas nos cruzamentos com as barras
  da grelha. O contrato do snapshot só tem carga uniforme por barra; a resultante e os momentos batem, mas os esforços
  locais perto da parede podem diferir. Comparar no K.7c (parede DIP da L4 do Mod-Padrão).
- Resolve com: a comparação do K.7c. Se a diferença local pesar, a carga concentrada entra no contrato do snapshot
  (frente de Análise).

## D-110 — Editor dos paramétricos e grupo (hipóteses adotadas, 12/11/2026, N.4c3)

- O editor trabalha na biblioteca do escritório. Editar um exemplo de fábrica cria um objeto novo no escritório (os
  exemplos não mudam). Cada parte é uma linha de texto: dimensões `chave = expressão | …`, pontos `x; y | …`,
  posição `dx; dy; dz`, replicação `n; px; py; pz`; o `;` dentro de parênteses é da função.
- O grupo não se seleciona sozinho no clique (o sólido avulso continua editável); "Selecionar grupo" leva a seleção
  ao grupo inteiro, e aí Mover, Girar, Copiar e Apagar da aba Modelo agem em todos. "Desagrupar" esvazia o grupo e
  mantém o nome da definição como registro. A cópia de um grupo forma um grupo novo, como nos eixos.
- Mudar a definição na biblioteca não muda os objetos já inseridos (são sólidos comuns, D-104).

## D-109 — Inserir objeto paramétrico (hipóteses adotadas, 12/11/2026, N.4c2)

- A janela mostra os exemplos de fábrica e a biblioteca do escritório, que fica em
  `objetos-parametricos.estructo-parametricos.json` na pasta das bibliotecas (Preferências; sem pasta, na de
  recuperação), como os detalhes típicos. "Importar…" junta outra biblioteca à do escritório e grava na hora.
- Valores e ângulo se escolhem antes do clique; o clique (planta ou 3D) dá o ponto de inserção. No 3D, a cota do ponto
  clicado vira a base, no pavimento achado como na D-103.
- A biblioteca dentro do arquivo do projeto veio em 23/12/2026 (N.4e, D-105).

## D-108 — Varredura por cliques (hipóteses adotadas, 12/11/2026, N.4c1)

- Os pontos clicados são o caminho (dois ou mais, até o Enter), com a origem no primeiro, como a extrusão. A seção nasce
  com 20 × 20 cm, centrada no caminho e com a base no ponto clicado; muda no painel (u; v em cm). No 3D, o primeiro
  ponto dá o pavimento e a cota da base (D-103).
- Botão "Caminho" no grupo Perfis da aba Volumetria (o nome curto cabe no botão grande; a busca acha também
  "extrusão ao longo de caminho" e "varredura").

## D-107 — Varredura nos objetos paramétricos (hipóteses adotadas, 12/11/2026, N.4d)

- Parte de forma "Varredura": o caminho é uma lista de pares de expressões (x; y, locais da parte). A seção vem da
  seção padrão (retangular com chanfro, I, T, L) com a largura em u, centrada no caminho, e a altura em v, a partir de
  0 (a base do perfil fica na cota da parte); ou, com o perfil preenchido, dos pares u; v escritos, sem deslocar.
- O campo `caminho` só vale na varredura (outra forma com caminho é recusada, para não esconder erro de digitação).
  Arquivo de biblioteca de antes, sem o campo, abre igual.

## D-106 — Extrusão ao longo de caminho (hipóteses adotadas, 12/11/2026, N.2c)

- Tipo "Varredura": o caminho é uma polilinha aberta em planta (horizontal), no sistema local do objeto; a seção é um
  polígono no plano (u, v), com u à esquerda do sentido do caminho e v para cima a partir da cota da base. Caminho
  inclinado, curvo (arco) ou fechado fica para depois, se o Eng. Rodrigo pedir.
- Juntas em meia-esquadria (o corte no plano da bissetriz da dobra), como os perfis soldados e os rodapés; pontas
  retas (perpendiculares ao trecho). Dobra acima de 179° é recusada (a esquadria iria ao infinito), e também a seção
  larga demais para um trecho curto (as juntas se cruzariam) ou que faz a faixa de um trecho entrar na de outro
  (silhueta em planta que se cruza; regra conservadora, pela faixa inteira de u). Perto de 179° a ponta da esquadria
  fica longa (0,4 m do lado de fora a 178° vai a ~23 m); fica assim, sem limite proporcional, até o Eng. Rodrigo dizer.
- Espelhar troca o lado da seção (u → −u), para o sólido ser o espelho do original; escalar multiplica o caminho e a
  seção e mantém o ponto mais baixo da seção na mesma cota (como a revolução, D-101).
- Ainda sem comando de clique: o caminho se cria pelo comando de domínio (MCP) e se edita no painel; o clique na
  planta e no 3D entra junto com a tela dos paramétricos (N.4c), depois do P.1, que mexe na planta.

## D-84 — Medir no 3D com captura (hipóteses adotadas, 11/11/2026 22h45, J.21)

- Pedido (22h28): priorizar medidas ortogonais. Regra adotada para a distância:
  - 1º ponto num vértice: o 2º num vértice dá a distância livre; numa face, o pé da perpendicular sobre ela.
  - 1º ponto numa face: o 2º numa face dá a medida ao longo do eixo global (X, Y ou Z) mais próximo da normal dela,
    até o plano dela. "Nas três direções ortogonais" foi lido como os eixos globais do edifício.
  - Face com mais de 30° de todos os eixos (hipótese do limite): vale o pé da perpendicular.
  - O 2º ponto num vértice depois de uma face também mede livre até o vértice.
- "Ponto qualquer": Shift no clique (ou na prévia) mede até o ponto clicado, sem captura.
- Captura de vértice: o vértice do triângulo sob o mouse a até 10 px na tela (já existia). Arestas e pontos médios
  ficam para depois, se pedidos.
- Rótulo: "(perp.)" e "(eixo Z)" no lugar do "⟂", que a fonte do VTK não tem; rótulo sempre à frente do modelo.

## D-83 — Pilar Em L e Em U pelas abas (hipóteses adotadas, 11/11/2026 22h35, K.2e3)

- Decisão do Eng. Rodrigo (22h25): abas independentes. Em L: aba 1 ao longo do x local e aba 2 ao longo do y local,
  cada uma com comprimento total e espessura; "Canto do L" escolhe o canto da caixa em que elas se encontram. Em U:
  alma ao longo do x (embaixo, no y local mínimo) e as duas abas subindo nas pontas, cada uma com o seu comprimento
  (contando a alma) e a sua espessura. A abertura do U se gira pelo ângulo do pilar.
- b e h passam a ser a caixa envolvente (o painel continua mostrando); digitar b ou h no L/U muda o comprimento das
  abas (b: a do x ou a alma; h: as do y). A inserção (Centro, cantos) vale para a caixa, como no retangular.
- Ao escolher Em L ou Em U, as abas começam pela caixa b × h atual com espessura de 20 cm (ou menos, para caber);
  voltar a outra forma tira as abas.
- Seção: a do contorno (K.2c), com J pela soma dos retângulos (aproximação marcada, MODELO-ANALITICO 4.2).
- Perfil (metálico) continua com K2-SECAO até haver catálogo (K.2e5).

## D-82 — Juntas de dilatação: um edifício por corpo (DECIDIDA, 11/11/2026 22h12, K.2e2)

- Decisão do Eng. Rodrigo no cartão: cada corpo separado por junta é lançado como um edifício do projeto. Não há
  objeto de junta nem atribuição de elemento a corpo; cada edifício gera o seu pórtico e as suas grelhas, sem nó comum.
- Os campos `Edificio.corpos` e `Edificio.juntas` continuam no arquivo (compatibilidade); com mais de um corpo ou com
  junta, os geradores dão o aviso K2-CORPOS/K3-CORPOS apontando para esta regra. A tabela de corpos e juntas sai da
  aba Modelo dos Dados do edifício, salvo nos arquivos que já a usavam.
- Pendente para o G05/G08: somatórios, vento e estabilidade por corpo passam a ser por edifício; a abertura da junta
  (distância entre os edifícios) fica para a verificação de interferência quando houver.

## D-81 — Pilar circular (hipóteses adotadas, 11/11/2026 22h20, K.2e1)

- O diâmetro é o b do lance; o h fica guardado e não vale (o painel mostra "Dimensão b (Ø no circular)"). O centro é o
  do quadrado b × b pela inserção: com a inserção num canto, o círculo encosta nas duas retas do canto.
- Em planta, no 3D, nos encontros e no peso próprio o círculo é um polígono regular de 48 lados com a mesma área do
  círculo (raio um pouco maior que d/2, cerca de 0,14 %). Assim o volume e o peso próprio saem exatos; a diferença no
  contorno fica abaixo de 0,3 mm num pilar de 40 cm.
- No pórtico a seção é a do círculo, em fórmula fechada (A = π·d²/4, I = π·d⁴/64, J = π·d⁴/32), não a do polígono.
- A confirmar: se o TQS desenha o pilar circular com outra discretização (ou como círculo no DXF); na exportação DXF o
  pilar circular deve sair como CIRCLE (a fazer no G.13).

## D-80 — Fontes GOST e Romans como padrão (hipóteses adotadas, 11/11/2026 21h40)

- Pedidos de 21h22 (GOST como padrão) e 21h31 (Romans para as cotas). A padrão dos textos é a OpenGost Type A TT:
  das GOST com licença de distribuição (SIL OFL 1.1), é a única que tem os acentos do português; a Type B e a
  GOST 2.304 não têm Ç, Ã, Ô etc. e o Qt trocaria a fonte só nessas letras.
- As duas OpenGost vão com o programa, com o `OFL.txt` ao lado, e são registradas só no Qt (nada é instalado no
  Windows). A GOST 2.304 e a GOST type A (ASCON) dizem "All rights reserved": não vão no repositório nem no instalador;
  valem quando estão na pasta de fontes do usuário (Configurações) ou instaladas no Windows.
- Cotas em Romans: na tela, até a liberação do traço das SHX (D-78), a Romans aparece na TrueType parecida (D-75).
- Pasta de fontes do Eng. Rodrigo (docs\Fontes, fora do repositório): ficaram as SHX de uso corrente em desenho
  técnico (txt, monotxt, simplex, romans, romand, romanc, romant, complex, italic, isocp/isocp2/isocp3,
  isoct/isoct2/isoct3, technic, techbold e ltypeshp, que é das linhas) e as TrueType GOST; as outras 4405 SHX foram para
  a Lixeira do Windows (pedido de 21h23). A TechnicBold passou a apontar para `techbold.shx`, o nome do arquivo.

## D-79 — Origem compartilhada (hipóteses adotadas, 11/11/2026 21h20)

- Decisão do Eng. Rodrigo (20h58): coordenada interna + origem compartilhada. Os campos origem X/Y do Projeto (antes
  sem uso) passam a ser a origem compartilhada; entra a rotação (rad, anti-horária, X interno medido no X
  compartilhado; é a mesma convenção do IfcMapConversion do IFC4). O Norte continua separado (vento, insolação).
- Nível (Z) fora da transformação: é o nível absoluto de cada pavimento (Eng. Rodrigo, 20h53).
- A arquitetura quase sempre vem alinhada (20h57): o Ponto conhecido usa um ponto e a rotação digitada; o de dois
  pontos (`por_dois_pontos`) fica no domínio para quando for pedido.
- A alteração vai para o desfazer das configurações (como os Dados do projeto), não para o do modelo: não mexe em
  elemento nenhum. Com a barra de estado na compartilhada, o valor digitado também é lido nela: #x;y e x;y sem ponto
  base pela origem; @dx;dy, x;y a partir da base e o polar giram de −θ (revisor J.19c).
- Dois pontos com distâncias diferentes nos dois sistemas (erro de digitação ou de escala): avisar quando o
  `por_dois_pontos` for ligado à tela.

## D-77 — Copiar planta sem pilares (hipótese adotada, 11/11/2026 20h52)

- Pedido: "o copiar planta não vale para pilares". Leitura adotada: os pilares saem do Copiar planta (substitui a parte
  de pilares da D-74). O pilar continua pelas plantas em que nasce e morre, no editor. Outra leitura possível: a cópia
  de pilares não estava funcionando (antes só mudava o pilar que morria na planta). A confirmar com o Eng. Rodrigo; a
  remoção se desfaz com facilidade.
- Filtro rápido "Só cargas": hoje a carga é propriedade da laje e da viga, não objeto da planta; o botão fica pronto e
  passa a valer quando a carga lançada virar objeto selecionável.

## D-76 — Modos de captura no padrão do AutoCAD (hipóteses adotadas, 11/11/2026 19h22)

- Aquisição: o AutoCAD adquire a linha quando o cursor para sobre ela; aqui a linha fica adquirida assim que o cursor a
  toca (as quatro últimas), para Extensão, Paralelo e Interseção aparente.
- Interseção aparente (no AutoCAD, para objetos em planos diferentes do 3D): na planta 2D, o cruzamento das retas
  prolongadas de duas linhas que não se cruzam de verdade.
- Nó: os pontos de definição das cotas e as marcas de nível. Inserção: o ponto do pilar e o ponto dos textos, notas,
  títulos e símbolos. Centro geométrico: contornos de pilar, laje, abertura, hachura, retângulo e polígono (a viga não: o centroide
  da viga dobrada cai fora dela, perto do eixo, e tiraria do eixo a ponta da viga lançada); com
  o cursor perto do centroide em todos, e com o cursor sobre o contorno só nas formas desenhadas e hachuras (nos
  elementos estruturais isso roubaria o lançamento perto das bordas). Centro e Centro geométrico pela curva ou pelo
  contorno ficam depois da Tangente e do Mais próximo, e não acodem com o Ortogonal guiando.
- Disputa: entre os de ponto vence o mais perto do cursor; no empate, a ordem Extremidade, Interseção, Ponto médio,
  Centro, Quadrante, Nó, Inserção, Centro geométrico, Interseção aparente.
- Ligados de fábrica: os que o antigo "Ponto" cobria (Extremidade, Inserção, Centro, Quadrante, Nó), Centro
  geométrico (o centro do retângulo e do polígono, que antes vinha no "Ponto"), Interseção e No eixo. Raio de captura de 3 a 30 px (10 px de fábrica).

## D-75 — Fontes de CAD nos desenhos (hipótese adotada, 11/11/2026 20h19)

- As fontes Romans, Simplex, Romans_IV25, Technic e TechnicBold são fontes de traço (SHX) do AutoCAD e do TQS; não
  são TrueType e o Qt não as desenha. Na tela, cada uma usa uma TrueType parecida: Arial (Romans, Simplex, Technic),
  Arial Narrow (Romans_IV25, mais estreita) e Arial em negrito (TechnicBold). O nome escolhido fica gravado e será o
  arquivo SHX do estilo de texto na exportação (romans.shx, simplex.shx, romans_iv25.shx, technic.shx,
  technicbold.shx). Conferir com o Eng. Rodrigo o nome do arquivo da Romans_IV25 no TQS e se as SHX do escritório
  devem ser traçadas na tela (exige ler o arquivo SHX, que é formato do AutoCAD).
- A Arial Narrow vem com o Office, não com o Windows; sem ela, o Qt usa a fonte vizinha e a Romans_IV25 sai mais
  larga na tela (só na tela). A TechnicBold é sempre negrito (a caixa Negrito não a afina).

## D-74 — Pedidos de 11/11/2026, 19h14–19h49 (hipóteses adotadas)

- Copiar planta: "imediatamente acima" é a planta de cota maior mais próxima. Os pilares são do edifício, então
  copiar pilares quer dizer continuar na planta de cima os que morrem na atual, com a seção do último lance
  (SUBSTITUÍDO pela D-77: o Copiar planta não tem mais pilares). Furo de
  viga só vai junto com a viga dele. Nome repetido na planta de cima ganha um apóstrofo. Elemento que cairia sobre
  outro já existente é recusado pela consistência (a cópia inteira não entra), sem substituir nada em cima.
  Exceções de repetição (pavimento-tipo) não vão junto: a cópia leva a definição base do elemento. Cota amarrada a
  elemento que não vai junto, ou a pilar que não chega à planta de cima, sai solta no ponto em que o elemento está.
- Filtro de seleção: Pilares = pilar; Vigas = viga; Lajes = laje; Fundações = sapata, bloco e estaca; Cargas = cargas;
  Cotas e textos = desenhos da planta. Sapatas, blocos e estacas ainda não são lançados na planta: "Só fundações"
  não pega nada até a fase das fundações (a dica do botão avisa). Com algum filtro ligado, aberturas, bordos, eixos e furos ficam fora.
- Anotação nas fôrmas: conta como anotação o desenho da planta (texto, cota, linha, símbolo, hachura, legenda), o
  eixo de locação, as marcas de nível da laje e, nos elementos, só a posição do título e do texto do furo (na laje
  sem contorno o ponto do título é o que a faz existir, então é modelagem). Qualquer outra alteração é modelagem.
- Hachura: oito padrões (sólida, diagonal, diagonal invertida, cruzada, cruzada diagonal, horizontal, vertical,
  pontilhada), cor e transparência de 0 a 1; fica sob vigas, pilares e textos e não vira preto na plotagem.
- Filtros rápidos: o botão liga "só aquele tipo"; clicado de novo, volta a todos os tipos.

## D-73 — Pedidos da noite de 11/11/2026, 18h25–18h45 (hipóteses adotadas)

- Grupo de eixos: cada direção de uma malha de eixos é um grupo (a malha cria dois). Mover um eixo leva o grupo
  inteiro; eixo avulso e eixo de arquivo antigo não têm grupo e andam sozinhos. A cópia de um grupo forma um grupo
  novo. Os outros comandos (girar, espelhar, estender, grip) continuam valendo só para o que foi escolhido.
- Cadeia travada: a cota contínua tem o cadeado travado quando algum elo está amarrado a vértice. Mover um elo, ou o
  grip da linha dele, leva a linha de todos os elos; os pontos medidos ficam (estão presos aos vértices). Cadeia
  destravada: a cota escolhida anda inteira, sozinha.
- Ir para o Corte: a "elevação na posição do corte" é a vista 3D numa janela própria, com o edifício inteiro, em
  projeção ortogonal, de frente para o plano e recortada pela caixa de escopo do corte (a mesma região do Mostrar no
  3D). O desenho do corte em 2D (fôrmas) fica para a emissão de desenhos.
- Caixa de seleção nos desenhos: janela pega o desenho todo dentro (a união das partes visíveis); cruzamento pega o
  que tem um traço ou texto tocando a caixa. Os cortes continuam fora da caixa (escolhidos pelo clique).
- Brilho do título: vale para o título do pilar, da viga, da laje, da fundação, para a marca de nível da laje e para o
  texto do furo de viga. Sobre o título só aparece o pontilhado (o elemento não se pinta).
- Texto do furo: o deslocamento é medido do ponto automático (junto do vértice inferior direito do furo), que depende
  da escala da vista; o ângulo é absoluto. Girar ou espelhar a viga não gira o texto do furo.
- Título da planta: a escala é sempre a metade da altura do título (8 mm → 4 mm do pedido de 10/11).
- Caixa flutuante do texto: vale para texto, nota, título, texto com chamada e tag; o ângulo só para texto e nota.
- Viga entre pilares: a viga liga os pontos de inserção (x; y) dos dois pilares, com a seção e as opções da barra da
  viga (ou as lembradas). Shift e Ctrl somam à seleção em qualquer comando de seleção da planta.
- Seção lembrada: a janela de inserção abre só no primeiro lançamento do tipo na sessão (e quando não há seção do
  tipo no catálogo); depois a última seção se repete. Os botões Dados do pilar, da viga e da laje reabrem a janela.
- Propriedades flutuantes: dois cliques no elemento (ou no título) e o menu Propriedades tiram o painel da lateral
  para o centro da janela; o Aplicar vira OK, e o OK ou o Cancelar o devolvem à lateral. Pelo botão do painel ele
  continua abrindo onde está.

## D-72 — Parâmetros de visualização da planta (hipóteses adotadas, 11/11/2026 10h16)

- As abas Fundações, Pré-moldados, Cargas, 3D e BIM do TQS ficam para quando esses desenhos existirem na planta.
- Os parâmetros valem só na vista aberta (não mudam o modelo nem o esquema de plotagem); trocar o modo (Ctrl+P,
  Ctrl+Shift+V) volta aos itens do modo.
- Item ligado que o modo esconde aparece com a aparência (cor, linha, pena) da verificação, ou do modelador.
- Predefinido 1, Predefinido 2 e o padrão (Ler/Gravar padrão) ficam nas configurações do usuário, fora do projeto.
  A confirmar: se devem ir no edifício (template), como os estilos de anotação.
- **RESPONDIDA (11/11/2026 19h00, J.17):** títulos do Predefinido 1 e 2 editáveis (✎); "Gravar padrão" grava no programa;
  "Redefinir padrão do aplicativo" na Central de critérios apaga as preferências gravadas no programa e volta às de
  instalação (ficam os arquivos recentes e a posição da janela; os projetos não mudam).

## D-71 — Estilos de anotação (hipóteses adotadas, 11/11/2026 09h20)

- Tipos com estilo: tag, texto com chamada, nota e título da planta (os pedidos). Texto simples, nível, inclinação e
  nuvem podem entrar depois, pelo mesmo módulo.
- Os estilos ficam no edifício (vão no template). "Gravar como meu padrão" grava nas configurações do usuário; edifício
  novo sem template começa com esse padrão; com template, vale o do template.
- Cor vazia = a cor da layer (esquema de plotagem). O "Padrão" de cada tipo tem os valores que os comandos usavam até
  hoje e não pode ser excluído nem renomeado.
- O desenho guarda o nome do estilo e uma cópia dos valores. Mudar o estilo muda os desenhos dele (um Ctrl+Z do
  modelo); mudar um valor do desenho pelo painel não o solta do estilo, e a próxima mudança do estilo volta a valer.
- Renomear um estilo leva o nome novo aos desenhos dele; excluir solta os desenhos (ficam com os valores que tinham).
  Carregar um template nos Dados do edifício troca esquema, DWG e estilos pelos do template. O Ctrl+Z do modelo volta
  os desenhos; o do estilo fica na pilha das configurações. Pendentes: escolher o estilo de um desenho já existente
  pelo painel e a cor por desenho no painel.
