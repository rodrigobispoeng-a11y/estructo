# Progresso do Estructo

Diário das iterações, mais recente no topo. Cada entrada: data, item, o que mudou, testes,
pendências. Itens `[validação]` terminam com `AGUARDA VALIDAÇÃO: ...`; a resposta do Eng. Rodrigo
é registrada logo acima, com data, como `VALIDADO por Eng. Rodrigo em <data>: <decisão>`.

---

## 12/11/2026 — P.6a Cores e hachuras do detalhe da sapata (pedidos do Eng. Rodrigo, 16h08)

- Pilar em planta cheio de cinza (`#808080`, opaco; cor 8 no DXF do SapataCalc), na sapata e na viga alavanca; o DXF
  exportado leva a cor própria da hachura (`dxf_documento`).
- Concreto magro em linhas a 45° a cada 1,2 mm de papel, como linhas de verdade (iguais na tela e no DXF; 84 linhas no
  S1 de referência, como o arquivo do app), em vez da hachura de padrão da tela.
- Impressão (Ctrl+P, esquema de plotagem padrão): os níveis das barras (211, 220, 239) saem em azul `#0000FF`
  (SAP-ARMADURA é cor 5 no DXF de referência). As camadas do DXF seguem com a cor do número do nível (D-136); o
  refinamento das penas fica para o F.5, como o Eng. Rodrigo indicou ("vamos refinando").
- S8 de referência (16h20): só a barra sai em azul; a linha de distribuição e os textos do ferro saem na pena das
  cotas (nível 221, preto) na impressão (`documento_vista`), as barras cortadas (224) em preto, e as cotas do croqui
  passaram ao nível 221.
- Teste: `test_pilar_cinza_magro_em_linhas_e_ferro_azul_na_impressao`. Capturas `docs/capturas/P.6a-cores-impressao-antes.png`
  e `-depois.png`.

---

## 12/11/2026 — P.6a Formato da família no detalhe da sapata (pedido do Eng. Rodrigo)

- Pedido do Eng. Rodrigo (12/11/2026, com o DXF `armadura-S1.dxf` do SapataCalc): o detalhe de armadura da sapata não
  saía igual ao da referência. Comparação: quantidades, comprimentos, espaçamentos, trechos e coordenadas já eram iguais
  (N1 31 C/9,5 C=276, N2 19 C/10,5 C=374, resumo 157 m e 151 kgf); a diferença era só de formato.
- Corrigido (opção «formato da família» da D-149, ligada na aplicação de sapata e de viga alavanca):
  - faixa de distribuição com setas abertas e traços nas pontas e o texto «31 N1 C/9,5» do lado de fora;
  - chamada completa da barra no croqui («31 N1 ø 12,5 C/9,5 C=276») e vírgula decimal;
  - ponto cheio na chamada da planta;
  - título «S1» a 4,8 mm com «(ESCALA 1:50)», títulos de corte a 2,8 mm e letras de corte a 2,4 mm;
  - tabela de ferros no modelo do app (cabeçalho de três linhas com COMPRIMENTO UNIT/TOTAL e unidades, linha do
    elemento, números à direita) e resumo de aço («RESUMO DE AÇO», linha de unidades, «Peso Total 50A = 151 kgf»
    dentro da grade, sem linha de perdas), com as medidas do DXF de referência;
  - nota «Aço CA 50».
  - `ferro_desenho` (`formato`), `relacao_ferros` (`TabelaFerros.formato`, `desenho_tabela_familia`,
    `desenho_resumo_familia`), `sapata_desenho`, `alavanca_desenho`, `dxf_documento` e a vista 2D. O formato do
    Estructo continua o padrão dos outros desenhos.
- Diferenças que ficam (D-157): a fonte (Arial no app, Romans no Estructo) e a nota «Envoltória das combinações de
  cálculo», que depende do cálculo da sapata (o Estructo ainda não dimensiona).
- Testes: `test_formato_da_familia_como_o_dxf_de_referencia` e `test_tabelas_no_formato_da_familia` (oráculo: o DXF
  de referência, sapata 200×300, h 90/50, ø 12,5) e os textos novos nos testes da sapata e da viga alavanca.
- Capturas: `docs/capturas/P.6a-formato-familia-antes.png`, `-depois.png` e `-referencia.png`.
- Pendências (revisão): o DXF reaberto traz as tabelas no formato da família mas os ferros no do Estructo (o formato
  do documento não vai no XDATA); documento de sapata gravado antes desta mudança abre no formato do Estructo até o
  primeiro campo alterado.

---

## 12/11/2026 — P.6a4d2c Viga alavanca: janela e ribbon

- `estructo_ui/janelas/alavanca.py`: `JanelaAlavanca`, como a da sapata: geometria (cm), pilares P1 e P2, aço, fck,
  escala (1:25 ou 1:50), arranjo da viga (ø, barras do topo e do fundo, pele, costura, estribos dos dois trechos com
  os ramos), da sapata de divisa (principal e distribuição) e a sapata do P2 opcional (B, L, h, malhas; o pilar dela é
  sempre o P2 da viga, centrado). Cada campo refaz pelo `alavanca_desenho.refazer`, com desfazer; dado inválido não
  muda o desenho. Abrir, salvar, exportar DXF. Ribbon: Armaduras › Editor › Aplicações › Viga alavanca, com a dica.
- Testes: 6 em `tests/test_janela_alavanca.py`. Captura `docs/capturas/P.6a4d2c-janela-alavanca.png`.
- Pendente: P.6a5 [validação] (aguarda a D-149, a D-155 e a D-156).

## 12/11/2026 — P.6a4d2b Viga alavanca: documento de desenho

- `estructo/aplicacoes/alavanca_desenho.py`: documento "armadura_fundacao" no arranjo do SapataCalc
  `desenho_alavanca`: planta de forma (divisa hachurada, sapatas, pilares, viga, cotas, as faixas da principal e da
  distribuição da sapata de divisa) com o CORTE B-B (pelo P1) à direita e os croquis da sapata de divisa embaixo dele;
  corte longitudinal (barras, estribos, zonas de estribos cotadas, marcas A e B, z) com os croquis das longitudinais
  alinhados em x = c; CORTE A-A com as chamadas e os croquis do estribo e do grampo (`tipos_ferro`); a sapata do P2
  (`sapata_desenho`) embaixo, sem as tabelas dela; tabela e resumo consolidados e notas. `alavanca.para_dict/de_dict`,
  `validar_aplicacao`, `novo` e `refazer` (comando com desfazer, como a sapata).
- D-156 (hipótese): um documento numa escala (1:25), sapata do P2 numerada depois da viga.
- Testes: 12 em `tests/test_aplicacao_alavanca_desenho.py` (tabela 560/458/420/189/280/130 e S2 190/188 à mão,
  faixas, níveis das barras, corte longitudinal, arranjo sem sobreposição, notas, cortes únicos, pilar da S2, S2 que
  invade a S1, gravação e
  refazer/desfazer, cotas legíveis). Captura `docs/capturas/P.6a4d2b-viga-alavanca.png`.
- Revisão (1ª rodada, reprovada): a sapata do P2 repetia os títulos CORTE A-A e B-B e as marcas da viga; agora os
  cortes dela são C-C e D-D (`sapata_desenho.documento(letras=...)`). O pilar da sapata do P2 diferente do P2 da viga
  (nome ou lados) é recusado. Testes novos para os dois. 2ª rodada: o P2 fora do centro da S2 também é recusado
  (a planta e o corte longitudinal desenham a S2 centrada no P2, como o SapataCalc).
- Pendente: P.6a4d2c (janela e ribbon).

## 12/11/2026 — P.6a4d2a Viga alavanca: posições

- `estructo/aplicacoes/alavanca.py`: `AlavancaDados` (geometria da sapata de divisa com viga alavanca, como o
  SapataCalc `alavanca`, e o arranjo do dimensionamento), `validar`, `detalhar` → posições na ordem do SapataCalc:
  topo (pernas hv − 2c), fundo (gancho a 90°, perna max(8ø + D/2 + ø; 10ø) ≤ hv − 2c), pele (as duas faces),
  costura (0,4·As, de c até B1 + ℓb em má aderência, `concreto.ancoragem.lb`), estribos fechados dos dois trechos
  (⌈L1/s1⌉ + 1 redistribuídos em [c, B1] e ⌈L2/s2⌉ além), grampos dos ramos além de dois, principal ∥ A1 (pernas
  h0 − 2c na inclinada) e distribuição ∥ B1 da sapata 1. Avisos de barra acima de 12 m.
- Testes: 6 em `tests/test_aplicacao_alavanca.py` com oráculos à mão (C 560/458/198/88/280/130, costura 189 com
  ℓb = 53,81 cm, zonas 15 + 15, validação).
- Revisão (1ª rodada, reprovada): espaçamento de estribo minúsculo vindo de arquivo esgotava a memória; agora s ≤ ø
  do estribo é recusado (limite físico: eles se tocam; o mínimo de norma fica com o dimensionamento). Avisos para
  viga sem barras longitudinais e distribuição sem principal. Anotado: η1 = 1,00 do CA-60 em `ancoragem` é o lado
  conservador (ℓb maior) se a costura em CA-60 for usada.
- Pendente: P.6a4d2b (documento de desenho) e P.6a4d2c (janela).

## 12/11/2026 — P.6a4d1 Estribos da sapata

- `sapata.Estribos(ø, s, pares)`: a malha única de estribos (punção e cortante juntos) com os pares de ramos dados
  pelo dimensionamento, como o SapataCalc (`design.malha_transversal`, `armacao._estribos`). Uma `PosicaoEstribo`
  depois das de flexão: b = s + ø; h = altura − 2c no ponto (na trapezoidal a menor dos dois ramos, de 5 em 5 cm para
  baixo, com `sapata.espessura`); gancho a 135° (ponta max(5ø; 5 cm) + arco no eixo com o pino da Tabela 9.2,
  `gancho_estribo_cm`); C = 2(b + h) + 2 ganchos (médio na altura variável); massa estribo a estribo. Validação:
  bitola nominal com pino, ramos a s em x ou em y, face no cobrimento, sem ramo repetido. Gravação em
  `"estribos": [ø, s, [[x0, y0, x1, y1], ...]]`. `plataforma` passou para o domínio.
- Desenho: na planta, o traço de cada estribo com os pontos dos ramos e a chamada curta junto ao mais afastado; nos
  cortes, o estribo no plano inteiro e o ramo do que é atravessado; croqui do estribo (o `Ferro` com os ganchos da
  ferramenta Estribo) com b, h (faixa na trapezoidal) e os ganchos. Janela: mantém os estribos do arquivo.
- D-155 (hipótese): a tabela usa o comprimento do editor (153 cm no exemplo) e o domínio o do SapataCalc (150 cm).
- Testes: 3 em `test_aplicacao_sapata.py` (b 16, h 50, gancho 9 = 5 + 0,375π × 3,2, C 150; trapezoidal: alturas
  35 e 40, C médio 125; validação e gravação), 1 em `test_aplicacao_sapata_desenho.py` (traços, retângulos 0,158 ×
  0,50 nos dois cortes, ramo atravessado, ferro e tabela) e 1 em `test_janela_sapata.py`.
- Captura: `docs/capturas/P.6a4d1-sapata-estribos.png`.
- Revisão (1ª rodada, reprovada): perto da borda da trapezoidal a altura do estribo, de 5 em 5 cm para baixo, caía a
  zero e passava na validação (o desenho quebrava). Agora é recusada com a mensagem do estribo; teste com h0 = 0,12.
  Anotado: o SapataCalc aceita estribo de 5 cm que não passa das camadas inferiores (não conferido aqui também).
  Aprovada na 2ª rodada.
- Pendente: P.6a4d2 (viga alavanca).

## 12/11/2026 — P.6a4c Malha fora das faixas e malha no topo plano da plataforma

- `sapata.Malha` ganha `coordenadas` (posições dadas pelo dimensionamento, m: a malha mínima da associada só fora
  das faixas, SapataCalc E10), `trecho` (faixa de distribuição) e `vao` (comprimento da barra) da plataforma da
  trapezoidal, como o SapataCalc: com `trecho` a malha superior da trapezoidal é detalhada (sem o aviso); com `vao`
  a barra fica só no vão, centrada nele (`Posicao.centro`), perna pela altura h. Validação: uma posição por barra,
  face dentro do cobrimento, trecho e vão crescentes dentro da base. Gravação: `[ø, n, s]` como antes ou
  `[ø, n, s, {coordenadas, trecho, vao}]`.
- Desenho: a barra da planta e o U do corte saem do centro da barra; a perna da barra da plataforma no corte vai até
  h − c.
- Janela: os campos da malha mantêm trecho, vão e posições que vieram do arquivo (as posições só enquanto n não
  muda).
- Editor (`ferro_desenho.representacao`): trechos que diferem menos de um ø empatam e a chamada vai no do meio (no
  U de reta igual à perna ela ficava em pé na perna).
- Testes: 3 em `test_aplicacao_sapata.py` (posições dadas: C = 290, −60 a 60 cm, validação pela face 1,94375 m;
  plataforma: −134,5 a 150,5 cm, reta 70, perna 50, C = 170, centro 10 cm; gravação), 2 em
  `test_aplicacao_sapata_desenho.py` (barra de −0,25 a 0,45 m; chamada deitada) e 1 em `test_janela_sapata.py`.
- Revisão (1ª rodada, reprovada): n barras a s podiam passar do trecho e da base sem erro (furo que vinha do P.6a1
  na malha da base inteira, sem a outra malha para redistribuir). Agora `validar` confere a face da última barra
  no cobrimento, com as mesmas coordenadas do detalhamento; teste com oráculo (trecho de 100 cm: 6 barras a 15
  cabem, 7 não; L = 4,00, s = 13: 30 cabem, 31 não). 2ª rodada: a conta é a do arranjo, sem a folga das dobras
  (com ela a redistribuição acomodava barras a mais e o "C/13" ficava falso); o teste cobre as duas malhas.
  Consequência na janela: diminuir a base com um arranjo que não cabe nela é recusado com a mensagem; ajustar
  barras ou espaçamento antes (dois testes de desenho passaram a usar o arranjo que cabe na base deles).
- Captura: `docs/capturas/P.6a4c-sapata-associada-trapezoidal.png`.
- Revisão aprovada na 3ª rodada. Menores anotados: o corte desenha a malha com trecho mesmo fora dele (o SapataCalc
  faz igual); o trecho é conferido contra a base, não contra a plataforma (confia no dimensionamento).
- Pendente: P.6a4d (estribos e viga alavanca); posições e trecho ainda sem campo próprio na janela (vêm do
  arquivo, isto é, do dimensionamento da sapata quando ele entrar no Estructo).

## 12/11/2026 — S.3c-3: molas G7 na fundação

- No .GRE da Fundação (pasta privada), os 12 pilares têm Z = E·A/1,0 e giros com Σ = 1/1,0: lance fictício de 1,0 m
  abaixo, sem o de cima, embora o pilar suba 2,8 m e comece 0,45 m abaixo (no bloco). `grelha.lances` devolve esse lance
  na planta em que o pilar nasce (primeiro lance começando nela ou atravessando-a), com aviso K3-G7-FUNDACAO.
- Revisão: 1ª rodada reprovou o vazamento da regra para o G11 e para pilar nascendo em planta elevada; agora só G7 e só
  na planta mais baixa do edifício, os outros casos bloqueiam.
- Testes (`test_mola_g7_fundacao_s3c3.py`, 4): pilar 20 × 40 nascendo na Fundação com viga em X e com viga em Y e bloco
  0,45 m abaixo (molas à mão com L = 1,0); pilar nascendo no Tipo e G11 na Fundação continuam bloqueando.
- Mod-Padrão: as quatro grelhas (Fundação, Tipo, Cobertura, Reserv) resolvem com os critérios padrão. Cobertura
  comparada por pilar na pasta privada (totais a 1 % no PP e 6 % acima em permanente e acidental; o P2, onde o TQS liga
  a laje ao centro do pilar por barras rígidas, fica abaixo). Fundação: as cargas ainda divergem (somatório do K.7c),
  sem comparação por pilar.

## 12/11/2026 — S.3c-2: mola G7 de viga inclinada (V5 curva da Cobertura)

- No .GRE da Cobertura (pasta privada), as molas das pontas da V5 a 5° e 175° do lado maior de um pilar 35 × 14 são as
  da viga alinhada divididas por cos⁴ φ (giro em torno da viga) e cos³ φ (flexão), com Z igual: dimensões do pilar
  divididas por cos φ. `grelha._mola_g7_inclinada` aplica isso em pilar retangular enquanto as cordas pelo centroide
  saem pelos lados opostos; fora disso continua sem regra (K3-G7-INCLINADA). As duas molas da V5 conferem com o .GRE.
- Revisão aprovada; aviso K3-G7-EXTRAPOLADA acima de 6° (medido só a 5°).
- Testes (`test_mola_g7_inclinada_s3c2.py`, 3, com o aviso a 32°): viga a 5° num pilar 20 × 40 com a conta à mão nos eixos globais e a
  razão 1/cos⁴ φ; a grelha resolve com o peso da viga nas reações. Os testes de bloqueio passaram a usar a viga a 32°
  num pilar 20 × 40 (corda saindo pelo lado vizinho, fora da regra).
- Mod-Padrão: Tipo, Cobertura e Reserv resolvem; falta a Fundação (lance fictício de 1,0 m abaixo no .GRE).

## 12/11/2026 — S.3c-1: mola G11 ligado pela fórmula medida no Mod-Padrão

- Nos .GRE da Cobertura e do Tipo (pasta privada), o apoio G11 é uma barra RIGID da face a um nó dentro do pilar, com
  a mola de um pilar fictício da largura da barra de laje; cinco apoios diferentes batem a quatro algarismos com a
  fórmula da D-186 (Σ = 2/L do lance de baixo com o pilar continuando, 1/L no topo; divisores G11 de 4 na rotação e 4
  em Z).
- `grelha.molas_g11`: depois de montada a malha, cada apoio G11 recebe os coeficientes, com o braço rígido da face ao
  meio levado ao nó da face (termos UZ–RX e UZ–RY acoplados); a linha que atravessa o pilar vira uma mola só e um elo
  rígido entre as faces, como o nó único do .GRE. Barra fora de X e Y, pilar sem lance abaixo, seção que varia ou nó sem
  uma barra entrando: sem fórmula, aviso, o solver bloqueia.
- Testes (`test_mola_g11_s3c.py`, 4): canto de laje lisa com a conta à mão (matriz 3 × 3 com o braço, topo do pilar),
  pilar que continua (Σ = 2/L do lance de baixo), linha que
  atravessa o pilar interno (2 apoios, 2 elos, largura 0,175 à mão), laje lisa com critérios padrão resolvendo com
  equilíbrio (29,88 kN). Revisão: 1ª rodada reprovou o Σ no topo do pilar (o .GRE usa 1/L ali), corrigido. Testes que esperavam 4 apoios no pilar interno passaram a 2 com elo (o que o .GRE mostra), e os
  de bloqueio passaram a usar a viga inclinada (a laje lisa resolve agora).
- Mod-Padrão: Tipo e Reserv resolvem; bloqueiam ainda a V5 curva da Cobertura (2 molas G7) e a Fundação (24 molas G7 sem
  lance abaixo; o .GRE usa um lance fictício de 1,0 m, regra a confirmar). Reserv comparado por pilar com o .Lst na pasta
  privada (S3c-reserv.md): a divisão entre os pilares bate a 0,02 tf; o total do TQS é 1,9 % maior em permanente e acidental.

## 12/11/2026 — S.2b2b-4: molas G7 pela fórmula medida no Mod-Padrão

- Conferi nos .GRE do Mod-Padrão (pasta privada) a fórmula levantada pela thread dos roteiros CT-D: 35×14 e 40×19,
  com e sem lance acima, giros e Z batem com o .GRE.
- Contrato (esquema 4): `MolaLigacao.coeficientes` (rigidez = E do material × coeficiente, por par de GL globais) e
  `material_id`. Grelha: G7 com a fórmula (D-183), Z também como mola; nó da laje no centroide com o G11 desligado com
  os giros do pilar inteiro. Viga fora de X e Y fica sem fórmula (aviso K3-G7-INCLINADA, o solver bloqueia).
- Núcleo: `Problema.molas_acopladas` (termos fora da diagonal da mola do nó, simétricos), com reação −K·u.
- Adaptador: a regra com coeficientes vira mola com o E do material e aviso S2-MOLA-MEDIDA; sem coeficientes segue
  bloqueando (G11 ligado, P1).
- Testes (`test_mola_g7_s2b2b4.py`, 7): molas à mão para pilar 20 × 40 nas duas direções, soma dos lances de baixo e
  de cima, LEPMOL e REDMOL dos critérios, grelha padrão resolvendo com equilíbrio e R = −k·u, centroide com G11
  desligado, viga inclinada bloqueia, mola acoplada no núcleo (θ = K⁻¹·M). Testes de geometria da grelha que diziam
  "UZ preso" e "centroide sem mola" passaram a dizer o que o .GRE do TQS mostra (sem mudar oráculo de cálculo).
- Mod-Padrão: as vigas importadas do LDF têm desvio de ~1e-6 rad (arredondamento), que o TQS grava a 0° ou 90°; a
  fórmula vale até |cos·sen| ≤ 1e-4 (INCLINACAO_TOLERADA). Com isso, no Mod-Padrão só bloqueiam a V5 curva da
  Cobertura, o G11 ligado e a Fundação (pilar sem lance abaixo).

## 12/11/2026 — S.2b2b-3: seção com produto de inércia no pórtico

- `solver/snapshot.py`: barra com Iyz ≠ 0 (pilar em L, U ou poligonal assimétrico) entra no núcleo nos eixos
  principais (θ por tan 2θ = −2Iyz/(Iy − Iz), Iy1 e Iz1 pela transformação; Gere e Goodno, 12.8 e 12.9); os esforços
  voltam aos eixos locais da barra, que são os do resultado (`eixos`). Bloqueia (S2-SECAO-IYZ) só se a liberação não
  for igual em y e z, ou se os modificadores de Iy e Iz diferirem (não se giram). A grelha segue com a flexão restrita.
- Testes (`test_solver_iyz.py`, 6): círculo de Mohr; balanço com carga uniforme pela flexão assimétrica (Boresi e
  Schmidt, cap. 7: [v, w] = qL⁴/(8ED)·[Iy, −Iyz]) com os dois sinais de Iyz; momentos da base pela estática nos eixos
  locais; Iyz nulo igual ao anterior; liberação só em y bloqueia; pilar em L do gerador resolve.
- Revisão: a viga T de borda (Iyz ≠ 0, D-53) segue bloqueando, porque girá-la daria flecha lateral sob carga vertical,
  que o TQS não mostra; conferir no CT-C. Testes de bloqueio por modificadores diferentes e por viga T.

## 12/11/2026 — M.2a, servidor MCP sem tela (ADR-0008)

- `estructo/aplicacao/catalogo.py`: catálogo de comandos (nome estável, função, nível Leitura ou Modelagem, unidades da
  borda, se desfaz, chave do pavimento). Leitura: `listar_edificios`, `listar_pavimentos`, `listar_elementos`,
  `ler_elemento`, `consistencia`. Modelagem (planejadores): `mover`, `copiar`, `girar`, `apagar`, `criar_volumetria`,
  `alterar_volumetria`, `apagar_volumetria`. Unidades fixas do perfil TQS (D-163): m, cm, graus; conversão só ali.
- `estructo/mcp/sessao.py`: níveis Leitura, Proposta (padrão) e Execução; a proposta é conferida numa cópia do projeto
  (mesmo crivo do `Historico`) e fica à espera do aceite do engenheiro; proposta obsoleta recusada (D-162); rótulo
  "IA: <descrição>" e origem "IA: <cliente>" no `Historico` (`Historico.origem`); desfazer da IA só da própria ação.
- `Projeto.registro_ia` (D-160): uma linha por pedido de modelagem, aceite ou recusa (data, cliente, nível,
  ferramenta, parâmetros na unidade da borda, resultado, ids, revisão), gravada no arquivo do projeto. Consultas não
  geram linha.
- `estructo/mcp/servidor.py` e `python -m estructo.mcp --projeto x.estr --nivel ...`: uma ferramenta por comando, esquema
  com a unidade de cada parâmetro, recurso `estructo://catalogo`, `listar_propostas`, `nivel_da_sessao`, `desfazer` e,
  só sem tela, `salvar_como` (arquivo novo, nível Execução; o arquivo aberto nunca é gravado por cima).
- Dependência nova: `mcp` 2.3.0 (MIT) e as dependências dele, todas permissivas (LICENCAS.md; NOTICE das Apache-2.0
  no instalador).
- Chave do desfazer por pavimento no formato da tela, (edifício, pavimento): a do parâmetro `pavimento_id` ou o
  pavimento comum dos elementos; diferença vazia volta "sem mudança". Sem tela o nível padrão é Leitura (não há quem
  aceite proposta).
- Testes: `tests/test_mcp_m2a.py` (28): para cada ferramenta de modelagem, recusa no nível Leitura, Proposta sem mexer
  no modelo, aceite com rótulo, origem e chave, desfazer e proposta obsoleta; esquema e unidades; recusa do planejador e
  do `Historico` sem mudar nada; graus na borda (90°, 45° = π/4, 270° = 3π/2, pilar a 30°, oráculos à mão); registro no
  arquivo; `salvar_como`; ida e volta por stdio. Revisor: reprovado na 1.ª rodada por faltar teste por ferramenta
  (ADR-0008, 7), corrigido.
- Pendências: M.2b (borda Qt, painel de propostas, capturas) e M.2c (catálogo maior). O ROADMAP divide o M.2 nesses três.

## 12/11/2026 — Escada: respostas do Eng. Rodrigo às dúvidas da D-116 (14h58–15h01)

- Plissada com espessura mínima de 12 cm (erro abaixo disso, `ESPESSURA_MINIMA_PLISSADA`).
- Espinha de peixe com degraus maciços: cada degrau é um bloco cheio de espelho × piso × largura sobre a viga (volume
  e × L × b mais a viga; 3D com o bloco e a viga logo abaixo). O balanço continua com a placa de espessura h.
- Conforto pela fórmula de Blondel, 2e + p no degrau acabado, aviso fora de 63 a 65 cm (NBR 9050, cartão de 15h01).
- Testes: `tests/test_escada_k9b5.py` (volume maciço à mão, 12 cm, Blondel); dois testes antigos passam a esperar o aviso
  de Blondel nos seus casos (65,3 e 60,0 cm), sem mudar oráculo. Captura `docs/capturas/K9b5b-plissada-e-espinha-3d.png`.
- Pendências: faixa de Blondel por projeto. Respondido às 15h41: a viga da espinha de peixe fica fora do pórtico e o
  degrau do balanço segue como placa (D-116 fechada, sem mudança de código).

## 12/11/2026 — M.1 aceito

- VALIDADO por Eng. Rodrigo em 12/11/2026: "aprovo o ADR 008". ADR-0008 passa a Aceito; as D-160 a D-163 ficam
  respondidas pelas hipóteses do ADR (registro no arquivo do projeto, ações fora do domínio fora do MCP, proposta
  obsoleta recusada, unidades fixas do perfil TQS). Próximo da Fase M: M.2.

## 12/11/2026 — Q.2b1, bloco sobre estacas no modelo

- `elementos.BlocoEstacas` na planta (`Pavimento.blocos`): origem, ângulo, contorno local, altura, desnível do topo,
  embutimento, estacas do contrato (`contrato.Estaca`, sem cópia de campos), ids dos pilares e materiais (vazio = os do
  edifício). Arquivo, ids no projeto, revisões, template, cópia de edifício e as listas da janela principal.
- `modelo/blocos.py`: planta ↔ local, contorno e estacas na planta, `pilares_no_bloco`, `para_contrato` e
  `validar_bloco` (geometria, estacas, materiais, pilares existentes que nascem na planta e dentro do bloco; pilar em
  dois blocos e nome repetido na planta).
- Comandos: criar, mover, girar, espelhar (local espelhado em v, azimute −β), apagar; apagar um pilar do bloco recusa ou,
  propagando, tira o pilar do bloco. 3D: prisma do bloco e estacas verticais.
- Testes: `tests/test_bloco_q2b1.py` (caso à mão no cabeçalho). Hipóteses na D-216.
- Revisão: copiar e espelhar com cópia levavam a ligação com o pilar do original (erro "pilar já ligado a outro bloco");
  agora a cópia só leva os pilares copiados junto, com os ids novos (testes acrescentados).
- Pendências: Q.2b2 (tela, lançamento sob pilares, "selecionar semelhantes", captura); estaca inclinada no 3D; cor
  própria do bloco e da estaca no estilo 3D (hoje a da viga).

## 12/11/2026 — Q.5f: nós (CCC, CCT, CTT) e ancoragem

- `estructo/concreto/ancoragem.py`: fctd, fbd, ℓb e ℓb,nec (NBR 6118:2023, 8.2.5, 9.3.2.1, 9.4.2.4, 9.4.2.5; η1 da
  tabela 8.2 da 2023, CA-60 com 1,00). Serve a toda a família (vigas, pilares, sapatas).
- `estructo/fundacoes/blocos/nos.py`: classe de cada nó pela contagem de tirantes (D-240), tensão do nó (contato e
  bielas) contra fcd1/fcd2/fcd3 (22.3.2) e ancoragem dos tirantes a partir da face interna da estaca (22.7.4.1.1),
  do arranque do pilar e da suspensão da estaca tracionada. A checagem fixa de fcd1/fcd3 que estava em
  `bielas.resolver` saiu: a verificação pela classe do nó é esta.
- Visualizador: aba "Nós e ancoragem" e os avisos dela; captura `docs/capturas/Q.5f-nos-e-ancoragem.png`.
- Testes (oráculos à mão): `test_ancoragem.py` (fck 25, φ 20: ℓb = 753,4 mm, ℓb,nec = 452,0 com As,calc/As,ef = 0,6),
  `test_blocos_nos.py` (bloco de Blévot de 4 estacas: nó do pilar CCC com σ = 23 062 kPa e taxa 1,688; nó da estaca
  CTT com taxa 0,7613; ancoragem 0,7534/0,65; arranque e suspensão do bloco de 2 estacas).
- Ângulos: a faixa 0,57 ≤ tg θ ≤ 2 (22.3.1) continua verificada na montagem da treliça (avisos) e a de 45° a 55° no B1;
  o Q.5f não trouxe código novo para isso. B1 usa fcd3 junto à estaca e B3 usa fcd2 no nó com dois tirantes (D-240):
  na comparação de métodos, os limites diferem.
- Revisor: APROVADO; da lista fina entraram o aviso das barras sem ancoragem verificada (superior e entre arranques,
  Q.6), o tratamento da direção sem face, mm → m por `unidades`, o arredondamento do oráculo (267,0) e a tela que não
  cai com erro da verificação. Ficam: constantes γc/γs numa fonte única e docstring do B1.


## 12/11/2026 — S.2b2b-2: vínculo do pilar como modelo do apoio na grelha

- `grelha.py`: o `Pilar.vinculo`, lido na planta de referência, escolhe o apoio do pilar na grelha (print do TQS,
  aba Grelha/Pavimento): "Conforme critérios" segue G7/G11; articulado contínuo (nó no centroide, só UZ),
  articulado independente (um apoio só UZ por viga, laje na face), elástico contínuo (centroide com as molas do pilar
  em UZ, RX e RY). Elástico independente (D-185) e folga (não linear) bloqueiam com erro.
- Com o pilar fora do "conforme critérios", a grelha resolve mesmo com G7/G11 ligados nos critérios.
- Testes (`test_grelha_apoio_pilar_s2b2b.py`, 6): equilíbrio pela conta à mão (26,22 + 30,50 kN), lei da mola
  R = −k·u em UZ, RX e RY, limite mola rígida = articulado, articulado contínuo = critérios desligados, bloqueios.
- Pendências (D-185): repartição da mola no elástico independente e se a base do pórtico deve deixar de ler o vínculo.


## 12/11/2026 — P.6a4a e P.6a4b Sapata associada: faixas sob os pilares e formulário com vários pilares

- P.6a4a: `sapata.FaixaPilar(eixo, ø, n, s)` e `SapataDados.faixas` por pilar. Cada faixa vira uma posição depois
  das malhas inferiores (N3, N4… na ordem dos pilares), barras paralelas ao eixo escolhido, centradas no pilar
  (centro da caixa, D-154), perna da 2ª camada sobre a malha inferior; validação (pilar existe, eixo, bitola
  nominal, barras dentro do cobrimento, números), gravação no arquivo. Desenho: representativa na barra da ponta,
  cota da malha com a faixa, corte só mostra a faixa que ele cruza.
- P.6a4b: a janela da sapata troca o pilar único por uma grade "Pilares e faixas sob os pilares" (nome, bx, by, x,
  y, faixa ∥ sem/x/y, ø, barras, s, apagar) e o botão "Novo pilar". O pilar não retangular aberto do arquivo fica
  com o contorno enquanto a caixa dos campos não mudar. O comando dos próprios campos não refaz a grade (o campo em
  edição não some); desfazer e refazer sim. A lista de bitolas é refeita sem disparar o campo.
- Testes: 2 em `test_aplicacao_sapata.py` (N3 sob P1: [49, 190, 49], C = 288, coordenadas −140 a −100, rótulo
  "5 N3 φ 16 C/10 C=288"; validações), 1 em `test_aplicacao_sapata_desenho.py` (tabela 5 × 288, pontos 30 + 15 +
  10) e 2 em `test_janela_sapata.py` (novo pilar, faixa e apagar; contorno poligonal).
- Capturas: `docs/capturas/P.6a4-janela-sapata-associada.png` e `docs/capturas/P.6a4-sapata-associada-desenho.png`.
- Revisão (1ª rodada, reprovada): nomes de pilar repetidos davam a faixa sob os dois (agora recusados); arquivo com
  `faixas`, `malhas` ou `pilares` no formato errado quebrava a abertura (agora recusado com mensagem); a conferência do
  cobrimento passou a usar a face da barra (eixo + ø/2).
- Pendente: P.6a4c (malha só fora das faixas, se pedido) e P.6a4d (estribos e viga alavanca); D-154 aberta.
## 12/11/2026 — Q.8a: visualizador do bloco isolado (primeira versão)

- `estructo/fundacoes/blocos/vista.py` (sem Qt): cena do bloco para a tela (sólidos, barras da treliça com força,
  setas de cargas e reações, cores e espessuras, resumo das barras com As).
- `estructo_ui/blocos/`: `vista3d_bloco.py` (VTK, órbita e zoom na tela; fora da tela devolve o quadro como imagem),
  `planta_bloco.py` (QPainter) e `visualizador.py` (combinação, método de reações R1/R2, solução elástica ou mínimo
  aço, camadas, tabelas de reações com envoltória e geotecnia, de barras e de avisos; faixa "não comparado com o TQS").
  Nenhum cálculo na tela: tudo vem de `cargas`, `envoltoria`, `reacoes` e `bielas`.
- `tools/capturar.py bloco`: a vista 3D desenhada fora da tela é colada na captura. Captura em
  `docs/capturas/Q.8a-visualizador-bloco.png` (exemplo de 4 estacas, ELU5 com vento 0° principal; dados de exemplo).
- Testes: `test_blocos_vista.py` (cena com reações do Nokkentved à mão, R = 300 ± 30, e a tela mostrando os mesmos
  números; reação com peso próprio marcada "c/ PP").
- Revisor: APROVADO; da lista fina entraram o "c/ PP" nos rótulos, a legenda pelas cores do domínio e a recusa do
  método de reações tratada na tela; o resto foi para o Q.8b.
- D-204 respondida pelo Eng. Rodrigo (arranques pelo dimensionamento do pilar): item Q.5d3, contrato combinado com a
  frente de pilares (U.9, `ArranquePilar`); a tensão linear fica marcada como provisória nos avisos.


## 12/11/2026 — P.6a3 Formulário da sapata

- P.6a3a: `DocumentoDesenho.aplicacao` guarda os dados da aplicação (JSON) e os IDs dos objetos que ela gerou;
  `sapata.para_dict`/`de_dict` (com validação do pilar dentro da base); `sapata_desenho.novo` e `refazer`, comando
  com desfazer que troca só os objetos gerados (o desenhado à mão fica) e muda escala, níveis e dados juntos
  (`CAMPOS_DOCUMENTO` ganhou escala e aplicação); `documento.gravar`/`ler` (arquivo `.estructo-desenho.json`).
- P.6a3b: `estructo_ui/janelas/sapata.py` (`JanelaSapata`): formulário (forma, trapezoidal com folga, cobrimento,
  magro, pilar retangular, aço, fck, escala, as quatro malhas) que refaz o desenho a cada campo, sem botão Aplicar;
  dado inválido não muda o desenho; desfazer e refazer trazem os campos junto; avisos do detalhamento; salvar,
  abrir e exportar DXF. Entrada no ribbon: etapa Armaduras › Editor › Aplicações › Sapata.
- Testes: 2 em `test_aplicacao_sapata_desenho.py` (B 2,00 → 2,40: C de N1 290 → 330, desfazer volta, traço do
  usuário fica, escala 1:25 abaixo de 2 m) e 5 em `tests/test_janela_sapata.py`. Captura
  `docs/capturas/P.6a3b-janela-sapata.png`.
- Pendente: vários pilares e pilar não retangular no formulário (P.6a4).
## 12/11/2026 — Q.5d: B3 com estaca tracionada, arranque do pilar, pilar de qualquer forma e estaca inclinada

- `estructo/fundacoes/blocos/bielas.py`: a seção do pilar é cortada pela linha neutra; a parte tracionada vira nós
  de arranque com barra vertical até a cota do tirante (D-204), e a estaca tracionada ganha barra de suspensão até o
  topo, sem bielas chegando a ela. As barras novas (`arranque`, `suspensao`) são de aço na solução elástica e no
  mínimo aço. A tensão da biela distingue topo e base pela cota.
- Testes (oráculos à mão): estaca tracionada e arranque em bloco de 2 estacas (suspensão = 50 kN, arranque = 933,89
  kN), estaca inclinada 10° (tirante = 358,94 kN), pilar em L com tração (resultantes = N, My, −Mx) e o teste aleatório
  com momento grande. O teste de momento do Q.5c passou de My = 200 para My = 100, com o oráculo refeito à mão: com
  My = 200 a seção tinha uma faixa tracionada, que desde o Q.5d vira arranque.
- Revisor: rodada 1 reprovou (correção de cota com pilar de N < 0, bloco todo tracionado com erro sem motivo e
  biela chegando a nó tracionado do pilar); corrigido com pesos |N|/Σ|N|, recusa com motivo e ligação da estaca
  órfã só a nós comprimidos, mais dois testes (dois pilares com um tracionado; bloco todo tracionado). Bielas até a
  base dos arranques fora da faixa de ângulos ganham aviso (ancoragem no Q.5f).
- Pendente: Q.5d2 (estaca poligonal; bloco todo tracionado; momento não absorvido com vários pilares, D-210).

## 12/11/2026 — S.3b: transferência das lajes da grelha ao pórtico (ANA-02)

- `estructo/analitico/transferencia.py`: `transferir(portico, grelhas)` resolve cada grelha (todos os casos) e soma,
  em cada nó, a força e o momento que as barras de laje aplicam nele. Nó no apoio do pilar (direto ou pelo elo G14)
  vai à ponta do lance do pilar no pórtico, na cota da grelha; nó de viga vai à barra da mesma viga e ocorrência cujo
  intervalo contém a abscissa, no ponto do trecho deformável mais próximo, com o momento de transporte (X − Q) × F.
  Carga de outro elemento na barra de viga da grelha (parede da K.4d, escada): resultante no meio da barra (D-184).
  O peso das vigas não passa (o pórtico já tem). Ponto sem destino no pórtico vira erro S3-SEM-DESTINO e o solver
  bloqueia; grelha bloqueada (G7/G11, D-183) propaga o `Bloqueado`.
- `transferir_edificio(projeto, edificio, portico)`: gera e carrega a grelha de toda ocorrência e nível auxiliar com
  laje ou escada, transfere e troca o aviso K4-LAJES-PORTICO pelo S3-TRANSFERIDA.
- Balanço por planta e caso: (F, ΣF·y, ΣF·x) da laje na grelha e o recebido pelo pórtico.
- Testes (`test_transferencia_s3b.py`, 7), oráculos à mão: peso da laje no vão livre 25 × 0,12 × 3,80 × 2,30 =
  26,22 kN no centro, chegando inteiro e no lugar (momentos) e somado às reações do pórtico (68,72 kN com vigas e
  pilares); carga por área 2 × 10 = 20 kN; paredes no meio da laje e sobre o eixo da V1 (12 + 8 kN, momentos pela
  posição); laje lisa direto aos pilares (29,88 kN); viga ausente bloqueia; grelha com G7 bloqueia.
- Pendências: S.3c, comparação com o TQS (K.7c), espera D-183 ou uma rodada do TQS com o apoio articulado.


## 12/11/2026 — K.9b5, tipo da escada: lisa, plissada, espinha de peixe e balanço (pedido de 09h38)

- `Escada` ganha `tipo` (Lisa, Plissada, Espinha de peixe, Balanço), `viga_b`, `viga_h` e `lado_viga`; validação de tipo,
  viga e lado. `escadas.volume` por tipo, `volume_da_viga` e `faixa_da_viga` (D-116).
- Cargas na grelha: espinha e balanço carregam as pontas só na faixa da viga; o balanço soma um momento torçor concentrado
  Q/2 · t na barra mais carregada de cada ponta, por caso, com o aviso K9-ESCADA-TORCAO (resposta de 09h41).
- Planta: linhas da viga (e das pontas no balanço). 3D: plissada dobrada, viga em degraus na espinha e no balanço.
- Painel: Modelo com explicação dos quatro tipos, viga b × h e lado da viga.
- Testes: `tests/test_escada_k9b5.py` (volumes, pontas e momentos à mão no teste). Capturas
  `docs/capturas/K9b5-escada-tipos.png` e `docs/capturas/K9b5-escada-3d.png`.
- Pendências: o desenho esquemático de cada tipo no painel ficou como texto explicativo (figura no K.9b6, novo no ROADMAP);
  espessura mínima da plissada, longarina no pórtico e conforto do degrau aguardam o Eng. Rodrigo (D-116).

## 12/11/2026 — Q.4a, Q.4b e Q.4c: combinações do bloco, leitor do TQS e envoltória das reações

- `estructo/fundacoes/blocos/cargas.py`: `CasoCarga` com tipo (permanente, variável, vento, desaprumo e o misto
  permanente+variável do TQS) e ψ da tabela 11.2. `gerar` monta as combinações últimas normais (NBR 8681, 5.1.3.1,
  com cada variável como principal por vez), as características (D-205), as frequentes e as quase permanentes. Para
  cada principal, as permanentes (com o peso próprio) entram com 1,4 e com 1,0, e as demais variáveis entram com ψ0 ou
  ficam fora (ação variável favorável não entra, 5.1.3.1). Vento e desaprumo seguem as três alternativas do
  11.3.3.4.1 da NBR 6118:2023, pareados pela direção, e o desaprumo fica fora do serviço (D-215). Cada combinação guarda as parcelas, e
  `explicar` dá o texto para a tela e o memorial.
- `estructo/tqs/esforcos_fundacao.py`: o leitor do `ESFORCOS-ATUANTES.TXT`, reescrito do FundaCalc. Ele aceita
  qualquer número de casos, Mz opcional e nomes de bloco compostos, e tira a direção do título do vento e do desaprumo. A `Convencao` de sinais fica ligada ao contrato,
  e as forças passam de tf para kN com g = 9,80665.
- `estructo/fundacoes/blocos/envoltoria.py`: a envoltória por estaca (máximo e mínimo, com a combinação de cada um)
  e a verificação G1 nas características, com o fator para vento da D-201 (padrão 1,0) e a taxa crítica.
- Testes (oráculos à mão): `test_blocos_cargas.py` (5), `test_tqs_esforcos_fundacao.py` (3) e
  `test_blocos_envoltoria.py` (2). Nenhum arquivo do TQS no repositório: o texto dos testes é sintético.
- Revisor: rodada 1 reprovou (faltava a combinação de G favorável com Q, a soma vento + desaprumo e a exclusão do
  desaprumo no serviço); corrigido. Para a lista fina: a envoltória mistura finalidades (quem chama filtra), e se o
  fator da D-201 vale também para tração fica na própria D-201. Rodada 2: APROVADO; sem variáveis, o ELU repete G com 1,0 como
  "permanentes favoráveis" (inofensivo, para limpar).
- D-215 aberta. Q.4d pendente (peso do solo; cargas do processamento do Estructo).

## 12/11/2026 — K.9b4, degraus acabados e camadas da escada (pedido de 09h37)

- `Escada` ganha `camada_degraus`, `camada_pe` e `camada_topo` (m, padrão 0); o espelho e o piso passam a ser os do degrau
  acabado. `escadas.subida_acabada`, `espelhos_de_concreto` (1.º = e + c_pé − c_d; meio = e; último = e + c_d − c_topo) e
  `deslocamento_do_concreto`; n e o fechamento a 5 mm pelo desnível acabado. Sem camadas, nada muda.
- Validação: camada negativa e primeiro ou último espelho de concreto sem altura são erros. O 3D sobe ou desce os degraus
  de c_pé − c_d; o peso próprio não muda (perfil deslocado, D-116).
- Painel: grupo Camadas com as três espessuras e o 1.º e o último espelho de concreto calculados.
- Testes: `tests/test_escada_k9b4.py` (casos A, B e C à mão no cabeçalho). Captura `docs/capturas/K9b4-escada-camadas.png`.
- Pendências: limites de conforto do degrau aguardam o Eng. Rodrigo (D-116); a captura do 3D de perto fica para a K.9b5.

## 12/11/2026 — P.6a2b Sapata no documento: cortes, cotas e marcas de corte

- `sapata_desenho.documento` agora tem o arranjo inteiro do SapataCalc: planta com as marcas A-A e B-B; à direita o
  CORTE B-B girado (base à direita) e os croquis das paralelas a y; embaixo o CORTE A-A e os croquis das paralelas a
  x; tabela, resumo e notas à direita, embaixo; título em cima.
- Cortes pelo centro do 1º pilar (vários pilares: A-A na média dos centros em y): perfil (com a plataforma na
  trapezoidal), lastro de concreto magro hachurado (5 cm, só no desenho, nota própria), toco do pilar com linha de
  interrupção e arranques no nível de ocultas ("PREVER ARRANQUES"), barras paralelas em U (ponta em hb − c) e
  perpendiculares em ponto (raio max(ø/2; 0,13 t)), cadeia de alturas e h total à direita na trapezoidal.
- Cotas da planta: totais B e L, pilares (ou plataforma) por dentro, cadeia da posição dos pilares quando não há um
  pilar só e centrado. Valores escritos em cm.
- Testes: 6 novos em `tests/test_aplicacao_sapata_desenho.py` (corte pelo pilar, perfis 2,00 × 0,60 e 0,60 × 3,00,
  U de N1 1,90 × 0,50 e de N2 2,90 × 0,4875, 15 pontos de N2 a 6,875 cm, cotas 200/300/40/5/60, trapezoidal 5/25/35/60,
  pilar fora do centro 50/40/110, arranjo sem sobreposição). Capturas `docs/capturas/P.6a2b.png` e
  `P.6a2b-trapezoidal.png`.

## 12/11/2026 — P.6a2a Sapata no documento: planta, croquis, tabela e notas

- `estructo/aplicacoes/sapata_desenho.py`: `documento(arm)` monta o documento "armadura_fundacao" no arranjo do
  SapataCalc (REFERENCIA-SAPATACALC 3 a 7): planta com forma (plataforma e arestas na trapezoidal), pilares
  hachurados, a barra representativa de cada posição (a do meio balanço, fora dos pilares; superior no nível de
  ocultas) com a linha até a faixa e o ponto; croquis das paralelas a y girados à direita e das paralelas a x embaixo,
  com as medidas dos trechos; tabela de ferros e resumo de aço sem perdas; notas em linhas de 60 caracteres; título
  e escala (1:25 até 2,00 m de lado, 1:50 acima). Níveis pelas categorias do PADRAO-DESENHO-ARMACAO 3.2.
- Hipótese D-153: um ferro por posição, com o U do croqui e a faixa da planta; `Faixa.quantidade_fixa` (faixa
  `[início, fim, s, n]`) guarda a quantidade do dimensionamento. `SapataDados.folga` para a plataforma da trapezoidal.
- Testes: `tests/test_aplicacao_sapata_desenho.py` (8), `tests/test_ferro_faixa_fixa.py` (2) e um em
  `test_distribuicao.py`. Oráculos: C = 290 e 388 saindo dos ferros, faixas em x = 1,20 e y = −1,70, barra
  representativa em −76,36 cm, resumo 124,9 m de ø12,5 sem perdas. Captura em `docs/capturas/P.6a2a.png`.
- Pendente: P.6a2b (cortes, cotas, marcas de corte, magro).

## 12/11/2026 — P.6a1 Sapata: posições com as regras do SapataCalc

- O Eng. Rodrigo escolheu o P.6a no cartão (12/11 13h22). P.6a quebrado em P.6a1–P.6a5; o P.6a5 (caso comparativo)
  espera a D-149.
- `estructo/aplicacoes/sapata.py`: `SapataDados` (forma, cobrimento, aço, arranjo de cada malha) e `detalhar`, com
  as regras do app reescritas (REFERENCIA-SAPATACALC seção 4): U de medidas externas, trechos para cima em cm, 2ª
  camada com perna menor de um ø, folga das dobras na 1ª barra com espaçamento redistribuído, espaçamento escrito
  para baixo em 0,5 cm, avisos (superior em trapezoidal, perna curta para o gancho a 90°, barra > 12 m).
- `tests/test_aplicacao_sapata.py` (12 testes): o caso B 2,00 × L 3,00 × h 0,60, c 5 cm, ø12,5 das contas manuais do
  SapataCalc (N1 23 × 290 cm C/13; N2 15 × 388 cm, perna 49), trapezoidal com h0, gancho, 12 m, massa 120,3 kg.
## 12/11/2026 — S.3a: carga concentrada na barra

- Contrato (esquema 3): `CargaConcentrada` (caso, barra, posição a partir do início do trecho deformável, força e
  momento globais) e `AnalysisSnapshot.cargas_concentradas`. Núcleo: `Elemento.pontuais`, forças nodais equivalentes
  por N(a)ᵀ (lineares no axial e na torção, Hermite na flexão), exatas no elemento de Euler-Bernoulli. Adaptador:
  leva as do caso; carga fora do trecho, em barra inexistente ou em elo bloqueia (S2-CARGA).
- Testes (`test_solver_concentrada.py`, 7, e 1 no `test_solver_snapshot.py`): biapoiada com força vertical e
  horizontal (Pb/L, θ = Pab(L + b)/6EIL), momento concentrado (±M0/L, θ = M0(L² − 3b²)/6EIL), balanço com momento,
  axial e torção, biengastada (Pab²/L²), barra inclinada com offsets igual à barra dividida no ponto, balanço com
  carga concentrada pelo contrato (Pa²(3L − a)/6EI).
- Próximo: S.3b, transferência das reações das lajes na grelha às vigas do pórtico (ANA-02).

## 12/11/2026 — K.9a3b: C-03 (laje sem apoio) separado por nível auxiliar

- `consistencia_planta.lajes_sem_apoio`: a laje só se apoia em viga do mesmo nível auxiliar e em pilar que passa pela
  cota do nível (`_secoes_no_nivel`), como o C-02, o C-04 e o C-06. Plantas sem nível auxiliar não mudam. Fecha a
  pendência do K.9a3.
- Testes: dois em `tests/test_nivel_auxiliar_k9a3.py` (viga de outro nível não apoia; pilar que passa pela cota apoia).
  Mod-Padrão (privado) continua sem C-03.
- Dois testes do K.9a (`test_nivel_por_comando_e_desfazer` e `test_nivel_na_excecao_da_ocorrencia`) levavam a VE1 ao
  nível 0 com o patamar L9 no nível 1: agora o L9 fica sem apoio e a validação recusa. O primeiro passa a conferir a
  recusa e depois muda o nível sem o patamar; o segundo tira o patamar. Os oráculos de cota não mudaram.

## 12/11/2026 — S.2c: CT-03 e CT-04 no solver, com PyNite como segundo cálculo

- `tests/test_solver_ct03_ct04.py` (10 testes), geometria e cargas do roteiro (ROTEIROS-E8, seção 3): pilares 20 × 60,
  vigas 20 × 50, C30 granito, 2 tf/m e 1 tf (CT-03), 2 tf com e sem excentricidade de 15 % (CT-04).
- Oráculos à mão: pórtico plano biengastado (Kleinlogel, carga uniforme na viga e horizontal no nível da viga, sem
  encurtamento: área grande no teste), equilíbrio global do espacial, diafragma de 4 pilares em balanço com a rigidez
  montada à mão (k = 3EI/h³, torção GJ/h, mola em série na base: 1/k = 1/k_pilar + 1/k_mola).
- Segundo cálculo: PyNiteFEA 3.2.1 (MIT, só desenvolvimento, `requirements-dev.txt`, LICENCAS.md) no plano com
  encurtamento, no espacial e no espacial com viga articulada e pilar em mola: deslocamentos e reações de todos os nós
  iguais a 1e-7. O PyNite usa Y vertical: o modelo vai girado (x, y, z) → (Z, X, Y) e com Iy e Iz trocados, convenção
  conferida num balanço (`test_convencao_do_pynite`). O PyNite não tem diafragma, então o CT-04 foi conferido em três
  partes: diafragma com 4 pilares sem vigas (conta à mão, com mola em série), viga articulada e pilar em mola sem
  diafragma (PyNite), e o modelo inteiro do roteiro só por cinemática de corpo rígido, força na mola e equilíbrio.
  Excentricidade de 15 % lida como 15 % da dimensão perpendicular à força (4 m); o roteiro não diz a base. No CT-03
  plano, a deformada e os esforços ao longo das barras ficam conferidos pelo PyNite; à mão, reações e momento no nó.
- As comparações com o TQS (oráculo duplo do roteiro) esperam as listagens do V22.

## 12/11/2026 — U.7c1 Método geral: molas de rotação e balanço
- `estructo/pilares/metodo_geral.py`: `apoio="balanco"` (engaste na base, topo livre, y'' = +1/r com a 1ª linha
  exata do elemento engastado, braço N·(δ − y), desaprumo θ1·x) e `mola_base`/`mola_topo` na barra contraventada
  (momento de engastamento como incógnita, compatibilidade (θ − θI) + R/k = 0 com os giros exatos da curvatura
  linear; k = math.inf é engaste). O M1 dado é o do pórtico, já com a restrição: a mola restringe só o giro de 2ª
  ordem (θI = giro da biapoiada sob k(f·M1)), e na carga nula o M1 fica preservado.
- Revisão (1ª rodada) REPROVOU: a 1ª versão aplicava θ + R/k = 0 ao giro total, e as molas absorviam o M1 (com
  engastes e momento uniforme o resultado era M = 0, contra a segurança). Corrigido com o giro de 2ª ordem. A referência de estabilidade passou a ser o sinal do determinante da tangente na carga
  nula (com engaste a matriz geométrica sozinha é singular).
- Testes (2 novos em `tests/test_pilar_metodo_geral.py`): balanço com P e Q (δ e M da base fechados, convergência
  O(h²)), Euler do balanço π²EI/(4ℓ²), engaste-engaste 4π²EI/ℓ², engaste-articulação (tg u = u), molas iguais
  (equação característica do modo simétrico resolvida no teste), articulado; viga-coluna com M1 uniforme e
  engastes ou molas finitas contra a solução fechada (M no extremo e no meio); M1 preservado na carga nula.
- Pendências: U.7c2 oblíqua vetorial, U.7c3 comprimento de arco; mola de translação (pórtico deslocável) fica com
  os esforços do pórtico (U.9).

## 12/11/2026 — U.7b2 Fluência no método geral pelo diagrama alongado
- `Concreto.fluencia` (φef, só no diagrama de 2ª ordem): εc2 e εcu multiplicados por (1 + φef), σ(ε) = σ0(ε/(1 +
  φef)). Procedimento da literatura (EN 1992-1-1, 5.8.6(4)), não da NBR 6118: alternativa ao ecc da 15.8.4 (D-229).
  `LeiSecao(fluencia_ef=...)` passa ao método geral; com ele não se soma o ecc.
- Teste (em `tests/test_pilar_fluencia.py`): semelhança exata em seção sem barras, Mf(f·k) = M0(k) e ε0 escalado;
  recusas (ELU com fluência, φef negativo); o diagrama alongado aumenta o M do método geral.
- Comparação (20 × 50, Nd = 220 kN, ℓe = 12 m, M1 = 40 constante, φ = 2, hipótese da D-229): método geral sem
  fluência 45,45 kN·m; com ecc da 15.8.4 (ecc = 13,9 mm) 49,42; com o diagrama alongado φef = φ/1,4 49,52, e φef = φ
  50,74. Tolerâncias só com a D-230.

## 12/11/2026 — U.7b Fluência (15.8.4) e imperfeição local
- `estructo/pilares/fluencia.py`: `excentricidade_fluencia` (ecc = (Msg/Nsg + ea)(2,718^(φNsg/(Ne − Nsg)) − 1),
  Ne = 10·Eci·Ic/ℓe²; recusa Nsg ≥ Ne), com a hipótese conservadora da D-229 quando falta a combinação quase
  permanente; `theta1_local` e `excentricidade_imperfeicao` (ea = θ1·Hi/2, θ1 entre 1/300 e 1/200, H do lance pela
  D-236, nova). Quem chama soma Nd·ecc ao M1 e passa `fluencia_incluida=True` ao acoplado.
- Testes (`tests/test_pilar_fluencia.py`, 3): θ1 nos limites, Ne e ecc à mão, sinal, hipótese da D-229, recusas.
- Pendências: φ por critério do edifício (D-229); diagrama alongado no método geral (U.7b2).

## 12/11/2026 — U.7a Método geral: barra biapoiada em flexão reta
- `estructo/pilares/metodo_geral.py` (15.8.3.2): barra de comprimento ℓe discretizada, M(x) = M1(x) + N·(y + y0) na
  posição deformada, y'' = −1/r(M) com curvatura linear por elemento, Newton nos deslocamentos com a tangente da
  lei, continuação em carga e estabilidade pelo sinal do determinante da tangente; `carga_limite` por bisseção.
  Leis: `LeiElastica` (oráculos) e `LeiSecao` (seção armada, diagrama de 2ª ordem, N/γf3 e M/γf3, D-223),
  interpolada até o pico de momento dos dois lados. Imperfeição senoidal ea = θ1·ℓ/2 (11.3.3.4.2) opcional.
- Testes (`tests/test_pilar_metodo_geral.py`, 4): secante da viga-coluna com momentos iguais e desiguais
  (Timoshenko e Gere), Euler e amplificação N·a/(1 − N/Ncr), convergência O(h²) (razão ≈ 4) e Richardson, recusas.
- Comparação com o U.6c (20 × 50, Nd = 220 kN, ℓe = 12 m, M constante 40 kN·m): método geral 45,45 kN·m (n = 32),
  acoplado 44,32, curvatura aproximada 71,7. M2 do geral (5,45) é ~26% maior que o do acoplado (4,32): com M1
  constante a curvatura é quase uniforme no lance (1,12·10⁻³ no extremo, 1,43·10⁻³ no meio), e a flecha fica perto
  de κ·ℓ²/8, não do κ·ℓ²/10 da deformada senoidal do pilar-padrão (a diferença 10/π² explica só 1,3%). O
  pilar-padrão subestima o efeito com momento uniforme; dado para a D-230. Tempo: lei da seção ~1,7 s, barra ~5 ms.
- A discretização converge pelo lado contra a segurança (Ncr discreto = Ncr·(1 + θ²/12), θ = πh/ℓ): padrão de
  32 elementos (erro elástico ~0,08%); verificação automática de convergência fica para o U.7c.
- Pendências: U.7b fluência (D-229), U.7c vínculos, molas, oblíqua vetorial e comprimento de arco, U.7d ensaios.

## 12/11/2026 — U.6d Pilar-padrão em flexão composta oblíqua
- `estructo/pilares/obliqua.py` (15.8.3.3.5): `segunda_ordem_obliqua` aplica o pilar-padrão escolhido (curvatura,
  κ iterativo, κ direto ou acoplado a N-M-1/r) em cada direção, com a esbeltez dela, e monta as três seções de
  verificação (topo, base e intermediária com os dois Md,tot juntos, cada um com o sinal do M1d,A da sua direção);
  recusa seção não retangular e λ > 90 em qualquer direção. `verificar_secoes` usa a superfície exata (N constante,
  D-224); `interacao_17_2_5` e `momentos_resistentes_eixos` ficam como comparação (D-222).
- Hipótese conservadora (D-227): o M1d,A de cada direção vem com o mínimo, então na seção intermediária os dois
  mínimos podem atuar juntos; a envoltória mínima elíptica é verificada à parte.
- Testes (`tests/test_pilar_obliqua.py`, 5): curvatura à mão nas duas direções (inclusive o ramo ≥ M1d,A e os sinais
  da seção intermediária), κ direto = iterativo, recusas, N-M-1/r com o sentido do momento (β = −π/2), 17.2.5 à mão
  e a propriedade de convexidade: o segmento da 17.2.5 com α = 1 fica dentro da superfície exata.
- Pendências: D-222 segue aberta para Rodrigo confirmar a superfície exata como método de projeto; o N-M-1/r por
  direção usa a curva só na direção do eixo (vetorial fica no método geral, U.7).

## 12/11/2026 — U.6c Pilar-padrão acoplado a N-M-1/r
- `acoplado_nm1r` em `estructo/pilares/pilar_padrao.py` (15.8.3.3.4): Md,tot = αb·M1d,A + Nd·ℓe²/10·1/r, com 1/r da
  relação momento-curvatura da seção armada (U.4) no próprio Md,tot, na formulação de segurança da 15.3.1
  (diagrama de 2ª ordem, N = Nd/γf3, momento Md,tot/γf3; D-223). O equilíbrio é a menor raiz (primeira posição
  estável); sem raiz, recusa por perda de estabilidade ou ruína; λ ≤ 140; para λ > 90 exige M1d,A com a fluência
  (`fluencia_incluida`, 15.8.4).
- Revisão (1ª rodada) REPROVOU: calculava 90 < λ ≤ 140 sem a fluência obrigatória; corrigido com a recusa e o
  parâmetro explícito.
- Testes (`tests/test_pilar_padrao_acoplado.py`, 3): ponto fixo contra a conta à mão (equilíbrio escalar com o bloco
  parábola-retângulo, curvatura e ponto fixo por bisseção escalar), recusas. No caso do teste (20 × 50, Nd = 220 kN,
  ℓe = 12 m, M1d,A = 40) o acoplado dá 44,3 kN·m, contra 71,7 da curvatura aproximada e 70,1 do κ aproximado.
- Pendências: fluência para λ > 90 e consistência com o método geral (U.7, D-229); verificação da seção no ELU com
  o Md,tot a cargo de quem chama (U.9/U.10); desempenho (~2 s por chamada: inverter por interpolação); pilar-padrão
  melhorado não implementado.

## 12/11/2026 — U.6a e U.6b Pilar-padrão com curvatura aproximada e com κ aproximado
- `estructo/pilares/pilar_padrao.py`: curvatura aproximada (15.8.3.3.2, 1/r = 0,005/[h(ν + 0,5)] ≤ 0,005/h,
  Md,tot = αb·M1d,A + Nd·ℓe²/10·1/r ≥ M1d,A); κ aproximado (15.8.3.3.3) iterativo (dimensionamento, MRd,tot =
  MSd,tot, com histórico) e direto (raiz da equação do 2º grau para o retângulo). Cada método recusa, com a razão,
  λ > 90, seção ou armadura variável, armadura não simétrica e, no κ, seção não retangular (D-220).
- Revisão (1ª rodada) REPROVOU o κ iterativo: a iteração simples M → κ → M oscilava ou acusava instabilidade falsa
  para λ acima de ~65 (424 de 4224 casos). Agora o ponto fixo é achado com segurança (F(M) = M(x − L) − αb·M1d,A·x,
  bisseção com secante); a varredura da revisão passa inteira. Também: Nd ≤ 0 recusado; λ do direto conferido com
  ℓe·√12/h; αb·M1d,A = 0 não majora.
- Testes (`tests/test_pilar_padrao.py`, 10): contas por extenso (ν, 1/r com e sem o limite, M2, Md,tot, mínimo;
  coeficientes e raiz do 2º grau; iterativo = direto, inclusive λ de 66 a 87; ponto fixo satisfaz as duas
  equações da norma; recusas).
- Pendências: o κ em verificação (MRd,tot com a armadura conhecida) entra junto com o dimensionamento (U.10);
  `iteracoes` conta passos do solver, não voltas do processo da norma (a tela não deve chamá-las assim); fcd em
  kPa no pacote de pilares, como no núcleo de seção (anotar no ADR-0001).

## 12/11/2026 — U.5 Esbeltez, dispensa e momentos mínimos
- Pacote novo `estructo/pilares/` (sem Qt). `esbeltez.py`: ℓe (15.6, balanço 2ℓ), i, λ, αb nos casos a) a d) da
  15.8.2, λ1 com 35 ≤ λ1 ≤ 90, M1d,mín e envoltória elíptica (11.3.3.4.3), γn1 (15.8.1), λ ≤ 200 salvo
  Nd < 0,10·fcd·Ac (Emenda 1:2026), avisos de fluência (λ > 90) e método geral (λ > 140); `analisar_direcao` junta
  tudo por direção de flexão.
- Revisão (1ª rodada) REPROVOU dois pontos, corrigidos: a dispensa usava λ ≤ λ1 (a 15.8.2 pede λ < λ1); e o caso d)
  do αb usava a leitura da literatura chamando-a de conservadora. Agora o padrão é a leitura mais conservadora
  (qualquer extremo abaixo do mínimo dá αb = 1) e a da literatura é opção; as duas estão na D-227.
- Hipóteses: e1 do λ1 com o momento real (o mínimo aumentaria λ1, menos conservador); caso d) acima (D-227). A opção do TQS "M1d,mín altera MB" não foi
  implementada: espera a resposta da D-227 para não inventar o comportamento.
- Testes (`tests/test_pilar_esbeltez.py`, 9), todos com a norma aplicada à mão e as contas por extenso.
- Pendências: a envoltória mínima elíptica no caso oblíquo entra na verificação das seções (U.9); a convenção de
  sinal dos momentos (sentido do diagrama) é convertida na borda com o solver, com teste, no U.9.
- Pergunta ao Eng. Rodrigo pela D-227 (não para a fila: o código segue a hipótese mais conservadora, como manda o
  CLAUDE.md): qual leitura do caso d) do αb vira o padrão.

## 12/11/2026 — U.4 Relação momento-curvatura e rigidez secante
- `estructo/concreto/secao/momento_curvatura.py`: ponto com curvatura dada para N e direção de momento β (Newton em
  ε0 e na direção α do vetor curvatura, que só coincide com β em seção simétrica); curva M × 1/r até a curvatura
  última (εcu no concreto ou −10‰ no aço); rigidez secante pela 15.3.1 e Figura 15.1: curva de 2ª ordem com
  N = NRd/γf3, ponto B em M = MRd/γf3 (MRd do ELU em NRd), (EI)sec = (MRd/γf3)/(1/r)B e κsec = (EI)sec/(Ac·h²·fcd).
- Revisão: a 1ª rodada REPROVOU (a curvatura última ignorava o pivô C e passava do ELU no domínio 5, até 3,6×);
  corrigido em `_excesso` (εc2 a (1 − εc2/εcu)·h da borda, na direção do gradiente) e testado; 2ª rodada APROVADO.
- Testes (`tests/test_momento_curvatura.py`, 9): parábola integrada à mão no retângulo todo comprimido; pontos da
  curva e curvatura última nos pivôs A, B e C (domínio 5 com N e M integrados por quad em y) contra equilíbrio escalar com o bloco parábola-retângulo fechado; EIsec e κ com MRd e o
  ponto B achados só pela conta à mão; simetria no quadrado e flexão oblíqua em L (momento na direção pedida).
- Captura de resultado: `/mnt/project-files/estructo/pilares/capturas/U4-momento-curvatura.png` (provisória,
  matplotlib fora do repositório).
- Pendências: seção assimétrica com momento já em curvatura nula (N fora do centroide) não satisfaz a direção do
  momento para curvaturas pequenas (a curva para no primeiro ponto sem equilíbrio); o pico 1,10 fcd literal da
  Figura 15.1 contra o 1,10·0,85·ηc·fcd adotado segue na D-223; comparação informativa com o Kimura (Ex. 10 a 13);
  em 1/r = 0 não há solução para N entre N(εc2 uniforme) e o pico real (aço CA-50 com εyd > εc2); κ em flexão
  oblíqua usa h projetado na direção β (ambíguo em seção assimétrica, registrar com a D-222).

## 12/11/2026 — U.3 ELU e equilíbrio da seção
- `estructo/concreto/secao/elu.py`: planos de ruína pelos pivôs A, B e C (17.2.2, εc2 e εcu da 8.2.10.1, 10‰ no aço)
  num parâmetro contínuo t ∈ [0, 3] por direção θ; domínios 1, 2, 3, 4, 4a e 5; superfície de interação (malha
  θ × t); curva Mx-My num N (busca de t por troca de sinal e Brent); curva N-M numa direção de momento (busca de θ
  com teste de que a curva envolve M = 0); aproveitamento com N constante e radial (origem ou ponto de 1ª ordem,
  D-224).
- `estructo/concreto/secao/equilibrio.py`: plano de deformação para (N, Mx, My) por Newton com a tangente analítica
  e busca linear sobre o resíduo adimensional.
- Revisão (1ª rodada) REPROVOU dois pontos, corrigidos: (E1) o aproveitamento radial usava o de N constante como
  teste de pertinência e errava em seção assimétrica; agora a pertinência é a razão ao contorno vista do centro
  da curva Mx-My (`dentro_da_superficie`); (E2) o equilíbrio não convergia em flexo-tração com aço escoado
  (tangente singular); agora tem regularização mínima, continuação em carga e região de confiança partindo de
  planos de ruína escalados (50 de 50 casos da revisão convergem). 2ª rodada: APROVADO (radial conferido
  contra o casco convexo de uma nuvem de planos de ruína, mesma 4ª casa longe do N máximo).
- Testes (`tests/test_secao_elu.py`, 22): limites de N à mão; tração pura no domínio 1; flexão composta reta nos domínios 2, 3 e 4 contra
  equilíbrio escalar com o bloco parábola-retângulo fechado (∫f du e ∫f·u du); pivôs contínuos e domínios por x/d
  à mão; simetria Mx ↔ My no quadrado; consistência das curvas e da superfície; definições exatas do
  aproveitamento; radial em seção assimétrica; equilíbrio de ida e volta, perto da superfície, em flexo-tração e
  fora da capacidade.
- Captura de resultado (regra de 12/11): superfície e curvas de uma seção L em
  `/mnt/project-files/estructo/pilares/capturas/U3-superficie-e-curvas.png` (gráfico provisório em matplotlib, fora
  do repositório; a tela definitiva é o U.12).
- Pendências: desempenho (uma curva N-M de 40 pontos leva ~30 s; vetorizar e reaproveitar a varredura antes do
  U.12); comparação informativa com o Kimura e com o FundaCalc; diagrama retangular simplificado; oráculos à mão
  dos domínios 4a e 5 e de concreto acima de C50 no ELU; aviso quando as barras têm aços diferentes (fronteira
  3/4 usa o menor εyd).

## 12/11/2026 — U.1 (parcial) e U.2 núcleo da seção de concreto
- U.1: `docs/desenho/PILARES-REFERENCIA.md` com a especificação das pranchas de pilares do escritório (D-231), sem
  copiar arquivos nem dados de obra; bibliografia de oráculos proposta na proposta 1.7, aguarda aprovação (D-235).
  U.1 fica aberto até essa aprovação e os prints dos critérios de pilares do TQS.
- U.2: pacote `estructo/concreto/secao/` (sem Qt): `materiais.py` (εc2, εcu, n e ηc da 8.2.10.1 da 2023, perfil 2014
  sem ηc; diagrama de ELU 0,85·ηc·fcd e de 2ª ordem 1,10× pela hipótese da D-223; aço bilinear 8.3.6),
  `geometria.py` (contornos anti-horários, furos horários, retângulo, círculo de mesma área, momentos de área por
  Green, ponto dentro), `integracao.py` (plano ε = ε0 + φx·y + φy·x; Green com arestas cortadas em 0 e εc2 e
  Gauss-Legendre de 8 ou 16 pontos; tangente 3×3; barras pontuais descontando o concreto; fibras de conferência).
- Testes (`tests/test_secao_concreto.py`, 30): parâmetros C30/C70/C90 à mão, bloco parábola-retângulo 17/21 e 99/238
  (exato a 1e-12), n fracionário contra `scipy.integrate.quad`, L e caixão contra fibras, convergência das fibras,
  furo = diferença de seções, invariância por rotação, tangente contra diferença finita, círculo, só aço.
- Convenção interna do núcleo escrita no `__init__` (compressão positiva; conversão na borda no U.9, D-234).
- Revisão (revisor independente): APROVADO, sem erro de cálculo. Corrigido na mesma rodada: bitola da `Barra` em mm
  com a conversão única `mm_para_m`/`m_para_mm` em `estructo/unidades.py` (ADR-0001) e teste dimensional; teste da
  tangente com zona plastificada e barra escoada; tolerância contra fibras apertada (1e-5); convergência monotônica
  das fibras; erro real da tangente com n fracionário declarado no docstring; leitura conservadora da D-223
  (pico 1,10·0,85·ηc·fcd) escrita no código e na D-223. Suíte: 30 testes do item; suíte completa 2743 passou.
- Pendências: tangente com n fracionário poderia usar Gauss-Jacobi (só velocidade do Newton); diagrama retangular
  simplificado (λ, αc) da proposta 3.1 para comparação fica para o U.3.

## 12/11/2026 — U.0 aceito
VALIDADO por Eng. Rodrigo em 12/11/2026 (09h35, Cuiabá): "aceito o ADR". ADR-0011 aprovado; U.0 marcado [x]. Próximo: U.1.

## 12/11/2026 — P.4d Propostas de resolução das colisões

- `estructo/colisao/propostas.py` traz uma proposta por situação (PLANEJAMENTO 12.4). Cada uma tem nome de comando
  estável e é uma diferença barra antes → depois, com desfazer:
  - C1 e C2: desloca a barra de bitola menor do que falta;
  - C3: recua a barra para dentro;
  - C5: encurta a ponta até o cobrimento, pelo envolvente;
  - C4: não tem proposta automática;
  - nó viga–pilar: desce os negativos da viga que passa por baixo, com a perda em d.
- Os deslocamentos são arredondados para cima ao milímetro.
- `SessaoColisao` é o menu de avisos. O nó substitui os C1 dos seus cruzamentos, e a sessão filtra por classe e por
  elemento. Recusar tira o item da lista. Aceitar só vale para a lista explícita de índices e ignora a proposta cuja
  barra outra já mudou. Depois de aceitar, a sessão verifica de novo.
- As ocorrências passaram a dizer qual barra mover e em que sentido. `Face.mais_proximo` dá o ponto da face.
- Revisão:
  - a proposta só vale se a barra nova formar curva (senão vira «nenhuma»);
  - o aceitar é atômico;
  - o nó só esconde os C1 dentro do pilar e não esconde quando está recusado;
  - o C3 e o C5 da mesma barra aparecem os dois.
- `tests/test_colisao_propostas.py` tem 9 testes com oráculos à mão: recuo de 5 mm, deslocamento de 2 mm (1,35 → 2),
  afastamento de 3 mm (2,8 → 3), corte de 131 mm, descida de 13 mm e desfazer.
- A tela do menu vai junto com a vista 3D (P.4e). A frente troca agora para o P.6a, escolha do Eng. Rodrigo no cartão
  (12/11 13h22). P.4e–P.4g ficam para a volta.

## 12/11/2026 — P.4c C4 concretagem e nó viga–pilar

- `ocorrencias.concretagem`: C4 (média) quando a camada de cima das longitudinais de uma viga não deixa nenhum vão
  livre, pelo envolvente, para a agulha do vibrador (45 mm, D-152).
- `ocorrencias.nos_viga_pilar`: reconhece negativos de duas vigas que se cruzam em planta dentro de um pilar e se
  interpenetram. Para cada viga, calcula quanto ela desce se passar por baixo (vale para todos os cruzamentos do nó) e
  quanto isso tira da altura útil d. Propõe a prioridade (D-152) e mostra a alternativa.
- `Barra3D.elemento`: diz a que viga ou pilar a barra pertence.
- Revisão: o C4 varre o comprimento por faixas (barra corrida por vários vãos, negativos de apoios diferentes).
- `tests/test_colisao_no_concretagem.py` (9 testes, oráculos à mão): 36,6 mm < 45 mm; descida de 12,9375 mm; desnível
  parcial de 7,9375 e 17,9375 mm; viga mais alta por cima.
- Lista: o custo do C3 cresce com o número de faces, e um pavimento inteiro vai pedir BVH nas faces (revisão do P.4b).

## 12/11/2026 — P.4b Hospedeiro e classes C2, C3 e C5

- `estructo/colisao/hospedeiro.py`: o hospedeiro é um prisma de contorno qualquer, com coordenadas locais.
  - Os trechos de barra dentro dele são exatos, inclusive em contorno não convexo.
  - As faces externas descontam os furos dos vizinhos convexos (Sutherland–Hodgman).
  - A distância exata de segmento a uma face com furos é o mínimo entre a distância às arestas da borda e a distância
    ao plano nas pontas que projetam na região externa.
- `ocorrencias.py`:
  - C5: barra fora da união dos hospedeiros.
  - C3: cobrimento à face externa; nominal é grave, só com o envolvente é leve.
  - C2: espaço livre entre longitudinais paralelas com sobreposição, pela NBR 6118:2023 18.3.2.2 e 18.4.2.2 (conferido
    no texto da 2023 na pasta privada; 20 mm, ø, 1,2·dmax na horizontal e 0,5·dmax na vertical).
  - `verificar` junta as classes.
- Revisão: o C3 passou a medir até a borda da união (faces de todos os hospedeiros), caso da capa sobre laje.
- `tests/test_colisao_hospedeiro.py` (15 testes, oráculos à mão), com viga 20 × 50 chegando a pilar 40 × 40:
  - a face interna não cobra cobrimento;
  - a barra do pilar abaixo da viga tem cobrimento de 1,5 cm;
  - a face com furo dá √(0,2² + 0,1²);
  - mostra C2 horizontal e vertical e as exceções de emenda e estribo.
- D-151 aberta: dmax 19 mm e vizinho não convexo sem furo.

## 12/11/2026 — P.4a Núcleo da colisão de armaduras

- Pacote novo `estructo/colisao/` (sem Qt):
  - `barra3d.py`: a barra no espaço com a curva exata. Cada canto vira um arco de raio no eixo (pino da NBR 6118 pelo
    `barra.py`), e o comprimento desenvolvido sai dos retos e arcos. A colisão usa cápsulas: o arco vira cordas com
    flecha ≤ 0,5 mm e a flecha soma no raio. Há dois diâmetros (nominal e envolvente, D-150), e `de_ferro` põe no
    espaço o ferro do documento 2D.
  - `distancia.py`: distância exata entre segmentos (Ericson 2005, 5.1.9).
  - `indice.py`: BVH de caixas.
  - `ocorrencias.py`: interpenetração C1, uma por par de barras. As exceções vêm pelo papel: estribo × longitudinal
    e emenda ou feixe declarados só contam com os diâmetros nominais.
- Revisão aprovada; fator envolvente passou para 1,15 (D-150). `tests/test_colisao_nucleo.py` (17 testes, oráculos à mão): distâncias, barra em L (1,487124 m), estribo fechado,
  5 cordas no arco de 90° com r = 30 mm, C1 em barras cruzadas e no arco da dobra, exceções, BVH contra força bruta.
- A P.4 foi quebrada em P.4a–P.4g. A P.4g para em AGUARDA VALIDAÇÃO (G03A). A frente segue pela P.4 por orientação do
  coordenador, enquanto o cartão P.6a / P.4 / L e a D-149 esperam o Eng. Rodrigo.

## 12/11/2026 — K.9b3, ferramenta Escada na planta (fecha a K.9b)

- Lajes › Criar › Escada: dois cliques (pé e topo da linha de subida, no meio da largura); o segundo lança e volta ao
  Selecionar; U desfaz o pé; prévia com o retângulo do lance. O topo fica no nível da planta e o pé na planta de baixo
  (planta que se repete: a altura dela); n = desnível / 17,5 cm arredondado, espelho = desnível / n (fecha exato) e piso
  = comprimento / (n − 1) (`modelo/escadas.parametros_por_dois_pontos`). Criação pelo comando de domínio `criar`.
- Planta: figura "Escada" com contorno, divisas dos degraus e seta de subida (`escadas.linhas_da_planta`), título ao
  lado da seta; parte "Escada" no esquema de plotagem (contorno, degraus e seta) e item Escadas nos parâmetros de
  visualização (aba Lajes).
- Painel: nome, largura, espessura, espelho, piso, desníveis do pé e do topo, número de espelhos e linha de subida;
  alterações pelo comando `alterar` (validação e Ctrl+Z do H.2, caminho do MCP). Seleção, apagar, selecionar
  semelhantes e Copiar planta (grupo Escadas) incluem a escada.
- Testes: `tests/test_escada_k9b3.py` (oráculos à mão no cabeçalho: 17 espelhos de 3/17 m e pisos de 0,30; Tipo
  repetido com 16 de 0,18; divisas e seta do lance do K.9b2; figura; Copiar planta; tela por cliques, arquivo, Delete
  e Ctrl+Z; painel pelo domínio, com a recusa do espelho que não fecha). Suíte: 2644 passam.
- Capturas: `docs/capturas/K9b3-escada.png` e `K9b3-escada-painel.png`.
- Pendências: a escada desenha só na planta ativa (sem vizinhos); patamar como elemento e escada em L/U ficam para depois
  do K.3d.

## 12/11/2026 — Q.5a e Q.5c: Blévot (B1) e treliça espacial gerada (B3), um pilar; ADR-0010 aprovado

- VALIDADO por Eng. Rodrigo em 12/11/2026 09h03: "aceito o ADR" (ADR-0010 aprovado como proposto). Nota de
  implementação no ADR: a treliça é resolvida pelo método das forças em `bielas.py`, não pelo kernel do ADR-0009.
- `estructo/fundacoes/blocos/geometria.py`: integrais de polígono (área, momentos estáticos e de inércia), recorte por
  semiplano, eixos principais e repartição da seção do pilar em quartos ou, em pilar-parede, em faixas (D-204).
- `estructo/fundacoes/blocos/bielas.py`:
  - B1 Blévot para 2, 3 e 4 estacas, com os limites de nó da 22.3.2.
  - B3 em um pilar. A seção é dividida em sub-regiões pela σ linear, e as bielas entram na faixa 0,57 ≤ tg θ ≤ 2
    (22.3.1). Uma estaca sem biela na faixa liga ao nó mais próximo, com aviso. Também entram as barras da região
    nodal, os tirantes pelo contorno ou por Delaunay e o tirante superior entre pilares.
  - Os nós das estacas ficam no eixo da estaca, na cota do tirante. O momento da mudança de cota dos cortantes volta
    ao pilar, e assim a treliça fecha o equilíbrio de momentos.
  - O cortante e a torção vão aos nós de modo que Σ r × f seja exato no ponto do pilar, e o equilíbrio dos nós é
    conferido antes de resolver.
  - Há duas soluções. A elástica é a energia complementar mínima com as bielas só comprimidas, um programa
    quadrático no espaço nulo do equilíbrio (SLSQP). A de mínimo aço é uma programação linear (HiGHS) em que a tração
    na região nodal entra como fendilhamento (D-213) e o tirante inferior comprimido é concreto (D-214).
  - Recusa, com motivo: estaca tracionada, sub-região tracionada e topologia sem solução só com bielas comprimidas
    (ficam para o Q.5d e o Q.5e).
- `tests/test_blocos_bielas.py`, com 20 testes:
  - geometria;
  - Blévot de 2, 3 e 4 estacas à mão;
  - B3 = Blévot no bloco simétrico (2 e 4 estacas);
  - B3 com momento;
  - 4 estacas com momento e topologia fixa, por equilíbrio dos nós à mão (geometria de Gomes 2015, só conferência);
  - dois pilares com pilar-parede;
  - recusas;
  - equilíbrio aleatório nas duas soluções;
  - cortante e torção com momento, com e sem mola transversal e com pilar excêntrico, pela soma das forças e dos
    momentos dos nós.
- Revisor, rodada 1: REPROVADO. O cortante e a torção não fechavam o momento dos nós, e o critério do Q.5a tinha sido
  rebaixado. Ambos foram corrigidos: repartição pelo centro das forças, conferência do equilíbrio, recusa por resíduo
  e o Q.5a2 com o critério original. Também entraram a lista fina, a dedução do Blévot de 3 estacas, a D-214 e a
  elástica como programa quadrático. Rodada 2: APROVADO. Da lista fina, entraram o aviso de não convergência do SLSQP e a
  limpeza do LP; a verificação da biela horizontal entre as estacas fica para o Q.5f.
- Referências do Rodrigo (D-208, respondida em parte) catalogadas em `docs/blocos/REFERENCIAS-BLOCOS.md`. Os
  arquivos ficam em `privado/REF-BLOCOS/`. Regra do Rodrigo (09h04): só bibliografia técnica robusta vira oráculo.
- ROADMAP: novos Q.5h (CSFM) e Q.5i (stringer-panel). DUVIDAS: D-212 (cota do tirante) e D-213 (tração nodal).
- Pendências: Q.0b (D-200 a D-214), Q.5a2, Q.3a2 com fonte robusta (CRSI 2015, Santos et al. 2019).

## 12/11/2026 — S.2b2b-1: v_ref do pilar como referência do z local

- `portico.py`: o pilar grava v_ref = (−sen a, cos a, 0), a direção de h (z local), e o elo vertical (0, 1, 0); antes
  gravavam a direção de b (y local). `vista.eixos_locais` passa a ter uma regra só (z = v_ref ortogonalizado, y = z × x),
  como o ADR-0009, seção D. Os eixos locais do pilar não mudam (b em y, h em z); só a forma de gravar.
- MODELO-ANALITICO 2.3 e D-92 atualizados; testes do v_ref do pilar (`test_portico_espacial`, `test_vista_analitica`)
  trocados para a convenção aprovada. Os testes do solver com pilar (balanço nas duas direções e girado) passam sem
  mudança, o que confere que vista e solver continuam de acordo.
## 12/11/2026 — K.9b2, escada como carga nos apoios e importação do LANCE

- `analitico/escadas.py`: as duas pontas de cada escada de cada ocorrência (linha na largura, cota) e a grelha da cota
  de cada uma (planta ou nível auxiliar de qualquer planta).
- `analitico/cargas.py`: `carregar_grelha` põe metade de cada caso da escada em cada ponta, como carga linear na
  grelha da cota dela (repartida como a parede sobre laje, D-111), com aviso K9-ESCADA-APOIO; ponta sem grelha:
  K9-ESCADA-SEM-APOIO; ponta fora de viga e de laje: K9-ESCADA-LONGE. O pórtico avisa que a escada chega pela transferência da grelha (K.3d).
- `tqs/importar_ldf.py`: o `LANCE` com os quatro cantos com DFS vira `Escada` (pé e topo pelos DFS, espelho e piso pelo
  LANCE, espessura e cargas ADI como na laje). Mod-Padrão (privado): L8001 e L8002 importadas, pés e topos nas grelhas
  certas (patamar, Tipo e Fundação), projeto sem erro.
- Testes: `tests/test_escada_k9b2.py` (metade de 23,050 kN e de 4,80 kN em cada ponta, toda na VE1 e na V3; ponta sem
  grelha; nada muda sem escada) e dois em `tests/test_importar_ldf.py`. Hipóteses na D-114.
- Pendente: K.9b3 (tela).

## 12/11/2026 — U.0 Respostas do Eng. Rodrigo às dúvidas de pilares
- 09h11 (Cuiabá): D-220 aceita, com o método de projeto configurável nos critérios de pilares de forma clara (proposta,
  4.2); D-221, D-225 e D-233 (pyqtgraph) aceitas. Antes, 09h04: exemplos resolvidos de apostila não são oráculo (D-235, #265).
- Faltam o aceite da proposta e do ADR-0011 e a D-231 (imagem Eberick e pranchas). U.0 continua aberto.

## 12/11/2026 — S.2b2a: elo rígido e diafragma no solver

- `nucleo.Ligacao(mestre, escravo, gl)`: os GL escolhidos do escravo seguem o corpo rígido do mestre
  (u_e = u_m + θ_m × d, só com os GL do mestre da mesma lista). Eliminação por transformação (u = T·u_r,
  K_r = Tᵀ·K·T, F_r = Tᵀ·F; MGZ cap. 9, Cook et al. 9.2), sem barra de penalidade; cadeias resolvidas por substituição;
  GL escravo de duas ligações, ciclo e apoio em GL escravo dão ValueError. Reações pelo sistema reduzido.
- Adaptador: os elos ligados formam um corpo rígido com raiz no nó apoiado (dois apoiados: S2-ELO-APOIO); diafragma com
  o mestre só em UX, UY e RZ; escravo do diafragma que segue um elo sai do diafragma quando a raiz do elo está nele
  (senão S2-ELO-DIAFRAGMA). Elo com liberação, offset ou carga continua bloqueado. O elo não tem esforço no resultado.
- Testes: `tests/test_solver_ligacoes.py` (7: braço rígido na ponta do balanço, PL³/3EI + PaL²/2EI; diafragma em
  translação e giro de dois pilares, Mz = 2k(d/2)²θ + 2(GJ/h)θ; o diafragma não vincula UZ; cadeia; inválidos) e no
  `test_solver_snapshot.py` o pilar de canto que muda de seção (δ + θ·3 no topo) e o pórtico com diafragma (escravos no
  corpo rígido do mestre, equilíbrio).
- Pendências: S.2b2b (D-183, Iyz no pórtico, v_ref no `portico.py` depois do K.9a).
## 12/11/2026 — P.6a preparo: padrão de detalhamento do SapataCalc levantado

- `docs/desenho/REFERENCIA-SAPATACALC.md`: camadas, escala (1:25 até 2 m, senão 1:50), texto de 2 mm no papel, arranjo
  da folha (planta, cortes A-A e B-B, croquis, estribos, tabela, notas), chamadas, arredondamentos, tabela de aço com
  grupo por sapata e resumo sem perdas; diferenças para o Estructo e proposta de formato e tolerâncias do P.6a.
- Serve também à frente de blocos (Fase Q), que pediu o levantamento.
- D-149 aberta.
- AGUARDA VALIDAÇÃO: formato da aplicação de sapata e tolerâncias da comparação com o DXF do SapataCalc (seções 9 e 10).
## 12/11/2026 — K.9b1, escada (lance) no domínio

- `estructo/modelo/elementos.py`: `Escada` (linha de subida do pé ao topo, largura, espessura perpendicular à rampa,
  espelho, piso, desníveis do pé e do topo, cargas em projeção horizontal) em `Pavimento.escadas`; `validar_escada`
  (dois pontos distintos, dimensões positivas, topo acima do pé, espelhos fecham o desnível; comprimento diferente de
  (n − 1) pisos é aviso). Arquivo, IDs, revisões e comandos (alterar, mover, girar, espelhar, estender) como os outros
  elementos da planta.
- `estructo/modelo/escadas.py`: espelhos, comprimento, 1/cos α, espessura média h/cos α + e/2, área em projeção,
  volume, contorno e degraus.
- `cargas/somatorios.py`: peso próprio do lance e cargas na área em projeção, numa parcela própria.
- `geometria/solidos.py`: um prisma por degrau na vista 3D (tipo "Escada").
- Testes: `tests/test_escada_k9b1.py`, oráculo à mão (lance de 1,40 m com 8 espelhos de 17,5 e 7 pisos de 28 cm,
  1,20 × 1,96 m, laje de 10 cm: 0,483159045 m³ e 12,079 kN; conferido pela soma dos triângulos dos degraus e da laje
  inclinada). Hipóteses na D-115.
- Revisão: exceções por ocorrência da escada validadas, listadas e remapeadas ao duplicar o edifício; volume não
  positivo fora do somatório; aplicar os Dados do edifício mantém as escadas.
- Pendente: K.9b2 (carga nos apoios e importação do LANCE) e K.9b3 (ferramenta, desenho em planta, painel, árvore,
  busca e copiar planta com escadas).

## 12/11/2026 — P.5 DXF do editor: exportar por níveis e reabrir com os ferros

- `estructo/desenho/dxf_documento.py`:
  - `exportar(doc, caminho, unidade="cm", tabelas=None)`: uma camada por nível (tabela de conversão do tipo ou
    `N007-Ferros`, cor = número), primitivas, ferros pela representação da P.3d2 e tabelas da P.3g2 com textos no
    estilo Romans (romans.shx, âncora no meio da base), Texto e Nota (TEXT), cotas linear e alinhada (DIMENSION),
    Hachura (HATCH); as outras anotações como POINT. Cada entidade leva o id em XDATA "ESTRUCTO"; o JSON de cada
    objeto vai num XRECORD do dicionário "ESTRUCTO_OBJETOS" e o cabeçalho (tipo, nome, escala, níveis, unidade,
    ordem) num XRECORD do dicionário raiz.
  - `abrir(origem)`: o que tem XDATA volta igual (`para_dict` idêntico no teste de ida e volta); o resto entra pelo
    importador da J.20b nas coordenadas do arquivo (`importar(..., entidades=, no_canto=False)`), num nível por
    camada (o de mesmo nome ou um novo). DXF de fora inteiro abre como desenho simples. D-148.
- Telas: botão "Exportar DXF…" no editor de detalhe; "Importar DXF…" da janela Detalhes típicos reabre o DXF do
  editor com os ferros e a escala dele (id novo).
- Testes: `tests/test_dxf_documento.py` (17) e um no editor (exportar e reabrir na biblioteca). Captura:
  `docs/capturas/P5-exportar-dxf.png`.
- Revisão aprovada; o primeiro menor foi tratado logo: o JSON dos objetos saiu do XDATA (limite de cerca de 16 KB por
  entidade no AutoCAD) para um XRECORD por id no dicionário "ESTRUCTO_OBJETOS"; a entidade leva só o id e o cabeçalho
  traz a ordem. Com isso, apagar no CAD o desenho de um objeto não o perde, e registro ausente ou ilegível entra no
  relatório. Nomes da tabela de conversão passam pelo filtro de caracteres.
- Lista: reabrir não conhece a tabela de conversão (desenho de CAD numa camada convertida cria nível novo); Texto e
  Nota sem o estilo da fonte deles; Nota de várias linhas vira uma linha (MTEXT resolveria).
- Pendente para conferir no Windows: abrir o DXF no AutoCAD/TQS com romans.shx e ver as cotas (dimstyle padrão).
- Próximo: P.4 [validação] (3D e colisões) ou P.6, conforme a ordem combinada.

## 12/11/2026 — Q.1 (primeira leitura), Q.2a, Q.3a e Q.3b: contrato do bloco e reações do bloco rígido
- Q.0: o Eng. Rodrigo escolheu "Bloco rígido completo primeiro" (08h38). ADR-0010 segue Proposto; D-200 a D-211 abertas,
  menos a D-209: quatro pranchas de blocos do escritório recebidas (08h40), guardadas em `privado/REF-BLOCOS/` (obra
  de cliente, fora do repositório) e resumidas em `docs/blocos/PADRAO-DESENHO-BLOCOS.md`.
- `estructo/fundacoes/blocos/contrato.py` (novo): `Bloco`, `Estaca` (inclinação, azimute, rigidez axial e transversal,
  admissíveis), `PilarNoBloco` (polígono e rotação), `Esforcos` (N > 0 compressão, momentos pela mão direita nos eixos
  globais, igual à frente de pilares), `Carregamento`, peso próprio a 25 kN/m³ (NBR 6120, tabela 1).
- `estructo/fundacoes/blocos/reacoes.py` (novo): redução das ações ao centroide das cabeças; R1 Nokkentved (forma
  geral, 1 e 2 estacas, estacas alinhadas, recusa estaca inclinada e estacas diferentes); R2 bloco rígido de 6 GL
  (Schiel generalizado) com estacas inclinadas, rigidez própria e mola transversal; o que o estaqueamento não absorve
  sai como força e momento não absorvidos, com aviso (D-210).
- Testes: `test_blocos_reacoes.py` (22): oráculos à mão (quatro e três estacas, pilar excêntrico, eixos não
  principais, duas estacas, cavalete isostático com estaca inclinada, rigidezes diferentes, mola transversal), R2 = R1
  em 25 estaqueamentos aleatórios e equilíbrio do corpo rígido com estacas inclinadas quaisquer.
- Revisão: reprovada na 1ª rodada. Bloqueante de cálculo: sem rigidez axial informada o R2 usava a área (m²) contra a
  mola transversal (kN/m), proporção sem sentido; agora mola transversal exige rigidez axial em todas as estacas (teste
  novo de recusa e oráculo à mão com estaca inclinada e mola transversal acopladas). Também: Q.0 dividido em Q.0a
  (ordem, validado) e Q.0b (ADR-0010 e dúvidas, aberto); livro do Q.3a passou ao Q.3a2 aberto; o padrão de desenho
  ficou sem nenhum valor das pranchas da obra. Lista fina feita: estacas alinhadas em linha oblíqua, tolerância no
  formato das parcelas, R2 = R1 também no momento não absorvido.
- Pendências: Q.3b2 (cabeça engastada, estaca sem tração); Q.3a2 (livro, D-208); peso próprio sem descontar o volume
  das estacas embutidas e sem o solo sobre o bloco (D-206); Q.1 completo (critérios do TQS por prints, livros).
## 12/11/2026 — K.9a3, importação do PAX e consistência por nível (fecha o K.9a)

- `estructo/tqs/importar_ldf.py`: viga e laje com PAX n > 0 entram no nível auxiliar n (antes eram descartadas, D-98);
  PAX negativo (lance de escada) segue fora, com aviso, até o K.9b. Desnível do nível: o informado; sem ele, a altura
  dos lances de escada da planta (um só nível e lances iguais: espelhos × altura do espelho, `LajeLDF.degraus`); sem
  lance, a meia altura da planta de baixo. As duas últimas são hipóteses, com aviso (D-112). Apoio AV em viga de
  outro nível: aviso, o apoio fica pela geometria.
- `tools/importar_ldf.py`: `--pax "Tipo:1=1.40"`.
- `analitico/vista.py` e a vista analítica: a lista de modelos ganha "Grelha • planta • nível auxiliar n".
- `modelo/consistencia_planta.py`: vigas de níveis diferentes não se encontram. C-02 (mesmo alinhamento) e C-06 (nó
  quase coincidente) só comparam vigas do mesmo nível; no C-04 (viga solta) a viga do nível só se apoia em viga do
  mesmo nível e nos pilares cujo lance contém a cota do nível (mesma regra do pórtico do K.9a2).
  O lance é procurado pelas ocorrências (repetições do tipo), como no pórtico (revisão de 12/11/2026).
- Mod-Padrão (privado, fora do repositório): com Fundação, Tipo × 2, Cobertura e Reserv., o PAX 1 do Tipo sai com
  8 × 17,5 cm = 1,40 m (bate com os nós do pórtico do TQS em 1,40 e 4,20), patamar L9 e VE1 no nível 1, projeto sem
  erro na validação. As escadas L8001 e L8002 seguem fora (K.9b).
- Testes: `tests/test_nivel_auxiliar_k9a3.py` (C-02, C-04 e C-06 por nível, apoio da VE1 nos pilares que passam pela
  cota) e `tests/test_importar_ldf.py` (PAX pelo lance, pela meia altura e informado; leitura dos degraus).
- Limitação conhecida, de antes do K.9a: o C-04 da planta mais alta não vê os pilares que morrem nela (o lance do
  Estructo sai da planta para cima); no Mod-Padrão sem a Reserv. a V6 da Cobertura acusa C-04. Não muda com o K.9a3.
- Pendente: o C-03 (laje sem apoio) ainda não filtra por nível (laje do nível apoiada só em viga do nível 0 passa no
  C-03 e a grelha do nível acusa depois); captura da lista de modelos com a grelha do nível fica para o próximo lote.

## 12/11/2026 — U.0 Pilares: análise do que existe e proposta (frente nova)
- Pedido do Eng. Rodrigo (08h35): solver de pilares pelos métodos clássicos (curvatura e κ aproximados, N-M-1/r,
  método geral), esforços do pórtico, 2ª ordem, efeitos locais e localizados, dimensionamento, detalhamento,
  ferramentas de lâminas de pilar-parede e curvas e superfícies de interação em 2D e 3D.
- Inventário: nenhum app da família dimensiona pilar; FundaCalc `armadura.py` (seção circular de estaca até C50) vira
  conferência do núcleo novo; SapataCalc (arranque), Nokkentved (`Convencao`); modelo `Pilar` do Estructo (opção
  "Discretizado" ainda sem gerador); perfil de pilares do TQS V22 (lista de conferência); NBR 6118:2023 com a Emenda 1
  (15.8.1 λ ≤ 200, Figura 15.3, 15.7.3, 17.2.4.1); apostila de Kimura (2021) e aulas de Portela enviadas pelo
  Eng. Rodrigo, na pasta privada (fora do repositório), como fonte de oráculos.
- Novos: `docs/pilares/PROPOSTA-PILARES.md`, ADR-0011 (Proposto), PLANEJAMENTO 11.8 e gate G10P (v0.15), ROADMAP
  Fase U, D-220 a D-234.
- Sem código e sem testes nesta iteração (só documentação).

AGUARDA VALIDAÇÃO: aceite da proposta e do ADR-0011; respostas às D-220 (método de projeto), D-221 (alcance do método
geral), D-225 (pilar-parede), D-231 (imagem Eberick e pranchas) e D-233 (gráficos 2D).
## 12/11/2026 — K.9a2, pórtico e grelha no nível auxiliar

- `analitico/portico.py`: as vigas de cada nível auxiliar são geradas à parte, na cota do nível (nós no meio da alma em
  cota − desnível − DFS − h/2); o lance do pilar a que uma delas chega ganha nó na cota do nível (duas barras). Mesa
  colaborante só com lajes do mesmo nível; patamar e viga do nível fora do diafragma. Nada muda nos elementos do
  nível 0 (testes do pórtico, da grelha e das cargas sem alteração).
- `analitico/grelha.py`: `gerar(..., nivel=n)` e `niveis_da_planta`; a grelha do nível 0 deixa de fora os elementos dos
  níveis auxiliares. `analitico/cargas.carregar_grelha` só põe as cargas do nível da grelha (parâmetro do snapshot).
- Testes: `tests/test_nivel_auxiliar_k9a2.py`, à mão: lances de P1 e P3 partidos em 1,60 (P2 e P4 inteiros), nós da
  VE1 em 1,425, grelha do nível 1 só com a VE1 e PP de 4,90 kN (0,20 × 0,35 × 2,80 × 25).
- Pendente (K.9a3, feito): escolher a grelha do nível auxiliar na vista analítica e a importação do PAX do LDF.

## 12/11/2026 — P.3g3 Conferência contínua no editor

- `estructo_ui/janelas/editor_detalhe.py`: lista "Conferência" ao lado do desenho com os avisos de
  `relacao_ferros.conferir` (P.3g1), refeita a cada mudança do documento (também no desfazer); clicar num aviso
  seleciona os objetos apontados; o título mostra quantos avisos há.
- Teste: `test_conferencia_continua_lista_e_seleciona` (dois ferros iguais com marcas seguidas dão MESMA-FORMA; o
  desfazer apaga o aviso). Captura: `docs/capturas/P3g3-conferencia-ferros.png`.
- Fecha o P.3g. Pendências para a lista: marca visual na linha da tabela com MARCA-DIVERGENTE; medir a edição com 500
  ferros e uma tabela; textos do ferro no detalhe inserido na planta e âncora centro-baixo no DXF (P.5); posição da
  chamada editável.

## 12/11/2026 — P.3g2 Tabela de ferros e resumo de aço no documento

- `relacao_ferros.TabelaFerros` (tipo ferros ou resumo, origem = canto de cima à esquerda, elemento, perdas),
  `validar_tabela`, `tabela_de_dict`, `desenho_do_objeto` e `caixa_do_objeto`: o objeto só guarda onde fica; o conteúdo
  sai dos ferros do documento a cada desenho, então a tabela acompanha qualquer mudança (editar, desfazer, apagar).
- `documento.py`: campo `ObjetoDesenho.tabela` (um só entre primitiva, anotação, ferro e tabela), gravação e leitura,
  caixa no ponto de inserção; `para_detalhe` deixa as tabelas de fora (D-147).
- `comandos_documento.py`: mover, copiar, rodar, espelhar, escalar e estender levam só a origem (a tabela fica de pé e
  no tamanho do texto); grip único na origem.
- Ferramentas "Tabela de ferros" e "Resumo de aço" (um clique), botões na linha Ferros do editor; a vista desenha a
  tabela com os textos em Romans e a refaz em toda edição; Enquadrar inclui o tamanho de agora da tabela; snap no ponto
  de inserção. Colunas alargadas para caber o cabeçalho.
- Revisão aprovada na 1ª rodada. Da lista: a vista só refaz as tabelas quando a edição toca um ferro; o snap da tabela
  é só o ponto de inserção (a caixa no índice é a origem); falta medir o tempo por edição com 500 ferros e uma tabela.
- Testes: `tests/test_tabela_no_documento.py` (14), mais vista e editor. Captura: `docs/capturas/P3g2-tabela-de-ferros.png`.
- Próximo: P.3g3 (conferência contínua no editor).

## 12/11/2026 — P.3g1 Tabela, resumo e conferência pelos ferros do documento

- `estructo/desenho/relacao_ferros.py`: `posicoes(doc, elemento)` (uma `ferros.Posicao` por marca, quantidade somada,
  faixa pela `distribuicao`, comprimento pelas externas em cm, D-139), `tabela`, `resumo` (módulo `ferros` da F.3, perdas
  de 7,5 % da D-06), `conferir` (MARCA-DIVERGENTE, MESMA-FORMA, ESTRIBO-SEM-GANCHOS, BARRA, INVALIDO, cada aviso com os
  objetos; ESPACAMENTO-DIVERGENTE), `desenho_tabela` e `desenho_resumo` (grade e textos em Romans, cabeçalho 2,5 mm e corpo 2,0 mm do catálogo
  de armação, âncora centro-baixo como os textos do ferro).
- Nada é guardado: tudo sai dos ferros a cada pedido, então a tabela acompanha o desenho (a ligação no documento é a
  P.3g2). D-146 (marca com ferros diferentes) aberta com hipótese conservadora.
- Revisão: reprovado na 1ª rodada (marca com bitolas diferentes pesava tudo na bitola do ferro mais comprido e
  subestimava o resumo: 37 kg contra 58 kg). Corrigido: resumo ferro a ferro, linha da tabela pelo ferro de maior
  massa; espaçamento nominal da faixa; aviso de espaçamentos diferentes.
- Teste: `tests/test_relacao_ferros.py` (13), oráculos à mão (faixa de 10 estribos, 122 cm pelas externas, massa
  linear da NBR 7480, totais do resumo com perdas).
- Próximo: P.3g2.

## 12/11/2026 — Q.0 Blocos sobre estacas: análise do que existe e proposta (frente nova)
- Pedido do Eng. Rodrigo (08h26): solver de blocos de coroamento rígidos e flexíveis, vários pilares de qualquer forma,
  vários métodos comparados, bielas e tirantes, visualizador 2D e 3D e DXF fiel ao escritório.
- Inventário: FundaCalc `blocos/` (Nokkentved 2.0.0, só reações de bloco rígido com estacas verticais), repositório
  Nokkentved (versão antiga, não é fonte), SapataCalc (padrão de desenho `armacao.py`/`cad.py` e placa sobre molas
  `plate.py`), MuroCalc `bloco_estacas.py` (Blévot por metro), CalcPunc (punção), FundaCalc `analise.py` (molas);
  NBR 6118:2023, 22.3 e 22.7 (itens resumidos); ajuda do TQS V22 sobre os modelos simplificado, grelha e bielas e
  tirantes, e os edifícios de teste com blocos da instalação.
- Novos: `docs/blocos/PROPOSTA-BLOCOS.md`, ADR-0010 (Proposto), PLANEJAMENTO 11.7 e gate G10B (v0.14), ROADMAP
  Fase Q, D-200 a D-211.
- Sem código e sem testes nesta iteração (só documentação).

AGUARDA VALIDAÇÃO: aceite da proposta de blocos (ordem de entrega, método de projeto, ADR-0010) e respostas às
D-200 a D-211.
## 12/11/2026 — S.2b1: o modelo analítico no solver

- `estructo/analitico/solver/snapshot.py`: `resolver_snapshot(snap, caso)` monta o `nucleo.Problema` a partir do
  `AnalysisSnapshot` (Ecs = αi·Eci, NBR 6118 8.2.8; Gc = Ecs/2,4, 8.2.9; modificadores do conjunto do caso; z local de
  `vista.eixos_locais`, então a troca do v_ref do pilar no gerador fica isolada; offsets rígidos; liberações; vínculos;
  molas numéricas; GL inativos; cargas do caso) e devolve deslocamentos, reações e esforços pelos IDs do snapshot.
- Tabela `CAPACIDADES`: bloqueiam com diagnóstico o elo rígido (S2-ELO; pilar que muda de seção, encontro de vigas), as molas G7, G11 e P1 (regra de rigidez desconhecida, D-183), o
  diafragma, a formulação de Timoshenko (D-181), offset não rígido e seção com Iyz no pórtico; molas P18 de unidade a
  conferir entram com aviso. Viga T de borda na grelha: com UX, UY e RZ inativos, flexão restrita, só Iy entra.
- Testes (`tests/test_solver_snapshot.py`, 13): viga biapoiada na grelha (5qL⁴/384EI, qL²/8, qL/2), pilar em balanço
  nas duas direções e girado 90° (qL⁴/8EI: confere os eixos locais do pilar), fA = 3 do ELU vertical no encurtamento,
  molas da base, equilíbrio da grelha com laje (reações = balanço das cargas), bloqueios e mecanismo.
- Pendências: S.2b2 (elo rígido, D-183, diafragma, Iyz no pórtico, v_ref no `portico.py` depois do K.9a). Achado: a viga reta
  isolada na grelha é mecanismo em RX (nada impede o giro em torno do eixo); na grelha real as transversais impedem.

## 12/11/2026 — P.3f Renumerar com prévia
- `comandos_documento.py`: `proposta_renumeracao` (ferros iguais com a mesma marca, na ordem do documento, D-144) e
  `renumerar_ferros` (todos ou só os escolhidos, num passo de desfazer; sem ferro é recusa, já numerado é vazio).
- `estructo_ui/janelas/renumerar_ferros.py` (novo): a prévia "N5 → N1" com a chamada de cada ferro, todos marcados.
  Botão "Renumerar…" no editor de detalhe.
- Testes: `test_renumerar_ferros.py` (numeração à mão com L girado e espelhado, reto do mesmo comprimento, outra
  bitola; estribo começando em outro canto e no outro sentido; só os escolhidos; desfazer) e um em
  `test_editor_detalhe.py`.
- Revisão: reprovada na 1ª rodada porque a chave usava as dobras em módulo e juntava U e Z na mesma marca. Agora as
  dobras entram com o sentido de giro, e o espelho troca todos os sinais juntos (teste U ≠ Z, U = espelhado =
  invertido, L fechado espelhado e rodado). Medidas limpam o ruído antes de arredondar. Renumerar só parte dos
  ferros é recusado quando a marca nova cairia em ferro diferente. Vértice sem dobra sai antes da chave.
- Próximo: P.3g (tabela de ferros e resumo de aço ligados).

## 12/11/2026 — P.3e Transformar linha em ferro
- `comandos_documento.linha_em_ferro`: cada linha ou polilinha selecionada vira ferro genérico com o mesmo eixo, no
  mesmo lugar da lista, com o mesmo id e nível (polilinha fechada vira estribo fechado, sem ganchos); marcas seguintes
  à maior do documento; recusa círculo, arco, anotação, ferro e eixo que não seja barra; um Ctrl+Z volta tudo.
- Editor de detalhe: botão "Linha em ferro" (usa as opções do ferro na seleção).
- Testes: `test_linha_em_ferro.py` (id, nível, marcas 4 e 5, comprimento do L e do estribo fechado com os oráculos
  da P.3a, desfazer, recusas) e um em `test_editor_detalhe.py`.
- O uso sai da forma: polilinha fechada vira estribo, o resto longitudinal (o comando aceita outro), sem ganchos
  (D-143). Revisão aprovada; para a lista: aviso "estribo sem ganchos" na P.3g e opção de ganchos na conversão.
  Próximo: P.3f (renumerar com prévia).

## 12/11/2026 — P.3d4 Grips do ferro
- `ferro_desenho.py`: campo `pontas_gancho` ([início, fim]: vértices de gancho em cada ponta, 1 para 90° e 135°, 2
  para 180°), `grupo_do_vertice` (o canto e o gancho andam juntos; no estribo, os dois ganchos do mesmo canto),
  `mover_grip` (vértices do eixo e as duas pontas da faixa) e `pontos_do_grip`. As ferramentas da P.3d3 preenchem as
  pontas. `comandos_documento.mover_vertice` usa esses grips no ferro e valida; `editar_ferro` não muda o eixo de um
  ferro com ganchos nem `pontas_gancho` (o eixo muda pelos grips, com o gancho inteiro e a ponta mínima intacta).
- `documento_vista.py`: o ferro mostra um grip por vértice e um em cada ponta da faixa. O trecho reto muda de
  comprimento pelo grip do canto (o gancho vai junto).
- Testes: `test_grips_ferro.py` (canto com gancho de 90°, ponta do gancho, gancho de 180°, os dois ganchos do
  estribo, pontas da faixa com a quantidade nova, recusas) e um em `test_vista_documento.py`.
- Revisão: reprovada na 1ª rodada porque o grip do vértice vizinho ao canto girava o trecho e deixava o gancho com
  outra dobra e ponta abaixo da mínima (sonda: 0,0615 m contra 8ø = 0,08 m). Agora o gancho gira em volta do canto
  junto com o trecho em que nasce (`_girar_gancho`), e a dobra e a ponta ficam as desenhadas; os testes repetem a
  sonda (reto com gancho de 90°, grips 0 e 1, e o canto do estribo vizinho ao fecho). Duas expectativas do teste
  antigo (só translação do gancho) mudaram com a regra.
- P.3d concluído. Para a lista: a prévia do arrasto mostra só o vértice puxado (o gancho aparece no lugar ao soltar);
  posição da chamada editável; gancho girado que cruza o ferro ou sai do estribo (conferência contínua, P.3g).
  Próximo: P.3e (transformar linha em ferro).

## 12/11/2026 — P.3d3 Inserir e editar ferros no editor
- `estructo/desenho/ferramentas_ferro.py` (novo, sem Qt): ferramentas "Ferro reto" (início e fim, ganchos para um
  lado), "Estribo" (dois cantos das medidas externas), "Grampo" (duas faces externas), "Ferro genérico" (vértices,
  Enter conclui, C fecha) e "Faixa" (no ferro selecionado, pelo `editar_ferro`); marca automática (a maior do
  documento mais 1); recusa devolve o último ponto. Entram no registro de `ferramentas_documento`.
- `estructo_ui/janelas/ferro.py` (novo): janela do ferro (aço, bitola nominal do aço, marca, quantidade, espaçamento
  em cm com vírgula, pino, ganchos e lado). No editor de detalhe: linha "Ferros" com as cinco ferramentas, "Opções do
  ferro…" (valem até fechar) e "Editar ferro…" (bitola, aço, marca, quantidade, pino e espaçamento da faixa, com
  desfazer). O C fecha também o ferro genérico.
- Testes: `test_ferramentas_ferro.py` (coordenadas à mão do reto vertical com ganchos, estribo nos dois sentidos de
  canto, grampo, genérico, marca seguinte, recusas, faixa) e três em `test_editor_detalhe.py` (caminho na tela até
  gravar os ferros na biblioteca; janela do ferro). O teste do registro de ferramentas ganhou os cinco nomes.
  Captura: `docs/capturas/P3d3-ferros-no-editor.png`.
- Revisão: reprovada na 1ª rodada porque trocar a bitola de um ferro com ganchos deixava a ponta fora do mínimo da
  norma sem aviso. Agora o `Ferro` marca `ganchos_no_eixo` (reto ou genérico com gancho, estribo, grampo) e o
  `editar_ferro` recusa trocar bitola, aço, pino ou uso nele ("apague e desenhe de novo"); a janela desabilita esses
  campos. Corrigido também o "automática" no lugar da marca 1 na edição. Para a lista: estribo só alinhado aos
  eixos; opções do ferro valem até fechar o editor; regenerar os ganchos com a bitola nova (guardar os parâmetros do
  gerador) fica para depois.

## 12/11/2026 — P.3d2 Desenho do ferro
- `ferro_desenho.py`: `eixo_desenhado` (cada dobra vira o arco de raio no eixo tangente aos dois trechos, como na
  P.3a), `texto_chamada` ("[qtd] N<marca> ø <bitola> C=<cm>", comprimento pela convenção da D-139) e `representacao`
  (eixo, faixa com linha e marcadores de 0,75 mm de papel, texto da faixa em 1,7 mm e chamada em 2,0 mm, os dois em
  Romans, ao longo do traço e virados para leitura, a 1 mm acima dele).
- `documento_vista.py`: o ferro é desenhado pela representação, com os textos centrados no ponto como filhos do
  traço. `detalhes_tipicos.expandir`: o ferro inserido na planta aparece com as dobras e a faixa (sem os textos).
- Testes: `test_ferro_representacao.py` (arco da dobra à esquerda e à direita com centro e ângulos à mão, estribo
  fechado com o comprimento da P.3a, trecho sem dobra, faixa e textos, chamada com quantidade), o detalhe inserido
  em `test_ferro_documento.py` e o item da vista em `test_vista_documento.py`. Captura:
  `docs/capturas/P3d2-ferro-desenhado.png` (barra com ganchos, estribo com faixa e grampo).
- Revisão aprovada; corrigidos: a chamada vai para o lado de fora do ferro (oposto ao centro dos vértices; a
  expectativa do teste da barra em L mudou com a regra, não com o código), trecho curto para as dobras não desenha
  reta invertida, comprimento com meio centímetro arredonda para cima. Para a lista: textos do ferro no detalhe
  inserido (P.3g); a âncora centro-baixo dos textos do ferro precisa de tratamento na exportação DXF (F.5); posição
  da chamada editável (P.3d4).

## 12/11/2026 — P.3d1 Ferro como objeto do documento e do detalhe típico
- P.3d quebrado em P.3d1–P.3d4 no ROADMAP.
- `estructo/desenho/ferro_desenho.py` (novo, sem Qt): `Ferro` (eixo, bitola, aço, uso, fechada, pino, marca,
  quantidade, faixa opcional, tipo), `validar_ferro` (pela `Barra` e pela `Faixa`), `quantidade_total`,
  `transformar`, `caixa` e `de_dict` estrito.
- `documento.py`: `ObjetoDesenho.ferro` (um só conteúdo por objeto), `geometria(o)` (o eixo como polilinha),
  validação, gravação, caixa e ida e volta do detalhe típico. `detalhes_tipicos.py`: campo `ferros` (D-142),
  validação, leitura, caixa e o eixo no detalhe inserido. `comandos_documento.py`: mover, copiar, rodar, espelhar,
  escalar, estender e vértice levam o eixo e a faixa e recusam ferro inválido; `editar_ferro` novo.
- `documento_vista.py`: o ferro aparece pelo eixo, com snap nos vértices e grips (o desenho completo é a P.3d2).
- Testes: `test_ferro_documento.py` (coordenadas à mão em cada transformação, faixa junto, recusas, desfazer,
  biblioteca com níveis) e um teste da vista em `test_vista_documento.py`.
- Revisão aprovada; corrigidos: `editar_ferro` com pontos não iteráveis recusa limpo, caixa do detalhe com a faixa,
  caixa do ferro tolera ponto inválido. Para a lista: `separar_folha` ignora ferros (a folha vem só do DXF).

## 12/11/2026 — P.3c Faixas de distribuição, corrido e variável
- `estructo/desenho/distribuicao.py` (novo, sem Qt): `quantidade` (teto(L/s)+1), `Faixa` (comprimento, quantidade,
  espaçamento real, posições das barras, inclinada ou não), `texto_faixa` ("10 N5 ø 5 C/18"), `abscissas_variaveis`
  (trechos de espaçamento diferente, barra da divisa uma vez), `corrido` (peças comerciais de 12 m com emenda dada) e
  `variavel` (comprimentos em linha, total e médio). D-141 aberta (regras a conferir com o TQS).
- Testes: `test_distribuicao.py` com oráculos à mão (viga com estribos c/10–c/20–c/10, corrido de 30 m, variável de
  5 barras de 2 a 3 m).
- Revisão aprovada; corrigidos: espaçamento com meia unidade no texto ("C/12.5") e variável de uma barra com
  comprimentos diferentes recusado. Para a lista: última peça curta do corrido (D-141).
- A faixa liga-se ao ferro desenhado na P.3d. Próximo: P.3d (inserir e editar o ferro no editor).

## 12/11/2026 — P.3b Tipos paramétricos do ferro
- `estructo/desenho/tipos_ferro.py` (novo, sem Qt): `reto` e `generico` (ganchos de 90°, 135° e 180° nas pontas da
  barra aberta, para um lado), `estribo_generico` (polígono do eixo em qualquer sentido, fecho num vértice escolhido,
  ganchos para dentro), `estribo_retangular` (medidas externas, sobre o genérico, fecho no canto de cima à esquerda)
  e `grampo` (regras de estribo), todos gerando a `Barra` da P.3a; `ponta_minima` pelos itens 9.4.2.3 e 9.4.6.1
  (D-145).
- Testes: `test_tipos_ferro.py` com oráculos montados por partes (retos entre tangências, arcos e pontas), sem usar
  a fórmula por vértice do `barra.comprimento` (inclui estribo triangular e barra genérica com gancho).
- Revisão: reprovada na 1ª rodada por faltar o estribo genérico com ganchos e ganchos no genérico; feito, e
  corrigidos `lado` booleano e bitola inválida em `ponta_minima`. Para a lista (D-145): no estribo, os ganchos de
  180° se cruzam e os de 90° ficam sobre os lados no desenho 2D; afastar na representação da P.3d.
- Próximo: P.3c (faixas de distribuição).

## 12/11/2026 — K.9a1, nível auxiliar da planta (domínio, arquivo, 3D e telas)

- `estructo/modelo/__init__.py`: `NivelAuxiliar` (número, desnível em m positivo para baixo, nome),
  `Pavimento.niveis_auxiliares`, `desnivel_do_nivel` e a validação (número inteiro ≥ 1 e único, desnível finito e não
  nulo; laje e viga, inclusive nas exceções por ocorrência, só apontam nível que existe).
- `elementos.py`: `nivel_auxiliar` na viga e na laje (0 = nível da planta). Arquivo pelo `arquivo_provisorio`.
- `geometria/solidos.py`: topo da viga e da laje desce o desnível do nível (cota − desnível − DFS ou rebaixo).
- Telas: propriedade "Nível" da viga e da laje (planta ou nível auxiliar 1 a 9); coluna "Níveis aux." na aba
  Pavimentos dos Dados do edifício ("1 = 1,40; 2 = 0,70"). Correção junto: aplicar os Dados do edifício apagava os
  furos em viga e a volumetria das plantas.
- Testes: `tests/test_nivel_auxiliar_k9a.py`, oráculos à mão (viga 20 × 35 no nível de 1,40 m na cota 3,00: topo 1,60 e
  fundo 1,25; com DFS 0,10: 1,50 e 1,15; laje h 12: 1,60 e 1,48; viga do nível 0 sem mudança). Captura
  `docs/capturas/K9a-niveis-auxiliares.png`.
- Planta (`estructo/planta.py`): marca de nível e desnível da laje e da viga somam o desnível do nível auxiliar (o
  patamar mostra 1,60 e não a cota da planta). Validação limita o número do nível a 1 a 9, como o painel.
- Revisor: aprovado. Ficam para o K.9a2: pórtico e grelha ainda põem os elementos do nível auxiliar na cota da planta
  (sem aviso); a consistência C-02/C-04 não olha a altura (já valia com o DFS). Lista fina: captura do painel com a
  propriedade "Nível".
- Pórtico, grelha e importação do PAX ficam no K.9a2 e no K.9a3.

## 12/11/2026 — S.2a: núcleo do solver linear

- `estructo/analitico/solver/nucleo.py` (sem Qt; numpy e scipy): elemento de pórtico espacial de 12 GL (MGZ, cap. 4),
  eixos pela regra do ADR-0009 (v_ref = referência do z local), offsets rígidos (u_ponta = u_nó + θ × o), liberações
  por condensação estática com recuperação dos GL liberados, carga distribuída uniforme global pelas forças de
  engastamento perfeito, apoios, molas por GL, GL inativos (grelha), Cholesky em banda após RCM e SuperLU,
  `Mecanismo` para sistema singular (diagonal nula, Cholesky que falha ou resíduo alto).
- Testes: `tests/test_solver_nucleo.py` (10, oráculos à mão): balanço (axial, dois planos, torção), carga distribuída,
  biengastada, engastada-apoiada por liberação (com a rotação liberada), offset na ponta, carga excêntrica por offset
  (torção), elemento girado (CT-02), mola e GL inativos, mecanismo, banda × SuperLU com equilíbrio global.
- Ainda não lê o `AnalysisSnapshot` (S.2b): materiais, modificadores, molas G7/G11, diafragma e a troca do v_ref do
  pilar no gerador.
- Revisor, rodada 1: REPROVADO (mecanismo escondido: barras colineares giradas com RY e RZ liberados no nó do meio
  passavam no Cholesky por arredondamento). Corrigido: pivô do fator contra a diagonal original (Cholesky em banda
  e U da SuperLU); abaixo de `PIVO_RELATIVO` = 1e-10 é mecanismo (hipótese do S.2a; conferido sem falso positivo num
  pórtico de 1.859 nós com um em cada sete elementos 10⁶ vezes mais rígido). Também: `metodo` inválido, carga em GL
  inativo e mola em GL preso viram erro (ADR-0009, seção C); limite da banda por memória (2 GB) no lugar de 6000 GL;
  testes da liberação em RZ e na ponta i, da carga distribuída com offset e do mecanismo girado (14 no total).
- Revisor, rodada 2: REPROVADO (pivô da SuperLU comparado com a diagonal de outro GL: a coluna k do fator é a
  original argsort(perm_c)[k], e a `splu` trocava linhas). Corrigido: `splu` com pivô na diagonal e modo simétrico,
  comparação com `diag[argsort(perm_c)]`, teste `test_pivos_da_superlu_na_coluna_certa` (U_kk ≤ a_kk num pórtico de
  permutação não trivial); método inválido validado no início de `resolver`. Limite registrado: contraste de rigidez
  acima de cerca de 10⁸ entre barras do mesmo nó dá falso mecanismo (10⁸ passa, 10⁹ não); conferir com o elo rígido
  do S.2b. `MEMORIA_BANDA` (2 GB) conta só a matriz em banda; o pico da fatoração é cerca do dobro.
- Revisor, rodada 3: APROVADO. Lista para depois: sinais dos momentos (hoje com abs) e reações no teste da grelha.
- Hipótese registrada (D-182): a carga distribuída da barra vale só no trecho deformável (o contrato K.4b2 já a
  define assim); a parte sobre o trecho rígido do offset não entra.

## 12/11/2026 — S.1 aceito: ADR-0009 aprovado

- O Eng. Rodrigo aprovou o ADR-0009 "como proposto" em 12/11/2026 11h42 (cartão de decisão), com a regra do v_ref
  (D-92 decidida). scipy 1.18.1 (BSD) entra no `requirements.txt` e no LICENCAS.md. D-181 (cortante) segue aberta.
- Próximo: S.2 (kernel de produção). A troca do v_ref no gerador do pilar (`portico.py`) espera a liberação do
  coordenador (K.9a/K.9b mexem no arquivo).

## 12/11/2026 — S.1: ADR-0009 backend do solver (proposto)

- `docs/decisoes/ADR-0009-solver.md`: elemento, montagem, liberações, offsets e molas em código próprio; scipy (BSD)
  para a solução (Cholesky em banda com RCM, SuperLU como alternativa); PyNite (MIT) só como segundo cálculo nos
  testes; OpenSeesPy (não comercial sem contrato) e anaStruct (GPL) rejeitados. Licenças conferidas nas wheels.
- Protótipo `tools/ensaio_solver/kernel.py` (numpy, fora do app) e `tests/test_ensaio_solver.py` (5, fórmulas
  clássicas calculadas à mão: balanço, viga com a seção do contrato, balanço girado, biengastada, equilíbrio de pórtico
  espacial). Medição de desempenho até 115 mil GL
  no ADR (scipy instalado só no rascunho, não no projeto).
- ROADMAP: Fase S (S.1 a S.3). DUVIDAS: D-181 (cortante no elemento).

- Revisor, rodada 1: REPROVADO (o protótipo lia o v_ref como y local e trocava as inércias da viga do contrato; a D-92
  pedia a regra única no ADR). Corrigido: ADR com a seção D (v_ref = referência do z local em todas as barras), protótipo
  e testes nessa convenção, teste com a seção de `geometria.secoes`. Rodada 2: APROVADO.

AGUARDA VALIDAÇÃO: aprovar o ADR-0009 (backend do solver: código próprio + scipy BSD; PyNite MIT só nos testes),
decidir a D-92 (v_ref sempre como referência do z local; muda só o gerador do pilar) e responder a D-181 (o pórtico e
a grelha do TQS consideram a deformação por cortante?).

## 12/11/2026 — K.2e5a: pilar poligonal com lado inclinado

- `secoes.j_integracao_numerica`: J de polígono simples qualquer pela função de tensão de Prandtl, elementos
  triangulares lineares (triangulação por orelhas, refino pelos pontos médios, Richardson), gradientes conjugados em
  numpy (sem dependência nova). `propriedades_poligono` usa o numérico só com lado inclinado; o pórtico marca a seção
  com fonte "integracao_numerica" e o K2-SECAO deixa de valer para o poligonal.
- Testes: `tests/test_torcao_numerica.py` (6, oráculos de Timoshenko & Goodier) e
  `test_pilar_poligonal_com_lado_inclinado` no lugar do teste que esperava o erro (comportamento mudou).
- DUVIDAS: faixa nova da Análise D-180 a D-199 (pelo coordenador); D-180. Pendente K.2e5b (Perfil, sem catálogo).
- Antecipação consciente: o ROADMAP ligava a integração numérica ao G04; é propriedade de seção, não solver.
- Revisor: APROVADO. Da lista dele entraram: recusa de lados cruzados (SecaoInvalida), teste côncavo de
  invariância, nota do erro em côncavo (~0,3 %) no D-180 e a mensagem do K2-SECAO atualizada.

## 12/11/2026 — K.3d6a: comprimento máximo das barras da grelha

- Critério `grelha_barra_maxima` (1 m, CRITGRE; 0 desliga). Barra de viga ou de laje mais longa que o máximo vira
  n = teto(L / máximo) partes iguais; cada parte de viga leva o seu trecho do eixo físico (as cargas vão por ele) e só
  as pontas originais levam rótula. Regra conferida no FOR0003M.GRE (2,15 m em três partes de 0,717).
- Testes: `tests/test_grelha_barra_maxima.py` (4, oráculos à mão); `test_viga_inclinada_recebe_as_barras_de_laje`
  desliga o critério para manter o oráculo do K.3 (a V4 de 1,41 m seria dividida); contagens da central de critérios.
- Mod-Padrão: Fundação de 25 para 73 barras, Tipo 1384, Cobertura e Reserv iguais; nenhuma barra acima de 1 m.
- K.3d8c2 (linhas do capitel): o .GRE dá e/2 e largura do capitel / intervalos em x, mas não explica a direção y;
  registrado no D-99, sem implementar.
- Revisor: rodada 1 REPROVADO (faltava teste da divisão das barras de laje; corrigido com três testes: laje, tocos do
  G12 e viga inclinada; "5 cm ao contorno" voltou ao K.3d6b); rodada 2 APROVADO.

## 12/11/2026 — K.3d8c1: capitéis da nervurada

- `NervuraLaje.capiteis` (validação e arquivo), importação do CAPITEL do LDF, critérios
  `grelha_capitel_divisor_flexao` (1,6) e `grelha_capitel_divisor_torcao` (6) do NERVURA.DAT; na grelha, barra com o
  meio no capitel fica retangular com os dois divisores (`secao_da_laje` devolve também o fator de flexão).
- Testes: `test_capitel_divide_flexao_e_torcao` (grelha), `test_capitel_valida_e_passa_pelo_arquivo`, CAPITEL no LDF
  inventado do importador; contagens da central de critérios.
- Mod-Padrão: L1 e L4 da Cobertura com um capitel cada; 28 barras de capitel (o TQS tem 156, com linhas a meio
  intereixo dentro do capitel: K.3d8c2).
- Revisor, rodada 1: APROVADO. Lista fina para o K.3d8c2: barra dentro do pilar com G11 desligado usa a torção G1 e
  não o 6 do capitel; capitel que cruza o contorno entre duas lajes só divide na laje do centroide; falta teste de toco
  plastificado (G12) com o meio no capitel.

## 12/11/2026 — K.3d8b: grelha da nervurada pelas nervuras

- `grelha.nervuras`, `secao_da_laje` e `secao_nervura`: linhas da malha nas nervuras (intereixo da fôrma, a partir
  dos vazios), T da nervura nas barras com vazio ao lado, retângulo no trecho maciço. Erro K3-TIPO-LAJE fica para
  treliçada, fôrma unidirecional, nervurada sem vazios e fôrma girada fora dos eixos.
- Critério novo `grelha_divisor_torcao_nervuras` (100, padrão observado no .GRE do TQS).
- Testes: `tests/test_grelha_nervurada.py` (5; T da nervura à mão, retângulo do maciço, linhas, fôrma a 90°, erros);
  contagens da central de critérios.
- Mod-Padrão: a grelha da Cobertura sai sem erro (591 barras; .GRE 704), linhas nas mesmas abscissas do TQS, PP 20,86
  tf. Próximo: K.3d8c (maciço em 4 nervuras, capitéis, treliçada).
- Revisor, rodada 1: REPROVADO (direções da fôrma misturadas: as bases dos vazios usavam `vazio_*_x` como extensão em
  x; só aparecia em fôrma retangular). Corrigido com uma convenção única (`extensoes_do_vazio`, D-99) na grelha, no
  somatório, na validação e no importador do LDF; testes novos com fôrma retangular a 0° e a 90° e vazio cortado em
  fôrma retangular. Também: nervurada só com vazios cortados é erro (sem vazio inteiro para alinhar a malha).
- Revisor, rodada 2: APROVADO. Mod-Padrão regenerado com o ângulo da laje como eixo da fôrma: PP da Cobertura sem os
  pilares continua 20,86 tf. Para a lista: linha de pilar que caia dentro de um vazio; folga de 5 mm da sonda junto de
  vazio cortado.

## 12/11/2026 — K.3d8a: laje nervurada com fôrma e vazios

- `elementos.NervuraLaje`, `VazioLaje` e `Laje.nervura` (fôrma, capa, ângulo, enchimento, vazios inteiros ou cortados),
  validação (`problemas_da_nervura`) e leitura do arquivo, também na exceção por ocorrência.
  `formas_nervura.volume_do_vazio` (prismatoide) e `larguras_cortadas`.
- `somatorios`: nervurada com vazios pesa o volume de maciça menos os vazios; enchimento em parcela própria; vazio que
  invade viga ou pilar não desconta (aviso). Sem vazios, o peso de maciça de antes, com um aviso só.
- `importar_ldf`: NERV vira a fôrma e os `VNERV` vão para a nervurada que os contém (aviso para os de fora).
- Testes: `tests/test_laje_nervurada.py` (9: volume do vazio inteiro e cortado e peso à mão, exceção pelo arquivo,
  vazio sobre viga) e `test_lajes_cargas_e_descartes` (fôrma da LT2 à mão, vazio fora de nervurada).
- Revisor, rodada 1: REPROVADO (exceção H.3 com nervura voltava do arquivo como dicionário); corrigido, com teste. Na
  mesma rodada: vazio em treliçada não desconta, vazio sobre viga/pilar não desconta duas vezes. Ao conferir no
  Mod-Padrão apareceram os 19 vazios cortados (29 cm) do LDF: entrou o `VazioLaje` com a largura de cada vazio.
- Mod-Padrão regenerado: Cobertura com 129 vazios, PP sem os pilares 20,86 tf contra 20,72 do TQS (D-99).
- Revisor, rodada 2: APROVADO. Atendido: limite inferior da largura do vazio cortado na validação. Para a lista: base do
  vazio cortado centrada na largura média (desloca uns 5 mm, a favor da segurança no teste de invasão); eixos da fôrma
  pelo primeiro VNERV, conferir contra o ângulo da laje quando LNX ≠ LNY.
- Interface para lançar a fôrma e os vazios fica para a frente J (a laje importada já traz tudo). Próximo: K.3d8b.

## 12/11/2026 — K.7c (parte): parede sobre laje do LDF como carga linear (K.4d)

- `importar_ldf._lajes`: o `DIP` na laje vira `Laje.cargas_lineares` (reta entre os dois nós do LDF, natureza pelo
  caso 3 ou 4, kN/m); nó não definido fica de fora com aviso. Teste em `test_lajes_cargas_e_descartes` (LT2, nós 5 e 6,
  0,70 tf/m × 9,80665).
- Mod-Padrão regenerado: o aviso da L4 saiu (8 avisos esperados); a parede de 0,85 tf/m × 2,00 m entra no permanente
  da grelha do Tipo (49,44 → 51,14 tf, +1,70 tf, balanço da grelha). A diferença de cerca de 3 vezes contra o TQS no
  Tipo continua com a pergunta aberta ao Eng. Rodrigo.

## 12/11/2026 — K.3d7a: inércia T das vigas na grelha

- Critério novo `grelha_secao_t` (Modelo de grelha, padrão 1, categorias Análise e Vigas). A grelha gera o pórtico
  com a mesa ligada e usa, em cada barra de viga, a seção T do trecho do pórtico que contém o meio da barra (mesma
  mesa nos dois modelos, item 14.6.2.2, D-53), com a torção da alma retangular, como o .GRE do TQS. Sem laje maciça ao
  lado, retangular. Aviso K3-PARAMETRO atualizado (falta só o G10).
- Testes: `tests/test_grelha_secao_t.py` (4, Iy e área da T à mão para V1 e V3 do caso base). O primeiro oráculo
  escrito à mão punha os apoios a 5 cm do centro do pilar (a = 3,90); o pilar do caso base está centrado na ponta do
  eixo, então a = 4,00: corrigido o cálculo à mão, não o código. `test_secoes_e_divisores_de_torcao` passa a desligar
  a T para conferir a viga retangular; contagens da central de critérios (Análise, Vigas 14).
- Mod-Padrão: Tipo com vigas T (bf iguais ao pórtico), Cobertura retangular (nervurada, K.3d8), tempo da grelha do
  Tipo 0,6 s. Diferenças de bf contra o .GRE anotadas na D-97 para o K.7c.
- Revisor: APROVADO. Atendido: aviso K3-SECAO-T quando o pórtico não gera barra para a viga. Para a lista: teste de
  viga contínua com T diferentes por vão (conferido por script), desempate do trecho para barra com o meio no pilar,
  pórtico regenerado a cada grelha (0,6 s no Tipo), seção L com iyz ≠ 0 a tratar no solver (G04).
- Pendente: K.3d7b (G10).
## 12/11/2026 — Plano do nível auxiliar e das escadas (K.9a, K.9b propostos)

- ROADMAP: K.9a (nível auxiliar da planta) e K.9b (escada) entram como itens propostos, sem implementação; os arquivos
  são da frente de Análise até o K.3d8.
- DUVIDAS: D-112 (nível auxiliar como no TQS ou desnível por elemento), D-113 (escada como elemento próprio) e D-114
  (escada na grelha antes do solver), com a recomendação de cada uma.
- AGUARDA VALIDAÇÃO: o Eng. Rodrigo responde D-112 a D-114.
- VALIDADO por Eng. Rodrigo em 12/11/2026: D-112 níveis auxiliares como no TQS; D-113 escada como elemento próprio
  (lance); D-114 escada só como carga nos apoios até o K.3d. K.9a e K.9b começam depois do K.3d8 (arquivos da frente
  de Análise).

## 12/11/2026 — K.4d, pendências da revisão fechadas

- `comandos._excecoes_junto`: mover, copiar, girar e espelhar agora transformam também a geometria gravada nas exceções
  por ocorrência (contorno, pontos, furos e paredes), pela mesma função que transforma o elemento; a matriz polar
  também (achado do revisor). Fecha a limitação antiga que o K.4d herdou, para os campos de `CAMPOS_GEOMETRIA`.
- `comandos.estender`: recusa na hora a parede que sairia da laje (mesma regra da validação, D-111).
- `analitico/cargas._distribuir_lineares`: laje sem barra própria entrega a parede às barras de viga quando há; o
  aviso K4-SEM-BARRA fica só para o caso sem barra nenhuma. Regra e aviso K4-LINHA-NA-VIGA registrados na D-111.
- Testes novos em `tests/test_cargas_k4d.py`: exceção que acompanha mover, girar, espelhar e copiar; esticar
  recusado; recuo K4-LINHA-MOMENTO (barra única); parede da borda só com barras de viga (0,5 e 0,5 à mão).
  `elementos.py` e `arquivo.py` não mudaram (com a frente de Análise no K.3d8).
- Revisor: reprovou na 1ª rodada (matriz polar sem as exceções); corrigido com teste. Pendência que já existia:
  `CAMPOS_GEOMETRIA` não tem os vetores de anotação (`deslocamento_titulo`, `deslocamento_dimensao`,
  `marcas_nivel`), então esses campos numa exceção não giram nem espelham junto.

## 12/11/2026 — K.4d, carga linear na laje (parede sobre laje)

- `estructo/modelo/elementos.py`: `CargaLinearLaje` (polilinha, natureza, valor em kN/m, descrição, origem) e a lista
  `Laje.cargas_lineares`, com leitura do arquivo (também nas exceções) e validação (dentro da laje ou na borda, fora
  dos furos). `pavimento_tipo` lê a exceção por ocorrência. `comandos`: mover, esticar, espelhar, girar e a
  transformação global levam a parede; "copiar propriedades" não a leva.
- `estructo/cargas/somatorios.py`: parcela por linha (`parte` = "linear:<n>"), valor × comprimento.
- `estructo/analitico/cargas.py`: entrega à grelha perto da linha, com a parede sobre a viga indo à viga e o fator
  linear da D-59 preservando resultante e momentos. `grelha.py` e `portico.py` não mudaram.
- Tela: tabela "Cargas lineares sobre a laje" na janela de cargas da laje (pontos em "x; y | x; y"), gravada pelo
  comando `alterar` (Ctrl+Z desfaz). O somatório mostra a parcela em kN/m × m.
- Testes: `tests/test_cargas_k4d.py`, com oráculos à mão. Parede reta de 6 kN com M_x = 7,5 e M_y = 6,0; parede em L
  de 12 kN com M_x = 9,375 e M_y = 26,625; parede na borda que vai à V1. Também cobrem validação, arquivo com exceção
  por ocorrência, transformações e tela. Captura `docs/capturas/K4d-paredes.png`.
- Hipóteses em D-111. A importação do DIP na laje pelo LDF fica com a frente de Análise (K.7).
- Revisor: aprovado. Pendências menores, em lista:
  - mover, girar e espelhar não transformam a geometria das exceções por ocorrência, limitação que já existia e agora
    alcança a parede;
  - esticar não recusa na hora a parede que sai da laje (a validação acusa depois);
  - parede na borda de laje sem barras é descartada com aviso;
  - faltam testes do recuo K4-LINHA-MOMENTO e da laje sem barras.
  - (Fechadas na entrada acima.)

## 12/11/2026 — K.7c (parte): viga de face a face do pilar no pórtico

- `portico._saida_do_poligono`: ponto do eixo sobre a face do pilar (BORDA) não conta como dentro. A viga desenhada
  até a face (V5 do Tipo e V6 da Cobertura do Mod-Padrão) perdia a barra (K2-BARRA-CURTA): sem saída adiante, a face
  ia para o fim do eixo. Teste `test_viga_desenhada_de_face_a_face_do_pilar` (offset ±0,20 e vão livre 4,60 à mão).
- Somatórios do Mod-Padrão por pavimento comparados com as listagens (só na pasta privada): Cobertura e Caixa d'água
  perto de 1:1 em permanente e acidental; Fundação e Tipo de 2 a 3 vezes no TQS, pergunta aberta ao Eng. Rodrigo.

## 12/11/2026 — L.1, referência das lajes (versão 1, parcial)

- `docs/desenho/LAJES-REFERENCIA.md`: especificação das lajes a partir do que já estava extraído (inventário dos DXFs
  de exemplo do TQS e cópia privada do `SUPORTE\LAJES` e `NORMAS` do TQS V22). Ela cobre:
  - plantas de positivo e negativo (composição, chamada, barras observadas, faixa entre parênteses);
  - cisalhamento de nervurada, telas soldadas e treliçadas;
  - critérios padrão da grelha de lajes (malha de 35 cm, Wood-Armer, plastificação) e o grupo Lajes do perfil
    normativo (de 2014 para 2023 mudam só punção e ancoragem);
  - itens da NBR 6118 por etapa, só o número;
  - casos CT-25a a i propostos.
- D-140: regras da solução de barras (contagem na faixa, comprimento do negativo, dobras), com hipótese conservadora.
- Revisor: reprovou a primeira versão porque dizia uma barra por posição; o TQS desenha uma barra por faixa (N1 em 2
  faixas, N3 em 3). Corrigido, com a leitura registrada na D-140, e as sugestões menores aplicadas.
- O L.1 continua `[ ]`. O computador do Eng. Rodrigo estava desligado, e faltam três coisas: os critérios de armação
  de lajes do TQS V22, a geometria dos DXFs `L_3_14` e `L_3_15`, e as pranchas do escritório (D-132). Sem código,
  sem teste.

## 12/11/2026 — M.1, ADR do servidor MCP (controle por IA)

- `docs/decisoes/ADR-0008-servidor-mcp.md` (Proposto). Ele propõe:
  - o SDK oficial `mcp` 2.3.0 (MIT), com as licenças das dependências conferidas, todas permissivas;
  - o servidor dentro do Estructo aberto, por HTTP em 127.0.0.1 com token, e stdio sem tela para lote e testes;
  - os níveis Leitura, Proposta (padrão: a `Diferenca` planejada sem aplicar, com aceite pelo `Historico`) e
    Execução;
  - uma ferramenta por comando de um catálogo novo (`estructo/aplicacao/catalogo.py`);
  - rótulo "IA:", origem no `Historico` e registro de ações.
- Protótipo fora do repositório confirmou: proposta sem mexer no modelo, aceite e desfazer, recusa pela validação,
  0,38 ms por chamada em memória e 3,0 ms por stdio.
- Lacunas achadas: pavimentos, critérios, materiais e outras configurações mudam por `QUndoCommand` da interface,
  fora do domínio (D-161). Os documentos 2D têm histórico próprio e ficam fora da v1 (D-08: depois do G11A).
- Revisor: reprovou a primeira versão (desfazer da tela pelo `ComandoDominio`, documentos 2D, envelopes do `criar`,
  lista de lacunas, unidades conforme o ADR-0001); tudo corrigido.
- Dúvidas D-160 a D-163, faixa nova da Fase M (D-160 a D-179). Nenhum código nem dependência entrou: o `mcp` só entra
  no M.2, depois do aceite.

AGUARDA VALIDAÇÃO: aceite do ADR-0008 pelo Eng. Rodrigo e respostas às D-160 (registro da IA dentro do arquivo do
projeto?), D-161 (lacunas fora do MCP até virarem comando), D-162 (proposta obsoleta recusada) e D-163 (unidades fixas
do perfil TQS na borda MCP).

## 12/11/2026 — N.4c3, editor dos paramétricos e grupo

- `estructo_ui/volumetria_editor.py`: editor da definição (nome, categoria, descrição, parâmetros, partes em texto),
  com o volume ao vivo e Gravar só se monta. Janela dos paramétricos com Novo, Editar e Apagar (escritório).
- `estructo/modelo/volumetria.py`: `ids_do_grupo` e o comando `desagrupar_volumetria`; `comandos.copiar` dá grupo
  novo às cópias. Aba Volumetria: Selecionar grupo e Desagrupar.
- Testes: `tests/test_volumetria_n4c3.py` (prateleira 0,3 e 0,6 m³ à mão). Captura `docs/capturas/N4c3-editor.png`.
- Hipóteses em D-110. Do N.4 falta só a biblioteca dentro do projeto (D-105, pergunta ao Eng. Rodrigo); N.5 e N.6
  esperam o G03.

## 12/11/2026 — N.4c2, inserir objeto paramétrico

- `estructo_ui/volumetria_parametricos.py`: janela com os exemplos e a biblioteca do escritório, parâmetros com
  limites, ângulo, volume e "Importar…". Botão Paramétrico (aba Volumetria, grupo Objetos) e ícone.
- `estructo/modelo/parametricos.py`: `Insercao` escolhida para o clique, prévia (`objetos_da_insercao`) e
  `inserir_no_ponto`; `volumetria.objetos_dos_pontos` e `objetos_do_3d` servem a prévia de vários sólidos.
- Planta e 3D: o comando `vol_parametrico` insere no clique (um desfazer), com prévia no cursor.
- Testes: `tests/test_volumetria_n4c2.py` (mesa e guarda-corpo à mão). Captura `docs/capturas/N4c2-parametrico.png`.
- Hipóteses em D-109. Falta o N.4c3 (editor da definição e o grupo junto).

## 12/11/2026 — P.3a Geometria da barra (ferro inteligente)
- P.3 quebrado em P.3a–P.3g no ROADMAP.
- `estructo/desenho/barra.py` (novo, sem Qt): `Barra` (eixo em poligonal aberta ou fechada, bitola nominal, aço,
  uso, pino opcional), `pino_minimo` (NBR 6118:2023 9.4.2.3 e 9.4.6.1, múltiplos do SapataCalc), `raio_eixo`
  (D/2 + ø/2), `comprimento` nas convenções eixo, externas e simples, `massa` (NBR 7480) e `verificar` (pino abaixo
  do mínimo ou fora da tabela, trecho reto curto para as tangentes das dobras). D-139 aberta (conferir múltiplos e
  convenção da tabela de ferros).
- Testes: `test_barra.py` com oráculos à mão (barra em L ø10, estribo 20×50 ø5 CA-60, dobra de 45° ø12,5, pinos).
- Revisão: reprovada na 1ª rodada por erro de transcrição meu (gancho do CA-60 em 5ø; o SapataCalc e a Tabela 9.1
  dão 6ø); corrigidos a tabela e o oráculo transcrito errado (40 → 48 mm para ø8). Ponto não numérico agora dá
  ValueError. Para a lista: o pino abaixo do mínimo é aviso de `verificar`, a mostrar na conferência da P.3g.
- Próximo: P.3b (tipos paramétricos).

## 12/11/2026 — P.2d Separar uma folha DXF em vários detalhes
- `estructo/desenho/separar_folha.py` (novo, sem Qt): `separar(folha, folga)` agrupa os objetos pela proximidade das
  caixas (varredura em x e união e busca), põe a origem de cada grupo no canto de baixo à esquerda e dá o nome pelo
  texto mais alto (D-138); níveis vão junto.
- `estructo_ui/janelas/separar_folha.py` (novo): grupos com prévia, folga ajustável, renomear e desmarcar. Botão
  "Separar folha DXF…" na janela Detalhes típicos: nome repetido ganha " (2)"; grava uma vez, com volta se falhar.
  A prévia da biblioteca virou a função `desenhar_previa`, usada pelas duas janelas.
- Testes: `test_separar_folha.py` (três grupos com oráculo de posição e nome, folga menor e maior, níveis; tela com
  um DXF em cm, folga, renomear, nome repetido e desmarcar). Captura: `docs/capturas/P2d-separar-folha.png`.
- Revisão aprovada; corrigido: folga com vírgula decimal. Para a lista: o nome trocado na janela se perde quando a
  folga muda; a caixa de texto é só o ponto de inserção (D-138); testes dos caminhos de falha da gravação.
- P.2 concluído (P.2a–P.2d). Próximo: P.3 (ferro inteligente).

## 12/11/2026 — P.2c Redefinir os detalhes já inseridos
- `estructo/modelo/comandos.py`: `detalhes_inseridos` (os "Detalhe" do projeto vindos de um detalhe da biblioteca,
  pelo id do conteúdo), `diferenca_do_inserido` e `redefinir_detalhes` (conteúdo e nome novos nos inseridos, todos ou
  os escolhidos; ponto e ângulo ficam; um Ctrl+Z volta todos; recusa quando não há inserido ou nada muda).
- `estructo_ui/janelas/redefinir_detalhes.py` (novo): a lista dos inseridos por pavimento com "muda" ou "já igual";
  os que mudam vêm marcados. Depois de salvar no editor, a janela Detalhes típicos chama
  `JanelaPrincipal.redefinir_detalhes_inseridos`, que só pergunta quando algum muda e executa pelo desfazer da janela.
- Testes: dois em `test_detalhes_tipicos.py` (três inseridos em dois pavimentos, um de outro detalhe; escolhidos,
  recusas, desfazer) e dois em `test_editor_detalhe.py` (janela principal com o Ctrl+Z; marcação da janela).
- Revisão (1ª rodada reprovada): o nome do inserido (DT1, DT2… da inserção) era trocado pelo do detalhe e entrava na
  comparação, e depois de salvar e abrir o projeto o conteúdo (pontos em listas) nunca batia. Agora a comparação lê e
  escreve o conteúdo dos dois lados (`_conteudo_normalizado`) e olha o texto, e o nome do inserido fica. Testes novos:
  salvar e abrir sem mudança (recusa "nada muda") e inserção pela tela com nomes DTn; a lista mostra o DTn.

## 12/11/2026 — P.2b2 Níveis e nome do desenho por comando
- `comandos_documento`: a diferença ganha `propriedades` (campo do documento, antes, depois) para "niveis" e "nome";
  novos `criar_nivel` (sem número, o maior mais 1), `renomear_nivel`, `definir_nivel` (visível, travado),
  `apagar_nivel` (só vazio e nunca o último) e `renomear_documento`. O histórico volta também os campos quando a ação
  falha e, com campo do documento mudado, confere todos os objetos.
- `VistaDocumento.comando_documento`; mudança de nível redesenha tudo. Editor: Visível, Travado, Novo nível,
  Renomear, Apagar e Levar ao nível; o nome entra pelo histórico ao sair do campo (o desfazer volta o nome).
- Testes: três em `test_comandos_documento.py` (criar e desfazer, recusas, nome e volta quando falha) e um em
  `test_editor_detalhe.py` (níveis pela tela, gravação na biblioteca e nome desfeito).
- Revisão aprovada; menores corrigidos: diferença só de propriedades iguais conta como vazia (não empilha) e
  `criar_nivel` recusa booleano como número.

## 12/11/2026 — P.2b Editor de detalhe típico
- `estructo_ui/janelas/editor_detalhe.py` (novo): `JanelaEditorDetalhe` abre o detalhe no `VistaDocumento` com a barra
  de ferramentas da P.2a, o nível corrente, a barra de comando com a dica, Desfazer, Refazer e Enquadrar; Salvar grava
  no lugar do original (mesmo id e categoria) e a biblioteca vai para o disco na hora (falhou, volta como estava);
  Fechar com mudança não salva pergunta antes de descartar. Botão "Editar…" na janela Detalhes típicos.
- Domínio: `dt.substituir` (grava a edição pelo id, recusa nome repetido na categoria); níveis do detalhe na
  biblioteca, opcionais (D-137): `de_detalhe` e `para_detalhe` levam os níveis e o nível de cada objeto.
- Testes: `test_documento_desenho.py` (níveis vão e voltam, validação, `substituir`) e `test_editor_detalhe.py`
  (desenhar círculo e texto, salvar e reabrir do disco; recusa sem seleção, fechar pergunta, nome vazio recusado;
  janela da biblioteca mostra o salvo). Captura: `docs/capturas/P2b-editor-detalhe.png`.
- Revisão aprovada; menores corrigidos: o botão do comando em curso fica marcado (QToolButton com o tema), detalhe
  com níveis sem o nível 1 e sem o nível de cada objeto é recusado, captura refeita com o tema. Registrados na D-137:
  o nome muda fora do histórico e a ordem primitivas/anotações não se mantém na biblioteca.
- Pendente: P.2b2 (criar e renomear níveis no editor com desfazer).

## 12/11/2026 — P.2a Ferramentas de desenho e edição do documento
- `estructo/desenho/ferramentas_documento.py` (novo, sem Qt): cada ferramenta recebe os cliques (já com snap) e devolve
  a diferença de `comandos_documento` a executar. Linha e Polilinha criam tudo no Enter (um passo de desfazer); C
  fecha a polilinha; Retângulo por dois cantos; Círculo por centro e ponto; Arco por três pontos (circuncentro, sentido
  pelo produto vetorial); Texto num clique; Mover, Copiar, Rodar (centro e direção nova), Espelhar (eixo por dois
  pontos, cópia) e Escalar (centro, referência e ponto novo) sobre a seleção.
- `VistaDocumento`: `iniciar_ferramenta`, prévia tracejada, clique com snap (o último ponto vira base do Ortogonal e
  da Perpendicular), Enter e botão direito concluem, U tira o ponto, Esc cancela, Ctrl+P sai do comando; sinal
  `pedidoMudou` com a dica da barra de comando; `nivel_corrente` (o nível corrente, ou o primeiro livre).
- Testes: `test_ferramentas_documento.py` (oráculos à mão: raio 5 pelo 3-4-5, arcos de π e −π, quarto de arco fora da
  origem, retângulo, transformações) e dois testes da vista (Linha com snap, U, Enter e desfazer; edição pede seleção,
  botão direito, Esc e fôrmas).
- Revisão aprovada; menores corrigidos: Ctrl+C e Ctrl+U não agem no comando, Delete não apaga com comando em curso,
  Linha e Polilinha recusam ponto repetido (duplo clique) e a polilinha fechada pede três pontos. Fica para o manual:
  o Rodar usa a direção absoluta (de +x), sem a opção de referência do AutoCAD.
- P.2 dividido em P.2a–P.2d no ROADMAP. Próximo: P.2b (janela do editor de detalhe).


## 12/11/2026 — N.4c1, varredura por cliques na planta e no 3D

- `estructo/modelo/volumetria.py`: `campos_dos_pontos` da varredura (caminho e seção padrão), `ATE_O_ENTER`.
- Planta (`vol_varredura`, Enter conclui, prévia), 3D (Enter conclui), botão Caminho e ícone `vol_varredura`.
- Testes: `tests/test_volumetria_n4c1.py` (0,28 m³ e 0,04·(2 + √13) m³ à mão). Captura `docs/capturas/N4c1-varredura.png`.
- N.4c dividido: N.4c2 (inserir paramétrico) e N.4c3 (editor e grupo) a seguir. Hipóteses em D-108.

## 12/11/2026 — N.4d, varredura nos objetos paramétricos

- `estructo/modelo/parametricos.py`: forma "Varredura" com `caminho` em expressões e seção padrão ou livre (perfil u; v);
  JSON com o campo novo (arquivos de antes abrem igual).
- Testes: `tests/test_parametricos_varredura.py` (volumes à mão no docstring: 0,02; 0,0348; 0,171).
- Pedido: coordenação da frente Volumetria (ordem do Eng. Rodrigo de 12/11/2026 05h29), dentro do PLANEJAMENTO 15.4.
- Hipóteses em D-107 (a seção L fica centrada pela caixa envolvente, não pelo centroide). A tela (editor da definição e inserção) continua no N.4c, depois do P.1e3.

## 12/11/2026 — P.1e3 Desempenho do editor 2D com 16 mil traços
- Condição de revisão do ADR-0007: até 100 ms por edição com 16 mil traços. Medida inicial: ~400 ms (cada edição
  refazia a cena, validava o documento inteiro e refazia as referências de snap de todos os objetos).
- `VistaDocumento._atualizar`: a edição (comando, desfazer, refazer, troca de seleção) refaz só os itens dos objetos
  da diferença; o desenho inteiro só ao abrir, mudar de escala ou de estado de plotagem.
- `estructo/desenho/indice_espacial.py` (novo, sem Qt): grade de caixas; o snap consulta só os objetos perto do
  cursor (`referencias_perto`), com as referências refeitas sob demanda. `documento.caixa_objeto` (nova) dá a caixa.
- `documento.validar(doc, objetos=)`: o histórico confere só os objetos tocados; as regras do documento inteiro
  (níveis, IDs repetidos) continuam valendo sempre.
- `snaps._candidatos_de_ponto`: a Interseção percorre os segmentos do mais perto ao mais longe e para quando nenhum
  par pode bater o melhor candidato (o cruzamento fica a pelo menos a distância do segmento mais longe do par); o
  resultado e o desempate são os do laço completo (teste com força bruta). A planta usa a mesma função.
- `tools/medir_editor_2d.py`: 16 mil linhas em X (dois traços cruzados por célula de 10 cm), mede cada edição já
  com o primeiro snap depois dela. Resultado na nuvem (Linux, offscreen, máximo de 5 repetições, depois da revisão):
  selecionar 36 ms, mover 63 ms, desfazer 36 ms, refazer 50 ms; abrir ~340 ms. Falta medir no notebook do
  Eng. Rodrigo (Windows).
- Revisão (1ª rodada reprovada): o centro de um arco curto ficava fora da caixa do índice e saía do snap; agora o arco
  entra com a caixa que inclui o centro (`caixa_do_snap`), com teste contra as referências completas. Menores
  corrigidos: a ordem de desenho (z) segue a do documento (`_ordem`, com vão entre vizinhos e renumeração quando não
  cabe mais), a seleção e o redesenho conferem o nível pelo mapa ID → objeto, sem percorrer o documento, e as linhas
  temporárias saem por uma lista própria, sem varrer a cena.
- Testes: `test_indice_espacial.py` (força bruta), validação parcial e caixa por objeto, itens não tocados ficam os
  mesmos depois de mover, desfazer e selecionar, snap vê o objeto movido, Interseção igual à força bruta.
- Próximo: P.2 (editor de detalhes típicos).

## 12/11/2026 — N.2c, extrusão ao longo de caminho (varredura)

- `estructo/modelo/volumetria.py`: tipo "Varredura" com `caminho` (polilinha local) e `secao` (u, v), validação
  (caminho sem trecho nulo nem cruzamento, dobra até 179°, seção simples e que cabe nas juntas) e arquivo.
- `estructo/geometria/volumetria.py`: volume exato V = A·L − 2·A·ū·Σ tg(φ/2), malha fechada com juntas em
  meia-esquadria, projeção em planta, caixa envolvente e cotas.
- `estructo/modelo/comandos.py`: espelhar troca o lado da seção; escalar mantém a base. Painel: caminho e seção em cm.
- Testes: `tests/test_volumetria_varredura.py` (caminho em L calculado à mão no docstring: 0,28; 0,792; 0,888).
- Pendência: comando de clique do caminho na planta e no 3D, com o N.4c (depois do P.1). Hipóteses em D-106.

## 12/11/2026 — P.1e2 Estilos e penas no núcleo 2D
- `estructo_ui/desenho2d/estilos.py`: `EstilosNucleo` com o esquema de plotagem e os três estados (modelador,
  verificação e fôrmas), os parâmetros de visualização, `parte`, `cor_parte`, `fundo_parte`, `caneta_parte`,
  `pincel_do_desnivel`, `_cor_do_nivel` e `definir_estado_plotagem`, que saíram da planta sem mudança. Ganchos:
  `_sobreposicao_esquema` (a planta devolve o esquema do edifício) e `_antes_de_plotar` (a planta larga o comando).
  Nova `caneta_do_nivel`: cor do nível; na tela 1 px cosmético, nas fôrmas a espessura impressa na escala.
- A vista do documento desenha cada objeto com a pena do seu nível; Ctrl+P alterna fôrmas (fundo branco, pena
  impressa, sem seleção nem edição) e modelador.
- Níveis do documento passam a ir de 1 a 255, padrão 1 (D-136), para todo nível ter cor e pena; os testes do
  documento trocaram o nível 0 por outro número livre (só rótulos, nenhum oráculo mudou).
- Teste em `test_vista_documento.py` (nível 1: vermelho ACI na tela; 0,50 mm × 50 / 1000 = 0,025 m nas fôrmas) e
  casos 0 e 256 na validação do documento.
- Revisão aprovada; um menor corrigido (Ctrl+P com seleção avisa a seleção vazia).
- Próximo: P.1e3 (medida de desempenho).

## 12/11/2026 — P.1e1 Anotações no núcleo 2D
- `estructo_ui/desenho2d/anotacoes.py`: `AnotacoesNucleo` com `desenhar_anotacao` (o corpo do laço de
  `_desenhar_desenhos` da planta, sem mudança), as cotas (`geometria_da_cota`, `_desenhar_cota`, cadeado), os
  símbolos (nuvem, tag, ponta da chamada, borda da nota) e as medidas em mm de papel; `caminho_da_cota` e as
  constantes saíram da planta, que as reimporta com os mesmos nomes (a amostra do estilo de cota continua igual).
- Ganchos com padrão neutro: `estilo_projeto`, `cor_parte`, `texto_do_nivel`, `z_anotacao`, `z_hachura` e
  `mostrar_cadeado`. A planta mantém os dela (Z_ROTULO, hachura sob as vigas, esquema de cores, cota do pavimento).
- A vista do documento desenha as anotações com o núcleo, sem o cadeado (não há cota paramétrica no documento
  solto, D-135); o clique no texto seleciona a anotação (o filho leva à raiz).
- P.1e quebrado em P.1e1 (este), P.1e2 (estilos e penas, a planta como aplicação) e P.1e3 (medida de desempenho).
- Teste em `test_vista_documento.py` (cota de 1 m mostra "100" sem cadeado; clique no texto seleciona).
- Revisão aprovada sem correções.
- Próximo: P.1e2.
## 12/11/2026 — N.4b, biblioteca de objetos paramétricos

- `estructo/modelo/biblioteca_parametrica.py`: arquivo `*.estructo-parametricos.json` (abrir, gravar atômico, erros
  com o caminho), `adicionar` com nome único, `remover`, `procurar`, `da_categoria`, `importar` e quatro `exemplos`.
- Testes: `tests/test_biblioteca_parametrica.py` (volumes dos exemplos calculados à mão no docstring).
- Pendência: biblioteca dentro do arquivo do projeto (pergunta na D-105); tela no N.4c, depois do P.1.

## 12/11/2026 — P.1d3 Vista do documento de desenho
- `estructo_ui/desenho2d/documento_vista.py`: `VistaDocumento(VistaDesenho2D)` abre um `DocumentoDesenho` com o
  histórico dele, desenha as primitivas dos níveis visíveis (o travado esmaecido e fora da seleção), seleciona pelo
  clique (Shift soma; Esc limpa), mostra os grips de vértice do objeto selecionado sozinho e move o vértice com snap
  pelo comando `mover_vertice`; Ctrl+Z, Ctrl+Y e Delete pelo histórico; `comando(planejar, ...)` roda qualquer
  comando da P.1d1 sobre a seleção e avisa a recusa (`comandoRecusado`).
- Snaps do documento (`referencias_do_documento`): pontas e vértices, lados, círculos e arcos (com as pontas do
  arco) e o ponto de inserção das anotações; os modos ligados de início são os da planta sem o "No eixo".
- `caminho_da_primitiva` no núcleo (o mesmo traço do detalhe inserido na planta). As anotações aparecem em prévia
  simples (contorno ou cruz no ponto de inserção) até a P.1e.
- Teste `test_vista_documento.py` (oráculos à mão: caixa do arco de 0° a 90°, pontas do arco, nível escondido fora
  e travado sem seleção, grip levado ao centro do círculo pelo snap, desfazer e refazer pelo teclado, Enquadrar no
  centro (2,25; 1) da caixa visível).
- Revisão: 1 correção (clique no grip sem arrastar 3 px não muda a geometria) e dois menores (Shift alterna o objeto
  na seleção; a seleção que perde um objeto apagado ou desfeito avisa pelo sinal), com testes.
- P.1d concluído. Próximo: P.1e.

## 12/11/2026 — P.1d2 Grips e linhas temporárias no núcleo 2D
- `estructo_ui/desenho2d/grips.py`: `GRIP_PX`, a folga do clique (GRIP_PX/2 + 2 px), `criar_grips`, `no_grip_item`,
  `indice_do_grip` (sobrepostos: o mais perto no modelo), `grip_sob_cursor` e `brilhar_grip` (pedido de 11/11/2026
  19h34). A planta continua dona dos grips de título, dimensão, corte e vértice e do que cada um move.
- `estructo_ui/desenho2d/temporarias.py`: estado das linhas e formas temporárias, `referencias_temporarias`,
  desenho, `adicionar_forma_temporaria` e `limpar_linhas_temporarias` com ganchos (a planta larga a linha escolhida e
  o grip pendente e redesenha os grips de vértice). A vista base passa a limpar as temporárias no zoom e no Enquadrar
  sem depender da aplicação; a cor "marcador" entrou na paleta de apoio do núcleo (a mesma da planta).
- P.1d2 sem mudança de comportamento na planta; a vista do documento ficou para a P.1d3.
- Teste `test_nucleo_grips_temporarias.py` (oráculos à mão: folga de 6,5 px, grips a 2 px na tela a 100 px/m,
  brilho e volta, snaps da linha temporária e do círculo, limpeza no Enquadrar).
- Revisão aprovada sem correções.
- Próximo: P.1d3.

## 12/11/2026 — N.4a, objetos paramétricos de volumetria (domínio)

- `estructo/modelo/parametricos.py`: `DefinicaoParametrica`, `Parametro`, `ParteParametrica`; `avaliar` (expressões
  pela árvore sintática, sem eval); `contorno_da_secao` (retangular com chanfro, I, T, L); `instanciar` (posição,
  ângulo e replicação em duas direções, rotação da inserção); `para_json`/`de_json`; comando `inserir_parametrico`.
- `ObjetoVolumetria.grupo` e `objeto_parametrico` (gravados; arquivo antigo abre com eles vazios); o painel mostra o
  objeto paramétrico de origem.
- Testes: `tests/test_parametricos_n4.py` (áreas das seções e a mesa girada calculadas à mão no docstring).
- N.4 dividido em N.4a (feito), N.4b (biblioteca) e N.4c (tela, depois do P.1). Hipóteses em D-104.

## 12/11/2026 — P.1d1 Comandos do documento de desenho
- `estructo/desenho/comandos_documento.py` (sem Qt): planejadores criar, apagar, mover, copiar, espelhar (com ou sem
  apagar os originais), rodar, escalar, estender (stretch pela caixa), mover vértice e trocar de nível. Cada um
  devolve uma `DiferencaDocumento` (criados, alterados, apagados) que `aplicar` executa e `reverter` desfaz;
  `HistoricoDocumento` valida o documento depois de cada ação e volta se ficar inválido.
- Primitivas: translação, rotação R(φ) (o arco soma φ ao início), reflexão (o arco [i, i+s] vira [2θ−i−s, 2θ−i],
  mesmo sentido) e homotetia (raio vezes f). Anotações usam as transformações da planta (texto legível no espelho,
  D-46; cota linear troca a orientação; Escalar muda a altura do texto).
- Objeto em nível escondido ou travado recusa o comando inteiro. Cota com âncora é recusada (hipótese D-135).
- P.1d quebrado em P.1d1 (este) e P.1d2 (grips e linhas temporárias no núcleo da vista, ligando a vista ao histórico).
- Teste `test_comandos_documento.py` (oráculos à mão: rotação de 90° e de 180°, espelho em x = 0 e em y = x com o
  arco de 0° a 30° indo a 60° a 90°, homotetia de razão 2, stretch de um vértice, ida, desfazer e refazer).
- Revisão: 1 correção (volta do histórico quando a aplicação falha no meio, ação recusada fica na pilha, criados e
  apagados copiados na lista), com teste de cada uma.
- Próximo: P.1d2.

## 12/11/2026 — N.2b, criar volumetria clicando no 3D

- `volumetria.pavimento_da_cota`, `ponto_no_plano_horizontal`, `campos_do_3d` e `criar_pelo_3d` (domínio, sem Qt):
  o 1º ponto clicado dá o pavimento e a cota da base; os demais valem em planta (D-103). `previa.solidos_da_previa_3d`.
- Vista 3D: modo de volumetria (`iniciar_volumetria`, `encerrar_volumetria`, prévia ao mover o mouse, Enter conclui a
  extrusão, Esc cancela); `RendererVTK.raio_no_pixel`. O comando do ribbon corre na planta e no 3D ao mesmo tempo
  (`JanelaPrincipal._iniciar_volumetria` e `_volumetria_do_3d`, pelo `criar_volumetria`).
- Testes: `tests/test_volumetria_n2b.py` (oráculos à mão no docstring). Capturas `docs/capturas/N2b-volumetria-3d.png` (prévia) e `N2b-volumetria-3d-criado.png`
  (picking real, Xvfb).
- Pendências: confirmar a D-103 (sólido numa ocorrência intermediária do tipo); extrusão ao longo de caminho; N.4.

## 12/11/2026 — P.1c Capturas no núcleo 2D
- `estructo_ui/desenho2d/captura.py`: mistura `CapturaNucleo` da vista base com o estado das capturas (modos ligados,
  raio, linhas adquiridas, sistema local, coordenada compartilhada) e `capturar`, `angulo_ortogonal`,
  `entrada_em_metros`, `ponto_da_entrada`, `leitura_relativa` e os formatadores. As regras geométricas continuam em
  `estructo.geometria.snaps`.
- A planta passa a usar o núcleo no `_resolver_sem_restricao`, no `digitar`, no `ponto_do_texto` e no grip digitado;
  a captura magnética da viga, as cotas vizinhas e a poligonal em andamento continuam nela.
- Teste `test_nucleo_captura.py` (oráculos à mão: raio de 10 px a 100 px/m, ortogonal a 0° e a 45°, cm → m,
  compartilhada girada de 90°, leitura 3-4-5).
- Suíte completa verde; revisão aprovada sem correções.
- Próximo: P.1d.


## 12/11/2026 — P.1b Seleção no núcleo 2D
- `estructo_ui/desenho2d/selecao.py`: funções de item (`pai_do_item`, `descendentes`, `caminho_cruza`,
  `formas_dos_itens`, `pega_na_caixa`, `distancia_ao_traco`) e a mistura `SelecaoNucleo` da vista base
  (`ident_no_pixel` com o raio do clique, `retangulo_da_caixa`, `pintar_caixa`, `brilho_cheio`, `brilho_pontilhado`).
- A planta passa a usar o núcleo no clique (`elemento_em`), na caixa (`elementos_na_caixa`, `arrastar_caixa`) e no
  brilho; o filtro por tipo, o que cada item escolhe (`_ident_do_item`) e as regras do brilho continuam na planta. Os
  nomes antigos (`_caminho_cruza`, `_descendentes`, `_pai_do_item`, `RAIO_CLIQUE_PX`) seguem valendo.
- Teste `test_nucleo_selecao.py` (aplicação mínima, oráculos à mão: V aberto que o Qt fecharia, janela e cruzamento,
  raio de 5 px, distância 3-4-5 à ponta, direção da caixa, pinturas).
- Suíte completa verde; revisão aprovada sem correções.
- Próximo: P.1c.

## 12/11/2026 — K.7b, Mod-Padrão do TQS montado no Estructo

- `estructo/tqs/importar_ldf.py` (`edificio_de_ldf`): pavimentos pelas cotas dadas, pilares com lances (seção da
  planta de cima, nasce/morre pelo NAS/MOR, HFUN), vigas pelo eixo do LDF (divididas onde a seção muda, apoio
  declarado pelo AV), lajes maciças e nervuradas com rebaixo, cargas dos casos 3 (permanentes) e 4 (variáveis) e
  conferência do caso 1. Escadas, nível auxiliar (PAX) e carga linear em laje ficam fora, com aviso (D-98).
- `tools/importar_ldf.py`: linha de comando que grava o .estr. Mod-Padrão gravado em
  `privado/MOD-PADRAO/Mod-Padrao.estr` (fora do repositório), sem erro na validação do projeto.
- Teste `tests/test_importar_ldf.py` com dois LDF inventados (8 testes, oráculos à mão).
- Primeira geração analítica do Mod-Padrão: achados anotados no K.7c (barra curta no pórtico com viga terminando na
  face do pilar; contagens da grelha do Tipo diferentes das do TQS; escadas, patamar e parede na L4 fora).


## 12/11/2026 — P.1a Documento de desenho e vista base do núcleo 2D
- A P.1 foi quebrada em P.1a a P.1e no ROADMAP (seleção, capturas, comandos e grips, anotações e plotagem), para a
  extração de `estructo_ui/planta/vista.py` andar sem regressão.
- `estructo/desenho/documento.py` (sem Qt): `DocumentoDesenho` com tipo (escolhe a tabela de camadas "formas" ou
  "armaduras"), escala 1:N, níveis (visível, travado), objetos (primitiva do detalhe típico ou `DesenhoPlanta`),
  validação, gravação estrita, caixa (arco pelos quadrantes cruzados) e ida e volta do detalhe típico. D-134.
- `estructo_ui/desenho2d/` (núcleo): `VistaDesenho2D` e `CanvasDesenho2D` com zoom no cursor, arrasto do meio,
  Enquadrar, escala 1:N, fator das anotações, grade e eixos da origem. A `VistaPlanta` herda dela e o `_Canvas` do
  canvas do núcleo; 20 métodos saíram da planta sem mudar o código deles.
- Testes: `test_documento_desenho.py` (oráculos à mão: caixa do arco, validação, ida e volta) e
  `test_nucleo_desenho2d.py` (aplicação mínima sem a planta: Enquadrar, zoom com o ponto parado, y para cima,
  arrasto, estado da vista, 1:N só nas anotações, botão do meio; a planta é aplicação do núcleo). Suíte completa verde;
  revisão aprovada, com a grade no papel testada e a validação do nome e dos identificadores.
- Próximo: P.1b.

## 12/11/2026 — K.7a, leitor do LDF do TQS

- `estructo/tqs/ldf.py` (`ler_ldf`): lê o LDF de cada planta (nós em cm → m; vigas com os apoios do eixo e as seções
  por trecho; pilares com situação, seção retangular ou poligonal, BASE, ângulo, HFUN e DFS; lajes com opções,
  vértices, bordo livre, espessura, DFS, balanço e nervura; capitéis; vazios da nervurada; cargas DIS, DIP e ADI em
  kN pelo fator do caso, D-17). Comentários (`$`) nunca são guardados: o cabeçalho com a pasta e o licenciado some.
- Teste `tests/test_tqs_ldf.py` com LDF inventado e oráculos à mão (canto do pilar girado, intereixo da nervura).
- Conferência com os quatro LDF reais do Mod-Padrão (fora do repositório): 36/64/46/12 nós, sem aviso; hipóteses e o
  que foi conferido na D-98.
- Pendente: K.7b (montar o edifício, falta o pé-direito de cada planta) e K.7c (comparar com as FOR000nM).

## 12/11/2026 — P.0 validado
- VALIDADO por Eng. Rodrigo em 12/11/2026 (01h00): ADR-0007 (editor gráfico e de armaduras) aprovado. Próximo: P.1.

## 12/11/2026 — L.0 validado
- VALIDADO por Eng. Rodrigo em 12/11/2026 (00h51, "aceito"): plano da 11.6 (gate G10L, Fase L, CT-25) e propostas
  das D-130 (maciça no R2 com esforços importados; demais tipos no R4; protendida no G13), D-131 (grelha; Czerny e
  Bares só como oráculo) e D-133 (rigidez equivalente primeiro). D-132 segue aberta, aguardando as pranchas de lajes
  do escritório.
- Próximo da Fase L: L.1; a L.7 e a L.8 dependem da Fase P (P.1 a P.5).

## 12/11/2026 — N.1 a N.3, sólidos de volumetria

- N.1 domínio: `estructo/modelo/volumetria.py` (`ObjetoVolumetria`: caixa, cilindro, cone/tronco, extrusão de contorno,
  revolução de perfil com ângulo parcial; material de aparência, cor, opacidade, classe IFC não estrutural, atributos)
  e os comandos `criar_volumetria`, `alterar_volumetria`, `apagar_volumetria` (diferença, desfazer, nome estável para o
  MCP). `Pavimento.volumetria`, arquivo provisório e SQLite, template limpa. Fica fora da assinatura das fôrmas e do
  hash das revisões (não é estrutural). `estructo/geometria/volumetria.py`: volume exato (Pappus-Guldin, tronco de
  cone, área de Gauss), caixa envolvente exata, projeção em planta e malha fechada (conferida pelo teorema da
  divergência). Convenções em D-100.
- N.3: mover, copiar, girar, espelhar e escalar (homotetia, base mantida) pelos comandos existentes (D-101).
- N.2 interface: aba BIM › Volumetria (grupo Sólidos, cinco ícones próprios), criação pela planta com prévia na planta
  e no 3D, projeção tracejada na planta (parte "Volumetria" do esquema de plotagem e dos Estilos da planta), grupo
  Volumetria na árvore do pavimento, painel Propriedades só com os campos do sólido (aplica pelo `alterar_volumetria`
  numa ação), 3D com a cor do material e opacidade própria, um sólido por ocorrência do pavimento-tipo; os sólidos não
  entram nos encontros estruturais. Escolhas de tela em D-102.
- Testes: `tests/test_volumetria_n1.py`, `test_volumetria_n2.py`, `test_volumetria_n3.py` (oráculos à mão no
  docstring de cada um). Captura `docs/capturas/N2-volumetria.png`.
- Pendências: criação por clique no 3D (N.2b); extrusão ao longo de caminho; N.4 a N.6 (paramétricos, booleanas e IFC
  dependem do ADR do kernel e do perfil IFC, G03).

## 12/11/2026 — L.0 Detalhamento de lajes como frente própria [validação]
- Pedido do Eng. Rodrigo (12/11/2026 00h38): atualizar o planejamento considerando que o detalhamento de lajes, por si
  só, vai exigir muito esforço.
- PLANEJAMENTO v0.13: seção 11.6 (por que é frente própria, tipos em ordem, fonte dos esforços, divisão e esforço),
  gate G10L, caso CT-25, risco R12, DIM-03, 11.4, 13.5, versões R2/R4, backlog e histórico (com a linha da v0.12 que
  faltava). ROADMAP: Fase L (L.0 a L.11) e nota na Fase P. DUVIDAS D-130 a D-133. EQUIVALENCIA: linhas de lajes no G10L.
- Só documentação; nenhum código mudou.
- AGUARDA VALIDAÇÃO: aceite do plano da 11.6 e respostas às D-130 a D-133 (L.0) pelo Eng. Rodrigo.

## 12/11/2026 — K.3d3b, leitura dos catálogos de lajes do TQS

- `estructo/tqs/catalogo_lajes.py`: `ler_formas` (FABNER.DAT → fôrmas com capa, peso do enchimento, inércia e volume
  do catálogo), `inercia_difere` (aviso acima de 1 %) e `ler_enchimentos` (ENCHTRE.DAT, com a largura da nervura e o
  intereixo pela base da vigota). Arquivos do TQS só na pasta privada; nos testes, textos sintéticos (D-96).
- Conferido nos arquivos do Eng. Rodrigo: 342 fôrmas e 190 enchimentos lidos; 57 fôrmas com inércia > 1 % da calculada.
- Testes: `tests/test_catalogo_lajes_tqs.py` (5; oráculos à mão e das telas do TQS; linhas inventadas no formato,
  nenhum registro do catálogo do TQS: correção da revisão). Fator tf→kN de `estructo.unidades.KN_POR_TF`.
- Critérios da grelha do TQS (CRITGRE, LAJEPLAN, NERVURA) mapeados na D-97; nota na D-94 (G13 com G14 em revisão);
  novos subitens K.3d5 a K.3d8 no ROADMAP. Edifício de referência proposto pelo Eng. Rodrigo: Mod-Padrão do TQS.

## 12/11/2026 — K.3d3a, estrutura do catálogo de fôrmas de nervurada

- `estructo/modelo/formas_nervura.py` (sem Qt): `FormaNervura` (bidirecional ou unidirecional, altura, intereixo e
  vazios embaixo e em cima por direção), `validar_forma` e `secao_da_nervura` (seção T de uma nervura com a capa).
  Sem fôrmas no catálogo: as dimensões de fabricante aguardam o Eng. Rodrigo (D-95).
- Testes: `tests/test_formas_nervura.py` (9; oráculo da seção T por momentos na base, método diferente do código).
- Próximo (K.3d3b, com o catálogo): campos da laje (fôrma, capa, direção), persistência, tela e a grelha das nervuras.


## 12/11/2026 — P.0, proposta do editor gráfico e de armaduras (ADR-0007)

- Pedido do Eng. Rodrigo (00h04): editor gráfico como o editor de armaduras do TQS, reaproveitando as ferramentas da
  planta, para os desenhos gerados e para os detalhes típicos. Leitura da documentação do TQS (EAG, AGC, ferro
  inteligente, Editor Rápido de vigas, pilares e blocos) e das telas que ele enviou (fora do repositório). Proposta
  em documento compartilhado; decisões respondidas às 00h30: editor único, dados como fonte, só DXF por enquanto,
  ordem livre, aplicações da família na ordem sapata e estaca, muro e punção, viga com protensão.
- Pedidos na mesma conversa: estilo de detalhamento dos apps da família como referência (00h17); ferros em 3D com
  interferências e engarrafamento (00h19); textos de ferro em Romans, como no TQS (00h20).
- ADR-0007 proposto, PLANEJAMENTO 11.5 (v0.12) e ROADMAP Fase P (P.0 a P.7).
- AGUARDA VALIDAÇÃO: aceite do texto do ADR-0007 (P.0) pelo Eng. Rodrigo antes da P.1.

## 12/11/2026 — K.3d4, folga laje–viga como critério

- A folga fixa de 2 cm (hipótese do K.3) virou o critério `grelha_folga_laje_viga` (Modelo de grelha, padrão 0,02 m,
  0 a 0,20 m), usado na ponta da barra de laje da grelha e na busca da vizinha da mesa T no pórtico.
- Testes: `tests/test_grelha_folga.py` (V4 a 3 cm do bordo da laje: com 2 cm a laje fica livre; com 4 cm liga no eixo)
  e `test_portico_espacial.py::test_mesa_vizinha_pela_folga_laje_viga` (vizinha da mesa T com 2 e 4 cm).
- Nervuradas e treliçadas: aguardam as dimensões das fôrmas (catálogo do TQS ou lista do escritório), pedidas ao
  Eng. Rodrigo em 12/11/2026.

## 12/11/2026 — K.3d2, laje sobre pilar: G11 desligado, G13 e G14

- `grelha.py`: com `grelha_apoio_laje_pilar_independente` = 0, a laje que chega à face do pilar sem viga vai ao nó do
  centroide (apoio simples) por elo rígido (G14) ou barra plastificada (G13, divisor de plastificação). Três critérios
  novos no catálogo (Modelo de grelha; Central: Análise e Lajes). Hipótese em DUVIDAS D-94.
- Testes: `tests/test_grelha_pilar_na_laje.py` (7, oráculos à mão); listas do catálogo nos testes da Central (+3).
- Pendências do K.3d: G10, nervuradas e treliçadas (decisão de 12/11: catálogo de formas, como o TQS), rebaixo fora do
  plano, folga de 2 cm como critério, transferência grelha → pórtico (G04).

## 12/11/2026 — K.5c, volumetria no pórtico e nomes nas barras

- Pedidos do Eng. Rodrigo de 12/11/2026 00h07 e 00h08. Na janela do modelo analítico, o pórtico abre com o sólido
  transparente por padrão (85 %, cinza escuro numa cor só: `RendererVTK.cor_transparente`); a grelha continua com o
  sólido desligado. Caixa "Nomes nas barras" (Pilares e Vigas ligados, Lajes desligado): nome do elemento físico sobre
  as barras, um por elemento e nível (pilar: um por lance), no tamanho do texto, sem os elementos ocultos; o VTK tira
  os nomes sobrepostos (`vtkLabelPlacementMapper`). Agrupamento sem Qt em `analitico.vista.rotulos`.
- Testes: `test_vista_analitica.py` (rótulos, oráculo à mão) e `test_modelo_analitico_janela.py` (+3).
- Capturas: `docs/capturas/K5c-portico-volumetria.png` e `K5c-grelha-nomes.png` (Xvfb).
## 12/11/2026 — J.20d, importar pasta de detalhes e áreas cheias do DXF

- Pedido do Eng. Rodrigo: montar uma biblioteca semi configurada com os detalhes do escritório (WSE_DET-TÍPICOS_V0,
  76 DXFs do TQS em 11 pastas). `importar_dxf_detalhe.importar_pasta` cadastra a pasta de uma vez (categoria pela
  subpasta, repetidos e erros no relatório) e a janela ganhou o botão Importar pasta…. SOLID e TRACE entram como
  hachura sólida (eram 4.942 áreas cheias de fora na biblioteca), sem área ficam de fora; %%c, %%d e %%p viram Ø, ° e ±.
  D-93. A biblioteca montada fica fora do repositório (pasta privada do projeto): 73 detalhes, 3 repetidos.
- Testes: 4 em `test_importar_dxf_detalhe.py` (SOLID com oráculo à mão, códigos de texto, pasta, nome da categoria) e
  1 de tela. Captura `docs/capturas/J20d-importar-pasta.png` (dados de teste, sem os detalhes do escritório).
- Escala 1:50 em cm confirmada pelo Eng. Rodrigo. Pendência: folhas inteiras (FUN-SAPATA2, PADRÃO-PENAS,
  DET-PISO_10 e 11, FOR_ARRIMO-CONTENCAO) seguem como um detalhe só.

## 12/11/2026 — K.5, vista analítica no 3D

- `estructo/analitico/vista.py` (sem Qt): `montar(snapshots, caso)` dá traços das barras por tipo (pelo trecho
  deformável), trechos rígidos, nós, vínculos (engaste, articulado, mola, apoio em Z), triedros dos eixos locais, setas
  das cargas e ligações do diafragma; `modelos_do_edificio` e `gerar_modelo` (pórtico e grelha de cada planta, com as
  cargas do K.4b2).
- `estructo_ui/vista3d/analitico.py`: janela "Modelo analítico" (comando da aba Análise), como o visualizador de
  grelhas do TQS (pedido de 11/11/2026 23h36): escolha do modelo, objetos, camadas, caso de carga, tamanho dos
  símbolos e do texto, sólido desligado/transparente/normal com transparência, fundo escuro, rotação livre, ocultar e
  mostrar elementos pelo clique na barra, diagnósticos do gerador e do K.6, aviso "não comparado com o TQS" e aviso
  de modelo velho com botão Atualizar.
- `Cena3D.definir_solido` e `Vista3D.rotacao_livre`. Uma linha em `janela_principal.py` liga o comando.
- Testes: `tests/test_vista_analitica.py` (eixos locais, offsets e setas à mão) e
  `tests/test_modelo_analitico_janela.py`. Capturas `docs/capturas/K5-grelha-do-pavimento.png` e
  `K5-portico-espacial.png` (Xvfb). Hipóteses e achado do v_ref do pilar em DUVIDAS D-92.
- Pedido de 11/11/2026 23h38: os controles de esforço (cores por direção, isocurvas, discretização) foram para o K.5b.
- Revisão independente: reprovada na 1ª rodada (elemento criado com o sólido desligado aparecia opaco; ocultar não
  tirava eixos e setas); corrigido com testes.
## 12/11/2026 — J.20, detalhes típicos

- `estructo/desenho/detalhes_tipicos.py`: detalhe (geometria e anotações), biblioteca em categorias (arquivo JSON
  estrito, gravação atômica), detalhe a partir da seleção e expansão na planta pela escala (D-89). `DesenhoPlanta`
  ganha o tipo "Detalhe" e o campo `conteudo`; girar e espelhar levam o ângulo.
- `estructo/desenho/importar_dxf_detalhe.py`: cadastro pela importação de DXF com relatório do que entrou e do que
  ficou de fora. Dependência nova: ezdxf 1.4.5 (MIT), registrada em `requirements.txt` e em LICENCAS.
- Tela: botão Desenho › Detalhes típicos (DT), só no modo fôrmas; Ferramentas › Blocos de detalhes abre a biblioteca;
  janela com categorias, prévia, Importar DXF, Criar da seleção na planta, Apagar e Inserir; o detalhe se desenha na
  planta e responde ao clique como um elemento só.
- Testes: `tests/test_detalhes_tipicos.py`, `tests/test_importar_dxf_detalhe.py`, `tests/test_detalhes_tipicos_tela.py`.
  Capturas `docs/capturas/J20-detalhe-na-planta.png` e `J20-biblioteca.png`.

## 12/11/2026 — K.3d1, malha sobre a face do pilar e testes dos tocos G12

- `grelha.apoio_no_pilar` e `unir_nos_nos_apoios_g11`: o cruzamento da malha sobre a face do pilar, onde outra linha
  chega à face, usa o nó do apoio G11 (corrige o achado K6-NOS-SOBREPOSTOS do K.6). Canto de pilar e toco G12 de
  pilar com viga não mudam. D-91.
- Testes: `test_checagem_analitica.py::test_grelha_com_malha_sobre_a_face_do_pilar_usa_o_apoio_g11` (nó único,
  3 barras, vínculo do P2), `test_grelha_pavimento.py::test_toco_g12_em_viga_inclinada` ((b/2)/sen 45°) e
  `::test_toco_g12_termina_no_no_da_mola_g7`, `::test_malha_na_face_de_pilar_com_viga_nao_cria_g11` e
  `::test_canto_de_pilar_sem_linha_chegando_nao_ganha_g11`. Oráculos à mão.
- Revisão independente: reprovada na 1ª rodada (o cruzamento virava G11 em qualquer ponto da face, até em pilar com
  viga e nos cantos); trocado pela união só onde já há apoio G11.

## 12/11/2026 — K.6, checagem do modelo analítico sem solver

- `estructo/analitico/checagem.py`: `checar(snapshot)` e `anexar(snapshot, omitir)`. Referências quebradas, nó solto,
  barra curta ou com offsets cruzados, barra sem ligação, grupo sem apoio, grupos desconexos, nós sobrepostos sem
  ligação, nó rotulado em todas as barras (mecanismo), vínculo duplo, vazio, redundante ou em GL inativo, diafragma
  contraditório (escravo preso, dois mestres, corpos diferentes, mestre com barra ou vínculo). Cada achado aponta para
  o elemento físico de origem.
- Pórtico e grelha chamam a checagem no fim (`anexar`, sem repetir nó solto e grupo sem apoio, que já davam).
- Testes: `tests/test_checagem_analitica.py` (snapshots montados à mão, topologia contada no teste; integração com o
  edifício-exemplo, sem achado K6). Hipóteses em DUVIDAS D-90.
- Revisão independente: reprovada na 1ª rodada (diafragma contava como apoio; mestre e material sem teste; falso
  positivo na grelha). Corrigido; o caso da malha sobre a face do pilar é achado real do gerador e foi para o K.3d.
  Aprovada na 2ª rodada.
## 12/11/2026 — J.24 e J.25, barra do 3D e botões que se abrem ao passar o mouse

- J.24: `Vista3D` ganha o trecho de funções rápidas na barra flutuante (`botoes_rapidos`, `expandir_barra`,
  temporizadores de abrir e recolher); botões de projeção e de distância acompanham o menu. Ícones novos
  `vista_topo`, `vista_frente`, `vista_iso` e `limpar_medicoes`.
- J.25: `estructo_ui/expandir_ao_passar.py` (`ligar`, `ligado`): abre a lista do botão após a pausa do mouse e fecha
  ao afastá-lo; ligado na seta de Cota linear e nos grupos recolhidos do ribbon, nos grupos da barra do 3D e em
  Corte/Exibir da planta (D-88).
- Testes: `tests/test_barra_flutuante_expandida.py` e `tests/test_expandir_ao_passar.py`. Capturas
  `docs/capturas/J24-barra-3d-recolhida.png`, `J24-barra-3d-expandida.png` e `J25-cota-ao-passar.png`.

## 12/11/2026 — J.23, salvamento automático incremental

- `estructo_ui/versoes.py`: `guardar_versao` copia o arquivo para `Obra_versoes/Obra.NNNN.estr` e apaga as versões
  além das N mais novas (só dentro dessa pasta, para não alcançar arquivo do usuário). Preferências `salvamento_automatico`, `intervalo_salvamento`, `versoes_salvamento` na aba Geral das
  Configurações. Temporizador na janela chama `salvar_automatico()` (pula sem arquivo, sem alterações, desligado ou
  com comando em curso). Fechar o modelador com alterações pergunta Salvar / Fechar sem salvar / Cancelar (D-87).
- Testes: `tests/test_salvamento_automatico.py` (inclui arquivos do usuário com nome parecido, comando da planta e erro
  de gravação sem caixa). Captura `docs/capturas/J23-salvamento-automatico.png`.
- De passagem: em Configurações, marcar "Fundo escuro nas vistas" agora atualiza o aviso de alteração.

## 11/11/2026 — J.26, primeiro número dos títulos e renumerar a seleção

- `PadraoTitulo.inicio` (validação 1 a 99999); `proximo_titulo` e `numeracao.renumerar` começam nele; janela de
  padrões com a coluna "Primeiro nº" e o exemplo a partir dele; Renumerar do menu usa só os selecionados do tipo
  quando há seleção (D-86).
- Testes: `tests/test_numeracao_inicio.py` (próximo título, renumerar a partir de 526 e de 101 com seleção, validação,
  janela, gravação e o botão com e sem seleção). Captura `docs/capturas/J26-primeiro-numero.png`.

## 11/11/2026 — J.22, desfazer por pavimento

- `Historico` com chave por ação (o pavimento): `desfazer(chave)`/`refazer(chave)` pegam a última ação da chave;
  fora de ordem, conferem o estado dos elementos (cópia antes/depois de cada ação, sem a revisão) e a validação, com
  rollback; `motivo_para_nao_mover` simula sem mudar nada (D-85).
- Janela: `QUndoGroup` com uma pilha por (edifício, pavimento); `pilha_desfazer` é a do pavimento de trabalho;
  Desfazer/Refazer confere antes e avisa na barra se recusar; salvar, limpar e "alterado" olham todas as pilhas.
- Testes: `tests/test_desfazer_por_pavimento.py` (a sequência do pedido, refazer por pavimento, recusa por elemento
  alterado depois e por erro novo) e dois testes de tela em `tests/test_desfazer_modelo.py`. O teste dos tipos de
  corte (`test_vista_planta`) passou a desfazer o corte do edifício no pavimento em que foi feito (regra nova).
- Pedidos anotados: J.26 (primeiro número nos títulos; renumerar só a seleção).


## 11/11/2026 — J.21, medir no 3D com captura

- `medicao3d.segundo_ponto_distancia` (vértice → vértice livre; vértice → face, pé da perpendicular; face → face, ao
  longo do eixo global da normal da outra face; Shift livre), `eixo_da_normal` (até 30°, D-84) e `ao_longo_do_eixo`.
- Vista 3D: `_captura_no_pixel`, prévia da captura ao mover o mouse medindo (marca, linha e valor), rótulos com
  `vtkTextActor` em coordenada de mundo (não somem atrás de laje ou pilar), texto "(perp.)" e "(eixo Z)".
- Testes: `tests/test_medicao3d.py` (oráculos à mão) e `test_vista3d_widget.py::test_medicao_3d_captura_j21`.
  Captura `docs/capturas/J21-medir-3d-captura.png` (picking real, Xvfb): 1740 cm ao longo do Z de laje a laje e a
  prévia de face a face ao longo do Y.
- Pedidos novos anotados no ROADMAP: J.22 a J.25.

## 11/11/2026 — K.2e3, pilar Em L e Em U pelas abas

- `LancePilar.abas` e `Pilar.canto_abas`; `definir_abas`, `abas_padrao`, `problemas_abas` (validação); `alterar_secao`
  com b/h mexendo nos comprimentos das abas. `solidos.poligono_abas` e `contorno_do_pilar` (caixa pela inserção).
- Pórtico e grelha aceitam o L e o U com abas; título L60/40 e U80/50; painel com as três abas e o canto do L (D-83).
- Testes: `tests/test_pilar_abas.py` (áreas e centroides à mão, inércia do L, validação, título, painel, gravação).
  Captura `docs/capturas/K2e3-pilares-l-e-u.png`. Novo pedido anotado: J.21 (medir no 3D com captura).

## 11/11/2026 — K.2e2, um edifício por corpo

- Decisão do Eng. Rodrigo (22h12): juntas de dilatação = um edifício por corpo (D-82). Os geradores já geram por
  edifício; o aviso K2-CORPOS/K3-CORPOS passa a dizer a regra quando o edifício tem corpos ou juntas.
- Dados do edifício: a tabela de corpos e juntas só aparece nos arquivos que já a usavam; nota na aba Modelo.
- K.2e1 (revisor, rodada 1): a grelha aceita o pilar circular (não dava mais K3-SECAO falso), o ponto fixo e a tabela
  de elementos usam o diâmetro; teste da inserção no canto com oráculo à mão.
- Testes: `tests/test_corpos_por_edificio.py` e os novos de `tests/test_pilar_circular.py`.

## 11/11/2026 — K.2e1, pilar circular

- O K.2e foi dividido: K.2e1 pilar circular (este), K.2e2 corpos pelas juntas, K.2e3 pilar Em L, Em U e Perfil (e o
  poligonal com lado inclinado), K.2e4 mecanismo (com o solver).
- `solidos.circulo_pilar` e `contorno_do_pilar`: o pilar Circular vira polígono de 48 lados com a área do círculo,
  diâmetro = b, centro pela inserção (D-81). Planta, 3D, encontros, snaps e peso próprio usam esse contorno.
- `portico.secao_circular`: seção exata do círculo (geometria.secoes); o K2-SECAO continua para Em L, Em U e Perfil.
- Título "Ø40"; painel: "Dimensão b (Ø no circular)" e Forma Circular saindo do poligonal.
- Testes: `tests/test_pilar_circular.py` (área do contorno = π·d²/4, centro pela inserção, seção A/I/J à mão, título,
  Em L recusado, painel). Captura `docs/capturas/K2e1-pilar-circular.png`.

## 11/11/2026 — J.18d, fontes GOST e Romans como padrão

- `estructo_ui/tema/fontes/`: OpenGost Type A TT e Type B TT (SIL OFL 1.1) com o `OFL.txt`; `tema.qt.registrar_fontes`
  as registra no Qt na abertura (e as TrueType da pasta de fontes do usuário), sem instalar nada no Windows.
- `elementos.FONTE_PADRAO = "OpenGost Type A TT"` (a que tem os acentos do português) nos textos, estilos de anotação,
  títulos de elementos, furos e eixos; `FONTE_PADRAO_COTA = "Romans"` no estilo de cota. As GOST abrem a lista de
  fontes; as SHX de uso corrente em desenho técnico (txt, monotxt, romand, romanc, romant, isocp, isoct, complex,
  italic) entram ao lado das que já havia; TechnicBold → `techbold.shx`.
- Pasta docs\Fontes do Eng. Rodrigo limpa a pedido (21h23): 4405 SHX para a Lixeira, ficaram 18 SHX e as TrueType.
- Testes: `tests/test_fontes_gost.py` (arquivos e licença, padrões, registro no Qt, acentos pela tabela de caracteres
  do arquivo) e `tests/test_fontes_cad.py` (lista de SHX, nome do arquivo da TechnicBold).
- Licenças: LICENCAS.md com as OpenGost (distribuídas) e as GOST sem licença (não distribuídas). D-80.

## 11/11/2026 — J.19d, mover/girar o modelo inteiro

- Comando de domínio `transformar_edificio(edificio, dx, dy, angulo, centro)`: pilares, eixos e todos os elementos e
  anotações de todas as plantas giram em volta do centro e depois andam; as exceções por ocorrência que guardam
  geometria (pontos da viga numa repetição) vão junto. Uma ação no Ctrl+Z, com os cortes desenhados.
- Transformação global › "Mover/girar o modelo…": deslocamento X/Y, rotação e centro. A recusa (consistência) é
  conferida antes, numa cópia, para não deixar ação pela metade.
- Testes em `tests/test_transformacao_global.py` (oráculo: (x; y) girado 90° vai a (−y; x)). Captura:
  `J19d-mover-girar-modelo.png`.

## 11/11/2026 — J.19c, Transformação global: origem compartilhada (pedido de 20h52, decisão de 20h58)

- `estructo/geometria/coordenadas.py` (sem Qt): `Referencial` (interna ↔ compartilhada), `por_ponto`,
  `por_dois_pontos`, `do_projeto`. Projeto ganha `rotacao_origem` (validada e gravada); origem X/Y viram a origem
  compartilhada no painel do projeto.
- Botão Transformação global (aba Modelo): janela com X, Y, rotação, Zerar e "Ponto conhecido…" (clique na planta com
  as capturas e as coordenadas dele na arquitetura). Desfaz pelo Ctrl+Z das configurações.
- Barra de estado: botão "Compartilhada" mostra a coordenada do cursor no sistema da arquitetura; o #x;y digitado é
  lido nela.
- Hipóteses: D-79. Testes: `tests/test_transformacao_global.py` (oráculos à mão). Capturas:
  `J19c-transformacao-global.png`, `J19c-ponto-conhecido.png`, `J19c-barra-compartilhada.png`. Próximo: J.19d (mover/girar o modelo inteiro).

## 11/11/2026 — J.19b, Copiar planta sem pilares e filtro Só cargas (pedido de 20h52)

- `copiar_planta` não tem mais o grupo Pilares: nenhum pilar muda (antes, o que morria na planta passava a morrer na
  de cima). A cota amarrada a pilar segue amarrada só se o pilar já chega à planta de cima. A nota da janela explica.
- Botão "Só cargas" (ícone `filtro_cargas.svg`) ao lado dos outros filtros rápidos. Hoje as cargas são propriedades da
  laje e da viga, não objetos próprios da planta: o filtro passa a valer quando a carga lançada virar objeto.
- Leitura do pedido e filtro sem efeito por enquanto: D-77 (substitui a parte de pilares da D-74 e da entrada J.18).
- Testes: `tests/test_pedidos_11_11_1914.py` (copiar sem pilares; botões de filtro com Cargas). Capturas:
  `J19b-filtro-so-cargas.png`, `J19b-copiar-planta-sem-pilares.png`.

## 11/11/2026 — J.19, modos de captura do AutoCAD (pedido de 19h22)

- `estructo/geometria/snaps.py`: Extremidade, Ponto médio, Centro, Centro geométrico, Nó, Quadrante, Interseção,
  Extensão, Inserção, Perpendicular, Tangente, Mais próximo, Interseção aparente e Paralelo, mais No eixo e Ortogonal.
  Os de ponto disputam pela distância ao cursor; Centro e Centro geométrico também acodem sobre a curva ou o contorno
  desenhado, depois dos modos de reta (Tangente, Mais próximo) e nunca com o Ortogonal guiando;
  Extensão, Paralelo e Interseção aparente usam as linhas adquiridas (as últimas tocadas pelo cursor).
- Referências novas da planta: círculos e arcos das formas (Centro, Quadrante, Tangente), contornos fechados (Centro
  geométrico), ponto de inserção do pilar e dos textos (Inserção), pontos das cotas e marcas de nível (Nó), hachuras.
- Barra de estado: botões de Extremidade, Ponto médio, Interseção, Perpendicular, Mais próximo, No eixo e Ortogonal; a
  lista ao lado tem todos e "Configurar capturas…" (caixa com os modos, Ligar todos, Limpar e o raio em pixels). O
  estado fica gravado no programa.
- Revisão (1ª rodada reprovada): a Tangente era tomada pelo Centro sobre a curva; o Centro geométrico saltava para o
  centroide da laje no lançamento; o meio do arco tinha sumido; linhas adquiridas apagadas continuavam guiando. Tudo
  corrigido com testes (`test_tangente_com_o_centro_ligado`, `test_centro_geometrico_nao_rouba_o_lancamento_perto_da_laje`,
  `test_ponto_medio_do_arco`, `test_linha_adquirida_apagada_sai`); Centro geométrico passa a vir ligado de fábrica.
- Correção: trechos vizinhos do traçado de um círculo não dão mais "interseção" nas pontas comuns.
- Testes: `tests/test_snaps_autocad.py` (oráculos manuais), `tests/test_capturas_j19.py`; ajustados os que usavam o
  nome antigo "Ponto" (continua aceito como apelido). Capturas: `J19-caixa-modos-de-captura.png`,
  `J19-centro-do-circulo-e-barra.png`. Hipóteses: D-76.

## 11/11/2026 — J.18b, fontes de CAD (pedido de 20h19)

- Romans, Simplex, Romans_IV25, Technic e TechnicBold entram na lista de fontes (textos, notas, títulos, cotas,
  estilos de anotação e Propriedades). O nome fica gravado no desenho; o arquivo SHX de cada uma (`FONTES_CAD`) vai
  para o estilo de texto quando houver a exportação DXF/DWG. Na tela, a família TrueType parecida (D-75).
- Testes: `tests/test_fontes_cad.py`. Capturas: `J18b-fontes-cad-na-planta.png`, `J18b-caixa-do-texto.png`.
- Pedido de 20h22 (detalhes típicos) registrado no ROADMAP como J.20.

## 11/11/2026 — J.18, pedidos de 19h14–19h49

- Copiar planta (aba Modelo › Planta): a janela escolhe os grupos (pilares, vigas, lajes, aberturas e shafts, bordos,
  furos em vigas, textos/cotas/desenhos) e copia da planta atual para a imediatamente acima (pela cota), nas mesmas
  coordenadas, num Ctrl+Z (`comandos.copiar_planta`, `pavimento_acima`). Pilar que morre na planta atual passa a
  morrer na de cima, com a mesma seção. Apoios, contornos, laje da abertura e viga do furo apontam para as cópias.
  Cópia que repete o que já existe em cima é recusada pela consistência (C-02) e nada muda.
- Filtro de seleção: vale na caixa (janela e cruzamento), no clique e no brilho; o grupo "Fundações" cobre sapata,
  bloco e estaca; sem filtro, eixos e furos continuam selecionáveis.
- Brilho de seleção: ciano (#00E5FF) só no pilar; os demais como estavam. Aberturas, shafts e furos de viga brilham.
- Modo fôrmas: textos, cotas, títulos, símbolos, legendas e eixos de locação se editam sem restrição; só a modelagem
  continua restrita ao modelador e à verificação (`comandos.so_anotacao`).
- Barra flutuante do 3D: só Vista, Visibilidade, Corte, Medir e Enquadrar (os comandos do modelo saíram).
- Hachura de desenho (aba Desenho › Chamadas, só no modo fôrmas): dois cantos e Enter fazem um retângulo, três vértices
  ou mais um polígono fechado; a janela escolhe o padrão (oito), a cor e a transparência. A hachura sai na cor
  escolhida também na plotagem.
- Pedido de 19h49: botões Só pilares, Só vigas, Só lajes e Só fundações no grupo Elementos (aba Modelo); de novo no
  mesmo botão volta a selecionar todos.
- Testes: `tests/test_pedidos_11_11_1914.py`, `test_esquema_vista.py`, `test_barra_flutuante_3d.py`.
- Revisão (1ª rodada): a cópia com exceção de repetição era recusada (agora leva a definição base); cota amarrada a
  elemento que fica, ou a pilar que não sobe, saía com pontos velhos ou âncora perdida (agora solta no ponto atual);
  título da laje sem contorno saiu da lista de anotação; o filtro das fôrmas confere depois do ajuste das lajes.
  Testes novos com as relações de verdade (apoios, contorno, abertura, furo, cota, apóstrofo no nome).
- Hipóteses: DUVIDAS D-74. Snaps no padrão AutoCAD ficam no J.19.

## 11/11/2026 — J.17, respostas às pendências e pedidos de 19h00–19h38

- Pilar que continua: a borda é traçada de novo por cima da hachura inclinada (a hachura não passa sobre a linha).
- Pilar que nasce: os traços dos cantos saem a 45° das faces (bissetriz externa; no canto reentrante do L, para fora).
- J.15e: viga mais larga que o pilar (canto que passa ao lado dele) mantém a face da ponta no ponto definido.
- D-65: sem prioridade por tipo; o clique pega o item de cima (o do brilho) ou, fora de tudo, o mais perto (5 px).
- D-63: a cota perdida volta a ter âncora quando o ponto dela vai para um vértice novo (já funcionava; teste novo).
- D-72: títulos editáveis do Predefinido 1 e 2 (gravados no programa); Redefinir padrão do aplicativo na Central de
  critérios (apaga as preferências do programa, mantém recentes e janela, pede confirmação).
- Regra de 19h08: o selecionado se arrasta com o botão esquerdo (é o Mover: um Ctrl+Z, grupos e cadeia travada).
- Grips (19h34 e 19h38): o grip sob o mouse brilha (maior e claro); arrastar o grip respeita o ortogonal a partir dele;
  o número digitado é o deslocamento na direção do mouse; F pede a referência, e o x;y digitado conta dela.
- Testes: `tests/test_respostas_11_11_noite.py`, `test_planta.py` (45°), `test_pedidos_j15.py` (clique sem prioridade).
- Capturas: `J17-pilar-nasce-45-e-borda-sobre-hachura.png`, `J17-grip-brilhando.png`.
- Revisão: arrastar sobre um corte escolhido dava erro (corrigido, teste novo). Pendência: o brilho do grip fica nos
  itens permanentes do grip; se ele for escondido enquanto brilha, volta brilhando até o mouse se mover.

## 11/11/2026 — J.16, pedidos de 18h25–18h45 (planta de lançamento)

- Mover: o eixo tem `grupo` (cada direção da malha é um); mover um eixo leva o grupo, e a cópia forma grupo novo. Na
  cota contínua com o cadeado travado, mover um elo (ou o grip da linha) leva a linha de todos os elos; os pontos
  medidos ficam (`comandos.grupo_de_mover`, `elos_da_cadeia_travada`).
- Medir distância: `D` + Enter na linha de comando e Shift+F9.
- Botão direito na linha de corte › Ir para o Corte: a elevação na posição do corte, numa janela 3D própria
  (ortogonal, de frente para o plano, recortada pela caixa de escopo).
- A caixa de seleção pega também linhas, textos, cotas, símbolos, eixos de locação e furos de viga; o cruzamento mede
  o traço de verdade (a linha inclinada não pega pela área do triângulo).
- Brilho de seleção do título (pilar, viga, laje, fundação, marca de nível, furo): retângulo pontilhado discreto em
  volta do texto, na rotação dele.
- Texto do furo de viga com grip de mover (inserção) e de girar (fim da primeira linha); `FuroViga.deslocamento_texto`
  e `angulo_texto`.
- Título da planta: a escala sai com a metade da altura do título (estava fixa em 4 mm, maior que os títulos de 2,5 mm
  do modelo de exemplo); o exemplo passa a ter títulos de 8 mm e eixos em dois grupos.
- Dois cliques num texto abrem a caixa flutuante do texto (conteúdo, altura, fonte, negrito, itálico, cor, ângulo).
- Coordenada digitada no lançamento: enquanto se digita, a prévia vai para o ponto; o Enter confirma.
- Ver › Vista 3D em janela separada funciona (estava "em construção").
- Colocar viga › Entre pilares: escolha dois pilares (Shift ou Ctrl somam) e Enter; com mais de dois, erro e o comando
  continua esperando.
- Propriedades flutuantes no centro (dois cliques no elemento ou no título, e o menu Propriedades); OK ou Cancelar
  devolvem o painel à lateral.
- A janela de inserção não pergunta de novo a seção depois do primeiro lançamento; os botões Dados do pilar, da viga e
  da laje a reabrem. Hipóteses em DUVIDAS D-73.
- Testes: `tests/test_pedidos_11_11_noite.py`.
- Revisão (1ª rodada reprovada, 2ª aprovada): mover a planta toda leva o elo escolhido inteiro quando os elementos
  amarrados também andam; a caixa do texto não grava altura/ângulo arredondados sem edição; Esc e Selecionar largam a
  coordenada digitada; o Shift só soma à seleção (restaurar o título e pular grips continua só com o Ctrl); a prévia do
  Mover mostra o grupo de eixos; o brilho da parte repõe a caneta. O painel de propriedades flutuante volta à lateral
  ao fechar a janela (o teste dos dois cliques deixava uma janela solta e o processo caía na saída, com o VTK).
- Pendências menores: elo de cadeia com várias amarrações (basta um elemento amarrado andar para o elo escolhido ir
  inteiro); Shift sobre cadeado, grip de corte, vértice e linha de construção sem teste próprio.
- Suíte completa num processo só: verde (rc 0), depois de devolver o painel flutuante no teste dos dois cliques.

## 11/11/2026 — Pedido de 13h33 (novo modelo de teste do edifício)

- `exemplos/Edificio-exemplo-3D.estr` refeito pelo `tools/exemplo_3d.py` com o que entrou na planta desde o G02: eixos
  de locação A–D e 1–3, corte do edifício A; no Tipo, cargas de teste nas lajes (1,0 kN/m² permanente e 1,5 kN/m²
  variável, digitadas), DFS de 5 cm na viga da sacada, furo F1 na V1, cotas em cadeia nas duas direções, título da
  planta, nota, nível com chamada na sacada, tag no shaft, texto com chamada, nuvem de revisão e corte local B; na
  Cobertura, inclinação do telhado e título. `edificio_exemplo()` continua a base pura dos testes; o acréscimo é
  `completar_modelo_de_teste()`.
- Teste: `tests/test_exemplo_3d.py`. Capturas: `docs/capturas/exemplo-novo-tipo.png` e `exemplo-novo-tipo-formas.png`.

## 11/11/2026 — Pedido de 13h24 (atalho abre direto, sem rodar os testes)

- `Abrir Estructo.cmd` deixa de rodar a suíte a cada abertura: atualiza o código, confere o ambiente e abre o app, que
  mostra a tela de carregamento do programa. A janela do atalho abre minimizada; avisos (sem atualizar, versão fixada)
  e erros (sem Git ou Python, falha de dependências) aparecem numa caixa de mensagem.
- Novo `Testar Estructo.cmd` (`iniciar.ps1 -ComTestes`): roda a suíte e abre o app, como o atalho fazia antes. Os
  roteiros de aceite do `docs/TESTAR.md` passam a indicar esse atalho. `-SemTestes` continua aceito, sem efeito.

## 11/11/2026 — Pedidos de 10h01–10h02 e 10h16 (linha clara na plotagem, parâmetros de visualização)

- Linha clara sobre a face da viga na plotagem: era o contorno da laje traçado de novo sobre a face (meio traço para
  fora quando a pena da laje é mais grossa que a da face ou a aresta está a milímetros dela). A laje agora traça só
  as arestas livres (`planta.arestas_livres_da_laje`: fora de viga e pilar, com 3 mm de tolerância) e o X dos furos;
  escolhida, o contorno inteiro acende como antes.
- Parâmetros de visualização da planta (10h02 e 10h16, modelo: a janela do TQS que o Rodrigo enviou): Exibir ›
  Parâmetros de visualização… na planta, ou Modelo › Configurações › Parâmetros de visualização. Abas Vigas, Pilares,
  Lajes e Outros, uma caixa por item (faces, título, dimensões, eixos, vinculações, nós, furos, desníveis...). Grupos
  Modelo, Fôrmas e Verificação carregam o que o esquema mostra em cada estado; Predefinido 1 e Predefinido 2 (nomes
  pedidos às 10h21) e Ler/Gravar padrão ficam gravados no programa. Vale só na vista; trocar o modo volta aos itens
  do modo. Um item que o modo esconde aparece com a aparência da verificação (ou do modelador). O antigo
  "Parâmetros de visualização" da aba Ver passa a se chamar "Modelos de vista". Hipóteses em D-72.
- Revisão: a aresta da laje é recortada pela viga e pelo pilar no trecho exato (viga mais curta que a borda ou vão
  entre vigas deixam o trecho livre); a tolerância de 3 mm vale só para face paralela.
- Testes: `tests/test_plotagem_auxiliares_e_laje.py`, `tests/test_parametros_visualizacao_planta.py`. Capturas:
  `docs/capturas/pedido-11-11-parametros-visualizacao.png` (a janela) e
  `docs/capturas/pedido-11-11-auxiliares-na-plotagem.png` (fôrmas com eixos e nós de viga ligados).

## 11/11/2026 — Pedido de 09h20 (estilos de anotação)

- Desenho › Chamadas › Estilos de anotação (atalho EA): estilos com nome para tag, texto com chamada, nota e título da
  planta (altura em mm de papel, fonte, negrito, itálico, cor e o que é de cada tipo). Um "em uso" por tipo vale nos
  desenhos novos (a janela da chamada e da tag já abre com a ponta e a forma do estilo). Mudar um estilo muda os
  desenhos dele por um comando de domínio.
- Domínio sem Qt em `estructo/desenho/estilos_anotacao.py` (validação, dicionário mínimo no edifício, arquivo
  .ESTANOT); `Edificio.estilos_anotacao` (fora da assinatura do modelo); `DesenhoPlanta.cor` e `estilo_anotacao`.
- Padrão do usuário: "Gravar como meu padrão" nas configurações; edifício novo começa com ele; o template leva os
  estilos do edifício.
- Correção achada no caminho: aplicar os Dados do edifício perdia o esquema de plotagem e a configuração do DWG; agora
  seguem do original (ou do template carregado).
- Hipóteses em D-71. Testes: `tests/test_estilos_anotacao.py`. Capturas:
  `docs/capturas/pedido-11-11-estilos-de-anotacao.png`, `docs/capturas/pedido-11-11-nivel-em-planta.png`.

## 11/11/2026 — Pedidos de 09h16–09h22 (nível em planta e marca de nível com DFS)

- Nível em planta: grip no texto (`vertices_do_grip` devolve símbolo e texto); arrastado, grava o segundo ponto
  (opcional, `elementos.pontos_aceitos`) e desenha a linha de chamada da borda do círculo até o traço horizontal sob o
  texto, para o lado em que o texto foi (`comandos.mover_vertice`, com Ctrl+Z). Largado sobre o símbolo, volta sem
  chamada.
- O nível em planta sem texto digitado acompanha o DFS da viga e o rebaixo da laje sob o símbolo
  (`PlantaVista.desnivel_no_ponto`).
- Revisão de 338ce82/27a2988 aprovada; das observações: coluna do padrão da hachura só nas partes de desnível, dois
  testes sem `parentItem()` em item de topo, eixos antigos restritos registrados em D-70.
- Marca de nível automática da laje com DFS (09h22): desce para baixo do círculo do desnível
  (`planta.MARCA_NIVEL_FOLGA_CIRCULO_MM` = 6 mm de papel abaixo do círculo); sem desnível fica onde ficava.
- Teste: `tests/test_nivel_planta_desnivel.py`. Hipóteses em D-70.

## 11/11/2026 — Pedidos de 09h04–09h12 (tipos de eixo, hachura de desnível)

- Três tipos de eixo (Desenho › Eixos: horizontal, vertical, inclinado; o "Inserir eixo" do Modelo é o inclinado).
  `Eixo.orientacao` ("" nos arquivos antigos = pelos pontos); `elementos.orientacao_do_eixo` vale a gravada enquanto
  os pontos baterem com ela (girado pelo Rodar, vira inclinado). O fim do eixo horizontal fica na altura do início e o
  do vertical no mesmo alinhamento; o grip das pontas anda só na direção do eixo (`comandos.ponto_do_grip_do_eixo`,
  também na prévia). A malha de eixos sai horizontal e vertical pelos pontos.
- Hachura de desnível: a laje com rebaixo ganha a hachura (antes só viga e pilar). Partes novas no esquema de
  plotagem, em Laje e Viga: "Desnível − (rebaixo)" e "Desnível +", com cor, opacidade e padrão (propriedade nova
  `hachura_padrao`: sólida, diagonal, cruzada...). Padrão: cinza-claro (254 na tela, 9 nas fôrmas), 55 % / 50 %
  transparente; − sólida, + cruzada diagonal. A janela do esquema ganhou a coluna "Padrão da hachura".
- Hipóteses em DUVIDAS D-70. Testes: `tests/test_tipos_de_eixo.py`, `tests/test_pedidos_11_11_manha.py`.
  Capturas: `docs/capturas/pedido-11-11-eixos-e-rebaixo.png`, `docs/capturas/pedido-11-11-rebaixo-na-plotagem.png`.
- Pendente: fundações com rebaixo, quando a fundação for desenhada na planta (ainda não é).

## 11/11/2026 — Pedidos de 08h59–09h07 (brilho, marca de nível, variação de seção)

- Bug do brilho: `elemento_em` chamava `parentItem()` em itens de topo; no PySide 6.12 isso passa a posse do item ao
  Python, e o eixo da viga (e outros itens de topo sem referência) sumia da cena na coleta. `_pai_do_item` evita a
  chamada em item de topo. O brilho fica logo acima do preenchimento do próprio elemento (abaixo dos eixos, das vigas
  sobre a laje e dos pilares) e contorna as seções que ficam por cima (laje: vigas e pilares; viga: pilares).
- Marca de nível: o texto começa junto do círculo (7) e o traço acaba 3 unidades depois do texto (antes ia até 68).
- Pilar com variação de seção: o trecho da seção de baixo que morre no pavimento fica cinza sólido, sem a hachura
  inclinada (a hachura fica só na parte da seção de cima fora da de baixo).
- Testes: `tests/test_pedidos_11_11_manha.py`. Capturas: `docs/capturas/pedido-11-11-brilho-e-marca-de-nivel.png`,
  `docs/capturas/pedido-11-11-brilho-da-laje.png`.
- Pendente: a linha branca sobre a face da viga no modo de plotagem não se reproduz no edifício-exemplo.

## 11/11/2026 — J.15p título da laje sobre abertura ou shaft é erro

- Regra C-08 em `estructo/modelo/consistencia_planta.py` (`titulos_sobre_vazio`): título da laje sobre um furo dela
  ou sobre uma abertura da planta (borda inclusa) é erro do grupo lajes. Fica em `ERROS_QUE_NAO_RECUSAM`: a abertura
  desenhada por cima ou o título movido ficam lançados, com o título vermelho na planta (`Figura.titulo_sobre_vazio`).
- Comando Laje: com o cursor sobre o shaft o h= da prévia fica vermelho e o clique não fecha a laje (mensagem na
  barra); continua no título até um clique dentro da laje.
- O exemplo (`tools/exemplo_3d.py` e `exemplos/Edificio-exemplo-3D.estr`) tinha a L6 com o título no shaft: o título
  foi para (7,0; 1,25). Hipóteses em DUVIDAS D-69. Testes: `tests/test_titulo_laje_sobre_vazio.py`. Captura:
  `docs/capturas/J15p-titulo-da-laje-sobre-shaft.png`.

## 11/11/2026 — Revisão do lote J.15k–J.15o, J.15l2, J.15l3, J.14c, J.14d

- B1 (J.15n): o grip do clique-clique é largado quando a seleção muda, no redesenho (modelo mudado, Ctrl+Z), ao
  voltar ao Selecionar e quando os vértices do elemento já não são os do clique; o clique seguinte é comum. "2x" só
  vale no grip de escala do texto. Testes novos em `tests/test_pedidos_j15.py`.
- B (J.15l3): o primeiro clique do Ajustar face usa a mesma regra do brilho (a viga mais perto, até meia largura +
  10 cm do eixo); antes brilhava uma face que o clique recusava.
- J.15k: o snap fica desligado no Ajustar face e no Viga × viga, para a parte que brilha ser a do clique.
- Tolerância de 1° e cruzamento pelas linhas de inserção registrados em DUVIDAS D-68.
- Pendências menores: J.15o pede "clique + Enter" no ROADMAP e ficou em dois cliques; lajes com `vigas_contorno` não
  são reajustadas quando a ponta anda; cor 256 na definição da layer precisa de regra no gravador de DXF.

## 11/11/2026 — J.14d arquivo de configuração do DWG

- `estructo/desenho/config_dwg.py` (sem Qt): para cada parte de cada objeto, layer, cor ACI (1–255, 256 = BYLAYER),
  tipo de linha (acad.lin) e espessura. O padrão nasce das layers da fôrma (estado fôrmas do esquema de plotagem do
  edifício); o edifício guarda só o que muda em `Edificio.config_dwg` (validado em `validar`, fora da assinatura do
  processamento). Exportar e importar em `.DWGCFG` (JSON); `lineweight()` arredonda para o lineweight padrão.
- Projeto › Camadas CAD › Configuração do DWG abre `estructo_ui/janelas/config_dwg.py`: tabela editável, cor pintada,
  importar, exportar, restaurar as layers da fôrma; OK grava pelo desfazer; layer inválida é recusada.
- Hipóteses em DUVIDAS D-67. Testes: `tests/test_config_dwg.py`. Captura: `docs/capturas/J14d-configuracao-do-dwg.png`.
- Pendência: o gravador de DWG/DXF (fase de desenho) passa a ler esta configuração.

## 11/11/2026 — J.14c janela do esquema de plotagem

- Projeto › Camadas CAD › Esquema de plotagem abre `estructo_ui/janelas/esquema_plotagem.py`.
- O estado (modelador, verificação, fôrmas) escolhe o que a tabela de partes mostra. Para cada parte de cada objeto, a
  tabela tem:
  - visível;
  - nível, com a amostra da cor ACI;
  - hachura e transparência;
  - estilo de linha;
  - espessura na tela.
  - Nas partes de texto, só o visível e o nível valem.
- Aba Conversão: nível → cor e espessura impressas. Cor inválida é recusada com a lista.
- Importar e exportar .LAYER (D-64) e Restaurar o padrão.
- O edifício grava só o que difere do padrão, pela pilha das configurações (`SubstituirEsquemaPlotagem`, como os
  estilos da planta). As plantas redesenham, também no desfazer e no refazer das configurações.
- Testes em `tests/test_esquema_plotagem_janela.py`:
  - três mudanças em estados diferentes dão exatamente essas três diferenças;
  - ida e volta pelo .LAYER;
  - cor e arquivo inválidos;
  - aplicação no edifício com a cor nova na planta e o desfazer.
- Capturas `docs/capturas/J14c-esquema-de-plotagem.png` e `J14c-esquema-conversao.png`.
- A cor impressa é digitada (#RRGGBB) na célula. O seletor de cor fica como melhoria.

## 11/11/2026 — J.15l3 brilho da parte nos comandos de viga

- Nos comandos que escolhem a parte de uma viga, o brilho mostra o que o clique vai escolher
  (`VistaPlanta.partes_do_comando`):
  - Viga × viga, 1º clique: o pedaço da ponta mais perto, até 1/3 do trecho final e no máximo 50 cm.
  - Viga × viga, 2º clique: o trecho da outra viga.
  - Ajustar face: a face da viga mais perto do cursor; no 2º clique, a face do pilar ou da viga de referência.
  - Dividir: a linha do corte, de face a face.
- Viga × viga e Ajustar face escolhem pelo cursor sem snap, porque o snap levava o cursor ao canto do pilar e trocava
  a viga escolhida. O Dividir mantém os snaps, porque cortar num cruzamento ou no meio é útil.
- O brilho da parte não conta para o J.15l2 (`brilho_id` vazio).
- Teste com oráculo manual em `tests/test_pedidos_j15.py`: a ponta de x = 0 a 0,5; o corte em x = 7 de face a face;
  a face y = −0,075; a face do P2 y = −0,10.
- Captura `docs/capturas/J15l3-brilho-da-parte.png`, com os três comandos.

## 11/11/2026 — J.15l2 acelerador aceita o elemento que brilha

- Sem nada escolhido, os comandos de edição pelo acelerador aceitam na hora o elemento que brilha sob o cursor e
  seguem. Isso vale para F4 (Mover), Ctrl+Shift+C (Copiar), Espelhar, Rodar e Delete. O elemento aceito é o mesmo que
  o clique escolheria (`elemento_em`, J.15d), conforme a referência TQS V22 "Brilho de seleção".
- Sem elemento brilhando, o comando avisa como antes. Com seleção, vale a seleção.
- Teste em `tests/test_pedidos_j15.py`:
  - F4 longe de tudo só avisa;
  - F4 sobre o pilar escolhe o pilar e começa o Mover;
  - Delete sobre a viga apaga a viga, e o Ctrl+Z volta.
- Captura `docs/capturas/J15l2-f4-no-elemento-sob-o-cursor.png`.

## 11/11/2026 — J.15o Viga × viga

- `comandos.viga_x_viga(edificio, v1, ponto1, v2, ponto2, distancia_maxima)`, pela referência do TQS V22 (Modelador,
  comando "Viga x viga"):
  - A ponta da viga 1 mais perto do primeiro clique vai até o cruzamento da reta do trecho final dela com a reta do
    trecho da viga 2 mais perto do segundo clique. Ela estende ou corta, com nó coincidente (canto em L).
  - Só as coordenadas das pontas mudam. O alinhamento e a excentricidade ficam.
  - A viga 2 também tem a ponta levada ao cruzamento quando a ponta dela mais perto está a até a distância máxima.
  - Se não está, o cruzamento precisa cair no trecho da viga 2 (encontro em T) e ela fica como está.
- Recusas:
  - ponta da viga 1 a mais que a distância máxima do cruzamento;
  - vigas paralelas;
  - trecho final que viraria ao contrário;
  - pontas já no cruzamento;
  - exceção de eixo na ocorrência.
- As cotas amarradas às vigas mudadas ficam soltas, como no J.15i.
- Critério novo `formas_viga_viga_distancia_maxima`: 0,50 m por padrão, como no TQS. Fica nos escopos escritório e
  edifício, nas categorias Formas e Vigas da Central de critérios, e não invalida nenhum cálculo.
- Vigas › Viga × viga: o primeiro clique vai perto da ponta da viga 1 e o segundo sobre a viga 2. Na recusa, o comando
  continua, para tentar de novo. Ctrl+Z desfaz.
- Pendente: o pedido fala em Enter depois de cada clique; aqui o clique basta. O brilho da ponta escolhida fica para o
  J.15l3.
- Testes com oráculo manual em `tests/test_pedidos_j15.py`:
  - canto em L com as pontas a 0,30 e 0,20 m;
  - T na V1;
  - 0,70 m recusa com 50 cm e passa com o critério de 1 m;
  - paralelas.
- Captura `docs/capturas/J15o-viga-x-viga.png`, com o antes e o depois.

## 11/11/2026 — J.15n grips da linha

- A linha (de construção, temporária) a até 3 px do clique fica escolhida e mostra 3 grips: as duas pontas e o meio.
  - Ponta: move só aquela ponta.
  - Meio: move a linha inteira.
- Os grips funcionam arrastando e também por clique-clique (do J.15m). O valor digitado conta a partir do grip.
- Durante o grip, a barra de comando mostra as cotas dinâmicas DIST, DX, DY (cm) e ANG, como no EAG.
- Pendente: o EAG desenha essas cotas e o arco do ângulo na própria planta. Aqui elas ficam por enquanto na barra.
- Esc ou clique fora larga a linha. Ela continua temporária: some no zoom, como antes, e não entra no Ctrl+Z.
- Teste com oráculo manual em `tests/test_pedidos_j15.py`: DIST = √5 m = 223,6 cm e ANG = 26,6°; o meio levado
  a (2;5,5) move a linha (0;4). Captura `docs/capturas/J15n-grips-da-linha.png`.

## 11/11/2026 — J.15m grips do texto

- O texto escolhido mostra 3 grips nos cantos da caixa como desenhada, medida na tela, porque depende da fonte:
  - inferior esquerdo: a inserção; arrastar move o texto;
  - inferior direito: gira o texto em volta da inserção, com o ângulo da inserção ao ponto;
  - superior direito: escala livre. O fator é a projeção do ponto na diagonal da caixa.
- A prévia mostra a caixa movida, girada ou esticada.
- Clique no grip sem arrastar deixa o grip escolhido; o próximo clique é o destino. É o clique-clique do EAG, que
  serve também para os outros grips. Com o grip escolhido, um valor digitado é o ponto (x;y a partir do grip, #x;y
  ou @dx;dy). No grip de escala do texto, o número é o multiplicador (2 ou 2x). Esc larga o grip.
- Domínio:
  - `mover_vertice(..., referencia)` cobre o texto (`_grip_do_texto`), e a referência é o canto antes do arrasto;
  - `multiplicar_texto` cobre o valor digitado;
  - a altura mínima é 0,1 mm.
- Testes com oráculo manual em `tests/test_pedidos_j15.py` (ângulo de 90°, fator 0,58/0,29 = 2, 2x, Esc). Captura
  `docs/capturas/J15m-grips-do-texto.png`.

## 11/11/2026 — observações da revisão do J.15j

- Unir troca a viga eliminada pela que fica também nas exceções H.3 de apoios das outras vigas (por ocorrência).
- O teste do engaste ficou mais forte: só a ponta livre da V4 é engastada, e o engaste do encontro sai.
- Ficam anotados:
  - o furo não tem exceção por ocorrência no modelo, então a observação sobre a posição do furo não se aplica;
  - no empate de numeração (ou com títulos sem número), a viga que fica depende da ordem interna da seleção;
  - o número do título é o último grupo de algarismos ("V10-2" vale 2);
  - a união pode criar apoio mútuo, que a consistência mostra como aviso.

## 11/11/2026 — J.15k ajustar face

- `comandos.ajustar_face(edificio, viga, ponto_viga, aresta)`: a face da viga mais perto do primeiro clique (pelas
  faces do alinhamento e da excentricidade, mesma convenção de `faixa_viga`) vai para a reta da face de referência. A
  viga inteira anda na normal do trecho clicado, sem mudar a largura, a excentricidade nem o comprimento. Recusa quando:
  - a face de referência não é paralela ao trecho (até 1°, hipótese);
  - a face já está alinhada;
  - há exceção de eixo na ocorrência.
- As cotas amarradas à viga ficam soltas onde estavam.
- `planta.aresta_mais_proxima`: a face do elemento clicado é a aresta do contorno mais perto do segundo clique.
- Vigas › Ajustar face: primeiro clique na viga, perto da face que anda; segundo clique no pilar ou noutra viga, perto
  da face de referência. Ctrl+Z volta.
- Testes com oráculo manual em `tests/test_pedidos_j15.py`:
  - V1 para a face de baixo do P2: −2,5 cm;
  - viga com alinhamento pela face superior: +30 cm;
  - recusas.
- Captura `docs/capturas/J15k-ajustar-face.png`: a V2 com a face de cima alinhada à do P6.

## 11/11/2026 — correções da revisão do J.15h e do J.15i

- B1: dividir ou unir mudam os vértices da viga, e a chave da cota paramétrica ("<id>|n<N>...") continuaria valendo num
  ponto diferente: a ponta do fim viraria o corte. Agora as cotas amarradas às vigas mudadas ficam soltas onde estavam,
  e o usuário amarra de novo pelo cadeado. O J.15j faz o mesmo, em vez de deixar a cota perdida.
- Dividir: a laje contornada pela viga inteira ganha a parte nova no contorno.
- Exceção H.3 no eixo ou nos engastes de uma ocorrência: dividir e unir recusam até a exceção sair (hipótese
  conservadora).
- Inverter o sentido devolve o título e a dimensão movidos à mão para a posição automática (Ctrl+Z devolve).
- Ficam como estão, anotados:
  - o clique de Dividir usa o eixo do modelo, não a ocorrência; com a recusa acima, os dois coincidem;
  - um furo que atravessa o ponto do corte vai inteiro para o lado do seu centro, sem aviso.
- Testes em `tests/test_pedidos_j15.py` (cota de 14 m continua de (0;0) a (14;0), recusas, título). O teste da volta
  ao Selecionar ficou exato.

## 11/11/2026 — J.15j unir vigas

- `comandos.unir_vigas(edificio, id_a, id_b)`: duas vigas da mesma planta que se encontram pela ponta viram uma só;
  sai a de maior numeração (último grupo de algarismos do título; empate, fica a primeira). O sentido da que fica é
  mantido e a outra entra invertida se preciso. Encontro reto perde o vértice do meio; em L, o canto fica. Os furos da
  eliminada passam para a que fica, com a posição no eixo unido; os engastes das pontas livres continuam e os do
  encontro saem. As escolhas de apoio se somam, e as vigas apoiadas e as lajes contornadas pela eliminada passam para a
  que fica, sem repetir. Vigas sem ponta comum são recusadas.
- Hipótese: a seção, o DFS, o alinhamento e as cargas são os da que fica, sem aviso quando diferem. As cotas
  paramétricas amarradas às duas ficam perdidas, porque o número de vértices muda (regra do J.12). O mesmo vale para a
  viga dividida no J.15i.
- Vigas › Unir age nas duas vigas escolhidas; com outra escolha, a barra avisa. Ctrl+Z separa de novo.
- Testes com oráculo manual em `tests/test_pedidos_j15.py` (V4 + V1 em L com furos, engastes, apoios e laje; V1
  dividida e unida de novo; recusas). Captura `docs/capturas/J15j-unir-vigas.png`.

## 11/11/2026 — J.15i dividir viga

- `comandos.dividir_viga(edificio, id, posicao, nome_novo)`: corta o eixo a `posicao` m do primeiro ponto (em
  qualquer trecho da polilinha; corte num vértice não repete o vértice). A primeira parte fica com o ID e o título; a
  segunda nasce com as mesmas propriedades e o próximo título livre. O engaste do fim vai com a parte nova. Os furos
  depois do corte passam para ela, com a posição contada do corte. As escolhas de apoio valem para as duas partes, e
  quem apoiava na viga inteira passa a apoiar também na nova. Corte fora das pontas é recusado.
- Vigas › Dividir: clique na viga no ponto do corte (escolha da viga como no furo). O encontro das duas partes fica
  indefinido (asterisco) até o usuário dizer quem apoia em quem. Ctrl+Z junta de novo.
- Testes com oráculo manual em `tests/test_pedidos_j15.py` (V1 cortada a 7 m, V8 em polilinha, corte no vértice,
  furos, engastes, planta). Captura `docs/capturas/J15i-dividir-viga.png`.

## 11/11/2026 — J.15h inverter o sentido da viga

- `Viga.titulo_invertido` e `comandos.inverter_vigas` (Vigas › Inverter o sentido, nas vigas escolhidas; de novo,
  volta; Ctrl+Z desfaz). `planta.rotulo_da_viga(..., invertido)`: o título e a dimensão giram 180° (lidos do outro
  lado). Eles começam na outra ponta e ficam junto da outra face.
- Hipótese: só o desenho muda. O eixo, os engastes, as cargas e os furos não trocam de ponta, e o modelo analítico
  não é afetado. Se o sentido também tiver que mudar o cálculo (numeração dos vãos), fica para a Fase K.
- Testes com oráculo manual em `tests/test_pedidos_j15.py`. Captura `docs/capturas/J15h-viga-invertida.png` (a V1
  invertida).

## 11/11/2026 — J.15g3 alinhamento da cota pelo snap Sobre a linha

- `estructo/geometria/snaps.py`: snap `SOBRE_A_LINHA` ("Sobre a linha"), o ponto mais perto do cursor sobre qualquer
  segmento das referências, depois de Ponto, Interseção, Perpendicular e No eixo e antes do Ortogonal. A marca é a
  ampulheta do "mais próximo".
- Planta: só na posição final da cota (último clique das cotas linear, alinhada, angular e de arco; na contínua, só no
  primeiro elo) o snap liga sozinho. As referências ganham as linhas de cota das cotas do pavimento, guardadas até o
  próximo redesenho, e o clique sobre a linha da cota vizinha, de uma face ou de uma linha define o alinhamento.
- Testes em `tests/test_pedidos_j15.py`: projeção à mão no snap, e a cota B alinhada pela linha da cota A
  (y = −0,8). Captura `docs/capturas/J15g3-snap-sobre-a-linha.png`.

## 11/11/2026 — J.15g4 texto da cota pequena vai para fora

- `estructo/desenho/cotas.py`: na cota reta (linear e alinhada), quando a largura estimada do texto passa da distância
  entre as linhas de chamada, o texto vai para fora. Ele fica depois da ponta a (esquerda ou de baixo) e embaixo da linha
  de cota, que se prolonga até o fim dele, como na imagem do pedido. `GeometriaCota.texto_fora` indica o caso.
- A largura sai de `largura_do_texto_mm`: proporções da Arial em relação à altura das maiúsculas (algarismo 0,78;
  vírgula 0,39). `ParametrosCota.texto_mm` vem do estilo de cota.
- Teste com oráculo manual (cotas de 5 e 20 cm a 1:50) em `tests/test_pedidos_j15.py`. Captura
  `docs/capturas/J15g4-texto-da-cota-pequena.png`.
- Fica de fora: cota de raio, diâmetro, angular e de arco continuam com o texto no meio.
- Revisão: reprovado uma vez porque o critério usava só a medida. Agora usa o texto que aparece ("<>" trocado), o
  bloco de várias linhas fica todo embaixo da linha, e o cadeado vai para o outro lado do texto quando ele está fora.
  Para depois: a largura é estimada pela Arial (outra fonte, negrito e o " ?" da cota perdida não entram).

## 11/11/2026 — J.15g2 grips da cota

- Cota escolhida sozinha: grips nos pontos medidos (onde estão agora, na paramétrica) e na posição da linha, pelo
  mesmo mecanismo dos grips de vértice (arrastar com snaps; Ctrl+Z desfaz). A prévia do arrasto é a própria cota.
- `comandos.mover_vertice` aceita cota (`_mover_ponto_da_cota`): a posição é livre; na paramétrica, o ponto medido
  só cai num vértice de pilar ou viga e a âncora passa a ele (fora de vértice, recusa e manda soltar pelo cadeado);
  na comum, vai para onde for. Recusa pontos medidos no mesmo lugar.
- Testes em `tests/test_pedidos_j15.py`: domínio (oráculo pelas coordenadas do P1) e planta (3 grips, arrasto da
  posição, desfazer). Captura `docs/capturas/J15g2-grips-da-cota.png`.
- Cadeado da cota contínua (resposta de 11/11/2026 00h04 à D-66): `DesenhoPlanta.cadeia` identifica os elos criados
  juntos; `alternar_cota_parametrica` troca todos num Ctrl+Z (soltar: todos; amarrar: os que têm vértice). Teste
  `test_cadeado_da_cota_continua_troca_a_cadeia`.
- Revisão aprovada. Para depois: recusar com mensagem os arrastos que deixam a cota sem medida (linear com dx = 0 na
  orientação fixada, arco com 3 pontos alinhados), em vez de deixá-la vermelha.

## 11/11/2026 — J.15g1 cadeado da cota (paramétrica ou comum)

- J.15g dividido em g1 (cadeado), g2 (grips da cota) e g3 (alinhamento pelo snap sobre a linha).
- `estructo/desenho/cotas.py`: `cadeado(fechado)` (corpo e alça em mm de papel) e `cota_parametrica(d)` (alguma
  âncora). `estructo/modelo/comandos.py`: `alternar_cota_parametrica`. Fechado → aberto: tira as âncoras e grava os
  pontos onde a cota está agora. Aberto → fechado: amarra os pontos medidos que estão num vértice; sem nenhum, recusa.
- Planta: o cadeado fica à direita da linha de baixo do texto, 0,6 mm depois dele, na direção do texto. Fica fora do
  modo fôrmas. O clique nele alterna (Ctrl+Z desfaz) e a dica diz o estado.
- Cadeia (cota contínua): os elos já nascem com a mesma escolha (o botão Cota paramétrica). Hipótese: um elo sem
  nenhum ponto em vértice fica comum (cadeado aberto), porque a paramétrica precisa estar vinculada a um vértice.
- Testes em `tests/test_pedidos_j15.py`, com oráculo das medidas do cadeado e das posições calculadas à mão. Captura
  `docs/capturas/J15g1-cadeado-da-cota.png`.
- Revisão aprovada. Ajuste: com dois cadeados no alcance do clique, vence o mais perto. D-66 registra a hipótese da
  cadeia. Observações para depois: o cadeado fica antes do grip de vértice no clique; depois da seleção ele fica na
  cor das linhas até o próximo redesenho; em cota estreita encosta na linha de chamada.

## 11/11/2026 — J.15f coordenada x;y + Enter a partir do ponto de referência

- `estructo/geometria/snaps.py`: "x;y" passa a ser ("coordenada", …), somada ao ponto de referência quando há um (o
  ponto F/A, senão o ponto base do comando: o ponto tomado no Mover flutuante, o ponto inicial do Mover por dois
  pontos, o ponto anterior da viga, linha ou polilinha, o original no Colar); sem referência (primeiro ponto de um
  lançamento) continua da origem. "#x;y" é a coordenada absoluta; "@dx;dy" segue igual.
- Vale para todos os comandos que pedem ponto, porque todos passam por `VistaPlanta.digitar`. Dicas do Mover e do
  Colar e o texto da caixa de entrada atualizados; D-30 (DUVIDAS) anotada.
- Testes: `tests/test_snaps.py` e dois testes em `tests/test_pedidos_j15.py` (Mover flutuante, Mover por dois pontos,
  #x;y, pilar com e sem F, segundo ponto da viga), oráculo por soma manual; falham com o código anterior.
- Revisão: reprovado uma vez porque o "#" teclado com o foco na planta era descartado (virava x;y relativo); agora
  vai para a entrada como os dígitos, com teste de teclado. Observações para depois: no corte, a profundidade conta
  do primeiro ponto; na elipse, o 3º ponto x;y conta da ponta do eixo; a linha de comando principal não aceita
  coordenada (só a entrada da planta).

## 11/11/2026 — J.15e a ponta da viga encosta no apoio (sem vazio)

- `estructo/planta.py`: `encostar_no_apoio` (com `_cantos_da_ponta` e `_raio_ate_poligono`). No acabamento dos
  encontros, a ponta da viga apoiada em pilar (dentro da seção ou a até 5 cm dela) e a ponta que chega em T numa viga
  têm cada canto avançado na direção do eixo até encostar no apoio; o recorte (pilar > viga, a viga que recebe ganha)
  tira a sobra. Cada canto anda o seu tanto, então a ponta segue a face do apoio sem atravessá-lo. Limite de 1 m;
  canto cujo raio não encontra o apoio (viga mais larga que ele) fica como está.
- Só desenho (como todo o acabamento, ADR-0006): sólidos e modelo analítico não mudam.
- Testes (oráculo por cálculo manual da interseção do raio com a face) em `tests/test_pedidos_j15.py`; falham com o
  código anterior. Captura `docs/capturas/J15e-viga-inclinada-no-pilar.png`.
- Fica de fora: em T muito inclinado, o canto que já passa da face de trás da viga que recebe continua passando
  (comportamento anterior, não é vazio). Idem a lasca no L inclinado com pilar no canto.
- Revisão: reprovado uma vez por desempenho (laço sobre todos os pilares a cada ponta, até 8x mais lento em 565 vigas);
  corrigido com pré-filtro pela caixa do pilar ampliada de 5 cm, de volta ao tempo anterior (0,19 s em 565/300).
- Pendências: viga mais larga que o pilar deixa vazio do lado que passa ao lado dele; testes de cobertura para a
  ponta a até 5 cm, pilar girado/poligonal, polilinha e o limite de 1 m.

## 11/11/2026 — J.15l brilho de pré-seleção

- `PlantaVista.atualizar_brilho` (chamado em `mover_cursor`): no Selecionar, fora do modo fôrmas, o elemento que o
  clique escolheria (`elemento_em`, a mesma regra do J.15d) brilha se for pilar, viga ou laje: viga e laje preenchidas
  em claro (branco translúcido no fundo escuro, petróleo no claro), pilar com um retângulo menor no centro
  (`FATOR_BRILHO_PILAR` = 0,6). Elementos de desenho não brilham (correção de 02h13). Some ao afastar o cursor, ao
  sair da planta, durante comandos e no redesenho.
- Teste em `tests/test_pedidos_j15.py`. Capturas `docs/capturas/J15l-brilho-{pilar,viga}.png`.
- Revisor (aprovado): o comando que começa pelo teclado apaga o brilho (`comando` virou propriedade). Ficam na lista:
  brilho preso durante arrastos de caixa/pan/grip, cor ao trocar o fundo, cache das prioridades por redesenho.
- Pendente: J.15l2 (acelerador aceita o elemento sob o cursor) e J.15l3 (brilho da parte nos comandos de viga).

## 11/11/2026 — J.15d prioridade do clique; eixo da viga traço longo-traço; título da viga junto da face

- J.15d: `elemento_em` usa a prioridade `PRIORIDADE_CLIQUE` (pilar 0, viga 1, fundação 2, laje 3, cota 4, os
  demais 5). No clique sobre um item: se o de cima é anotação (texto, cota, furo, marca de nível, eixo), ele vence
  (senão um texto sobre a laje não se escolheria pelo clique; 4 testes antigos pegaram isso); entre estruturais
  sobrepostos, a prioridade. No raio de 5 px (clique fora de tudo): a prioridade primeiro, depois o de cima e o
  mais perto. Interpretação em DUVIDAS D-65. Fundação: prioridade 2 reservada (ainda sem figura). Esquemas já salvos
  pelo usuário com o eixo "Contínua" não mudam sozinhos.
- Eixo da viga (pedido de 02h39): tipo de linha novo "Traço longo-traço" (8 / 1,5 / 2 / 1,5 mm de papel) em
  `esquema_plotagem.TIPOS_LINHA`; padrão do esquema para Viga.eixo nos três estados.
- Título e dimensão da viga (pedido de 02h40): a linha de base fica a `FOLGA_TITULO_VIGA` = 1 unidade de anotação
  da face (antes a caixa inteira do texto, com a descida da fonte, ficava 2 unidades acima).
- Testes em `tests/test_pedidos_j15.py`; captura `docs/capturas/J15d-verificacao-eixo-titulo.png`.

## 11/11/2026 — J.15a, J.15b e J.15c (eixo no centroide, símbolos de apoio do TQS, título do pilar)

- J.15a: `eixo_no_centroide` e `deslocamento_do_centroide` em `estructo/geometria/solidos.py` (centro entre as
  faces, com esquadria nos vértices); `Figura.eixo_centroide` só para o desenho: o eixo verde e os nós da verificação
  passam no centroide; o eixo lançado (`Figura.eixo`) segue para snap, encontros e apoios.
- J.15b: `marcas_de_apoio` (só desenho) dá "livre" (ponta que não toca pilar nem outra viga) e "indefinido" (L ou X sem escolha,
  fora de pilar, uma vez por par). Símbolos com raio 3,5 (era 6): círculo; triângulo inscrito no pilar; cruz inscrita
  na viga que recebe; "*" sem círculo no encontro indefinido.
- J.15c: título e dimensão do pilar a 1,0/0,5 unidade de anotação do vértice (era 3,0/2,0).
- Testes: `tests/test_pedidos_j15.py` (oráculo por cálculo manual) e `test_apoios_vigas.py` (pontas livres e "*";
  `apoios_da_viga` não muda). Capturas `docs/capturas/J15abc-verificacao*.png` e `J15b-marcas.png` (ponta livre, cruz no T, "*" no L). Revisor: as marcas foram separadas dos apoios estruturais (`Figura.marcas_apoio`, `marcas_de_apoio`), sem mudar oráculos.

## 11/11/2026 — J.14b esquema de plotagem na planta
- A planta tem três estados:
  - modelador;
  - verificação (Ctrl+Shift+V, botão Visualizar verificação): mostra os nós das vigas;
  - fôrmas (Ctrl+P).
- Cores, visibilidade, estilo de linha e espessura de cada parte vêm do esquema do edifício (`CHAVES_DO_ESQUEMA`,
  `PARTES_DA_FIGURA`, `caneta_parte`, `fundo_parte` em `estructo_ui/planta/vista.py`).
- Na tela:
  - a cor é a do nível na paleta ACI, e no fundo claro a 7 e os cinzas se invertem;
  - a espessura é em pixels;
  - o traço é em mm de papel na escala da vista.
- Nas fôrmas:
  - cada parte sai na pena impressa do seu nível (cor, e espessura em mm de papel);
  - a viga sai sem eixo, sem nós e sem apoio;
  - o modelo não é editado: `_executar_dominio` recusa e avisa.
- O Ctrl+P deixou de usar a tabela de penas da D-62.
- Pedido de 01h45, já nesta entrega:
  - o eixo da viga é verde e contínuo (nível 3);
  - o centro do pilar é um ponto verde sem dimensão (parte nova "centro" do pilar, caneta cosmética redonda).
- Testes:
  - novo `tests/test_esquema_vista.py`;
  - ajustados os de cor que esperavam as cores fixas do tema: `test_vista_planta`, `test_furo_viga` e
    `test_planta_pedidos_11_11`;
  - `test_comandos`: o atalho livre do teste passou a Ctrl+Alt+V.
- Capturas: `docs/capturas/J14b-*.png`.
- Revisor:
  - fôrmas sem edição também nos cortes (`_sem_edicao_nas_formas`);
  - esquema conferido uma vez por desenho (antes, um `json.dumps` por cor);
  - nós da viga acima dos pilares;
  - captura da verificação refeita;
  - o teste da abertura compara com o valor fixo.
- O padrão do modelador foi reescolhido para ficar perto das cores de antes:
  - preenchimento da viga no nível 250, opaco;
  - pilar que continua com hachura no nível 11;
  - títulos 91, dimensões do pilar 151, nível 131, apoio 41.
  - No fundo claro, a 7 e os cinzas se invertem (D-64).
- Pendências:
  - o Eng. Rodrigo confirmar a inversão dos cinzas;
  - a tela fica com o traço do zoom em que foi desenhada (redesenha ao mudar a vista);
  - um comando iniciado já nas fôrmas só é recusado no fim.

## 11/11/2026 — J.14a esquema de plotagem: formato .LAYER
- J.14 foi dividido em quatro partes:
  - a: o formato;
  - b: os estados na vista;
  - c: a janela de configuração;
  - d: o arquivo DWG.
- `estructo/desenho/esquema_plotagem.py`, sem Qt:
  - partes de cada objeto (`PARTES`);
  - as 4 propriedades, mais "visível", nos estados modelador, verificação e fôrmas;
  - conversão nível → pena impressa;
  - paleta ACI (`cor_aci`);
  - leitura estrita que lista todos os erros juntos;
  - `diferencas`, `do_edificio`, `exportar` e `importar`.
- Padrão do programa em `estructo/desenho/dados/esquema-plotagem-padrao.LAYER`.
- `Edificio.esquema_plotagem` guarda só o que muda e é validado com o projeto; vai e volta no arquivo .estr.
- Hipóteses em DUVIDAS D-64.
- Testes: `tests/test_esquema_plotagem.py`. O oráculo é a paleta ACI dos CADs e a regra de matiz das cores 10–249.
- O esquema fica fora das assinaturas do modelo e do hash das revisões (D-16): trocar uma cor não invalida o
  processamento (revisor).
- Pendências: J.14b, J.14c e J.14d. Ainda não muda nada na tela. O padrão do traço em mm de papel de cada estilo de
  linha entra no J.14b.

## 11/11/2026 — título do furo de viga justificado à esquerda (pedido de 01h25)
- As três linhas do título ("Furo", "20×20", "H25") começam no x do vértice inferior direito do quadro do furo (antes,
  centradas no furo), 1 mm de papel abaixo dele. Teste em `tests/test_furo_viga.py`; captura
  `docs/capturas/furo-titulo-a-esquerda.png`.

## 11/11/2026 — J.13 Escalar objeto
- Botão Escalar no grupo Modificar da aba Modelo; na linha de comando, SC ou ESCA (Scale, em inglês), com dica na
  barra de comando.
- Planta: o usuário clica o ponto base. Depois tem dois caminhos:
  - digita o fator e dá Enter;
  - ou, como o Scale › Reference dos CADs, clica o comprimento de referência e o novo (fator = novo / referência).
    Depois da referência, o número digitado é o novo comprimento, na unidade da tela.
  - A prévia escala as caixas dos desenhos com o cursor. Concluído, volta ao Selecionar.
- Domínio `comandos.escalar` (homotetia p' = c + f·(p − c)):
  - Escala só os desenhos da planta: textos, notas, títulos, nuvens, chamadas, tags, símbolos e cotas.
  - Altura do texto, largura e margem (mm de papel) multiplicam pelo fator.
  - A cota escala a geometria e o valor medido acompanha; o texto e os símbolos dela seguem o estilo de cota.
  - Cota paramétrica: o ponto amarrado fica no elemento, e só a linha de cota escala (como a cota associativa dos
    CADs).
  - Pilares, vigas, lajes, aberturas, bordos e eixos ficam de fora, e a barra de estado diz quantos ficaram. Seleção
    só com eles é recusada. Fator não positivo é recusado. Ctrl+Z desfaz.
- U tira a referência e depois o ponto base (também no Rodar). A espessura da borda da nota e da tag não escala (é
  espessura de linha, como nos CADs).
- Pendências: as linhas e formas da aba Desenho são temporárias (fora do modelo) e não escalam; a prévia e a contagem
  da barra de estado veem só o pavimento ativo (o domínio escala qualquer desenho da seleção).
- Objetos 3D inseridos no modelo ainda não existem; quando existirem, entram no mesmo comando.
- Testes: `tests/test_escalar.py` (oráculo: homotetia à mão). Capturas `docs/capturas/J13-*.png`.

## 11/11/2026 — J.12 cotas e cota paramétrica
- Aba Desenho, grupo Cotas, com três controles:
  - O botão Cota linear abre a lista suspensa, como nos CADs: alinhada, contínua, angular, comprimento de arco, raio
    e diâmetro.
  - Cota paramétrica é um botão de ligar e desligar; fica ligada por padrão e a escolha fica nas configurações do
    usuário.
  - Estilo de cota abre a janela de estilo.
- A cota é um `DesenhoPlanta` do pavimento com tipos novos e os campos `orientacao` e `ancoras`.
  - A geometria fica em `estructo/desenho/cotas.py`, sem Qt.
  - As linhas de chamada têm folga e extensão.
  - O texto nunca fica de cabeça para baixo e a vírgula é decimal.
  - "<>" no texto é trocado pela medida.
- Cota paramétrica: o ponto clicado num vértice de pilar ou de viga fica amarrado. A planta resolve as âncoras a
  cada desenho, então a cota acompanha mudança de seção e movimento.
  - Com o elemento apagado, ou com outro número de vértices, a cota fica perdida: vermelha, tracejada e com "?",
    nos pontos gravados.
  - Copiar remapeia as âncoras para a cópia do elemento, ou solta a cota onde o elemento está.
  - Girar ou espelhar ajusta a direção da linear e refaz as âncoras pela geometria: o espelho inverte a numeração
    dos vértices.
  - Esses ajustes vieram da 1ª e da 2ª rodada do revisor (D-63).
- Contínua: depois da primeira cota, cada clique cota do último ponto até ele, na mesma linha. Enter ou o botão
  direito concluem e voltam ao Selecionar.
- Estilo de cota (modelo: a janela de estilo de cota dos CADs), com amostra que redesenha a cada mudança. Três abas:
  - Símbolos e linhas: tick, oblíquo, setas, ponto; tamanho, extensão, folga, espessura e cor.
  - Texto: altura, fonte, negrito, itálico, cor e afastamento.
  - Unidades: cm, m ou mm; casas decimais e angulares; símbolo do arco.
- O estilo fica em `EstiloPlanta` e passa pela pilha das configurações. A janela Estilos da planta passou a usar
  `replace`, para não zerar os campos de cota.
- Texto e símbolos em mm de papel, na escala da vista (pedido de 00h32).
- Linha de comando: CL/DIM, CA, CC, CAN, CAR, CR, CD e EC, com os nomes em inglês (Dimlinear…) na lista.
- Painel de propriedades: texto da cota e direção da linear.
- Testes: `test_cotas.py` (oráculos à mão: distâncias, ângulos de 90°, 60° e 270°, arco π·r/2, escala 1:50 contra
  1:100, pilar que muda de 20 para 30 cm e anda 1 m) e `test_cotas_planta.py`.
- Capturas: `docs/capturas/J12-*.png`.
- Pendências:
  - Cota de arco e raio por clique num arco ou num pilar circular (hoje são por pontos).
  - Cota em DXF na emissão (G11A).
  - Âncora em vértice de laje e de abertura.
  - Matriz polar com "Girar elementos" desligado: a cota da cópia fica perdida (sinalizada).
  - Custo de `_reancorar` (cópia do edifício a cada giro ou espelho com pilar ou viga): medir em modelo grande.

## 11/11/2026 — J.11 pedidos de tela (00h00 a 00h24)
- Planta: pilar que nasce com fundo branco opaco nos dois fundos e o ponto do centro escuro sobre ele; o centro do
  pilar virou ponto cheio (era um anel). Título do furo em viga embaixo do furo, em três linhas centradas
  ("Furo", "20×20", "H25"), 2 mm no papel, sem linha de chamada (a caixa da janela do furo saiu; os campos chamada e
  deslocamento ficam no arquivo). Leitura DIST/DX/DY/ANG em 9 pt (a letra do painel de propriedades) e sem quadro.
- Modelador: dois cliques no vazio da planta trocam o arranjo em ciclo (Planta e 3D, padrão → Planta, 3D e elevação →
  Só planta → Planta e 3D), mantendo zoom e centro da planta. A "janela com o corte" foi lida como a Elevação (a vista
  ortogonal do edifício); se for outra vista, ajustar. Dois cliques no vazio do 3D continuam maximizando.
- Vista 3D: a barra de cima saiu; tudo na barra flutuante. Edições soltas (desfazer, refazer, apagar, mover, copiar,
  espelhar), grupos Vista (modo, modelo de vista, lado da elevação, projeção ortogonal, enquadrar, janela própria),
  Visibilidade (ocultar, isolar, mostrar tudo, transparência, cor, estilos), Corte e Medir, mais Enquadrar.
- Ctrl+P (Ver › Visualizar plotagem): fundo branco, sem grade nem eixos da origem, cores das penas
  (`estructo/desenho/penas.py`, D-62); o que ainda tem cor (título vermelho, marcas) vai para a pena de texto.
- Barra de comando embaixo: linha de comando, nome do comando com o atalho e a dica em até três linhas; todo comando
  tem dica (escrita para os de clique, geral para os de janela e processamento; `estructo_ui/dicas_comandos.py`).
- Mover (F4 ou M+Enter): a seleção descola e segue o mouse; o clique é a posição final. F (ou F+Enter na linha de
  comando) devolve ao lugar e pede ponto inicial e final; depois do ponto inicial, F volta a ser a referência. Esc
  sai sem mover.
- U desfaz o último ponto também na Linha (o último segmento), na Polilinha, nas formas e nas anotações de vários
  cliques. Enter ou botão direito concluem a viga, o bordo, a abertura, a Linha e a Polilinha e já voltam ao
  Selecionar (pedidos de 00h16 e 00h17; a abertura com menos de três pontos continua desenhando). Testes da viga
  que seguiam no comando depois do Enter passaram a reabrir o comando.
- Regra geral (00h20, "a seleção é a base"): todo comando concluído volta ao Selecionar: corte, formas, laje, bordo e
  abertura retangulares, anotações (só quando o texto foi aceito), Medir (a distância fica na barra de estado) e o
  pilar por Enter ou botão direito. Testes que encadeavam dois lançamentos passaram a reabrir o comando.
- Barra de estado: Ponto, Extremo, Interseção, Perpendicular, Ortogonal, Eixo e Grade viraram botões de ícone de 16 px
  (desenhos próprios em `tema/icones/`), com a lista de capturas ao lado, ícones e nomes completos.
- Linha de comando (00h24): lista suspensa com os comandos que começam pelo digitado; o do acelerador vem primeiro
  (M → Mover, depois Malha de eixos, Espelhar (Mirror), Modificar…), com abreviaturas, atalho e onde mora;
  `RegistroComandos.sugestoes` e nomes em inglês em `NOMES_INGLES`.
- Testes: `test_planta_pedidos_11_11.py`, `test_penas_plotagem.py`, `test_barra_comando.py`,
  `test_linha_comando_lista.py`; ajustados (mudança de
  comportamento pedida): furo, barra flutuante, duplo clique, Mover, tecla F, alturas de texto, grupo Visibilidade.
- Capturas em `docs/capturas/pedidos-11-11-*.png`.
- Pendências: espessura das penas só na emissão; arquivo de penas do escritório (D-62); a barra flutuante corta em
  janela 3D estreita (menos de ~430 px).

## 10/11/2026 — K.2d canto em L oblíquo e diafragma mestre–escravo
- O K.2d foi dividido: este item faz o canto oblíquo e o diafragma mestre–escravo; juntas e corpos, pilares Em L, Em U,
  Circular e Perfil sem polígono, lado inclinado e mecanismo ficaram no K.2e (dependem de campos novos no modelo ou
  do solver).
- `portico._encontros_de_vigas`: canto em L com tolerância b/(2·sen α).
- Contrato: `DiafragmaRigido` (mestre, escravos, GL) e o campo `diafragmas` do snapshot. Critério novo
  `portico_diafragma_mestre_escravo` (padrão 0). Hipóteses em D-61.
- Testes: canto a 60° (elo de 0,11547 m; sonda: com a tolerância antiga o teste falha); diafragma por ocorrência
  (mestre em (2,0; 1,25) nas cotas 3 e 6 m, quatro escravos em cada, P16 desligado); centroide com furo
  (1,8889; 1,2778). Contagem dos critérios da janela e da categoria Análise atualizada (27).
- Revisor: rodada 1 reprovou (nó de apoio virando escravo, restrição contraditória). Rodada 2 aprovou: nós com
  vínculo rígido em UX, UY ou RZ ficam fora (com aviso; mola entra), laje degenerada ignorada, laço em ordem de cota
  (escravo nunca em dois mestres, com aviso); testes do apoio (molas e articulado), canto obtuso a 120° (elo 0,2 m,
  abs 1e-8 pelo arredondamento dos nós) e 30° exatos. Lista (não bloqueante): dobra de 150° vira canto com elo de
  0,386 m (regra dos 30° da D-54); com apoio em parte dos nós o diafragma não amarra os livres aos apoiados (menos
  rígido, conferir no CT-C); `VERSAO_ESQUEMA` continua 2; canto oblíquo na grelha sem teste próprio.

## 10/11/2026 — K.4c cargas na tela
- `estructo_ui/janelas/cargas_elemento.py`: cargas da laje (por área) ou da viga (linear) selecionada, com natureza,
  valor na unidade do perfil e descrição; "Da biblioteca…" traz a carga NBR 6120 com a origem (travada). Grava pelo
  comando de domínio `alterar` (Ctrl+Z desfaz). Ribbon: Lajes › Carregamentos e Cargas › Carga distribuída.
- `estructo_ui/janelas/somatorio_cargas.py`: totais por caso de cada ocorrência e do edifício (tf ou kN pelo perfil) e
  as parcelas da planta escolhida, com os avisos; marcado "não comparado com o TQS". Ribbon: Cargas › Ler cargas.
- Barra de opções: a carga ao lançar viga ou laje entra como permanente (rótulo "permanente"). Hipóteses em D-60.
- Testes (`tests/test_cargas_k4c.py`): conversão tf/m² e kN/m, carga da biblioteca com origem, valor sem edição
  exato, somatório por ocorrência e do edifício nos dois perfis, gravação pela janela principal com desfazer.
- Capturas: `docs/capturas/K.4c-cargas_laje.png` e `K.4c-somatorio.png` (tema claro do Conceito A).
- Revisor: reprovado na 1ª rodada (total do edifício parcial quando uma planta tem carga inválida); corrigido (linha
  "Edifício" com "—" e o motivo, teste), mais aviso de exceção de cargas na janela. Aprovado na 2ª rodada.
  Pendências da lista: biblioteca importada dentro de "Da biblioteca…" não fica gravada nas preferências; falta teste
  pelo lançamento real com a carga da barra de opções (conferido por sonda).

## 10/11/2026 — K.4b2 cargas nas barras da grelha e do pórtico
- Contrato do modelo analítico, esquema 2: `CasoAnalise` (casos do somatório, cada um num conjunto de rigidez) e
  `CargaBarra` (uniforme no trecho deformável, kN/m, vetor global, origem com papel "carga").
- `estructo/analitico/cargas.py`: `carregar_grelha` (lajes pela área tributária, metade por direção, com correção
  linear que preserva resultante e momentos; vigas pelo trecho do eixo), `carregar_portico` (vigas de todas as
  ocorrências e lances de pilar; lajes pela transferência da grelha no K.3d, com aviso) e `balanco`. Hipóteses em D-59.
- Testes (`tests/test_cargas_k4b2.py`): resultante e momentos à mão no caso base, com furo fora do centro e em laje em
  L; carga da viga por metro nas barras (grelha 5,0 kN/m; pórtico com trecho rígido nulo e com trecho rígido de 0,05 m,
  20 / 3,9); pilar 1,0 kN/m com altura de fundação; Tipo repetido (139,5 kN); edifício de exemplo com balanço em todas
  as ocorrências e no pórtico. Sonda: sem a correção linear os três testes de momento falham.
- Revisor: aprovado na 1ª rodada. Ressalvas aplicadas: fator negativo cai para só a resultante (K4-FATOR-NEGATIVO,
  teste), teste do momento aproximado no pórtico com pilares diferentes (36,5 contra 40 kN·m) e D-59 explicitando o
  momento da área no peso próprio da laje.

## 10/11/2026 — K.4b peso próprio contado uma vez e peso dos pilares
- Decisão do Eng. Rodrigo (10/11/2026 22h52, cartão de decisão): contar o peso próprio uma vez só onde laje, viga e
  pilar se sobrepõem. O K.4b foi dividido: este item faz o somatório; as cargas nas barras dos geradores ficaram no
  K.4b2.
- `somatorios.somar`: PP = γ × volume de cada elemento recortado nos encontros (`geometria.encontros`), com os
  lances de pilar que chegam à planta. Hipóteses em D-58.
- Testes: oráculos do K.4a refeitos pela decisão (PP de 62,5 para 58,72 kN no caso base, com a conta na docstring:
  anel das vigas 2,60 m², laje 8,74 m²); pilares nos cantos (68,72 kN e nada na Fundação); edifício de exemplo: a soma
  das ocorrências é γ × volume de todos os sólidos recortados de uma vez (cada lance numa planta só).
- Revisor: reprovado na 1ª rodada (lance acima da planta mais alta se perdia; tolerâncias afrouxadas para 1e-9; viga
  sem peso próprio ainda recortava a laje). Corrigido: o lance sem planta acima pesa na planta da base (teste, Tipo
  80,72 kN); oráculos à mão de volta a rel=1e-12; viga sem peso próprio fora do recorte (D-58, a favor da segurança).
  No teste da viga sem peso próprio, a minha primeira conta à mão estendia a V3 e a V4 como se o canto com a V1
  existisse; refeita pela regra dos cantos em L: 49,86 kN. Aprovado na 2ª rodada.

## 10/11/2026 — K.4a cargas no domínio, peso próprio e somatório por pavimento
- O K.4 foi dividido em K.4a (domínio e somatório), K.4b (geradores e balanço) e K.4c (tela). O K.3d fica depois do K.4,
  porque depende das cargas, do CT-C e dos campos de nervura.
- `elementos.CargaAplicada` (natureza, valor, descrição, origem); `Laje.cargas` (kN/m²) e `Viga.cargas` (kN/m), com
  leitura do arquivo, validação (natureza, valor finito, aviso se negativa) e exceção por ocorrência
  (`pavimento_tipo.resolver` converte o dicionário lido do arquivo).
- `estructo/cargas/somatorios.py`: peso próprio da laje maciça e da viga, somatório por caso (PP, Permanente,
  Variável) e por ocorrência, com as parcelas; `carga_da_biblioteca` grava a origem da NBR 6120.
- Critério novo `peso_especifico_concreto_armado` (25 kN/m³). Hipóteses em D-57.
- Testes (`tests/test_cargas_k4a.py`): PP com oráculo manual (62,5 kN), γ do critério, viga sem PP, furo e abertura,
  comando com desfazer, gravação, validação, exceção numa ocorrência gravada, origem da biblioteca, nervurada, carga
  inválida na exceção, hash e copiar propriedades.
- Revisor rodada 1 REPROVADO: nervurada com PP zero não era conservadora. Agora pesa como maciça (limite superior),
  com aviso; D-57 diz se cada hipótese é conservadora; carga inválida numa exceção não derruba mais com TypeError;
  K.2d e K.3d desceram para depois do K.4c no ROADMAP. A convenção da dupla contagem vai ao Eng. Rodrigo. Rodada 2
  APROVADO.

## 10/11/2026 — K.3c pendências pequenas da grelha
- O K.3c ficou com o que não depende de dado novo nem de semântica do TQS a conferir; G10, G13 com G14, nervuradas,
  rebaixo fora do plano, folga e a transferência ao pórtico foram para o K.3d.
- `grelha._intervalos`: o trecho é partido nos vértices que caem sobre a reta e o pedaço sem laje de nenhum lado sai
  (`_laje_ao_lado`): tira a barra de laje sobre o elo do canto em L (pendência do revisor do K.3b) e a barra sobre o
  vazio de uma abertura no bordo.
- `contrato.MolaLigacao.redmol_z` (opcional): o apoio G11 guarda o divisor 4,0 em Z; G7 fica sem ele.
- Aviso K3-REBAIXO para laje rebaixada, que continua no plano da grelha. Hipóteses em D-56.
- Testes: canto em L sem barra sobre o elo, bordo livre colado em pilar de fachada, em abertura e em viga que termina
  antes (cobertura da linha com oráculo manual), divisores do G11, aviso de rebaixo. Edifício de exemplo: todas as
  ocorrências sem erro e com as mesmas barras.
- Revisor rodada 1 REPROVADO: o filtro decidia a linha inteira pelo ponto médio e derrubava bordos livres legítimos
  (pilar de fachada, abertura e viga faceando o bordo). Corrigido partindo o trecho nos vértices sobre a reta. Errei
  dois oráculos novos ao escrever (esqueci que a ponta na face da viga vai ao eixo, regra do K.3) e os corrigi pela
  regra, com o motivo na docstring. Rodada 2 APROVADO.

## 10/11/2026 — K.3b plastificação das barras de laje sobre as vigas na grelha (G12)
- O K.3b foi dividido: este item faz o G12; G10, G13 com G14, nervuradas, rebaixo, mola em Z, folga e transferência
  ao pórtico foram para o K.3c.
- `grelha.py`: `ponta` diz se a barra termina em viga, pilar ou bordo livre; a que chega a uma viga ganha nó na face e
  o trecho da face ao eixo recebe fIy = fIz = 1/`grelha_divisor_plastificacao`, motivo "malha_x_plastificada", com a
  largura da barra vizinha. Hipóteses em D-55.
- Critérios novos (Análise, Lajes): `grelha_plastifica_lajes_vigas`, `grelha_divisor_plastificacao`. Contagens da
  central de critérios atualizadas.
- Testes: G12 com oráculo manual dos 10 trechos sobre as vigas da laje 4 × 2,5 (divisor 40 e 20, desligado), trecho
  de 0,10 m também na malha de 35 cm, laje lisa sem plastificação. Os testes cujo oráculo é a malha sem o G12 passam
  a desligá-lo explicitamente (`_caso(plastifica=False)`); o teste de seção usa a barra do meio da linha.
- Revisor rodada 1 REPROVADO: uma asserção do teste de torção das vigas tinha ido parar no fim de outro teste (lista
  vazia), e a hipótese "barra de ponta inteira" dependia da malha. Corrigidos: asserção de volta, trecho do eixo à
  face, G13 adiado, D-55 com o efeito nos dois sentidos. Rodada 2 APROVADO; pendências: testes do toco em viga
  inclinada (b/2 / sen θ) e do toco no nó da mola G7, captura da central de critérios no fim do lote.
- Achado: um arquivo .pyc antigo (mesmo tamanho e segundo do fonte) fez um teste do pórtico falhar só nesta
  máquina; limpar `__pycache__` depois de sondas que trocam o fonte.

## 10/11/2026 — K.2c pilar poligonal e canto em L de vigas no pórtico e na grelha
- `estructo/geometria/secoes.propriedades_poligono`: área, centroide e inércias exatas (Green); J pela soma de
  retângulos da decomposição em faixas (a menor das duas direções, especificação 4.2), marcado aproximado quando há
  mais de um retângulo; lado inclinado devolve None (erro K2-SECAO no pórtico; a grelha usa só o contorno). `retangulos_ortogonais` faz a
  decomposição.
- `portico.py`: pilar com polígono em todos os lances usa a seção poligonal nos eixos locais, nó no centroide, Iyz e
  ângulo principal (eixo mais próximo do y local). Canto em L de vigas face a face sem pilar vira encontro com elo
  rígido (ângulo ≥ 30°, retas cortando a até meia largura da outra viga). `grelha.py` usa o mesmo contorno do pilar.
- Testes: 8 novos no pórtico (retângulo poligonal igual ao retangular, L com oráculo manual de A, centroide, Iyz,
  θ e J; girado a 30°; lado inclinado; L sem polígono; canto em L; quase colinear com folga; canto com outro encontro)
  e 2 na grelha. Hipóteses em D-54; D-53 confirmada pelo Eng. Rodrigo.
- Revisor rodada 1 REPROVADO: canto em L quebrava a grelha (ordenação de OrigemAnalitica) e J de Saint-Venant
  contrariava a especificação 4.2. Corrigidos, com os itens não bloqueantes (regra dos 30°, canto com outro encontro,
  convenção do ângulo, teste girado, oráculo de J independente).
- Pendências no K.2d: juntas e corpos, pilares Em L/U/Circular/Perfil sem polígono, mecanismo por rótulas,
  diafragma mestre–escravo.

## 10/11/2026 — K.2b seção T e diafragma no pórtico
- O K.2b foi dividido: este item faz P11 e P16; corpos e juntas, pilar não retangular, canto em L face a face, mecanismo
  por rótulas e o diafragma mestre–escravo foram para o K.2c.
- `estructo/geometria/secoes.viga_com_mesas`: alma com aba de cada lado (larguras e espessuras próprias), área e
  inércias pelo polígono, J pela soma dos retângulos (aproximado).
- `estructo/analitico/portico.py`:
  - mesa colaborante por barra de viga (P11, NBR 6118 item 14.6.2.2 citado): laje maciça de cada lado, b1 ≤ 0,5·b2 até
    a viga vizinha, b3 ≤ b4 até o bordo, os dois ≤ 0,1·a, com a pelo vão entre os apoios da viga (pilares e vigas em
    que ela se apoia; o pilar que nasce nela não conta) e a continuidade; "Máxima" e "Fixa" pela `Viga.mesa`;
  - nós da viga no meio da alma e cada barra no centroide da sua seção, ligada por offset vertical (no pilar, o
    offset da ligação já leva a cota da barra);
  - diafragma (P16, Q3 (b)): inércia lateral × 10 nas barras com laje ao lado, de qualquer tipo, independente da mesa;
  - avisos K2-MESA-TIPO, K2-MESA-ESPESSURA e K2-MESA-DESNIVEL.
- Critérios novos: `portico_secao_t` (1) e `portico_diafragma_fator_iz` (10); testes que enumeram o catálogo
  atualizados.
- Hipóteses em DUVIDAS D-53 (vão a, laje procurada pelo meio da barra, P16 como multiplicador, centroide lateral e
  ângulo principal desprezados até o G04).
- Teste: 10 casos novos com oráculo à mão em `tests/test_portico_espacial.py` (aba com bordo livre: A 0,125, zc 0,17,
  Iy 2,8042e-3; Máxima e Fixa; limite pela viga vizinha 0,925; vão entre apoios 0,175; continuidade 0,375; viga de
  transição 1,0; laje grossa; espessuras diferentes; critérios desligados e diafragma). Testes antigos sem mudança.
- Exemplo 3D: 46 seções T, sem erro.
- Revisor: rodada 1 REPROVADA (vão a medido por barra, exceção com mesa "Fixa" em laje grossa, diafragma preso à
  mesa); rodada 2 REPROVADA (pilar nascendo na viga contava como apoio); rodada 3 APROVADA.
- Pendência de texto: a especificação (Q2) fala em nó no centroide da seção T; o gerador põe o nó no meio da alma e a
  barra no centroide por offset (mesmo efeito mecânico, D-53).
## 10/11/2026 — Tela de carregamento (pedido do Eng. Rodrigo, fora da fila)
- Arte original gerada por código em `tools/splash/gerar_splash.py` (VTK fora da tela + Pillow): edifício de 3 × 2
  vãos e 5 pavimentos; à esquerda do plano de corte, concreto; à direita, modelo de análise deformado (deformada
  exagerada) com mapa de deslocamentos, malha de elementos finitos nas lajes, barras analíticas e eixos A–D/1–3 (sem legenda, a pedido do Eng. Rodrigo).
  O campo de deslocamentos é ilustrativo (função analítica suave), não é resultado de cálculo.
- `estructo_ui/tema/splash.png` (1920 × 1080) e prévia em `docs/capturas/splash-previa.png`.
- `estructo_ui/splash.py` (`TelaCarregamento`): escala a arte para ~55% da largura da tela (760 a 1280 px), desenha
  a mensagem de etapa e a barra de progresso no painel marinho. `app.py` mostra o splash antes de importar a janela
  principal (VTK) e o fecha quando a janela abre.
- Pillow registrado em LICENCAS só como ferramenta de geração (não entra nos requirements do app).
- Teste: `tests/test_splash.py` (arte 16:9, escala, limites do progresso, cor da barra).
- Pendência: aprovação visual da arte pelo Eng. Rodrigo.

## 10/11/2026 — K.3 gerador da grelha do pavimento (Modelo IV)
- `estructo/analitico/grelha.py` (`gerar(projeto, edificio, pavimento_id, ocorrencia)`): grelha plana de uma ocorrência
  da planta (a ocorrência com exceção tem a sua), GL UZ, RX e RY, sem cargas (K.4):
  - barras de laje maciça nas linhas k·e (espaçamento do critério, D-18; origem e ângulo do G5), recortadas pelo
    contorno, furos, aberturas, faixas das vigas e pilares; ponta na face da viga prolonga até o eixo (também com a
    viga inclinada); ponta na face de pilar sem viga, apoio próprio (G11); bordo, furo e abertura, ponta livre;
  - largura tributária pela metade da distância às linhas vizinhas ou até o bordo; linha extra pelo centroide do
    pilar sem viga dentro da laje e da laje menor que a malha;
  - vigas no eixo analítico, com nós nas pontas, vértices, encontros, barras de laje e pilares nascendo nelas; no
    pilar, nó e mola próprios por viga (G7, LEPMOL e REDMOL; rigidez no G04) ou nó comum com apoio simples;
  - torção dividida por G1 (lajes, 6) e G2 (vigas, 100, ou o divisor da viga); conjunto de rigidez "grelha";
  - diagnósticos: nó solto, grupo sem apoio, laje sem barra e laje nervurada/treliçada (erros); pilar sem barra, pilar
    nascendo (carga no K.4) e parâmetros a conferir (avisos).
- Contrato: `BarraAnalitica.largura_tributaria` e `Vinculo.mola_regra` (opcionais).
- Critérios novos (padrões do TQS V22): `grelha_divisor_torcao_lajes`, `grelha_divisor_torcao_vigas`,
  `grelha_apoio_elastico_independente`, `grelha_redmol` e `grelha_lepmol`; testes que enumeram o catálogo atualizados.
- Hipóteses em DUVIDAS D-52. Pendências no K.3b (G10, G12 a G14, nervuradas, rebaixo, mola em Z do G11, folga fixa,
  transferência grelha → pórtico).
- Teste: `tests/test_grelha_pavimento.py` (20 casos com oráculo à mão: laje 4 × 2,5 com malha de 1 m, 17 barras de
  laje e 14 de viga, 24 nós; larguras 1,4/1,0/1,4 e 1,4/0,9; seções e divisores; G7 ligado e desligado; bordo livre;
  abertura; malha de 35 cm; viga sobre viga; pilar no meio da viga; pilar nascendo em viga; laje lisa; pilar dentro da
  laje; viga a 45°; laje menor que a malha; viga excêntrica; exceção do tipo; determinismo).
- Exemplo `exemplos/Edificio-exemplo-3D.estr`: as 10 ocorrências geram sem erro, cerca de 0,5 s cada (2 663 barras na
  planta tipo).
- Revisor: rodada 1 REPROVADA (pilar dentro da laje sem linha, viga inclinada, laje menor que a malha, viga
  excêntrica, lance ausente: apoio perdido sem diagnóstico); corrigido com testes; rodada 2 APROVADA.

## 10/11/2026 — K.2 gerador do pórtico espacial (Modelo IV)
- Ordem do Eng. Rodrigo (15h19): K.2 antes da fase N.
- `estructo/analitico/contrato.py`: o contrato `AnalysisSnapshot` da especificação aprovada (H.4c): nós, barras,
  offsets, seções, materiais, vínculos, conjuntos de rigidez, parâmetros com a fonte, diagnósticos; IDs estáveis
  derivados da posição ou da origem e hash SHA-256 do JSON canônico sem as revisões.
- `estructo/analitico/portico.py` (`gerar(projeto, edificio)`), sem grelha e sem cargas:
  - pilar retangular: nó no centroide de cada lance em cada ocorrência do tipo e no topo; rebaixo ou altura da
    fundação e desnível do topo viram nó próprio; mudança de centroide entre lances, elo rígido;
  - viga: barra entre nós consecutivos do eixo (pontas, vértices, encontros com vigas e pilares), nó no centroide da
    seção (cota − DFS − h/2, Q2); no pilar, offset rígido do nó do pilar ao começo do trecho deformável: a face menos
    0,3·h (T1/T2) com a viga "apoia pelas faces", mais a excentricidade em planta e o vertical; trecho nulo vira aviso;
  - vigas que se encontram: nó comum se coincidem, elo rígido se não; ponta apoiada em viga sem engaste, rotulada;
  - base pela tabela 6.1 (P18 com a unidade a conferir, articulado, elástico); pilar nascendo em viga liga no nó da
    viga, sem vínculo, e dá erro se nenhuma viga passa sob ele; nascendo em laje, aviso (Q5);
  - conjuntos ELU vertical (MULAXI), ELU horizontal e ELS, com redutores de inércia e divisor de torção das vigas;
    ligação viga–pilar flexibilizada marcada nas pontas (P1 a P3; a rigidez sai com o material no G04).
- Critérios novos no catálogo (padrões do TQS V22 do mapa de calibração): `portico_flexibilizar_ligacoes`,
  `portico_lepmol`, `portico_redmol`, `portico_trecho_rigido`, `portico_trecho_rigido_fracao_h`, `portico_mulaxi` e
  `portico_divisor_torcao_vigas`. Os testes que enumeram o catálogo foram atualizados.
- Hipóteses em DUVIDAS D-51 (engaste das pontas, vínculo elástico, nó das vigas na mudança de seção). Pendências no
  K.2b (seção T, diafragma, juntas, pilar não retangular), todas declaradas como aviso no snapshot.
- Teste: `tests/test_portico_espacial.py` (15 casos com oráculo à mão: 2 e 3 pilares, offset pela altura da viga com o
  trecho deformável de 4,90 m, seções e eixos locais, critérios, vínculos, viga apoiada em viga, elo entre alturas
  diferentes, tipo repetido com rebaixo, exceção numa ocorrência, pilar nascendo em viga, seção não retangular,
  determinismo do hash, viga até a face da outra, viga solta, critério por pavimento, offset com a viga pela face).
  No edifício do ensaio do G05A (tipo × 10): 240 nós e 530 barras em 0,3 s, sem erro.
- Revisor independente: reprovado na 1.ª rodada (viga desenhada até a face da outra ficava solta, faltavam nó solto e
  mecanismo, critérios por pavimento não chegavam à barra, viga de transição com mola sob o pilar); corrigido e
  aprovado na 2.ª. Restos menores no K.2b.

## 10/11/2026 — Planejamento v0.11: objetos de volumetria
- Pedido do Eng. Rodrigo (15h06): sólidos 3D sem caráter estrutural, só de volumetria, para o IFC. Registrado no
  PLANEJAMENTO 15.4 (o que são, ferramentas na referência da Modelagem 3D do EAG e do Editor de objetos paramétricos do
  TQS, IFC e aceite), D-09 em proposta (classe IFC padrão `IfcBuildingElementProxy`), backlog P1 e fase N do ROADMAP
  (N.1 a N.6; booleanas e IFC esperam os ADRs do kernel geométrico e do perfil IFC, G03).

## 10/11/2026 — J.10 tabelas de elementos (pendência do G05A)
- Painel Tabelas na área de baixo, junto de Ocorrências, Processamento e Comandos (PLANEJAMENTO 5.3), recolhido no
  início como os outros: abas Pilares, Vigas e Lajes da planta de trabalho, só leitura (a edição continua pelo painel
  Propriedades). Colunas: pilar com nome, x, y, b, h, forma, nasce e morre; viga com b, h, DFS e comprimento; laje com
  tipo, h, rebaixo, área líquida e furos; todas com "Exceções" (quantas ocorrências da planta têm valor próprio, H.3).
  Os valores são os do tipo; as unidades e as casas são as da apresentação do projeto.
- As linhas vêm do domínio (`estructo/tabelas_elementos.py`, sem Qt) e são refeitas a cada comando, Ctrl+Z, troca de
  planta e mudança de configuração; com o painel recolhido a tabela só fica marcada e se refaz ao aparecer. Clicar numa
  linha seleciona o elemento em todas as vistas (o caminho da seleção do 3D); a seleção feita em outra vista marca a
  linha. Layout padrão na versão 6 (painel novo).
- Ensaio do aceite (`tools/ensaio_g05a/aceite.py`): o painel Tabelas fica aberto, entra no tempo de cada comando, e a
  conferência compara IDs, ordem e o texto de cada célula com o modelo, além da linha marcada do pilar selecionado.
  No contêiner, os 7 passos sem divergência. A rodada no Predator com as tabelas abertas fica para quando o Eng. Rodrigo
  quiser conferir os tempos (o aceite do G05A já está dado).
- Testes: `tests/test_tabelas_elementos.py` (oráculos à mão: viga em L de 3 + 4 m, laje 5 × 4 m menos furo 1 × 0,5 m,
  exceção numa ocorrência) e `tests/test_tabelas_painel.py` (tela, Ctrl+Z, painel recolhido, seleção cruzada e a
  conferência do ensaio achando a tabela atrasada); `test_menu_de_paineis_lista_todos` ganhou o painel; captura em
  `docs/capturas/J.10.png`.

## 10/11/2026 — J.9 editar um elemento só numa ocorrência pelo painel (pendência do G05A)
- Painel Propriedades: pilar (na planta de trabalho), viga e laje de planta que se repete ganham o grupo Ocorrência,
  com "Editar em" (Todas, que é o tipo, ou Ocorrência 1 a N) e "Diferenças do tipo" (os campos da exceção). Com uma
  ocorrência escolhida, os campos mostram o elemento como ele é nela e os que não variam por ocorrência (nome, posição,
  forma, nasce/morre...) ficam travados com o valor à vista. A ocorrência escolhida fica guardada por planta na janela
  (o painel é refeito a cada comando) e volta a "Todas" se a planta passa a ter menos ocorrências.
- A gravação vai pelo comando de domínio novo `pavimento_tipo.definir_na_ocorrencia` (preparo do MCP, PLANEJAMENTO
  10.1): o valor diferente do tipo vira exceção, o igual ao tipo tira o campo dela, e a exceção vazia some; recusa
  campo que não varia, ocorrência que não existe e comando que não muda nada. Vários elementos selecionados: uma ação
  só no Ctrl+Z.
- Testes: `test_definir_na_ocorrencia_grava_o_diferente_e_tira_o_igual_ao_tipo`,
  `test_definir_na_ocorrencia_na_secao_do_pilar_e_recusas` (oráculo à mão) e `tests/test_ocorrencia_painel.py` (tela);
  captura em `docs/capturas/J.9.png`; `test_propriedades_da_laje_e_da_abertura_no_painel` passa a conferir os campos da laje (a descrição ganhou o grupo Ocorrência); suíte completa verde no contêiner.

## 10/11/2026 — J.8 desfazer tudo volta também a replicação (pendência do G05A)
- `_configurar` (MOD-21) recomeçava o histórico do modelo sempre que a configuração mudava plantas, cotas, alturas,
  repetições ou lances. As ações guardadas apontam as plantas pelo ID, sem cota; mudar cota, altura ou aumentar as
  repetições não as invalida. Agora o histórico só recomeça quando mudam edifícios, a lista de plantas (IDs e ordem) ou
  os lances dos pilares, ou quando as repetições de alguma planta diminuem (hipótese conservadora: uma exceção guardada
  numa ocorrência que deixou de existir não teria onde voltar). As configurações continuam fora do Ctrl+Z (MOD-21).
- Ensaio do aceite: o passo final "Ctrl+Z das configurações até o fim" saiu (as configurações não têm desfazer na
  interface; o `SubstituirEdificio` desfeito devolvia a cópia inteira do edifício, com os elementos, o que só o ensaio
  fazia). Entrou "Ctrl+Y do modelo até o fim". O Ctrl+Z do modelo agora chega ao edifício vazio, ainda com as 10
  repetições, e o Ctrl+Y devolve os 640 prismas com a exceção da ocorrência 5.
- Testes: `test_replicar_o_tipo_mantem_o_historico_do_modelo_e_desfazer_tudo_volta_ao_vazio`,
  `test_reduzir_as_repeticoes_recomeca_o_historico`; `test_aceite_g05a` passa a conferir o vazio depois do Ctrl+Z e o
  estado completo depois do Ctrl+Y (antes conferia 82 prismas depois de voltar as configurações, comportamento que
  saiu); suíte completa verde no contêiner.

## 10/11/2026 — J.7 G05A aceito
VALIDADO por Eng. Rodrigo em 10/11/2026 (14h29): aceite do G05A com as pendências já conhecidas. J.7 marcado; as
pendências viraram J.8 (desfazer tudo além da replicação), J.9 (interface de edição numa ocorrência) e J.10 (tabelas
de elementos). Fase M criada para o controle por IA via MCP (D-08: depois do G05A, por ADR). Próximo: J.8.

## 10/11/2026 — J.7 rodada 6: as quatro latências dentro
- Rodada 6 no Predator (`docs/validacao/G05A-aceite-predator-rodada6.md`, 14h09), já com a janela de verdade em
  1600 × 900: sem divergência em nenhum passo; p95 de 84 ms (edição no tipo), 66 ms (ocorrência), 153 ms (replicação) e
  90 ms (Ctrl+Z), todos dentro dos limites O2.
- Ressalva registrada: nesse arranjo as duas vistas 3D do modelador ficam estreitas (cerca de 250 × 800 px), porque a
  planta ocupa a maior parte da janela; a Estrutura 3D ficou atrás da aba e só desenha ao aparecer. Com vistas 3D maiores
  o custo do desenho cresce, mas foi o Python (planta, recorte, lotes) e não a GPU que dominou o tempo no perfil do
  Predator.
- O Ctrl+Z é o de menor folga (p95 90 ms, máximo 99,6 ms).
- No fim da rodada 6 o console encheu de "wglMakeCurrent failed" (print do Eng. Rodrigo, 14h09). Reproduzido no
  Predator: só nas duas vistas visíveis, depois do ensaio; um paintEvent na fila redesenhava depois do `Finalize` e
  recriava o contexto numa janela que o Qt destruía. `Vista3D.fechar` passa a desligar as atualizações e esconder o
  interator antes do `Finalize`; conferido no Predator (sem nenhuma linha de erro). Não afeta as medidas.

AGUARDA VALIDAÇÃO: aceite do G05A pelo Eng. Rodrigo, com as pendências já conhecidas (desfazer tudo para na replicação,
edição de ocorrência sem interface, sem tabelas de elementos).

## 10/11/2026 — J.7 rodadas 4 e 5, vista escondida e ensaio com a janela de verdade
- Rodada 4 (`G05A-aceite-predator-rodada4.md`): pior que a 3 (tipo 126, ocorrência 120, desfazer 112 ms de p95). No
  contêiner o código das rodadas 3 e 4 mede igual (duas medidas de cada): oscilação da máquina. O Eng. Rodrigo deixava o
  Estructo aberto durante as rodadas 1 a 4; a rodada 5 (`G05A-aceite-predator-rodada5.md`), com ele fechado: tipo 100,1,
  ocorrência 112, desfazer 102, replicação 191 ms (p95); medianas de 86 a 88 ms.
- Perfil no Predator (edição no tipo, 20 vezes): ~108 ms de Python por comando com o perfilador ligado (planta 42,
  recorte dos encontros 21, lotes do 3D 22, consistência e validação ~11) e ~22 ms de Render das 3 vistas.
- Pergunta do Eng. Rodrigo (13h06): limitar a duas telas. Resposta: não precisa; a Estrutura 3D principal fica atrás da
  aba quando o modelador está aberto e era refeita e desenhada à toa.
- `Vista3D.escondida()`: vista com OpenGL na tela e não visível (atrás de outra aba, janela fechada) recebe a diferença na
  cena, mas não refaz lotes nem desenha; `showEvent` desenha o que ficou pendente. Vista sem OpenGL (testes, captura)
  nunca conta como escondida.
- Ensaio do aceite (`tools/ensaio_g05a/aceite.py`): no Windows a janela abre de verdade (não mais "offscreen"), em
  1600 × 900, no arranjo planta, 3D e elevação; cada vista 3D fica no tamanho que o arranjo dá e o relatório lista os
  tamanhos e qual vista está escondida. Nova divergência: vista visível com desenho atrasado (lote sujo). Até a rodada 5
  as três vistas desenhavam fora da tela, cada uma em 1600 × 900, sem SSAO.
- Recorte dos encontros na edição: só entram no índice os cortadores que tocam a caixa dos alvos.
- `malha_de_prismas` guarda as últimas 64 malhas pela identidade dos prismas: as vistas abertas montam a mesma.
- Testes: `test_vista_escondida_nao_refaz_lotes_e_desenha_ao_aparecer`,
  `test_malha_guardada_pelos_mesmos_prismas_e_refeita_com_outros`; suíte completa verde no contêiner.

AGUARDA VALIDAÇÃO: rodada 6 do ensaio no Predator (com a janela de verdade) e o aceite do G05A.

## 10/11/2026 — J.7 rodada 3, crash dos testes no Windows e a cauda da edição no tipo
- Rodada 3 no Predator (`docs/validacao/G05A-aceite-predator-rodada3.md`): sem divergência; ocorrência 82, replicação
  156 e desfazer 91 ms (p95) dentro; edição no tipo com mediana 83 e p95 100,04 ms (a cauda de ~20% sobre a mediana).
- Crash dos testes no Windows (relatado pelo Eng. Rodrigo, 11h55): `test_latencias_vista3d` derrubava o Python
  (access violation em `renderer_vtk.escolher`): com o Render adiado, o seletor de hardware rodava numa janela ainda sem
  quadro. A escolha agora desenha antes o quadro pendente (e o primeiro, se nunca houve); os ensaios usam
  `desenhar_agora` e processam os eventos antes de esperar a placa.
- Cortes para a edição no tipo: a planta não calcula as figuras duas vezes (a comparação da J.7 passa as dela ao
  redesenho); a cena 3D, numa edição, só compara os prismas dos elementos refeitos (a ordem remover → adicionar fica).
- Contêiner, janela de 800 × 450: edição no tipo, mediana 122 → 108 ms.

AGUARDA VALIDAÇÃO: rodar o ensaio no Predator (rodada 4) e decidir o aceite do G05A.

## 10/11/2026 — J.7 latência do G05A, segunda rodada de cortes
- Rodada 2 no Predator (14h20, `docs/validacao/G05A-aceite-predator-rodada2.md`): sem divergência; replicação (157 ms)
  e desfazer (94 ms) dentro; edição no tipo no limite (p95 100,05 ms) e na ocorrência acima (125 ms).
- Cortes novos, sem mudar resultados:
  - validação: seções dos pilares guardadas pela forma; a mesma consistência é reaproveitada dentro de uma validação
    (`validar` abre o memo da `consistencia_planta`); a ocorrência com exceção é lida sem cópia (`pavimento_tipo.ler`);
  - planta: não redesenha quando a diferença só tem pilares, vigas, lajes, aberturas ou bordos, não há corte e as
    figuras saem iguais (exceção numa ocorrência que não é a da planta); marcadores só refeitos quando mudam (planta e
    3D); vazios com pré-filtro por caixa;
  - 3D: vizinhos do recorte com pré-filtro pela caixa de tudo o que mudou; células do índice guardadas; malha montada
    com uma soma só para os deslocamentos.
- Contêiner, tempo de Python por comando (sem o Render, que aqui é por software): edição numa ocorrência ~268 → ~158 ms.

## 10/11/2026 — J.7 latência do aceite do G05A (decisão do Eng. Rodrigo, 13h43: segurar o gate e otimizar antes)
- Rodada 1 no Predator (`docs/validacao/G05A-aceite-predator-rodada1.md`): nenhuma divergência nos 7 passos, mas as
  latências ~3 vezes acima do limite (p95: edição no tipo 328 ms, na ocorrência 360, replicação 684, desfazer 333).
- Perfil de um comando e cortes, sem mudar nenhum resultado:
  - vista 3D: um Render por volta do laço de eventos (antes, cinco por vista a cada comando: diferença, seleção,
    marcadores); `desenhar_agora` para captura e medição;
  - recorte dos encontros guardado (as três vistas pedem o mesmo), cantos em L guardados por pavimento e ocorrência
    (editar pilar não refaz os cantos das vigas) e índice espacial também por cota; vizinhos do recorte guardados;
  - malha guardada por prisma (refazer um lote só triangula o que mudou);
  - árvore só remonta quando muda o que ela mostra;
  - consistência uma vez por comando (marcadores e validação; o "limpo" do desfazer só troca o "*" do título);
  - planta: pré-filtro por caixa nos apoios da viga, na face do pilar e na sobreposição de polígonos; leitura das
    ocorrências do tipo sem cópia quando não há exceção (`pavimento_tipo.ler`).
- Teste novo em `tests/test_encontros.py`: o recorte com `somente` igual ao do edifício inteiro, elemento por elemento,
  no tipo do ensaio com 3 ocorrências e um canto em L com pilar só no dente fechado.
- No contêiner (sem placa de vídeo, cerca de 3 vezes mais lento): edição no tipo 799 → 244 ms, ocorrência 870 → 276,
  replicação 1698 → 333, desfazer 803 → 259 (medianas). Sem divergência.

## 10/11/2026 — Viga encostada na face do pilar (pedido do Eng. Rodrigo, 09h17)
- A ponta da viga cuja seção transversal encosta na face do pilar (até 1 mm) conta como apoiada, mesmo com o eixo
  fora do pilar: sai da C-04 e ganha o triângulo de apoio no meio do contato (`consistencia_planta.ponta_na_face`).
- Teste em `tests/test_consistencia_planta.py` (faixa de 20 cm encostando 5 cm na face: apoiada; a 1 cm do canto ou
  com a ponta 5 mm antes da face: solta). Registro na D-48.

## 10/11/2026 — J.7 [validação] aceite do G05A: material preparado
- Ensaio `tools/ensaio_g05a/aceite.py` no caminho real do programa (modelador "Planta, 3D e elevação" e Estrutura 3D):
  lança 20 pilares, 30 vigas e 12 lajes (uma com furo, uma rebaixada), replica o tipo em 10, edita o P8 no tipo e na
  ocorrência 5 e desfaz tudo; depois de cada passo compara planta, as três vistas 3D, árvore e inspector com o modelo
  recalculado do zero. Teste `tests/test_aceite_g05a.py` (oráculos: 82 prismas com o tipo simples, 640 com 10
  repetições). Relatório `docs/validacao/G05A-aceite.md`.
- Divergência achada e corrigida: a Elevação (J.5) não remontava depois da replicação (ficava com 1 repetição).
- Sem divergência nos 7 passos depois da correção.
- Latências medidas aqui não valem (sem placa de vídeo): falta a rodada no Predator. O perfil de um comando mostra a
  consistência rodando duas vezes (validação e marcadores), a planta redesenhada inteira e os recortes do 3D; o teste
  de caixas envolventes em `pilares_encostados` cortou a maior parte da consistência.
- Pontos para o Eng. Rodrigo: "desfazer tudo" não passa da replicação (a configuração recomeça o histórico do modelo,
  MOD-21); a edição numa ocorrência não tem caminho na interface; não há tabelas de elementos.

AGUARDA VALIDAÇÃO: rodar o ensaio no Predator e decidir o aceite do G05A, inclusive se o "desfazer tudo" que não
passa da replicação, a falta da edição de ocorrência na interface e a falta de tabelas de elementos ficam como
pendências ou seguram o gate.

## 10/11/2026 — J.6 consistência do lançamento como marcadores clicáveis
- Regras novas em `consistencia_planta` (hipóteses em DUVIDAS D-50): C-05 pilar sem apoio (pelo "Nasce em": fundação,
  viga, laje ou outro pilar na planta de baixo; erro grave que não recusa o comando, como a C-04), C-06 nós quase
  coincidentes (vértices de vigas diferentes entre 1 mm e 2 cm, aviso) e C-07 laje aberta (o aviso da J.3c ganha
  marcador no 3D; na planta o título vermelho já faz esse papel). A validação do modelo passa a vir de `consistencia_planta.ocorrencias`, fonte única das regras C-01 a
  C-06 e do lugar de cada marcador.
- Planta: marcador redondo de tamanho fixo na tela, vermelho (erro) ou âmbar (aviso), com "!" e a mensagem na dica;
  o clique nele escolhe o elemento. Só os do pavimento ativo.
- 3D: o mesmo marcador 10 cm acima da cota do pavimento; o clique nele escolhe o elemento.
- Ocorrências: dois cliques numa ocorrência C-01 a C-06 vão ao pavimento dela e selecionam os elementos.
- Botão "Marcadores na planta e no 3D" no grupo Consistência da aba Modelo (ligado por padrão). Os marcadores são
  refeitos a cada comando, desfazer e refazer.
- Testes: `tests/test_marcadores_consistencia.py` (oráculos à mão: lugares dos marcadores, regras C-05 e C-06 com casos
  que disparam e que não disparam, clique na planta e no 3D, Ocorrências, botão, Ctrl+Z). Captura
  `docs/capturas/J.6-marcadores.png`.
- Pendências: "laje com furo e rebaixo" do cenário da J.7 sem regra própria; o reconhecimento de ocorrência média
  (PLANEJAMENTO 7.1) entra com a emissão.

## 10/11/2026 — J.5 planta, elevação e 3D lado a lado
- Novo arranjo do modelador "Planta, 3D e elevação" (Ver › Arranjo): três janelas sincronizadas pelo mesmo
  edifício e pavimento. A janela Elevação passou a ser uma vista 3D de verdade (antes era só o rótulo da janela):
  edifício inteiro, câmera ortogonal pelo lado escolhido na caixa "Lado" (Frente, Direita, Trás, Esquerda).
- Tempo real: a elevação recarrega pelo mesmo caminho do 3D a cada comando, desfazer e refazer; o arranjo
  "Planta e elevação" também ganhou a elevação real.
- Testes: `tests/test_elevacao.py` (três janelas, câmera ortogonal pelo lado, troca de lado, viga criada aparece na
  elevação e some no Ctrl+Z). Captura `docs/capturas/J.5-elevacao.png` (o servidor de captura não tem OpenGL: o
  desenho do VTK fica fora da imagem, como nas capturas do G02).
- Pendências: cotas de nível na elevação e corte vertical pelo eixo (com os cortes da J.1) ficam para a Fase K.

## 10/11/2026 — J.4 editar pelos comandos da D.2L
- Mover, Copiar/Colar, Espelhar, Estender (esticar), Apagar, Converter elementos e o painel Propriedades já vinham
  dos itens J.2d, J.3e, J.3f e do pedido do Estender. Faltavam dois comandos da aba Modificar:
  - Rodar (RO/ROT): centro, ponto da direção de referência e ponto da direção final, como no CAD; a prévia gira os
    contornos com o cursor; repete com o botão direito/Enter; laje presa ao contorno não gira sozinha.
  - Selecionar semelhantes: na planta de trabalho, o mesmo tipo e a mesma seção (pilar: b × h ou polígono nesta
    planta; viga: b × h; laje: tipo e h; desenho: o tipo; os demais: o tipo).
- Testes: `tests/test_rodar_semelhantes.py` (ângulo pelo caminho mais curto, giro de 90° da V1 em volta de (7; 0)
  com o oráculo à mão, desfazer, semelhantes por seção). Captura `docs/capturas/J.4-rodar.png`.
- Fora do J.4 (continuam "em construção" na aba Vigas/Pilares): Dividir, Unir, Inverter, Retificar, Mover/Ajustar
  face, Rotacionar pilar e as janelas Dados.

## 10/11/2026 — J.3b furo em viga
- Pedido PLA-09 (09/11/2026 15h21). Elemento novo `FuroViga` (lista `furos_viga` da planta), hospedado na viga pelo
  ID, com a posição ao longo do eixo (acompanha a viga ao mover, girar e espelhar). Dados: identificação, formato
  retangular ou circular, largura (ou diâmetro) e altura, referência topo/eixo/base com a distância (o "H"), linha
  de chamada e posição do título.
- Vigas › Dados › Furos em viga: o clique sobre a viga escolhe a viga e a posição; a janela "Dados de furos em
  vigas" (medidas em cm, com a prévia do título) só libera o OK com o furo dentro da viga. Na planta, o quadro com o
  X na faixa da viga e o título vermelho "Furo 20×20 H25" com a chamada. Painel Propriedades com a viga e o título.
- Validação: furo fora do comprimento ou da altura da viga é erro (o comando é recusado); viga inexistente é erro.
  Apagar a viga pede a propagação e leva os furos junto. Título e chamada são desenho (fora da assinatura das
  fôrmas); o resto do furo é modelo.
- Hipóteses em DUVIDAS D-49 (como o "H" é medido; a verificação da NBR 6118:2023, 13.2.5, entra com o motor de vigas).
- Testes: `tests/test_furo_viga.py` (profundidade pelas três referências à mão, posição em viga poligonal, validação,
  arquivo, apagar com a viga, mover, assinatura, quadro 6,9 a 7,1 × ±0,075 m, fluxo pela janela). Captura
  `docs/capturas/J.3b-furo-viga.png`.
- Pendências: o furo ainda não aparece no 3D nem nos cortes; arrastar o título por grip.

## 10/11/2026 — estilos da planta (eixos) e plano da Central de estilos do modelador
- Pedido das 05h11: critérios para a letra da bolha do eixo, o tipo e a cor das linhas, e o plano de uma central de
  estilos do modelador. `Projeto.estilo_planta` (`estructo/estilo_planta.py`, sem Qt): altura da letra e raio da bolha,
  tipo de linha (traço-ponto, tracejada, contínua, pontilhada, traço-dois-pontos), espessura impressa e cor (vazia =
  cor do tema), tudo em mm de papel. Vai no arquivo (arquivos antigos ficam com o padrão) e passa pela validação.
- Janela Estilos da planta (Ferramentas › Modelos de desenho), pela pilha das configurações. A linha do eixo passa a
  ter espessura e traços em mm de papel (seguem a escala, como no papel impresso).
- Plano da central: `docs/interface/CENTRAL-ESTILOS-MODELADOR.md` (textos, linhas por categoria, eixos, estilos de
  vista, 3D e camadas DXF; ordem proposta).
- Testes: `tests/test_estilo_planta.py` (raio da bolha 6 mm a 1:50 = 0,30 m; altura do texto na razão 6/3;
  tracejada 4 + 2 mm = 8 e 4 larguras de 0,5 mm; desfazer volta ao padrão).

## 10/11/2026 — nota com margem e estilos, título da planta, nuvem de revisão, chamada e tag
- Pedidos das 04h59 a 05h01. Nota: margem do texto à caixa (o QTextDocument tinha 4 px próprios, retirados), fonte,
  negrito, itálico, estilo da borda (contínua, tracejada, pontilhada, traço-ponto, sem borda) e espessura em mm de papel.
- Título da planta (Desenho › Anotações): linha de 8 mm com "PLANTA DE FÔRMAS DO PAVIMENTO <NOME>" (editável) e,
  logo abaixo, "ESCALA 1/xx" em 4 mm, refeita a cada troca de escala da vista.
- Grupo Chamadas (aba Desenho): nuvem de revisão (dois cantos, arcos para fora, número da revisão em vermelho de 5 mm
  no meio); texto com chamada de uma ou mais linhas (ponta: seta cheia, seta vazada, círculo ou ponto; patamar
  horizontal no texto); tag com chamada (círculo, slot ou retângulo em volta do texto; a linha para na borda da forma).
  Os dois pontos da nuvem, da chamada e da tag são grips. Tudo editável no painel Propriedades.
- Também nesta leva (commits anteriores): viga solta volta a ser lançada e fica como erro grave C-04 na consistência;
  botão Medir distância em Ferramentas; grips na seta de inclinação e nas pontas dos eixos.
- Testes: `tests/test_chamadas_planta.py` (alturas 8/4 mm, ESCALA 1/50 → 1/100, margem 3 mm a 1:50 = 0,30 m, borda,
  flecha dos arcos 0,45 × corda à mão, as quatro pontas, as três formas, borda da forma por bissecção, grips,
  validação). Captura `docs/capturas/chamadas-nuvem-titulo.png`.

## 10/11/2026 — barra flutuante de edição na vista 3D
- Pedido das 04h54: botões com ícone numa barra flutuante embaixo da vista 3D, com as edições que valem no modelo.
  A barra fica no meio, 14 px acima da borda, e acompanha o redimensionamento; é uma janela nativa própria para ficar
  por cima da área OpenGL do VTK. Botões: Desfazer, Refazer, Apagar, Mover, Copiar, Espelhar (a janela executa pelo
  ID do ribbon, sobre a seleção; mover/copiar/espelhar pedem os pontos na planta), Ocultar, Isolar, Mostrar tudo,
  Transparência, Cor, Plano de corte em Z, Caixa de corte, Medir distância e Enquadrar (as mesmas ações dos menus de
  cima: o estado marcado é um só). Oito ícones novos; estilo na folha do tema (tokens).
- Testes: `tests/test_barra_flutuante_3d.py`. Suíte completa passando. Captura `docs/capturas/barra-flutuante-3d.png`
  (montada: sem OpenGL na nuvem, o 3D foi desenhado fora da tela).
- Pendência: conferir no Windows que a barra nativa fica por cima do VTK.

## 10/11/2026 — linhas ocultas dos vizinhos na planta e lajes que ficavam sem as vigas
- Pedido das 03h18 (com captura da planta): "linhas fantasmas de geometria oculta ainda surgem quando o zoom está
  longe" e "mesmo deletando vigas, as lajes ainda continuam existindo".
- Linhas ocultas: o pavimento vizinho (Abaixo/Acima) era escondido só pela ordem de desenho, atrás do preenchimento
  das lajes, vigas e pilares do ativo; com o zoom longe a caneta de 1 pixel passava da borda e a linha escondida
  aparecia. Agora `planta.linhas_visiveis_dos_vizinhos` recorta as arestas dos vizinhos pela cobertura do ativo
  (união das lajes, vigas e pilares visíveis, menos furos e aberturas, alargada 5 mm) com o Clipper; só sobra o que
  de fato fica fora. O filtro do modelo de vista vale (lajes ocultas não cobrem).
- Lajes: a regra J.3c só abria a laje com todos os lados exatamente sobre os eixos (1e-6 m). A laje desenhada pelas
  faces da viga, com vértices imprecisos ou só em parte apoiada continuava inteira. Agora também abre quando o comando
  apaga uma viga/bordo de `vigas_contorno` ou quando diminui o comprimento dos lados apoiados em vigas/bordos (lado
  paralelo dentro da faixa da viga, com largura, alinhamento e excentricidade, folga de 2 cm). A laje sem nenhum lado
  apoiado continua fora da regra (hipótese D-44 mantida).
- Testes: `tests/test_linhas_ocultas_planta.py` (comprimentos visíveis à mão: 0,78 m, com furo 2,76 m, filtro e borda
  coincidente; exemplo sem linha de baixo dentro do ativo) e 5 novos em `tests/test_laje_sem_contorno.py` (laje pelas
  faces: 18,4 m e 14,05 m de apoio à mão; vértices imprecisos; viga da lista; laje solta; viga de face). Suíte completa
  passando. Captura `docs/capturas/linhas-ocultas-e-lajes-sem-viga.png` (V3 apagada: L2, L3, L5 e L7 só com o título
  vermelho; a V3 de baixo aparece onde não há mais laje).

## 10/11/2026 — nasce / morre pelo esquema dos pavimentos
- Pedido: o botão Nasce / morre (Pilares) abre uma janela com o esquema dos pavimentos do edifício, e o nível em que o
  pilar nasce e o em que morre se escolhem graficamente. A janela usa o corte esquemático dos Dados do edifício: o
  primeiro clique num andar escolhe a planta em que nasce, o seguinte a planta em que morre (o seletor diz qual é a
  vez); os andares do trecho mostram o pilar central na cor da seleção, com "Nasce" e "Morre" ao lado; as listas
  embaixo mostram e mudam a escolha. Morre abaixo de nasce: aviso em vermelho e OK desligado. Vale para todos os
  pilares escolhidos, com um Ctrl+Z; os lances seguem a regra do modelo (`sincronizar_lances`, um por planta).
- Testes: `tests/test_nasce_morre.py` (cliques nos andares, lances = plantas do trecho, desfazer dos dois pilares,
  escolha invertida recusada, sem pilar escolhido). Captura `docs/capturas/J-nasce-morre.png`.
- Revisão aprovada. Ajustes: o aviso conta plantas e andares ("3 plantas (8 andares)") e diz que o pavimento-tipo vale
  para todas as repetições (nasce e morre são por planta no modelo: o clique numa repetição escolhe o Tipo inteiro);
  com pilares de nasce/morre diferentes, a janela avisa que abre com os do primeiro e que o OK vale para todos.

## 10/11/2026 — abertura e fechamento de bordo retangulares ou circulares
- Pedido das 00h14: os comandos Abertura e Fechamento de bordo ganham a escolha da forma na barra da planta:
  Retangular (dois cantos opostos), Circular (centro e um ponto do círculo; o raio pode ser digitado) ou Poligonal
  (um clique por vértice, como antes). A abertura começa em Retangular e o bordo em Poligonal; cada comando lembra a
  última forma. O círculo é a poligonal de 72 lados das formas da aba Desenho (`formas.circulo`); o bordo retangular
  ou circular é uma poligonal fechada (último ponto igual ao primeiro), e o vazio dentro dele aceita laje. A prévia
  mostra o retângulo ou o círculo até o cursor.
- Testes: `tests/test_abertura_bordo_forma.py` (cantos do retângulo e raio de 0,3 m à mão, desfazer, bordo fechado com
  4 lados). Captura `docs/capturas/J-abertura-forma.png` (abertura retangular feita e prévia da circular).
- A abertura circular fica gravada como polígono: o "circular" não é guardado como tipo (para a forma e o IFC, o
  polígono de 72 lados tem cerca de 0,13 % de área a menos que o círculo).
- Leitura adotada de "para formas poligonais, será utilizado o fechamento de bordo": a abertura mantém também a opção
  Poligonal (já existia); a confirmar com o Eng. Rodrigo. Revisão aprovada; testes acrescentados: o bordo fechado
  passa na consistência e delimita o vazio de 2 m × 3 m que aceita laje. No Estender, o canto da laje no pilar movido
  também vai junto.

## 10/11/2026 — Estender (stretch)
- Pedido das 00h00: com a seleção feita pela caixa da direita para a esquerda, Estender (F12, S ou EST + Enter, ou
  Modelo › Modificar › Estender) pede o ponto base e o destino. Os pilares cruzados andam inteiros; nas vigas, lajes
  (contorno e furos), aberturas, bordos, eixos e desenhos (texto, nível, inclinação, nota) andam só os vértices dentro
  da caixa; elemento sem vértice dentro fica. Recusa trecho de viga sem comprimento e contorno cruzado ou sem área.
  Seleção por clique não guarda caixa: o F12 avisa para fazer a caixa. A prévia estica os contornos pela caixa.
- Domínio: `comandos.estender(edificio, ids, caixa, dx, dy)` (uma diferença, um Ctrl+Z). Ícone próprio
  `estender.svg`.
- Testes: `tests/test_estender.py` (vértices calculados à mão, elemento só cruzado, recusa e o fluxo na planta com a
  caixa, o F12 e o desfazer). Captura `docs/capturas/J-estender.png` (prévia esticando o lado direito).
- Cotas: ainda não há cota gravada na planta; quando houver, entra no Estender pelos pontos, como os desenhos. As
  formas da aba Desenho (linha, retângulo, círculo) são linhas de construção temporárias e ficam de fora.
- Revisão (reprovada na 1ª rodada, um maior): o pilar só anda se a seção na planta cruza a caixa (antes andava todo
  pilar da seleção), e as pontas de viga e bordo dentro da seção do pilar movido andam junto (o apoio não se solta,
  mesmo com a caixa só na borda da seção). A caixa vale só para a seleção que ela fez (outra seleção, Ctrl+caixa ou
  repetir o comando pedem outra caixa). A prévia usa a mesma tolerância do domínio. Testes novos: pilar fora da
  caixa, pilar cruzado na borda, furo, abertura, bordo, laje só com título; os dois cliques abrem o painel de
  Propriedades. Rodada 2 aprovada; o menor dela (viga apoiada no pilar movido mas fora da seleção) também foi
  tratado: as vigas e bordos da planta com ponta na seção do pilar que anda vão junto.
- Ajuste de testes de tela: o clique em (7; 12) no eixo C caía no título da L7, que agora escolhe a laje; o teste
  clica em x = 9. O clique no furo da L6 foi para (6,65; 3,0), longe do título e da marca de nível.

## 10/11/2026 — título e dimensão separados
- Pedido: a seleção do elemento inclui o título e a dimensão; dois cliques no título abrem as propriedades; o título
  e a dimensão se movem separados (o título leva a dimensão, a dimensão anda sozinha).
- Modelo: `deslocamento_dimensao` (m, em relação ao lugar automático junto do título) no pilar, na viga e na laje, com
  leitura do arquivo, validação, espelhar/girar como o do título, fora do Copiar propriedades e entre os campos de
  desenho (não pedem reprocessamento). Na planta, a dimensão continua filha do título; o grip losango à esquerda dela
  a arrasta (Ctrl no losango volta ao automático), o quadrado do título leva os dois. O título do pavimento ativo
  escolhe o elemento no clique, no menu e nos dois cliques; o escolhido fica com o título e a dimensão na cor da
  seleção.
- Testes: `tests/test_titulo_e_dimensao.py` (deslocamentos impostos à mão, espelho em x = 0, desfazer, Ctrl,
  realce, clique no título). `test_clique_escolhe_e_vizinho_nao_pega` passou a clicar no furo fora do título da L6
  (o título agora escolhe a laje). Captura `docs/capturas/J-titulo-dimensao.png`.
- Revisão (aprovada): o círculo do desnível acompanha a dimensão; teste dos dois cliques no título pelo mouse.
  Pendências: a dimensão levada para longe não ganha linha de chamada; o Esc da medição 3D e o da janela podem
  disputar a tecla com um comando ativo na planta e a medição ativa ao mesmo tempo.

## 10/11/2026 — medição no 3D
- Pedidos das 01h42 a 01h44: botão Medir na barra do 3D com quatro modos. Distância: do primeiro ponto (vértice ou
  face) ao segundo; com o segundo clique numa face, vale o pé da perpendicular sobre o plano dela (marca "⟂"), e num
  vértice a distância inclinada. Ponto único: coordenadas em cm. Ângulo: vértice e um ponto em cada lado, com o arco.
  Inclinação: Δz sobre a horizontal, em % (negativa quando desce) e graus; "vertical" quando não há horizontal.
  Magnetismo nos vértices a 10 px. Medições ficam até Limpar; Concluir sai do modo. Magenta da paleta, valores em cm
  com vírgula. Geometria em `estructo/geometria/medicao3d.py` (sem Qt).
- Testes: `tests/test_medicao3d.py` (oráculos à mão) e `tests/test_vista3d_widget.py`; o clique real (pelo
  `vtkCellPicker`) foi conferido na captura `docs/capturas/J-medicao-3d.png` (Xvfb).
- Revisão do plano de corte: outra seleção solta o ícone escolhido (o Delete não apaga o plano por engano); o ícone
  escolhido muda o texto ("Corte · Delete apaga"), não só a cor; o contorno do plano concluído é refeito ao recarregar
  e ao trocar o modo.
- Revisão (rodada 3, aprovada): Esc agora conclui a medição (atalho ligado só com a medição ativa, para não disputar o
  Esc da janela). Pendências: o texto da medição fica em cm, fora da unidade de apresentação do projeto; a
  perpendicular usa o plano infinito da face (sem aviso quando o pé cai fora dela); conferir o pick com o plano de
  corte ligado; a seleção mista com marcas de nível ainda desfaz em dois passos.

## 10/11/2026 — plano de corte transparente, Concluir e apagar pelo ícone
- Pedido das 01h39: em edição o plano é uma lâmina âmbar transparente com borda amarela (sem a caixa em volta);
  Corte › Concluir plano (ou Enter na vista) tira a lâmina e o manipulador e deixa só o contorno fino do plano na
  caixa do modelo e o ícone "Corte" no centro; clicar no ícone o escolhe (amarelo) e o Delete apaga o plano, com o
  modelo de volta inteiro. Contorno pela interseção do plano com as arestas da caixa (`poligono_do_plano_na_caixa`).
- Testes: `tests/test_poligono_plano_caixa.py` (retângulo, hexágono regular do cubo e plano fora, à mão) e
  `tests/test_vista3d_widget.py`. Captura `docs/capturas/J-plano-corte-concluir.png` (em edição e concluído).
- A fonte do VTK não tem o desenho da tesoura; o ícone é o rótulo "Corte" numa caixa.

## 10/11/2026 — captura no eixo da viga que chega inclinada
- Pedido das 00h36: o snap novo "No eixo" (Modos de captura, ligado por padrão) leva o cursor ao ponto mais perto do
  eixo de qualquer viga, inclusive inclinada, onde a perpendicular não cai; marcador em ampulheta. A conexão automática
  da ponta (D-43) passa a valer para qualquer viga a 15° ou mais da paralela (antes, só a até 30° de 90°).
- Testes: `tests/test_snaps.py` (dois novos, oráculo à mão) e `tests/test_ligacao_vigas.py` (a viga a 45° agora liga;
  oráculo do caso de 45° mudou por pedido do Eng. Rodrigo, registrado em D-43).

## 10/11/2026 — estilo do 3D: arestas suaves, fundo, paleta e destaque da borda cortada
- Pedidos das 00h23, 01h38 e 01h40 (referência visual de um visualizador BIM enviada pelo Eng. Rodrigo; só os valores
  de cor): arestas em cinza médio e mais finas; as faces são empurradas para trás no lugar de puxar as arestas para a
  frente, e as arestas de trás de uma laje fina deixam de vazar. Estilos de visualização ganham a cor de fundo
  (Automático pelo tema, sete tons de branco a azul-noite e dois esmaecidos em degradê), a cor de destaque da borda
  cortada (nove cores) e a paleta fixa de 30 cores com "Personalizado…" pelo RGB. Perfil novo "Concreto claro".
- Testes: `tests/test_perfis_estilo3d.py` (fundo e destaque no arquivo, valores das paletas).

## 10/11/2026 — linha de chamada e marca de nível da laje
- Linha de chamada (pedido de 10/11/2026): seta vazada; a linha passa sob a primeira linha do título (o nome) e a
  chamada sai da ponta desse sublinhado mais perto do elemento. Teste: `tests/test_linha_de_chamada.py`; captura
  `docs/capturas/J-linha-chamada.png`.
- Marca de nível da laje independente do título (pedido de 10/11/2026): cada marca é escolhida sozinha, anda pelo
  grip e o Delete apaga só ela (a laje fica); Lajes › Nível da laje põe outra marca onde se clica. Gravadas em
  `Laje.marcas_nivel` (deslocamentos do centroide, desenho fora das assinaturas); None = uma automática abaixo do
  título. Testes: `tests/test_marcas_nivel_laje.py`; captura `docs/capturas/J-marca-nivel-laje.png`.
- Revisão: com o Ortogonal ligado, o "No eixo" toma o cruzamento do raio ortogonal com o eixo (a viga não entorta;
  teste com oráculo à mão); Delete de marcas de várias lajes é um Ctrl+Z só; seleção mista apaga marcas e elementos;
  Mover/Copiar ignoram marcas; título encostado no elemento não leva chamada.

## 10/11/2026 — consistência geométrica da planta (C-01 a C-04)
- Pedidos das 00h05 e 00h07: pilar encostado em outro (C-01), vigas sobre o mesmo alinhamento (C-02), laje sem apoio
  em viga ou pilar (C-03) e viga solta, sem nenhuma ponta em pilar ou viga (C-04) passam a ser erros da auditoria;
  o comando que cria um deles é recusado com a mensagem. Hipóteses em D-48. Teste: `tests/test_consistencia_planta.py`.
- Perfis de estilo de visualização (pedido de 10/11/2026): Padrão, Cores por tipo, Lajes transparentes, Raio X e
  Apresentação, pré-definidos; o usuário aplica, personaliza e salva como perfil dele (gravado no projeto), ou exclui.
  Testes: `tests/test_perfis_estilo3d.py`.
- Planos de corte pré-definidos no 3D (pedido de 10/11/2026): em Z (horizontal, no topo do pavimento ativo), em X e
  em Y (verticais no meio do que aparece, normal travada no eixo) e livre (inclinado, gira pelo manipulador). Um
  exclui o outro e a caixa. Teste em `tests/test_vista3d_widget.py`.
- Dois cliques (pedido de 10/11/2026): no vazio da planta, no vazio do 3D ou na barra da janela, a vista ocupa o
  modelador todo; de novo, volta ao arranjo. Num elemento da planta, abre o painel Propriedades. Teste:
  `tests/test_duplo_clique_maximiza.py`.
- Enter aplica (pedido de 10/11/2026): num campo de Propriedades, alterar e teclar Enter aplica, salvo se houver
  campo inválido ou obrigatório vazio; nas janelas o Enter já ia ao botão padrão. A unidade ao lado do campo não
  encolhe mais com o painel estreito (o "cm" aparecia como "m"). Testes em `tests/test_inspector.py`.
- Barra do 3D sem o botão Isométrica (pedido do Eng. Rodrigo: sobra ao lado de Perspectiva/Ortogonal); as vistas
  vêm do eixo de orientação e o carregar continua abrindo na isométrica.
- Prévia da viga (01h08): no lançamento, além do eixo tracejado, a faixa da viga (largura b) aparece transparente,
  na posição da referência (eixo ou faces) e com os vértices em esquadria. Teste em `tests/test_lancamento.py`;
  captura `docs/capturas/J-previa-faixa-viga.png`.
- Grade da planta (01h09): no tema escuro, os modelos Fôrmas e Verificação (fundo "Claro") pintavam a grade clara
  sobre o fundo escuro do tema; as cores da planta agora seguem o fundo realmente pintado. Teste:
  `tests/test_grade_tema_escuro.py`.
- Revisão: viga com pilar no meio e balanço nas duas pontas, e viga que cruza outra, contam como apoiadas; laje
  desenhada pela face da viga conta como apoiada; a recusa compara os erros pelos IDs (renomear num projeto com
  erro antigo passa). Pilar novo do painel nasce 1 m à direita da maior seção (antes, em cima do P1).
- Testes antigos que lançavam vigas e lajes soltas num canto vazio ganharam pilares de apoio (`tests/apoios_de_teste.py`)
  ou trocaram o deslocamento (cópia 5 m abaixo em vez de 5 m à direita, espelho por x = 8 em vez de x = 7, mover a V1
  5 cm). Os oráculos são os mesmos, recalculados para a nova entrada.

## 10/11/2026 — viga poligonal em esquadria e distâncias em cm no modelador
- Viga poligonal (00h16): `solidos.faixas_da_polilinha` faz os trechos se encontrarem em esquadria nos vértices (as
  faces do mesmo lado na interseção das paralelas ao eixo); a planta e o 3D usam essas faixas e não esticam mais os
  trechos da mesma viga (sumiram as pontas em X e o entalhe). Ângulo muito fechado (esquadria maior que 4 × b) ou
  trecho curto: retângulo simples, como antes. Oráculos: área = comprimento do eixo × b; o L de 20 cm dá o hexágono
  calculado à mão. Mudança de especificação pedida pelo Eng. Rodrigo: os centroides dos prismas do L em
  `test_cena3d.py` foram recalculados à mão para o trapézio (cálculo no próprio teste).
- Renumerar só os selecionados (00h26): nova opção no menu Renumerar; mesma ordem pelo CG, cada um com o menor
  número cujo título nenhum elemento fora da seleção usa. Teste com oráculo à mão em `tests/test_numeracao.py`.
- Um só modelador por edifício (00h18): abrir outro pavimento (árvore, Pavimento acima/abaixo) troca a planta no
  modelador aberto; a barra da planta ganha o seletor de pavimento, ligado ao do topo. Teste: `tests/test_um_modelador.py`.
- Parâmetros de visualização (00h28): a planta obedece aos Elementos visíveis (Pilares, Vigas, Lajes e bordos, Furos,
  Eixos) e aos textos (Títulos; Seções junto do título); oculto não dá snap nem fica na seleção. A Modelagem padrão
  passa a mostrar as seções; projeto já salvo com a Modelagem sem "Seções junto do título" passa a esconder a seção
  (basta marcar). Pendente (revisor): textos, níveis e notas da planta ainda não seguem o modelo. Teste:
  `tests/test_filtro_modelo_vista.py`.
- Distâncias digitadas e coordenadas (00h15): nova grandeza `coordenada`, em cm nos perfis TQS e SI (interno em m).
  Valem na entrada da planta, na barra de coordenadas, no Converter elementos e na Malha de eixos (espaçamentos em
  cm). Os testes que digitavam em metros passaram a digitar em cm (mesmos pontos esperados).

## 10/11/2026 — pedidos da madrugada: pilar poligonal, laje presa às vigas, fechar a poligonal
- Pilar poligonal (00h02): b e h ficam vazios e travados no painel; escolher Forma Retangular volta ao b × h.
- Laje de contorno por vigas ou bordos (00h00): não se move, gira nem espelha (apagando os originais) sozinha.
  `comandos.lajes_presas` e `_soltas`: sozinha recusa com o motivo; com outros elementos, a laje fica e os outros vão,
  e a barra avisa. Dois testes antigos passaram a levar a V1 (ou uma abertura) na seleção; os oráculos não mudaram.
- Fechar a poligonal (00h11): os vértices já clicados da Viga, do Fechamento de bordo, da Abertura, do contorno da
  Laje, da Linha e da Polilinha dão snap (inclusive o primeiro); com três pontos ou mais, C liga o último ao primeiro
  e conclui. Na Viga, como o domínio não aceita viga em anel, o trecho de fechamento vira uma viga própria (do
  último ao primeiro ponto). Testes: `tests/test_fechar_poligonal.py`.
- Lista do revisor (menores, para depois): seleção mista de pilar poligonal e retangular trava b e h dos dois;
  Forma Retangular com polígonos diferentes por planta pode deixar plantas poligonais; copiar só a laje presa ainda
  é aceito (a cópia fica com as vigas do contorno originais).

## 09/11/2026 — J.3i: malha de eixos
- Modelo: `Eixo` (nome e dois pontos) em `Edificio.eixos`, em todas as plantas; salvo no arquivo com o edifício,
  validado (nome único, dois pontos diferentes) e fora das assinaturas (desenho). Os comandos de domínio tratam o eixo
  como o pilar (lista do edifício): Mover, Copiar, Girar, Espelhar, Apagar e Ctrl+Z valem.
- `estructo/geometria/malha_eixos.py`: espaçamentos "3*5 4,5", nomes 1, 2, 3… (verticais) e A, B, C… (horizontais),
  extensão além dos extremos e giro em volta da origem (D-47).
- Aba Desenho › Eixos: Malha de eixos (janela com origem, espaçamentos, ângulo, extensão e primeiros nomes; um Ctrl+Z
  desfaz a malha toda; nome repetido recusa) e Eixo por dois pontos (o nome segue o último). Modelo › Eixos › Eixos e
  Inserir eixo passam a abrir os mesmos comandos. Na planta: traço-ponto com a bolha do nome nas duas pontas; os eixos
  dão snap nas pontas e nos cruzamentos. Linha de comando: ME e EI.
- Correção: OK em "Edifício e pavimentos" também mantém os cortes do edifício (só os da planta estavam no J.3h).
- Testes: `tests/test_malha_eixos.py` (oráculos à mão: posições acumuladas, giro de 90°). Captura
  `docs/capturas/J.3i-malha-eixos.png`.
- Pendências: "Pilares nos cruzamentos de eixos" e "Editar eixos" (janela de edição da malha) ainda sem ação.

## 09/11/2026 — J.3h: texto, níveis, inclinação e nota gravados na planta
- Modelo: `DesenhoPlanta` em `Pavimento.desenhos` (Texto, Nível em planta ou em vista, Inclinação, Nota), salvo no
  arquivo com o pavimento, validado (tipo, pontos, cor #RRGGBB, opacidade 0 a 1) e fora das assinaturas e do hash
  das revisões (é desenho, D-16). Mover, Copiar, Espelhar, Girar, Converter, Apagar e Ctrl+Z valem para eles.
- Aba Desenho › Anotações: Texto (várias linhas), Nível em planta (círculo com quadrantes cheios e a cota), Nível em
  vista (triângulo, haste e chamada, como o bloco dos cortes), Inclinação (seta de dois pontos, texto em cima e
  "i = x%" embaixo, sempre legível) e Nota (caixa com fundo translúcido, cor e opacidade no painel). Vazio no nível =
  cota da planta. Tamanhos em mm de papel; fonte Arial (estilo Standard). Linha de comando: TX, NV, IN, NT.
- Painel Propriedades por tipo (texto, altura, ângulo, estilo do nível, inclinação, largura, cor e opacidade da nota);
  o texto de várias linhas aparece com " | " entre as linhas. Hipóteses em D-46.
- Testes: `tests/test_desenhos_planta.py` (translação e giro de 90° à mão, espelho por x = 5, validação, arquivo,
  assinatura; na planta: criação, textos dos níveis e da inclinação, lado de cima/baixo, caixa da nota no ponto,
  clique, painel, mover, apagar e desfazer). Captura `docs/capturas/J.3h-anotacoes.png`.
- Pendência: aplicar no painel Propriedades limpa a seleção (já acontecia com a laje); malha de eixos (J.3i).

## 09/11/2026 — J.3g: aba Desenho com as formas de construção
- Etapa Modelo › aba Desenho (nova; o limite do ADR-0003 foi a 8 abas por decisão do Eng. Rodrigo, D-45 respondida):
  grupo Linhas (Linha, que saiu do grupo Eixos, Polilinha, Retângulo, Polígono) e grupo Curvas (Círculo, Arco, Elipse).
- `estructo/geometria/formas.py` (sem Qt): retângulo por cantos opostos, polígono regular inscrito (centro e vértice),
  círculo (centro e raio, 72 lados), arco por três pontos (centro pelas mediatrizes; sentido que contém o ponto do
  meio), elipse (centro, ponta do eixo, semi-eixo pelo terceiro clique). Pontos notáveis (centro, quadrantes, vértices
  da elipse, meio do arco) entram nos snaps.
- Planta: as formas viram linhas de construção (somem no zoom, no enquadrar, na troca de pavimento e no fim de outro
  comando), com prévia tracejada até o cursor; a polilinha fecha ao clicar no primeiro vértice; Esc larga a forma em
  andamento. O polígono pergunta o número de lados. Linha de comando: PL, REC, POL, C, ARC, EL.
- Leitura junto ao ponteiro (pedidos de 23h07 e 23h08, já no PR #124): Arial 7 pt (estilo Standard), em cm, empilhada.
- Testes: `tests/test_formas_desenho.py` (oráculos à mão: hexágono de lado r, arco de meia volta por cima e por baixo,
  elipse x²/a² + y²/b² = 1, quadrantes); listas de abas atualizadas (Desenho antes de Ver).
- Pendências: J.3h anotações gravadas (texto, nível, inclinação, nota), J.3i malha de eixos.

## 09/11/2026 — J.3f: Converter elementos
- Botão direito › Converter elementos… e Modelo › Modificar › Converter elementos: janela com a operação e os valores.
  Copiar (matriz em X e Y, distância e número de cópias; distância 0 = sem cópia naquela direção), Mover, Matriz
  polar (centro, itens, ângulo entre eles, girar os elementos), Girar (centro, ângulo, apagar os originais) e
  Reflexão (volta à planta para o eixo do Espelhar). Cada operação é uma ação só (Ctrl+Z). Hipóteses na D-45.
- `comandos.matriz`, `matriz_polar`, `girar` (rotação p' = c + R(φ)(p − c)); títulos novos sem repetir entre as cópias.
- Testes: distância 0 em Y com 3 cópias pedidas = só as 2 em X; grade 2 × 2; polar 4 itens a 90° (posições e ângulos
  à mão); viga girada 90°; janela e execução na planta.

## 09/11/2026 — J.3e: Espelhar e Linha temporária
- Espelhar (botão direito, Modificar › Espelhar, ES/ESP + Enter): dois pontos do eixo de simetria, com a prévia do
  espelho da seleção; depois a pergunta "Apagar os elementos originais?" (Sim, Não, Cancelar; decisão das 22h37).
  Não: cópias espelhadas com títulos novos (como Colar); Sim: os próprios elementos vão para o outro lado.
  `comandos.espelhar`: reflexão Ref = R(2θ)·diag(1, −1); pilar com ângulo 2θ − α e canto fixo trocado (Canto 1↔4,
  2↔3), polígono refletido; viga com os pontos em ordem inversa (o lado do alinhamento pela face segue o espelho).
- Linha (L + Enter, atalho L, Modelo › Desenho › Linha): cliques encadeados desenham linhas de construção, que dão
  snap; somem no zoom e quando outro comando termina; não vão para o modelo. A Laje passa a LA na linha de comando.
- Testes: pilar com canto fixo espelhado por x = 7 (cantos à mão), pilar poligonal por y = x, cópia espelhada de laje
  e viga, eixo nulo recusado, planta (Linha, Espelhar com e sem apagar, cancelar, zoom). Captura
  `docs/capturas/J.3e-espelhar.png`.
- Revisor: rodada 1 reprovada (M1: o engaste da viga espelhada ficava na ponta errada; agora troca início e fim, também
  nas exceções); m: linhas somem também no Enquadrar e na troca de pavimento, sem ruído −0,0 nos eixos ortogonais,
  testes do pilar girado em eixo oblíquo e da face da viga. A Linha ficou no grupo Eixos (limite de grupos da aba).

## 09/11/2026 — J.3d: teclas auxiliares M, A e F; DIST, DX, DY e ANG junto ao ponteiro
- Durante um comando com pontos: M pede dois cliques e o ponto do comando é o meio; A ou F pedem um clique que vira o
  ponto de referência (vale para o próximo ponto: a distância digitada na direção do cursor, o @dx;dy e o ortogonal
  contam dele). Esc larga a tecla auxiliar antes de largar o comando. Fora de comando, M segue abrindo o Mover.
- Linha tracejada do ponto de referência (ou do ponto base; no Colar, do ponto base da cópia) ao cursor, com caixa
  junto ao ponteiro: DIST, DX, DY (unidade da tela) e ANG (graus, 0 a 360 a partir de +x, anti-horário).
- Testes: leitura 3-4-5 e 270° à mão, M na viga ((22;24)+(26;24))/2, F no Mover (referência 10 m + 2 m digitados =
  12 m). Captura `docs/capturas/J.3d-leitura-mover.png`.

## 09/11/2026 — J.3c: laje sem contorno fechado
- Apagar (ou mover) a viga de um lado do contorno deixa a laje só com o título, em vermelho, com h e nível, no mesmo
  lugar (`Laje.ponto_titulo`); a geometria some da planta (sem o X de vazio) e do 3D. Viga ou fechamento de bordo que
  feche o painel em volta do título traz a laje de volta com o contorno do painel (D-44).
- `modelo/contorno_lajes.ajustar_lajes` acrescenta as lajes abertas ou fechadas à diferença do comando (mesma ação,
  um Ctrl+Z); `_executar_dominio` a chama em todo comando do modelo. A validação dá aviso, não erro.
- O título da laje aberta se escolhe pelo clique e anda pelo grip (move o ponto do título); mover e copiar levam o
  ponto do título.
- Testes: cobertura dos lados (lacuna de 10 cm à mão), V1 apagada abre L1, L6 e L4 (centroide (2,25; 2,5) à mão),
  bordo fecha (22,5 m² à mão), V2 apagada junta dois títulos e não fecha, viga nova fecha (4,5 × 5,5 m²), arquivo,
  planta (título vermelho, sem X, clique no título, Ctrl+Z). Captura `docs/capturas/J.3c-laje-sem-contorno.png`.
- Revisor: rodada 1 reprovada (M1: mover a viga com o painel fechado tirava a geometria das lajes; agora abre e fecha
  no mesmo comando; M2: mover só a laje apagava a geometria; agora a laje alterada pelo comando fica como ficou).

## 09/11/2026 — J.3a: grips de vértice e conexão automática da viga
- Pilar ou viga escolhido sozinho mostra grips nos vértices (cantos da seção do pilar na planta; pontos do eixo da
  viga). Arrastar o vértice do pilar o torna poligonal (`LancePilar.poligono`, `contorno_do_pilar`; D-42); o da viga
  move a extremidade ou o vértice. `comandos.mover_vertice` recusa lados cruzados e trecho sem comprimento; Ctrl+Z
  desfaz. Grips sobrepostos na tela: vale o mais perto no modelo.
- O pilar poligonal vai para o 3D, o corte, a numeração (centroide) e o arquivo; a planta escreve a área.
- Viga lançada: a ponta final a até b/2 + 0,20 m do eixo de uma viga a até 30° da perpendicular vai para o eixo dela,
  na direção do último trecho (`geometria/ligacao_vigas.py`; D-43); a barra de estado diz em qual viga ligou.
- Mudança de especificação: `ElementoFisico.secao` do pilar passa a (b, h, polígono) por planta (o polígono entra na
  invalidação); o teste de elementos físicos foi atualizado.
- Testes: trapézio 0,12 m² à mão, laço recusado, prismas do 3D, arquivo, grips na planta; ligação por interseção de
  retas à mão (estica, encurta, paralela, 45°, fora do trecho, a mais perto).

## 09/11/2026 — J.3: lançar lajes (contorno desenhado, aberturas, propriedades)
- Comando Laje: clicar fora de qualquer vazio começa um contorno por cliques (U desfaz o vértice, Esc larga o
  contorno, Enter ou botão direito fecha com 3 vértices ou mais); depois segue como o vazio (J.2e): o título acompanha
  o cursor e o clique dentro cria a laje. Contorno com lados cruzados ou que entra noutra laje (área em comum pelo
  Clipper, `encontros.area_em_comum`; encostar pela viga vale) é recusado.
- Lajes › Criar › Abertura: polígono por cliques, como o bordo; fica hospedada na laje que contém todos os vértices,
  fora de laje é recusada; repete com o botão direito (PLA-50).
- Painel Propriedades: laje (Nome, Tipo, Altura h, Rebaixo) e abertura (Nome, laje hospedeira); alterar é ação do
  modelo (Ctrl+Z) e refaz só a laje no 3D.
- Testes: laje desenhada (área 12 m² à mão), abertura (0,36 m²), propriedades (cotas da laje com rebaixo à mão),
  área em comum (oráculo manual) e laje sobreposta recusada. Captura `docs/capturas/J.3-laje-desenhada.png`.
- Revisor: rodada 1 reprovada (M1: o clique no canto de um vazio escolhia o vazio e impedia começar o contorno ali;
  agora só o clique dentro escolhe); m1 corrigido (abertura usa o critério da validação, inteira dentro sem encostar).
- Fica para depois: furos como anéis da própria laje (hoje a passagem é a abertura), editar o contorno por grips,
  abertura sobre viga, laje não convexa com mensagem própria, trocar de pavimento no comando Laje (m3 do J.2g).

## 09/11/2026 — D-41: corte fora da planta girado 180° (vista verdadeira)
- Escolha do Eng. Rodrigo (21h09, depois das capturas das duas opções): nos cortes com sinal de leitura −1, o desenho
  fora da planta é girado 180° em vez de espelhado; fica igual ao 3D e às setas, sem o alinhamento ponto a ponto com a
  planta. `rebater(..., girar=True)` mede u a partir de b; `secoes_do_pavimento` gira tudo menos o corte local (que
  fica sobre a planta, refletido no lugar); a cota de nível vai sempre para o lado de u crescente (direita da leitura).
- Testes: oráculo manual do ponto girado e da ordem igual ao 3D nos dois sentidos; o teste do corte completo para −y
  (`test_tipos_de_corte_completo_abaixo_e_do_edificio`) passou à especificação nova (x = u − 1 em vez de 11 − u).
- Captura: `docs/capturas/D-41-corte-girado.png`.

## 09/11/2026 — J.1q: corte da planta no 3D (renderizado) e correções do corte (pedidos das 20h53–20h54)
- J.1q (PLA-10): `cena3d.RegiaoCorte` (região convexa de planos) e `regiao_do_corte_da_planta` (plano do corte por a
  mantendo o lado da profundidade, laterais em a e b e, com profundidade, o fundo da caixa de escopo);
  `Cena3D.ver_corte` liga a região e põe a câmera ortogonal de frente para o plano, enquadrando o trecho e as cotas do
  que fica dentro (respeitando o modo do 3D). Botão direito no corte: "Mostrar no 3D" (usa o 3D do modelador; sem ele,
  abre uma janela 3D). Menu Corte do 3D ganhou "Corte da planta" (mostra a letra; desmarcar tira; plano e caixa
  trocam). Renderizado = esse corte no 3D, hipótese D-40.
- Pedido das 20h53: no corte, a viga secciona a laje pela face (`corte_rebatido._tirar_faixas`): o trecho da laje na
  largura cortada de uma viga cujas cotas cruzam as da laje sai; a ponta junto da face não leva interrupção. O teste
  `test_laje_so_junto_da_viga_com_interrupcao` foi refeito para a especificação nova (oráculo manual recalculado).
- Pedido das 20h54: o triângulo do símbolo de corte fica na ponta de fora e a letra entre a linha e o triângulo (as
  medidas do bloco contam do lado de dentro do trecho cheio).
- Resposta das 20h53: os textos do corte (letras, título e nível) giram com o corte. `sinal_de_leitura` passou à regra
  dos títulos das vigas (direção de leitura com ângulo em (−90°, 90°]); só muda nos cortes inclinados mais verticais.
- Testes novos: região e câmera do corte (oráculo manual), menu e janela 3D, laje recortada pela viga, sinal de
  leitura, triângulo na ponta e textos girados. Capturas: `J.1q-planta_corte_3d.png`, `J.1p-planta_corte_simbolo.png`,
  `J.1p-planta_corte_nivel.png`.
- Revisão: 1 M (D-41, vista espelhada nos cortes com sinal de leitura −1, vem do PR #117) depende de escolha do Eng.
  Rodrigo; menores conferidos (a escala ortogonal é a altura inteira, o VTK recebe a metade).
- Pendências: geração do corte do edifício inteiro (entra com as folhas); D-40 e D-41 abertas.

## 09/11/2026 — Símbolos de corte e de nível do Eng. Rodrigo (blocos DXF 1:75)
- Pedido de 20h40/20h41: usar os blocos enviados (símbolo de corte `_CORTEA` e nível da laje em corte), desenhados em
  cm na escala 1:75, ajustados à escala da vista. Medidas convertidas para mm de papel (cm × 10 / 75) em
  `SIMBOLO_CORTE_MM` e `SIMBOLO_NIVEL_MM` (`estructo_ui/planta/vista.py`); a planta converte pela escala da vista.
- Corte: em cada ponta, trecho cheio de 8,1 mm, triângulo cheio de 2,7 × 2,7 mm apontando para a vista e a letra
  (2,7 mm) entre o triângulo e a ponta. Nível: triângulo vazado 2 × 2 mm com a ponta no topo da laje, haste de 1 mm,
  chamada de 9 mm e o texto "N: +3,00m" (1,8 mm) alinhado à esquerda na haste.
- Os blocos (DXF) não entram no repositório: só as medidas, documentadas no código.
- Capturas `docs/capturas/J.1p-planta_corte_simbolo.png` e `J.1p-planta_corte_nivel.png`.

## 09/11/2026 — Corte de pé no sentido de leitura, lajes em vista e setas da linha de corte (respostas de 20h22)
- `corte_rebatido.sinal_de_leitura`: a seção fica de pé como os textos da planta (linha mais horizontal: o de cima é
  +y; mais vertical: lê-se de baixo para cima, o de cima é −x), qualquer que seja a ordem dos cliques. `rebater`,
  `secoes_rebatidas` e `fora_da_planta` recebem o sinal; o afastamento da planta conta o lado que volta para ela (o
  topo ou a base) e reserva o título, que fica sempre embaixo do desenho.
- D-39 respondida: trecho de 0,60 m mantido; lajes dentro da caixa de escopo entram na vista além do plano.
- Linha de corte: triângulo cheio em cada ponta, apontando para o lado da vista (no lugar do traço), como no esboço.
- Revisão: furos e aberturas da laje separam os trechos da vista. Pendentes: textos do corte (título, letras, cota)
  seguem horizontais num corte vertical ou inclinado; forma da seta a confirmar com o Eng. Rodrigo.
- Testes com oráculo manual `test_corte_de_pe_no_sentido_de_leitura` e `test_laje_com_furo_atravessando_a_vista`. Captura `docs/capturas/J.1p-corte-vista.png`
  refeita (corte traçado da direita para a esquerda, agora de pé).

## 09/11/2026 — J.1p: vista além do plano e cota do nível no corte do pavimento
- Pedidos do Eng. Rodrigo (20h02, com exemplo de corte do TQS): segmentar os pilares da vista além do plano e mostrar
  a cota do nível da laje.
- `corte_rebatido.vista_alem_do_plano`: vigas do pavimento e pilares que tocam a faixa entre o plano e a profundidade,
  projetados no plano (trecho em u pela interseção da base com a faixa, Clipper). O pilar fica entre o fundo da viga
  mais baixa − 0,60 m e o nível + 0,60 m, com interrupção onde continua (hipótese D-39); lances de mesma seção viram
  um trecho só (pilar que nasce sobre viga também entra; pré-filtro em planta). `niveis_das_lajes`: níveis distintos
  do topo das lajes cortadas. Pendente (revisão): lajes além do plano em vista, a confirmar com a D-39.
- Planta: no corte "completo" com profundidade, os elementos em vista vão em contorno fino sob a seção cheia; a cota do
  nível (linha tracejada, triângulo, "+3,00 m") fica na ponta da direita; o afastamento da planta conta a vista.
- Renderizado e plano no 3D ficam no J.1q.
- Testes: `tests/test_corte_rebatido.py` (oráculo manual, 3) e `tests/test_cortes_edicao.py` (1). Captura
  `docs/capturas/J.1p-corte-vista.png`.

## 09/11/2026 — J.1h: corte da planta, escolher, apagar e editar pelos grips
- O clique na linha, na letra, na seção ou na caixa de escopo escolhe o corte (`_ident_do_item`); o corte escolhido
  fica na cor da seleção e o inspector mostra "Corte A".
- Delete com cortes escolhidos: saem numa ação só (pavimento e edifício juntos), Ctrl+Z desfaz; elementos do modelo
  escolhidos junto ficam para um segundo Delete (a pilha do modelo é outra, MOD-21).
- Grips do corte escolhido: pontas (com os snaps) e o meio do lado de trás da caixa de escopo (profundidade). Passando
  a profundidade para o outro lado do alinhamento, as pontas trocam e a vista vira, como no desenho do corte.
- O resto do antigo J.1h (vista além do plano, renderizado, plano no 3D) virou o item J.1p.
- Revisão: o redesenho mantém o corte escolhido; Mover e Copiar levam só os elementos (no menu de um corte, só Apagar); a caixa de escopo não vai a profundidade zero pelo grip. Pendências: aviso quando a ponta é arrastada sobre a outra; menu de um corte mais enxuto.
- Testes `tests/test_cortes_edicao.py` (4). Captura `docs/capturas/J.1h-corte-grips.png`.

## 09/11/2026 — J.2c: apoios de viga definidos pelo usuário (resposta à D-30)
- Comando Apoios (aba da viga › Apoios; repete com botão direito/Enter): os encontros de vigas sem pilar ficam
  marcados com um círculo; o clique perto de um abre "Va apoia em Vb" / "Vb apoia em Va". A escolha grava em
  `Viga.apoios` (entra na apoiada, sai da outra; uma ação só, desfaz com Ctrl+Z).
- `planta.ponto_de_encontro`, `encontros_de_vigas` (L, T, X); `apoios_da_viga` usa a escolha entre duas vigas em
  qualquer encontro e a proposta pela geometria (T) só onde não há escolha; o acabamento dos encontros (PLA-48) dá o
  canto à viga que recebe (no T invertido, a que chega atravessa a outra).
- O modelo analítico (Fase K) vai ler `Viga.apoios`; até lá a escolha aparece no símbolo e no desenho.
- Testes `tests/test_apoios_vigas.py` (L, T, X, escolha e inversão, comando na planta, Ctrl+Z). Captura
  `docs/capturas/J.2c-apoios.png`.
- Revisão: os encontros ficam guardados na vista até o próximo redesenho (a prévia rodava a cada movimento do
  cursor) e `encontros_de_vigas` ganhou pré-filtro por caixa; apoio mútuo entre vigas (arquivo ou inspetor) gera
  aviso na validação.
- Pendências: (1) polilinha com mais de um encontro com a mesma viga mostra o símbolo só no primeiro, enquanto o
  acabamento usa a escolha em todos; (2) viga copiada sem a viga em que se apoia mantém o apoio na original, a
  tratar quando o modelo analítico (Fase K) ler `Viga.apoios`.

## 09/11/2026 — Linha do encontro de vigas, nome das seções e repetir comando (PLA-49, D-38, PLA-50)
- PLA-49: `planta.arestas_visiveis` tira de cada viga o trecho de aresta que coincide com a aresta de outra viga de
  mesmo fundo (a menos de 1 mm): no L e no T a linha entre as vigas some; com fundo diferente (altura ou desnível)
  fica. A planta desenha as arestas num filho do item da viga (o item só preenche; selecionado, contorno inteiro).
- D-38 respondida: seções novas "P01 20x40" / "V01 19x55" (próximo número do tipo); a janela de inserção abre só
  quando o tipo não tem seção no catálogo (laje: sem h usado na sessão); a barra começa na primeira seção do tipo.
- PLA-50: sem comando em curso, o botão direito na planta (fora de seleção) ou o Enter repetem o último comando
  (lançamentos, fechamento de bordo, mover, copiar).
- Testes: `test_planta` (L com fundo igual e diferente), `test_insercao` (nome, janela só sem seção, repetir);
  `test_vista_planta` (cor do contorno no filho). Captura `docs/capturas/PLA-49-encontro.png`.
- Revisor: aprovado; corrigidos m1 (seção do tipo pelo padrão "P01…"/"P 30x30", "Parede…" não conta) e m3 (aviso
  "Nenhum comando para repetir"). Fica: repetir Mover/Copiar sem seleção cai no aviso de selecionar; a regra da
  linha olha só o fundo (topos diferentes com o mesmo fundo perdem a linha, como pedido).

## 09/11/2026 — Canto em L de vigas fechado no 3D (PLA-48, complemento)
- `encontros.fechar_cantos`, antes do recorte do J.1n: quando a ponta de uma viga cai dentro da outra e vice-versa
  (L, não T), cada uma avança até a face de fora da outra; o recorte por prioridade decide quem fica com o canto.
  Trechos da mesma viga: o primeiro avança e o seguinte perde a parte coberta. Continuação reta não avança. Só
  desenho (ADR-0006): seleção pelo elemento, sólidos e modelo analítico iguais.
- Teste com cálculo manual (L, polilinha, T) em `tests/test_encontros.py`. Revisor: aprovado; corrigidos m1 (pares
  pela grade em planta), m2 (trecho curto, com lado maior menor que o dobro do menor, fica sem ponta: o prisma não
  guarda a largura) e m3 (sufixo "^k" nos pedaços do recorte da polilinha, sem colidir com o "~k").

## 09/11/2026 — J.2g: janela de inserção, seção no catálogo e prévia no 3D (MOD-17)
- Janela de inserção (`estructo_ui/janelas/insercao.py`): Pilar, Viga e Laje abrem a janela com a seção (do
  catálogo ou "Pelas dimensões"), b e h, ângulo e inserção do pilar; DFS, referência, carga e captura da viga; h e
  carga da laje. Os valores ficam lembrados por tipo; OK passa para a barra de opções, Cancelar encerra o comando.
- Barra de opções: campos b e h (a seção do catálogo é opcional: escolher uma preenche b e h; digitar b e h escolhe
  a seção igual, se houver); botões "Inserção (F2)", "Girar 90° (F4)" e "Alinhamento (F2)".
- `estructo/modelo/catalogo_secoes.py`: a seção b × h do lançamento entra no catálogo de Seções sem duplicar (igual a
  menos de 0,1 mm), fora do Ctrl+Z do modelo (MOD-21). Hipóteses em D-38 (laje ainda fora do catálogo).
- Prévia fantasma no 3D (`estructo/geometria/previa.py`): os prismas do elemento provisório pelas mesmas funções
  do modelo, num lote laranja translúcido e sem escolha pelo clique (`RendererVTK.definir_previa`); a planta avisa
  `previaMudou` quando o elemento em lançamento muda; F2/F4 atualizam a prévia.
- Testes: `tests/test_insercao.py` (catálogo sem duplicar, prévia da viga e do pilar com cotas à mão, seção digitada
  no catálogo uma vez, janela e botões F2/F4, prévia na vista 3D). `test_contexto` atualizado (campos b e h).
  Captura `docs/capturas/J.2g-insercao.png`.
- Revisor: aprovado. Corrigidos m1 (a prévia sai do desenho da escolha pelo clique no 3D), m2 (a prévia recebe o
  corte), m3 (troca de pavimento larga o vazio escolhido), m4 (a seção entra no catálogo só depois do lançamento
  aceito) e m5 (OK da janela recusa campo vazio ou inválido). Fica: escolher a seção na barra só muda a prévia no
  próximo movimento do cursor.

## 09/11/2026 — Acabamento dos encontros de vigas na planta (PLA-48)
- Pedido do Eng. Rodrigo (18h50, captura de um canto em L sem pilar): `planta.acabamento_dos_encontros` monta o
  contorno desenhado das vigas. No L (ponta com ponta) e nos vértices da polilinha cada trecho se estica até a face
  de fora do trecho que chega (continuação reta não estica); os trechos da mesma viga viram um contorno só; a viga
  de prioridade menor perde a parte coberta pela outra (T: a que chega para na face da que segue; L: ganha a que
  contém a outra em altura, depois a primeira nos IDs, como o 3D do J.1n); a seção dos pilares corta as vigas.
  União e diferença pelo Clipper (pyclipper, já no projeto). Só desenho: sólidos, eixo, vazios e modelo analítico
  não mudam.
- Testes com cálculo manual: L sem pilar, T, U, continuação reta, L com pilar. `test_planta` (V1 entre as faces dos
  pilares, U num contorno) e o snap do `test_vista_planta` (zoom maior: há cantos novos a 7,5 cm do ponto do P6)
  atualizados pela mudança pedida. Captura `docs/capturas/encontro-vigas.png` (P1 apagado, canto V1/V4).
- Revisor: aprovado. Corrigidos m1 (pilar que nasce não corta a viga, como no 3D), m2 (posição por dicionário e
  pré-filtro por caixa; antes ~1 s com 420 vigas) e m6 (comentário da `Figura`).
- Pendências: ângulo agudo na polilinha deixa entalhe no canto de fora
  (o trecho só estica ao longo do eixo); vigas colineares sobrepostas (modelo duvidoso) apagam o trecho comum;
  viga toda coberta por pilar volta sem recorte; alturas que não se contêm seguem sobrepostas (intencional).

## 09/11/2026 — J.2f: fechamento de bordo (PLA-27)
- Elemento novo `FechamentoBordo` (nome B1…, pontos, revisão, exceções do H.3) na lista `bordos` do pavimento: entra
  no arquivo (tabela de objetos, tipo "Bordo"; sem mudança de esquema), nos comandos (criar, alterar, mover, copiar,
  apagar, desfazer), no pavimento-tipo e na validação de IDs e revisões.
- Planta: linha tracejada vermelha; faixa de 2 cm só para clique e seleção. Entra no arranjo dos painéis como o eixo de
  uma viga (`planta.vazios`, `vigas_do_painel`): um balanço fechado por bordo vira vazio e aceita laje (J.2e).
- Comando Lajes › Criar › Fechamento de bordo: cliques como na viga (Enter ou botão direito conclui, U, Esc).
- Testes: painel em U fechado pelo bordo (área 12 m² à mão), lançar, salvar e abrir, apagar e desfazer. Captura
  `docs/capturas/J.2f-bordo.png`. Ícone novo `bordo.svg`.
- Revisor: reprovado na rodada 1 (M1 laje no painel do bordo recusada pela validação; M2 template levava os bordos),
  aprovado na 2: o bordo vale como lado do contorno da laje, entra no índice de elementos e o template o limpa; teste
  de ponta a ponta (U de vigas + bordo + laje). Suíte 1150 verde.
- Fica para depois: o bordo no modelo analítico (borda livre da laje) e no 3D.

## 09/11/2026 — J.2e: laje pelo vazio (PLA-27)
- Comando Laje liga o lançamento na planta: clique no vazio (painel fechado por vigas, com o X) o marca; Enter ou
  botão direito confirma; o "h=" segue o cursor com uma cruz e o clique dentro do contorno cria a laje com o h da
  barra, o título nesse ponto (`deslocamento_titulo` a partir do centroide) e as vigas do contorno
  (`planta.vigas_do_painel`). Fora do contorno o clique não faz nada. Esc volta um passo (título → vazio → nada →
  sai). Sem h na barra, recusa com aviso. Ação do modelo (Ctrl+Z); o título é a laje (selecionar e Delete apaga).
- Testes: `test_vigas_do_painel` (oráculo à mão) e `test_laje_pelo_clique_no_vazio`. Captura
  `docs/capturas/J.2e-laje-vazio.png`. Revisor: aprovado; m1 (tolerância do nó), m3 (sem h mantém o vazio) corrigidos,
  m2 (anel solto ou abertura no painel) anotado no D-37.

## 09/11/2026 — J.2d: mover, copiar com ponto base e colar (PLA-16, PLA-41)
- Mover: F4, M+Enter (linha de comando) ou o menu do botão direito, com seleção; ponto base e destino na planta,
  com snaps, ortogonal, sistema local e valor digitado; a seleção acompanha o cursor (prévia tracejada); `cm.mover`
  numa ação do modelo. No lançamento do pilar o F4 continua girando 90°.
- Copiar (Ctrl+Shift+C): pede o ponto base (clique ou x;y digitado). Colar (Ctrl+V): a cópia acompanha o cursor e o
  clique fixa onde fica o ponto base; x;y digitado cola na coordenada. `cm.copiar` com os próximos títulos livres;
  as cópias ficam selecionadas. Hipóteses em D-37. Revisor: aprovado; m1 (Esc no Mover limpa a prévia) e m2 (aviso
  de outro edifício) corrigidos, m3 (apoios da viga copiada) anotado no D-37.
- Linha de comando ligada (abreviaturas M, CO, COL, P, V, L, ou o nome do comando + Enter); uma letra digitada na
  planta sem comando vai para ela. Atalhos F4, Ctrl+Shift+C e Ctrl+V só nas vistas centrais (não roubam a tecla de
  campos e tabelas).
- Testes em `tests/test_lancamento.py` (mover e desfazer, F4 no lançamento, copiar com base digitada, colar por
  clique e por coordenada, títulos, letra para a linha de comando); teste do J.1k com o Mover ligado.
  Captura `docs/capturas/J.2d-colar.png`.

## 09/11/2026 — J.2: lançar pilar e viga com cliques (PLA-39, PLA-46)
- Comandos Pilar e Viga (ribbon e busca) ligam o lançamento na planta (`VistaPlanta.iniciar_lancamento`), com as
  opções da barra de opções; o elemento é criado numa ação do modelo (Ctrl+Z) e o comando continua até o Esc.
- Pilar: um por clique no ponto (snaps valem), com prévia tracejada da seção no cursor; F2 passa ao próximo ponto de
  inserção (Centro, Canto 1…4), F4 gira 90° anti-horário.
- Viga: cada clique é um vértice; botão direito ou Enter concluem (dois pontos, reta; mais, uma viga poligonal só);
  U tira o último vértice; Esc larga os pontos e, de novo, sai. F2 cicla a referência (eixo, faces).
- Captura magnética (PLA-46): opção "Captura no pilar" na barra da viga (Vértice, Meio da face, Desligada); até
  14 px do cursor cola no vértice ou no meio da face do pilar do pavimento ativo, antes dos outros snaps
  (`planta.captura_no_pilar`, marcador quadrado ou triângulo). Hipóteses em D-36.
- Testes `tests/test_lancamento.py` (oráculo da captura à mão, pilar com F2/F4 e prévia, viga poligonal, U, Enter,
  botão direito, Esc). Captura `docs/capturas/J.2-lancar-viga.png`.
- Fica para o J.2g: janela de inserção (MOD-17), prévia no 3D.

## 09/11/2026 — J.1l: agrupar botões (PLA-40)
- Barra da vista 3D: de 12 botões para 7. Isométrica e Enquadrar ficam; a projeção é um botão só que mostra a atual
  (Perspectiva ou Ortogonal) e alterna ao clicar; Visibilidade ▾ (Ocultar, Isolar, Mostrar tudo, Transparência, Cor);
  Estilos; Corte ▾ (Plano de corte, Caixa de corte, exclusivos como antes; o botão mostra "Corte: plano" ou
  "Corte: caixa" quando ligado, achado m1 do revisor); Janela própria.
- Rodapé da planta: Grade e Hachuras no grupo Exibir ▾ (itens marcáveis). A barra de cima (Selecionar, Medir,
  Corte ▾) e o ribbon (painéis com botões grandes) já estavam agrupados; sem mudança.
- Testes: `test_barra_agrupada` (3D), rodapé da planta e rótulo da projeção. Capturas `docs/capturas/J.1l-*.png`.

## 09/11/2026 — J.1o: renumerar pelo CG (PLA-45)
- `estructo/modelo/numeracao.py`: pilares (edifício inteiro, um título por pilar), lajes e vigas (pavimento atual)
  renumerados pelo CG, de 1 a N com o padrão de títulos do projeto, numa ação do modelo (desfaz). Pilares e lajes da
  esquerda para a direita e de cima para baixo; vigas horizontais de cima para baixo e da esquerda para a direita,
  depois verticais da esquerda para a direita e de baixo para cima. Nunca repete número. Hipóteses em D-35.
- Ribbon: Modelo › Renumerar abre o menu (pilares, vigas do pavimento, lajes do pavimento); Pilares › Renumerar
  pilares renumera direto.
- Testes `tests/test_numeracao.py` (malha montada à mão, tolerância de linha, CG da polilinha em L, unicidade e
  desfazer, menu da janela).
- Ponto fixo (PLA-47, pedido das 17h51): a bandeira virou um triângulo retângulo vermelho cheio no canto, com os
  catetos de 4 mm de papel sobre as arestas do pilar (`vista._triangulo_do_canto`); teste do J.1k estendido.
- Revisor: aprovado; m1 (escopo da unicidade por pavimento) registrado em D-35.
- Pendência: fundações (quando existirem) e a opção de outras regras (pela ordem de lançamento etc.).

## 09/11/2026 — J.1k: menu do botão direito e ponto fixo do pilar (PLA-38, PLA-42)
- Botão direito na planta, sem comando: sobre um elemento fora da seleção, seleciona só ele; com seleção, abre o menu
  Propriedades, Mover (F4) e Copiar (Ctrl+Shift+C) desligados até o J.2d, Apagar, Copiar propriedades e Aplicar
  propriedades; num canto de pilar (até 8 px), Ponto fixo neste vértice; pilar com canto fixo, Tirar ponto fixo.
  Com comando ativo o botão direito fica para a confirmação (J.2e).
- Copiar/Aplicar propriedades (`comandos.aplicar_propriedades`): leva tudo menos identidade, posição e geometria em
  planta, ligações e desenho (`FORA_DA_COPIA`); do pilar vai a seção das plantas em comum. Só entre elementos do
  mesmo tipo (tipos diferentes: recusado), numa ação do modelo.
- Ponto fixo (`comandos.fixar_canto_pilar`): o canto vira o ponto de inserção e x;y passam a ser a posição dele, com
  a seção da planta ativa; o pilar não se move e, daí em diante, mudar seção ou ângulo deixa esse canto parado. Um
  só por pilar (é o ponto de inserção). A planta marca o canto com uma bandeira vermelha.
- Testes: `test_aplicar_propriedades_entre_pilares_e_recusa_tipo_diferente`,
  `test_ponto_fixo_mantem_o_pilar_e_o_canto_parado` (oráculo manual, também girado 90°),
  `test_botao_direito_menu_propriedades_e_ponto_fixo`. Captura `docs/capturas/J.1k-ponto-fixo.png`.
- Pendências: menu do botão direito no 3D (lá o botão direito é o pan); com seções diferentes por planta, fixar o
  canto pela seção da planta ativa desloca a seção das outras plantas (o ponto de inserção é um só).

## 09/11/2026 — J.1j: grip em todos os títulos e linha de chamada (PLA-37)
- Pilar e laje ganharam `deslocamento_titulo` (como a viga desde o J.1g), com a mesma validação
  (`problemas_do_titulo`) e lidos do arquivo como par. O grip aparece no título do único pilar, viga ou laje
  selecionado (`elemento_do_grip`); arrastar grava o deslocamento (desfazer), Ctrl + clique volta ao automático.
  Fundações entram quando existirem (TIPOS_COM_GRIP).
- Linha de chamada (`planta.linha_de_chamada`): título movido pelo grip, fora do elemento e a mais de 5 mm de papel
  (DISTANCIA_CHAMADA_MM na escala da vista) do contorno ganha uma linha até o ponto mais perto do contorno, com seta
  cheia de 1,5 mm ali. Hipóteses em D-34 (5 mm; título do pilar igual em todas as plantas). Revisão M1: o título
  da laje ficava na assinatura das fôrmas (obrigava o global); agora sai, como o da viga e do pilar.
- Testes: `test_linha_de_chamada_do_titulo_movido` (oráculo manual: face a 1,00 m, canto a 0,5 m),
  `test_deslocamento_do_titulo_do_pilar_e_da_laje`, `test_grip_no_titulo_do_pilar_e_da_laje_com_linha_de_chamada`,
  `test_deslocamento_do_titulo_invalido_no_pilar_e_na_laje`. Captura `docs/capturas/J.1j-linha-de-chamada.png`.
- Pendência: a linha só se refaz ao soltar o grip (durante o arrasto ela fica onde estava).

## 09/11/2026 — J.1n: encontros sem sobreposição no 3D, aba do tipo, barra do 3D (VIS-09, PLA-43, PLA-44)
- VIS-09 (17h21): a vista 3D recorta os encontros em planta (`estructo/geometria/encontros.py`): o prisma perde a
  parte coberta por outro de prioridade maior cuja faixa de cotas contém a dele (pilar > viga > laje; entre vigas,
  a mais alta, e com a mesma faixa a primeira pelo ID). A `Cena3D` guarda os sólidos do ADR-0006 em
  `por_elemento` (caixa, enquadrar, seleção) e manda ao renderer os recortados (`exibidos`), refazendo só os que
  mudaram, inclusive os vizinhos de um elemento editado. Os sólidos do modelo não mudam (ADR-0006 vale para
  números); o recorte é só da vista. Encontros em que nenhuma faixa contém a outra (viga invertida acima do pilar)
  ficam sobrepostos até o kernel do G03; idem pilar com desnível de topo abaixo do topo da viga. A edição refaz só o
  elemento e os vizinhos (revisão m1: o edifício inteiro custava ~1,5 s com 23 mil prismas).
- Dependência nova: pyclipper 1.3.0.post6 (MIT; Clipper, Boost Software License), para a diferença de polígonos.
  Registrada em `requirements.txt` e em `docs/inventario/LICENCAS.md`.
- PLA-43 (17h25): selecionar pilar, viga ou laje (planta, 3D ou árvore) deixa ativa a aba Pilares, Vigas ou Lajes;
  a Modificar | <tipo> continua no ribbon. Mudança de especificação pedida pelo Eng. Rodrigo: os testes que
  esperavam a aba contextual à frente (D.2R) passaram a esperar a aba do tipo.
- PLA-44 (17h27): Topo, Frente, Trás, Esquerda e Direita saíram da barra do 3D (o eixo de orientação faz isso);
  a Isométrica fica.
- Testes: `tests/test_encontros.py` (áreas por cálculo manual), `test_selecionar_elemento_ativa_a_aba_do_tipo`,
  `test_barra_3d_sem_botoes_das_vistas_do_eixo`. Captura `docs/capturas/J.1n-encontros-3d.png`.
- Pendência: a junta entre lances do mesmo pilar ainda desenha a aresta horizontal.

## 09/11/2026 — J.1m: órbita do 3D com Z vertical (VIS-08)
- Pedido do Eng. Rodrigo (17h19): ao girar, o prédio inclinava. Causa: o estilo trackball do VTK gira em torno de
  eixos da tela e acumula rolagem. A rotação (botão esquerdo, e Shift + botão do meio) passou a ser a órbita
  "turntable": azimute em torno do eixo Z que passa pelo alvo, elevação no plano vertical limitada a ±89°, "para
  cima" sempre (0;0;1). Mesma taxa do trackball (200° por largura da vista); pan, zoom e clique não mudam.
- Da vista de Topo (Z na direção da câmera) o rumo sai do "para cima" da tela, sem pulo.
- Testes `test_orbita_*` em `tests/test_vista3d_widget.py` com cálculo manual (90° de azimute leva (10;0;0) a
  (0;10;0); 30° de elevação dão (0;8,660;5); sem rolagem acumulada; limite de 89°).
- Pendência: girar em torno do ponto sob o cursor ou da seleção (sugestão; hoje gira em torno do alvo).

## 09/11/2026 — J.1i: Selecionar e caixa de seleção (PLA-36)
- Botão **Selecionar** na barra da planta, ligado sempre que não há comando; ligar Medir ou Corte o desliga; Esc
  larga o ponto pendente, depois sai do comando e volta ao Selecionar; já no Selecionar, Esc limpa a seleção.
- Caixa de seleção: pressionar no vazio e arrastar. Da esquerda para a direita (linha cheia) pega os elementos do
  pavimento ativo com a forma 100 % dentro; da direita para a esquerda (tracejada) pega os que a caixa cruza; Ctrl
  soma à seleção; clique no vazio sem arrastar limpa. A seleção vai à árvore, ao inspector e às vistas 3D.
- Edição conjunta: vários do mesmo tipo aparecem juntos no inspector ("2 × Viga") e a alteração vale para todos;
  tipos diferentes não editam (já era assim no inspector; agora a caixa chega lá).
- Testes: Selecionar × Medir × Corte × Esc; janela em volta do P1 pega só o P1; cruzamento pega P1, V1 e V4; tipos
  diferentes sem edição; V1 e V3 juntas com h alterado nas duas e desfeito; Ctrl soma; clique no vazio e Esc limpam.
  Captura `docs/capturas/J.1i-caixa-selecao.png`.

## 09/11/2026 — Pilar sólido, painel recolhido, título da viga vertical e Delete (PLA-30 a PLA-33)
- PLA-30: a seção do pilar tem fundo opaco (a cor do fundo da vista; selecionado, a cor da seleção já misturada com o
  fundo), acima das vigas e dos eixos: as linhas das vigas não aparecem dentro dela. O teste antigo que esperava o
  pilar "continua" e "nasce" sem preenchimento passou a esperar o fundo sólido (mudança de especificação pedida).
- PLA-31: ao entrar no modelador o painel Edifícios vira uma faixa de 28 px com Expandir e Fechar; Recolher na barra
  do painel; ao sair do modelador volta inteiro.
- Testes: z e preenchimento opaco do pilar (também selecionado); faixa ao abrir o modelador, Expandir, volta no Início.
- PLA-32 (16h58): o título da viga vai para o início de leitura: na horizontal a ponta da esquerda; na vertical, com o
  texto lido de baixo para cima, a ponta de baixo (antes ficava na de cima, onde o lançamento começa). O oráculo do
  teste da vertical mudou por decisão do Eng. Rodrigo nesta data, não para o código passar: (0; 0,15) e (−0,10; 0,15)
  no lugar de (0; 4,85) e (−0,10; 4,85).
- Revisor M1: a faixa usada para levar o título até a face saía da ponta do lançamento (`inicio_da_viga`), e o título
  da ponta de leitura; numa viga em L vertical o título ficava sobre o eixo. Agora as duas usam `ponta_do_titulo`
  (teste: viga em L (20;0)→(20;5)→(23;5), b = 20 cm → título em (19,90; 0,15)). B1: fechar pela faixa e reabrir traz
  o painel inteiro.
- PLA-33 (17h01): Delete apaga os elementos selecionados (`JanelaPrincipal.apagar_selecao`, `comandos.apagar` com
  propagação), pela tecla na planta e pelo atalho das vistas centrais; Ctrl+Z traz de volta. Teste: V1 com a tecla,
  desfazer, L3 apagada, nada selecionado não muda nada.

## 09/11/2026 — J.1c: ajustes dos cortes e do nível da laje (PLA-26, PLA-28, PLA-29)
- Pedido do Eng. Rodrigo com captura: no corte rebatido junto das vigas fica só a seção (viga, trecho de laje e
  interrupção); a linha traço-ponto, as marcas e as letras saem. Os cortes do pavimento inteiro e do edifício
  continuam com linha, letra e caixa de escopo.
- PLA-28: o corte do pavimento inteiro deixou de ser desenhado como elevação solta abaixo da planta; agora é a
  seção rebatida transladada na normal da linha de corte (`corte_rebatido.fora_da_planta`), para o lado oposto ao da
  vista e além da planta: paralelo à linha e alinhado ponto a ponto com ela, também em corte inclinado (D-33).
- PLA-29: o símbolo de nível da laje (círculo com cruz e linha) fica centrado sob o título.
- Revisor M1: a caixa ocupada pelo corte completo saía só do título (retângulo nulo some no `united` do Qt); agora
  sai do polígono de todos os cantos, e o teste confere a seção inteira na caixa e dois cortes empilhados sem sobrepor.
- Registrado o pedido PLA-27 (lançar laje pelo vazio e fechamento de bordo) como J.2e e J.2f.
- Testes: o corte local tem seções e nenhuma linha ou título; oráculo à mão do afastamento (D = 6 m no exemplo) e
  do corte a 45° (deslocamento só na normal); na janela, a seção alinhada (x = 11 − u) e além da planta; a cruz do
  nível no x do ponto do rótulo.

## 09/11/2026 — J.1c: cortes na planta (PLA-10 e PLA-22 a PLA-25)
- Botão **Corte** na barra da planta (exclusivo com Medir): duas pontas com os snaps ou digitadas; Esc larga a ponta
  pendente e, de novo, sai do comando. O corte ganha a próxima letra livre do pavimento (A, B, …, Z, AA…) e entra pelo
  comando de alteração (desfazer e refazer).
- Modelo: `CortePlanta(titulo, a, b)` em `Pavimento.cortes`, gravado no arquivo e validado (título vazio ou repetido,
  coordenada inválida, pontas iguais). Campo de desenho: fora das assinaturas do processamento e do hash das revisões
  (`CAMPOS_DE_DESENHO`).
- Cálculo (`estructo/corte_rebatido.py`, sem Qt): os elementos são prismas retos (ADR-0006), então a seção por um plano
  vertical é exata, um retângulo [u0, u1] × [z0, z1] por trecho do alinhamento dentro da base (com furos); o ponto
  (u, z) vai para a + u·d + (z − cota)·n, rebatido em torno da linha de corte (acima do nível à esquerda de a → b).
  Não usa `geometria.secao_corte` porque aquele parte da malha do 3D (`estructo_ui`) e do plano infinito; aqui o
  corte é o segmento indicado. Vigas e lajes do pavimento, ocorrência 1.
- Desenho: seções cheias em cinza com contorno, linha traço-ponto entre as pontas com as marcas perpendiculares e a
  letra em cada ponta (4,0 mm no papel, segue a escala da vista).
- Testes: oráculos à mão dos trechos dentro (quadrado, furo, L), do rebatimento, da seção da V1 do exemplo
  (u 0,925–1,075, z 2,50–3,00) e das lajes (0,12 m), gravação, validação, assinaturas, e na janela: letras A e B,
  Medir × Corte, pontas iguais, Esc, desfazer e refazer. Captura `docs/capturas/J.1c-corte-rebatido.png`.
- Revisor: aprovado na primeira rodada. Nota (B1): o corte entra na pilha de desfazer como alteração de desenho
  (`AlterarValor`), não como comando do domínio, então não aparece no histórico de diferenças do arquivo; coerente
  com D-16 (desenho fora das revisões).
- Pedidos seguintes do mesmo dia (PLA-22 a PLA-25), no mesmo item: três tipos no menu do botão Corte.
  - Junto das vigas (padrão, sobre a planta): a laje só 0,50 m além das faces das vigas, com o símbolo de
    interrupção (D-33).
  - Pavimento inteiro: a seção toda, em verdadeira grandeza, desenhada abaixo da planta (sem sobrepor linhas e
    letras) com o título "CORTE A-A"; a vista e o enquadrar incluem o corte.
  - Edifício: só a linha e a letra, gravado no edifício (`Edificio.cortes`) e mostrado em todas as plantas; a posição
    define o corte do edifício na geração dos desenhos.
  - Os dois últimos pedem um terceiro clique: profundidade da vista e lado (caixa de escopo tracejada;
    `CortePlanta.profundidade`). Letras únicas entre os cortes do edifício e os das plantas.
- Testes novos: oráculos à mão do recorte da laje (0,50 e 0,40 m, laje curta, vigas próximas, sem viga), da elevação,
  e na janela os três tipos, a caixa de escopo, o sentido invertido pelo terceiro clique e o corte do edifício em
  outra planta.
- Pendências (J.1h): editar e apagar pela seleção (hoje só Ctrl+Z), grips da caixa de escopo, elementos além do
  plano dentro da profundidade, renderizado, plano no 3D; corte do edifício nas folhas.

## 09/11/2026 — J.1g: título da viga acima da face e grip do título (pedidos PLA-19 e PLA-20)
- `planta.rotulo_da_viga` recebe a faixa do primeiro trecho e leva o ponto do título até a face de cima no sentido de
  leitura (excentricidade e alinhamento contam); a vista põe o texto acima desse ponto, em qualquer escala.
- Grip: com uma viga selecionada, um quadrado no início do título; arrastar move o título e grava o deslocamento na
  viga (`Viga.deslocamento_titulo`, m, relativo à posição automática; acompanha a viga quando ela se move), pelo
  comando de alteração (desfazer e refazer); Ctrl + clique no grip volta ao automático. Gravado no arquivo e validado;
  fica fora das assinaturas do processamento e do hash das revisões (`processamento.CAMPOS_DE_DESENHO`, D-16):
  mover o título não desatualiza o processamento nem obriga o global (revisor M1, duas rodadas).
- Testes: oráculos à mão da face (15 cm no eixo → y = 0,075; vertical de 20 cm → x = −0,10; excêntrica → 0,30), o
  deslocamento nas figuras, gravação e validação, e o arrasto na janela com desfazer, refazer e Ctrl + clique.
- Pendência: grips para os títulos de pilar e laje.

## 09/11/2026 — J.1f: escala da vista é a do desenho impresso (Eng. Rodrigo, PLA-18)
- Correção do J.1d: a escala 1:N do rodapé deixou de ser zoom. Agora só dimensiona as anotações (títulos, seções,
  níveis, desníveis, símbolos de apoio e o ponto do pilar): altura no papel × N (`planta.altura_no_modelo`), com o
  alturas da planta 1:50 de referência do escritório (`planta.ALTURAS_TEXTO_MM`: título 3,2 mm, seção 2,4 mm,
  nível 2,5 mm; altura das maiúsculas, com o fator de cada fonte calculado para não depender do arredondamento das
  métricas); padrão 1:50 (D-32). As anotações deixaram de ignorar a
  transformação da vista: crescem e diminuem com o zoom, como no CAD. Saíram as funções de dpi do J.1d.
- Testes: oráculo manual (2,0 mm em 1:50 = 0,10 m; em 1:100 = 0,20 m; tabela do DXF: 16 cm ÷ 50 = 3,2 mm…); na vista,
  título do P1 com 0,16 m, seção 0,12 m e nível 0,125 m no modelo em 1:50, o zoom e a geometria que não mudam com a escala.

## 09/11/2026 — J.1e: vazio na planta (pedido do Eng. Rodrigo, PLA-17)
- Painel fechado pelos eixos das vigas e sem laje lançada ganha um X azul fino de canto a canto, como no exemplo do
  TQS. `estructo.planta.paineis` monta o arranjo dos eixos (nós nas pontas e cruzamentos, balanços fora, faces pelo
  percurso das semiarestas, de Berg et al., cap. 2); `vazios` tira os que têm área em comum com alguma laje
  (`area_em_comum`: triangulação e recorte de Sutherland–Hodgman; revisor: M1 em duas rodadas); `diagonais_do_vazio` dá o X.
  Na vista, o X não pega clique nem snap. Hipóteses na D-31 (eixos × faces internas, painel coberto em parte).
- Testes: oráculo à mão (grade 2 × 1 com balanço e viga solta → dois painéis de 12 m²; quadrado com vigas em X →
  quatro triângulos de 4 m²), o Tipo do exemplo sem a L1 → um vazio em volta do centro dela, e o X azul na vista.
  Captura `docs/capturas/J1e-vazio.png` (caso `planta_vazio`).

## 09/11/2026 — J.1d: rodapé de controle da vista, escala, hachura cinza-claro, ortogonal e sistema local (PLA-11 a PLA-16)
- Barra no rodapé da planta (como a do Revit, PLA-12): escala, vizinhos, grade, hachuras, enquadrar, Ortogonal e
  Sistema local com o ângulo. Em cima
  ficam o Medir e a entrada de distância.
- Escala (PLA-11): mostra 1:N a cada zoom, Enquadrar ou troca, e aplica a escala da lista (1:20, 1:25, 1:50, 1:75,
  1:100, 1:125, 1:200, 1:250, 1:500, 1:1000) ou digitada ("1:N", "1/N" ou "N"), com o mesmo ponto no centro;
  texto inválido volta a mostrar a escala atual. 1:N é a escala real no monitor: N = 1000·dpi/(px por metro·25,4),
  com o dpi físico informado pelo Windows (`QScreen.physicalDotsPerInchX`), 96 se o valor não for plausível.
  Funções em `estructo.planta` (`denominador_da_escala`, `px_por_metro_da_escala`, `ler_escala`, `texto_da_escala`).
- Hachura cinza-claro (PLA-13, resposta à D-30): vigas com desnível e pilares com variação de seção (na seção de
  baixo), em padrão de tela a 45° (espaçamento fixo em pixels). Campo `hachuras` no modelo de vista (padrão ligado),
  caixa em Parâmetros de visualização ("Textos e hachuras") e botão Hachuras no rodapé, que troca na hora.
- Ortogonal (PLA-15): F10 (F8 continua) ou o botão do rodapé, ligado à caixa "Ortog." da barra de estado; trava
  em 0° e 90°. Sistema local: qualquer ângulo (−180° a 180°); ligado, o ortogonal trava no ângulo e no ângulo + 90°
  (`snaps.ortogonal` já recebia o ângulo) e liga junto. Vale para a sessão da planta (não grava no projeto).
- Mover (F4 ou M+Enter, PLA-16) virou o item J.2d; F4 por contexto (na inserção de pilar gira 90°).
- Revisor: aprovado na 1ª rodada; B1 (faixa de variação de seção sumia quando a seção de baixo é menor) corrigido
  hachurando a faixa entre as duas seções; B2 (troca de monitor) corrigido com `screenChanged`; B3 comentário.
- D-30 respondida: apoio entre vigas definido pelo usuário, inclusive no canto em L e no cruzamento: novo item J.2c.
- Testes: oráculo manual da escala a 96 e 144 dpi (`test_escala_da_tela`), leitura do texto, `hachura_clara` nas
  figuras, rodapé, escala, hachuras, ortogonal F10 e sistema local a 45° (oráculo manual) na vista, e o modelo de vista chegando à planta refeita.
  Captura `docs/capturas/J1d-rodape.png`.
- Pendências: se o monitor informar tamanho físico errado, 1:100 na tela não medirá 10 mm por metro com a régua
  (calibração manual pode entrar depois); o 3D e a elevação ainda não têm o rodapé.

## 09/11/2026 — J.1b: legenda e rótulos do TQS na planta (exemplos do Eng. Rodrigo)
- Pilar que morre em cinza cheio, que continua hachurado a 45° (`planta.linhas_hachura`, recorte de Cyrus-Beck), que
  nasce vazio com traços nos cantos (`planta.tracos_dos_cantos`); contorno grosso e ponto no centro.
- Rótulos: viga "V1 15/50" no início (`planta.rotulo_da_viga`: da esquerda para a direita, de cima para baixo), pilar
  com a seção em azul embaixo, laje com h e o símbolo de nível com o nível do topo em relação ao +0,00.
- Testes com oráculo manual (hachura do quadrado unitário, traços, início e ângulo do rótulo, níveis 3,00 e 2,95).
- Também (PLA-05 a PLA-08): pilar com variação de seção (cinza da seção que acaba, hachura da que continua, "(sup)"),
  desnível no círculo (−dfs, −rebaixo, em cm), símbolos de apoio das vigas (`planta.apoios_da_viga`, pela geometria),
  abertura em azul com o X. Furo em viga (PLA-09) é elemento novo: J.3b no ROADMAP.
  D-30 atualizada com as respostas. Capturas `J1-planta*.png` refeitas.

## 09/11/2026 — J.1: planta de lançamento (ADR-0006)
- `estructo/geometria/snaps.py`: snaps de ponto, interseção, perpendicular e ortogonal (com a cruz girável) e a
  entrada digitada (distância, @dx;dy, x;y, r<ângulo). Testes com oráculo de geometria analítica feito à mão.
- `estructo/planta.py`: figuras da planta de um pavimento a partir do modelo (mesma geometria dos sólidos do 3D):
  pilares que passam, nascem ou morrem, vigas por trecho com o eixo, lajes com furos, aberturas, vizinhos
  esmaecidos; referências de snap só do ativo; passo da grade 1-2-5. Testes no edifício de exemplo, com as
  contagens e coordenadas conferidas à mão.
- `estructo_ui/planta/`: `VistaPlanta` em `QGraphicsView` com y para cima, grade adaptativa e eixos da origem, zoom
  no cursor pela roda, arrasto pelo botão do meio, Enquadrar, clique com raio de 5 px (o pixel vence; esmaecido não
  pega), marcador de snap, Medir com distância digitada, rótulos girados ao longo da viga, fundo claro e escuro.
- Modelador: a janela "Planta" deixa de ser aviso "em construção" e passa a ser a planta do pavimento de trabalho;
  segue a seleção (árvore, 3D e planta nos dois sentidos), as diferenças do domínio (executar, desfazer, refazer),
  a troca de pavimento e de arranjo. As Capturas da barra de estado ligam os snaps e o F8 volta para elas; X e Y do
  cursor aparecem na barra de estado.
- Revisão independente aprovada na rodada 1; achados baixos corrigidos (margem da cena no zoom mínimo, desempate do clique sem as diagonais) ou registrados em D-30 (polar relativa, seção do lance de baixo). Suíte: 1081 passaram.
- Hipóteses em D-30. Capturas `J1-planta.png` (Tipo, com o Medir em curso) e `J1-planta_cobertura.png` (pilares
  que morrem tracejados, viga invertida com dfs −50).
- Pendências: eixos de locação nomeados, desvio de colisão dos rótulos, latência medida da planta (entra com o J.2,
  quando houver edição pela planta).

## 09/11/2026 — I.6: G02 ACEITO
- O Eng. Rodrigo aceitou o G02 às 14h37 ("aceito o G02"). `docs/gates/G02-ACEITE.md` e ROADMAP atualizados.
- D-25 a D-29 seguem como hipóteses adotadas, sem resposta separada.
- Marca sugerida para esta versão: `g02-aceito` (o Eng. Rodrigo envia as tags).
- Próximo: Fase J (G05A), item J.1, planta de lançamento.

## 09/11/2026 — I.6c e I.6d: seção cortada preenchida e caixa Estilos de visualização (VIS-06, VIS-07)
- `estructo/geometria/secao_corte.py`: seção da malha fechada por um plano qualquer (anéis pelas arestas cortadas,
  furos pela contenção, triangulação do I.3). Testes com área à mão: pilar girado 0,080 m², viga 0,070 m², laje
  com furo 19 m² e 0,36 m² na vertical, plano a 45° com A/cos θ.
- `estructo/estilo3d.py`: estilo do projeto (cor e opacidade por tipo; preenchimento, hachura, cor da hachura,
  espaçamento e contorno da seção), gravado em `Projeto.estilo_3d` e validado.
- Renderer: um lote de seção por plano, recortado pelos outros planos da caixa, com a hachura como textura
  (`estructo_ui/vista3d/hachura.py`) e escolhível no clique; transparência por elemento no canal alfa (o teste do
  lote transparente passou a ler o alfa, 0,35 · 255 = 89, em vez da opacidade do ator: mudança de requisito VIS-07).
- `estructo_ui/janelas/estilos_3d.py`: caixa Estilos (botão "Estilos" na barra 3D), aba Elementos (por tipo, todos
  os tipos, selecionados nesta vista) e aba Seção cortada com prévia; entra pela pilha das configurações (MOD-21).
- Revisão independente aprovada na rodada 1; os seis achados leves foram corrigidos (tipo transparente sem seção
  cheia, estilo reposto a cada janela principal, leitura de arquivo antigo testada). Suíte: 1058 passaram.
- Hipóteses em D-29. Capturas `I6-vista3d_secao.png`, `I6-vista3d_secao_detalhe.png`, `I6-estilos_3d.png`.

## 09/11/2026 — Edifício de exemplo para testar o 3D (pedido do Eng. Rodrigo)
- `tools/exemplo_3d.py` gera `exemplos/Edificio-exemplo-3D.estr`: Fundação, Térreo, Tipo ×6, Cobertura e
  Reservatório; 12 pilares (seções e giro variados, núcleo subindo até o reservatório), vigas da malha, viga em L,
  viga invertida, laje com furo, abertura e sacada rebaixada. Só geometria, sem dimensionamento.
- Teste `tests/test_exemplo_3d.py` (sem erro de validação, todos os tipos no 3D, grava e abre igual); captura
  `docs/capturas/exemplo-3d.png`; roteiro I.6 do TESTAR passa a usar esse arquivo.

## 09/11/2026 — I.6b: documento de aceite do G02
- `docs/gates/G02-ACEITE.md`: entregas do G02 (ADR-0005, ensaio 1k/10k/100k, cena por diferença, vista 3D, picking,
  seleção cruzada, ocultar/isolar/transparência, cortes, latências no Predator, janela própria e cor), decisões
  D-25 a D-28 para confirmar e o que fica aberto (G.2 completo no G14V, navegação conferida à mão, quadros por
  segundo em janela visível).
- `docs/TESTAR.md`, seção I.6: roteiro de conferência no PC em oito passos.
- AGUARDA VALIDAÇÃO: o Eng. Rodrigo confere o roteiro I.6, responde D-25 a D-28 e aceita (ou não) o G02.

## 09/11/2026 — I.6a: vista 3D em janela própria e cor por elemento (G.2 parcial, VIS-05)
- `estructo_ui/vista3d/janela.py`: `JanelaVista3D`, aberta pelo botão "Janela própria" da barra 3D (tela inicial e
  modelador). Segue a seleção do projeto, as diferenças do modelo e as remontagens; fecha quando o edifício sai do
  projeto e junto com a janela principal.
- Cor por elemento: `Cena3D.definir_cor` (componentes de 0 a 1, None volta à cor do tipo) e `RendererVTK.definir_cores`
  com cor por triângulo só nos lotes afetados (a escolha pelo buffer de IDs não muda). Botão "Cor" com "Escolher cor…",
  "Cor original" e "Todas as cores originais"; vale para a vista (D-27).
- Testes: cor nos 12 triângulos do pilar e só 2 lotes refeitos; janela própria com seleção nos dois sentidos,
  diferença, cor só nela e fechamento com o projeto; cor no lote transparente; cor definida com o elemento apagado
  volta com o desfazer (achado da revisão).
- Revisão independente: aprovada na rodada 1; os três achados leves foram corrigidos. Suíte: 1037 passaram.
- Captura `docs/capturas/I6-vista3d-janela-cor.png`: janela própria com pilares em cor e lajes transparentes.
- Fica para o G14V (G.2 completo): anotação com captura gravada na pasta Anotações, corte em qualquer direção pela
  caixa girada.

## 09/11/2026 — I.5 (parte 2): latências medidas no Predator
- `docs/hardware/latencias-vista3d.md`: RTX 3070, duas vistas 3D em 1600 × 900, edifício de 579 prismas. Todos os
  cenários dentro dos limites provisórios, pelo p95: edição de viga pelo Propriedades 39 ms (limite 100), Ctrl+Z
  51 ms (100), pavimento inteiro movido 83 ms (500, D-28), viga de tipo com 20 repetições 38 ms (500), seleção depois
  de corte 6 ms no acerto, 5 ms pelo raio e 19 ms no vazio (100), 30/30 acertos em cada.
- A primeira rodada travou de madrugada (caixa "Salvar alterações?" fora da tela, PR #82); o relatório passou a dizer a
  placa de vídeo (PR #83), porque o notebook tem a Intel integrada e a RTX.
- I.5 marcada [x]. Próximo: I.6 (G.2 parcial: janela própria, cor e transparência; depois o aceite do G02).

## 09/11/2026 — I.5 (parte 1): ensaio de latências da vista 3D
- `tools/ensaio_vista3d/latencias.py`: mede no caminho real, pela `JanelaPrincipal` com as duas vistas 3D abertas
  (Estrutura 3D e janela 3D do modelador em "Planta e 3D"), cada quadro até a GPU terminar (`WaitForCompletion`), em
  1600 × 900 fora da tela (nada aparece na tela). Cenários, com aquecimento descartado e n = 30:
  - viga editada no painel Propriedades, ≤ 100 ms;
  - Ctrl+Z, ≤ 100 ms;
  - pavimento inteiro movido por comando de domínio, ≤ 500 ms (hipótese D-28);
  - viga de tipo com 20 repetições, ≤ 500 ms;
  - seleção depois de corte, ≤ 100 ms: acerto no pixel, clique 2 px abaixo de uma viga (raio) e vazio (pior caso).
  O limite é julgado pelo p95. Grava `docs/hardware/latencias-vista3d.md`.
- O painel Propriedades deixou de remontar a cena: manda às vistas 3D uma diferença só dos pilares e vigas editados
  (achado da revisão: a remontagem custava mais que a meta no Predator). O teste confere que não há remontagem.
- `tests/test_latencias_vista3d.py`: o ensaio roda, as duas vistas abrem e as três seleções acertam (sem julgar
  tempo na nuvem, que não tem GPU).
- Correção (09/11, manhã): no Predator o ensaio travou por horas. O `close()` da janela no fim perguntava "Salvar
  alterações?" numa caixa que ninguém responde fora da tela (na nuvem o `timeout` mascarou; o pytest troca a caixa).
  Agora a janela sai por `deleteLater` sem perguntar nem gravar o layout do usuário, e o teste falha se o ensaio abrir
  caixa de diálogo.
- Pendente: rodar no Predator (`python -m tools.ensaio_vista3d.latencias docs\hardware\latencias-vista3d.md`) e trazer
  o relatório; aí a I.5 fecha e a I.6 (aceite do G02) é preparada.

## 09/11/2026 — I.4b: seleção e corte na vista 3D (tela)
- `Vista3D`: clique (soltar a até 4 px do apertar) escolhe pelo buffer de IDs; Ctrl + clique soma ou tira; clique no
  vazio limpa. Barra com Ocultar, Isolar, Mostrar tudo e Transparência (agem na seleção desta vista), Plano de corte
  (horizontal logo acima do topo dos sólidos do pavimento ativo, mantém o de baixo) e Caixa de corte (caixa do que
  aparece + 5 %); na tela, `vtkImplicitPlaneWidget2` e `vtkBoxWidget2` (sem rotação) movem o corte. Trocar de edifício
  desliga o corte.
- Seleção cruzada: árvore → todas as vistas 3D (tela inicial e janelas 3D do modelador); clique no 3D → árvore,
  inspector e as outras vistas. Laje e abertura ainda não têm nó na árvore: ficam selecionadas no 3D e o inspector
  mostra o nome. O clique no 3D não troca a vista da tela inicial. Pedido na árvore de um elemento oculto aparece
  quando "Mostrar tudo".
- Revisão 1 (reprovada) corrigida: o plano de corte ficava acima do pavimento de cima (o lance do pilar entrava na
  conta); agora fica 1 cm acima das vigas e lajes do pavimento ativo e acompanha a troca de pavimento (oráculo: tipo
  2,91, térreo −0,04). Ocultar e isolar deixaram de mexer na seleção do projeto (D-27). A árvore move o item atual junto
  com a seleção vinda do 3D. Manipuladores testados com interator VTK genérico (plano, caixa, caixa achatada, Off ao
  fechar). Para a J.2: clique no 3D durante um comando de criação.
- Captura `docs/capturas/I4-vista3d-selecao-corte.png` (Xvfb + Mesa): P00 selecionado pela árvore em azul e caixa de
  corte com as alças.
- Pendente: a barra da vista 3D passa da largura em telas estreitas (os botões de corte vão para a seta de extensão);
  ícones próprios no lugar dos textos quando a ribbon da vista 3D for desenhada (G02).

## 09/11/2026 — I.4a: escolha por buffer de IDs, ocultar, isolar, transparência e caixa de corte (sem tela)
- `RendererVTK.escolher(x, y, raio)`: `vtkHardwareSelector` por triângulo, com o índice do prisma em cada célula do
  lote. Respeita o corte (os planos dos mappers entram no desenho dos IDs), o modo e o ocultar. Sem acerto no pixel,
  vale o mais perto num raio de 5 px (barra fina). Arestas e esmaecidos ficam fora só durante a captura, porque o
  seletor do VTK 9.5.2 desenha todo ator visível, pickable ou não.
- `Cena3D`: `ocultar`, `isolar`, `mostrar_tudo`, `definir_transparencia`, `escondidos()`, e `CaixaCorte` (seis
  planos para dentro). O renderer recebe `definir_visibilidade(escondidos, transparentes)` e refaz só os lotes com
  elementos que mudaram; os transparentes vão para um lote à parte com 35 % de opacidade. Hipóteses em D-27.
- Testes com oráculo geométrico na vista de topo: pilar, viga sobre a laje, laje, furo vazio, barra fina pelo raio,
  corte horizontal, ocultar, esmaecido, isolar, caixa de corte (filtro pela caixa envolvente com as cotas calculadas
  no comentário).
- Revisão 1 aprovada com achados médios corrigidos: trocar de edifício zera ocultar, isolar e transparência; apagar o
  último isolado desfaz o isolamento; o realce da seleção não pega o clique (o esmaecido selecionado não tapa o normal
  atrás); seleção ignora escondidos; teste com duas barras finas no raio. Pendente para o I.5: medir o clique (até 81
  `GenerateSelection` com raio 5) contra a meta de seleção.
- Suíte no notebook depois do PR #78: 1015 passaram, 1 pulado (D-09). As capturas com OpenGL real não foram feitas,
  porque abririam a janela na tela; ficam para quando o Eng. Rodrigo liberar.

## 09/11/2026 — I.3b: vista 3D no shell
- `estructo_ui/vista3d/widget.py`: `Vista3D` (VTK no Qt) com barra de modo (pavimento isolado, vizinhos
  esmaecidos, edifício inteiro), vistas padrão (topo, frente, trás, esquerda, direita, isométrica), perspectiva ou
  ortogonal e enquadrar; navegação: botão esquerdo órbita, meio ou direito pan, Shift + meio órbita, roda com zoom no
  ponto sob o cursor; cubo de orientação (`vtkCameraOrientationWidget`). Sem OpenGL na tela (testes offscreen), o
  VTK desenha fora da tela.
- Tela inicial: "Estrutura 3D" do edifício mostra a vista 3D no lugar da figura. Modelador: a janela "3D" do
  arranjo "Planta e 3D" mostra o edifício em vizinhos esmaecidos. O pavimento de trabalho da barra do topo é o
  ativo dos modos.
- Atualização por diferença: o `ComandoDominio` avisa as vistas ao executar, desfazer e refazer; só os lotes da
  diferença são refeitos. Mudança de configuração (plantas, cotas, edifício) remonta a cena sem mexer na câmera.
- Capturas: `docs/capturas/I3-vista3d-inicio.png` e `I3-vista3d-modelador.png` (Xvfb + Mesa).
- Testes: `tests/test_vista3d_widget.py` (zoom no cursor com oráculo manual, modos e vistas, diferença com
  desfazer e refazer na tela inicial e no modelador, pavimento de trabalho).
- Revisão 1 (reprovada) corrigida: edição no painel Propriedades (e o desfazer e refazer dela) remonta as vistas 3D
  por marcas `Avisar` no começo e no fim da macro; a janela VTK recebe `Finalize` ao trocar arranjo ou modelo de vista,
  fechar a aba, fechar o programa; fechar ou trocar de projeto tira o 3D antigo. Testes novos para cada caminho
  (oráculo: b dobrado dobra a área da base da viga; cota + 1 m sobe o topo em 1 m).
- Pendências para o I.4: a edição no Propriedades remonta a cena inteira (trocar por diferença dos IDs quando o
  inspector passar por comandos de domínio); a janela 3D de uma aba do modelador segue o edifício do pavimento de
  trabalho, não o da aba (o `Alvo` ainda não guarda o ID do edifício); o zoom usa o plano focal, não a superfície sob o
  cursor (vem com a seleção por buffer de IDs); pan e órbita pelos observadores não chamam `GrabFocus` (arrastar para
  fora da área pode perder o soltar).

## 09/11/2026 — I.3a: base da vista 3D com VTK (sem tela)
- `estructo/geometria/triangulacao.py`: corte de orelhas com pontes até os furos (Eberly, Geometric Tools); testes
  com oráculo manual de área e de V + 2H − 2 triângulos.
- `Cena3D`: modos `isolado`, `vizinhos` e `edificio` (estados por pavimento; trocar não mexe na câmera), vistas
  padrão (topo, frente, trás, esquerda, direita ortogonais; isométrica em perspectiva), enquadrar só o que o modo
  mostra. Hipótese D-26: vizinhos = o pavimento de baixo e o de cima.
- `estructo_ui/vista3d/`: `malha.py` (numpy, precisão dupla, volume pela divergência no teste) e `renderer_vtk.py`
  (lotes por pavimento e tipo, só os lotes da diferença refeitos, sólido + arestas, esmaecido com 25 % de opacidade,
  seleção em azul por cima, corte em todos os mappers, câmera ida e volta, SSAO). Testes fora da tela.
- Achado: a fábrica do OpenGL do VTK precisa ser importada antes de criar a janela (sem ela o `Render` derruba o
  processo); o módulo do renderer importa na carga.
- Pendente: I.3b (widget, navegação, cubo, ligação no shell).

VALIDADO por Eng. Rodrigo em 09/11/2026: renderer do ADR-0005 = VTK (cartão de decisão, depois das capturas).
ADR-0005 aprovado; VTK 9.5.2 e numpy 2.5.3 passam para o `requirements.txt`; I.2 marcada [x]. Próximo: I.3.

## 09/11/2026 — I.2 (parte 3): capturas visuais VTK × three.js (pedido do Eng. Rodrigo)
- Pedido: "gere capturas para me ajudar a decidir" (qual tem gráfico melhor e mais preciso, comparando com o
  Trimble Connect). O ensaio de desempenho desenhou cinza chapado, sem arestas e sem suavização; não serve para julgar
  o visual.
- `tools/ensaio_renderer/capturas.py` (+ `capturas_cena.py`, `captura_vtk.py`, `captura_three.py`,
  `web/captura.html`): mesmo edifício do modelador (7 níveis, 4 × 2 vãos, vão de escada), mesmas câmeras, cores e
  luz nos dois; MSAA, arestas de 1,5 px (VTK direto; three.js com LineSegments2, porque o WebGL só faz 1 px),
  oclusão ambiente (VTK `UseSSAO`; three.js `GTAOPass`), lajes transparentes, corte, seleção e o mesmo detalhe em
  coordenadas UTM. Seis imagens lado a lado e `LEIA-ME.md` em `docs/hardware/capturas-renderer/`.
- Achados do teste na nuvem (Mesa): no VTK 9.5.2 o FXAA junto com o SSAO apaga a imagem e o depth peeling com MSAA
  some com as lajes transparentes; ficou MSAA e mistura alfa simples (a mesma do three.js). No three.js o GTAO
  precisa de normais por vértice (cópia sem índice); sem elas a imagem sai preta.
- A primeira rodada de capturas (4 vistas, sem oclusão ambiente) já foi feita no notebook por um script
  temporário, fora do repositório; esta é a versão completa e repetível.
- Testes: `tests/test_capturas_cena.py` (4, contagem manual de peças, folga da seleção, passo do float32 em UTM).
- Sem revisor: ferramenta de apoio à decisão, sem cálculo nem tela do produto.

AGUARDA VALIDAÇÃO: o Eng. Rodrigo aprova o renderer do ADR-0005 (VTK ou three.js), agora também com as capturas.

## 09/11/2026 — I.2 (parte 2): ensaio rodado no Predator
- Rodado no notebook do Eng. Rodrigo (RTX 3070 nos dois candidatos, framebuffers de 1600 × 900, preferência de GPU
  devolvida). Relatório e leitura em `docs/hardware/ensaio-renderer.md`; resumo nas Evidências do ADR-0005.
- Os dois cumprem as metas; proposta: VTK com um lote por pavimento e tipo (menos RAM e devolvida ao descarregar,
  abertura mais rápida, sem ponte).
- AGUARDA VALIDAÇÃO: o Eng. Rodrigo aprova o renderer do ADR-0005 (VTK ou three.js).

## 09/11/2026 — I.2 (parte 1): scripts do ensaio VTK × three.js prontos
- `tools/ensaio_renderer/`: `cargas.py` (1k, 10k, 100k elementos com 80 % barras finas de 12,5 mm e a barra alvo
  à frente; edifício de 10 pavimentos do modelador, 579 elementos), `medicao.py` (percurso de 360 quadros,
  estatísticas, RAM com os processos filhos, VRAM pelo nvidia-smi), `ensaio_vtk.py` (malha única, seleção pelo
  `vtkHardwareSelector`, corte no mapper), `ensaio_three.py` + `web/ensaio.html` (three.js r170 copiado com a
  licença, carga por arquivo em servidor local, edições pela ponte do QWebChannel, seleção por buffer de IDs, corte
  global) e `rodar.py` (um processo por candidato e conjunto; relatório `docs/hardware/ensaio-renderer.md`;
  `--preferir-gpu-dedicada` marca a NVIDIA para python.exe e QtWebEngineProcess.exe e desfaz no fim).
- Dependências só do ensaio em `requirements-ensaio.txt` (VTK BSD, PySide6-Addons e PySide6-WebEngine LGPL, psutil
  BSD, numpy BSD), registradas em LICENCAS.md.
- Conferido aqui em renderização por software (Xvfb, llvmpipe): os dois candidatos rodam e acertam a barra fina
  10/10 antes e depois do corte. Os números de verdade são os do Predator.
- Revisão independente, rodada 1 reprovada e corrigida: escala de tela fixa em 1 nos dois candidatos (com o
  framebuffer real no relatório), primeira imagem desde a criação da janela (no three.js com o Chromium e a ponte)
  e carga da malha à parte, seleção e corte do three.js medidos no Python com a ponte, tipos MIME fixos no
  servidor local, preferências de GPU guardadas em arquivo antes de mudar (`--restaurar-gpu`), descarga completa
  no VTK, VRAM ao descarregar, vizinhas finas com ≈ 1 px de folga da barra alvo, sem o nome da máquina no JSON, pasta
  temporária apagada, processo filho morto com a árvore inteira.
- Testes: `tests/test_ensaio_cargas.py` (sem GPU). Ficam pulados onde não há numpy (o `requirements.txt` do app
  ainda não tem numpy; o `requirements-ensaio.txt` tem): justificativa registrada aqui, e o item I.2 só fecha com o
  ensaio rodado. Pendente: rodar no Predator, relatório e aprovação do ADR-0005.

## 09/11/2026 — I.1: Cena3D com renderer nulo e sólidos por extrusão (ADR-0005, ADR-0006)
- `estructo/geometria/solidos.py` (sem Qt): `Prisma` (base com furos, z0, z1; área, volume, centroide, caixa;
  `simplificado`, sem recorte nos encontros), `retangulo_pilar` (inserção e ângulo), `faixa_viga` (eixo, faces,
  excentricidade), sólidos de pilar (lance × ocorrência, rebaixo da base, altura de fundação, desnível do topo), viga
  (trecho × ocorrência, topo em cota − DFS) e laje (furos e aberturas, rebaixo); exceções do tipo por ocorrência.
- `estructo/geometria/poligonos.py`: `centroide` (Green).
- `estructo/cena3d.py` (sem Qt): `Cena3D` (carregar, aplicar diferença só nos elementos afetados, abertura refaz a laje,
  seleção, `PlanoCorte`, visíveis pela caixa, `Camera`, enquadrar) e o protocolo `Renderer` com `RendererNulo`.
- Testes: `tests/test_cena3d.py` (oráculos manuais de área, volume e centroide). Hipótese D-25 (cantos do pilar e
  faces da viga). Pendências: malha (triangulação de base com furos) e encontros recortados entram com o renderer do
  I.2/I.3; mudança de plantas ou cotas pede `carregar` (a diferença do domínio não traz pavimentos).

## 09/11/2026 — H.6: aceite do G01
VALIDADO por Eng. Rodrigo em 09/11/2026: "aceito o G01". O ROADMAP segue para a Fase I (G02). Marca sugerida
`g01-aceito` sobre o commit do aceite, a enviar pelo Eng. Rodrigo.

## 09/11/2026 — H.6: medição no Predator (passo 6 do roteiro)
- NOTE-RODRIGO (Predator Helios 300): Python 3.13.2, SQLite 3.45.3. Salvar 24 ms, abrir 31 ms, gravar alteração
  12 ms (limite 200 ms, ADR-0004), salvar trabalho 4 ms, reabrir 14 ms. Suíte no Windows: 963 passaram, 1 pulado.
- AGUARDA VALIDAÇÃO: aceite do G01 pelo Eng. Rodrigo (docs/gates/G01-ACEITE.md).

## 09/11/2026 — Testes sem janelas na tela (pedido do Eng. Rodrigo)
- `tests/conftest.py`: `QT_QPA_PLATFORM=offscreen` por padrão; no Windows a suíte roda sem abrir janelas sobre o
  trabalho. Para ver as janelas: `set QT_QPA_PLATFORM=windows` antes do pytest.

## 09/11/2026 — D.2T: casos de vento e coeficiente de arrasto na aba Vento (VEN-02)
- `estructo/modelo/vento.py`: `CasoVento` (ângulo em rad, Ca opcional, cota inicial opcional), `casos_padrao`
  (90°, 270°, 0°, 180°, como o TQS), `Vento.casos`, `excentricidade` (15 % padrão, hipótese conservadora: a maior
  das duas da NBR 6123) e `casos_nas_plantas`; `validar_casos` (ângulo em [0°, 360°), sem repetição; Ca na faixa
  0,5 a 2,5 ou vazio). Arquivos antigos sem os campos abrem com o padrão; campo estranho recusa o arquivo.
- `janelas/edificio.py`: grupo "Casos de vento e coeficiente de arrasto" na aba Vento com a tabela, Inserir
  (próximo múltiplo de 45° livre), Apagar, Calcular Ca (em construção, G05), excentricidade e caixa das plantas.
- Sem cálculo: o Ca é dado de entrada (decisão do Eng. Rodrigo no cartão de 09/11/2026).
- Testes: `tests/test_casos_vento.py`. Captura: `docs/capturas/VEN-02-casos-vento.png`.
- Pendência de texto: com as duas vizinhas iguais, a origem do V0 diz "vizinhas 30 e 30 m/s, adotada a maior".

## 09/11/2026 — G.15b: Ferramentas vira etapa da ribbon (FER-03)
- `estructo_ui/ribbon.py`: etapa 11 "Ferramentas" com os grupos Modelo (Compactar, Restaurar), Editores (Editor de
  folhas, Editor de listagens) e Modelos de desenho (Carimbos, Notas, Blocos de detalhes); `LIMITES["etapas"]` = 11.
- `estructo_ui/comandos.py`: os comandos de Ferramentas saem dos extras e passam a ser da etapa 11; Ctrl+1 a Ctrl+0
  continuam com as 10 etapas (a 11 fica sem atalho, editável na janela Atalhos).
- `janela_principal.py`: sai o botão Ferramentas da barra superior e o menu suspenso.
- Testes: `test_menu_ferramentas.py` reescrito (etapa, grupos, rótulos, em construção pelos botões, busca).
- Captura: `docs/capturas/FER-03-etapa-ferramentas.png`.

## 09/11/2026 — D.2S: pedidos de 09/11/2026 nos Dados do edifício (PAV-01 a PAV-03, COR-02 a COR-04, MOD-23, VEN-01)
- `estructo/modelo`: `nomes_automaticos`, `numeros_dos_pavimentos`, `nome_automatico` (nome pelo tipo e sequência
  0, 1, 2…; repetido "Tipo"; nomes digitados ficam); `problemas_ordem_pavimentos` no `validar` (subsolo entre
  fundação e térreo, mezanino acima do térreo, ático por último com barrilete, casa de máquinas, reservatório e
  cobertura permitidos acima: hipótese); `TIPOS_LARGOS`, `TIPOS_REDUZIDOS`, `SIGLAS_PAVIMENTO`,
  `siglas_das_ocorrencias` (padrão de nomenclatura; FUN, GAR, PEN, CMQ sem código na tabela: hipótese);
  `EXPLICACAO_MODELO`.
- Janela: renomeia ao mudar tipo, cota, pé-direito, repetições ou ao acrescentar/remover (não ao abrir, para não
  marcar alterado só por abrir); fck da planta por lista ("Do edifício", C20…C90); aba Modelo com o texto dos dois
  modelos e caixas de corpos e juntas com altura máxima de 130 px.
- Corte: forma "largo" (térreo, garagem, subsolo); só ático, barrilete e reservatório reduzidos; a cobertura tem a
  largura do andar de baixo; sigla de três letras no vão central; ocorrência do tipo como "Pavimento N".
- Isopletas (VEN-01): vizinhas pelas isopletas que cercam o ponto (DUVIDAS D-13).
- Hipóteses em DUVIDAS D-23 (acima do ático; siglas FUN, GAR, PEN, CMQ).
- Revisor: 1ª rodada reprovou (na concavidade de uma isopleta curva a própria curva virava a vizinha oposta);
  corrigido (outra isopleta, cone de ±45° primeiro, velocidade igual ou vizinha) com teste da parábola.
- Fundação (COR-04): `TIPOS_FUNDACAO` com Não definido (padrão do edifício novo, sem desenho) e Radier (laje
  contínua sob a base no corte). Projetos gravados com blocos ou sapatas continuam como estavam.
- Testes: `tests/test_pavimentos_tipos.py` novo; `test_vento` com o caso das duas isopletas de 30; os testes do corte
  (COR-01 e tipos novos) atualizados ao pedido novo.

## 09/11/2026 — G.15a: seletor do conteúdo ao compactar (FER-02, pedido do Eng. Rodrigo, 01h47)
- `estructo/modelo/arquivo.py`: `CATEGORIAS_COMPACTAR` (processamento = `*.npy`; listagens e desenhos vazias até o
  G08/G11 definir os arquivos) e `CONTEUDOS_COMPACTAR`: backup (só o modelo), envio para conferência (listagens e
  desenhos) e completo (tudo). `compactar(..., conteudo)` guarda só as categorias escolhidas, limpa blobs que o
  arquivo de origem já trazia e grava `conteudo_compactado` no manifesto; `conteudo_compactado()` lê de volta.
- `estructo_ui/janelas/compactar.py`: `DialogoCompactar` com as três opções e o que vai em cada uma; abre em
  Backup e lembra a última escolha. Restaurar mostra o tipo e, no Backup, lembra de processar de novo.
- "Envio para conferência" é proposta minha para o "etc." do pedido; fica a critério do Eng. Rodrigo.
- Testes: `test_compactar_conforme_o_conteudo_escolhido`, `test_compactar_abre_o_seletor_de_conteudo`.
  Captura: `docs/capturas/FER-02-compactar.png`.
- Revisor: aprovado na 1ª rodada; acertados a escolha lembrada inexistente e a extensão com caixa diferente.
- Pendências: restaurar só aceita `.npy`; seguir `CATEGORIAS_COMPACTAR` quando listagens e desenhos tiverem
  extensão. Abrir um compactado e salvar mantém os blobs e o `conteudo_compactado` antigos. Hoje Envio sai igual
  ao Backup (não há listagens nem desenhos).

## 09/11/2026 — MOD-21: Ctrl+Z e Ctrl+Y só no contexto do modelador (pedido do Eng. Rodrigo, 01h33)
- `JanelaPrincipal.pilha_configuracoes`: seções, materiais, critérios, durabilidade, biblioteca, unidades,
  funcionalidades, dados do edifício, novo edifício, padrões de título, parâmetros de visualização, anotações,
  lista de emissão e os dados do projeto no painel Propriedades aplicam por ela, fora do Ctrl+Z.
  `pilha_desfazer` (Ctrl+Z/Ctrl+Y) fica só com as ações do modelo (inserir, alterar propriedades de elementos).
- `ha_alteracoes()` junta as duas pilhas para o asterisco, a recuperação, salvar e compactar.
- Hipótese conservadora: configuração que muda edifícios, plantas (ordem, cota, altura, repetições) ou os lances
  dos pilares recomeça o histórico do modelo, com aviso na barra de status, porque as ações guardadas trazem o
  elemento inteiro e desfazê-las depois deixaria nasce/morre incoerente. Seções, materiais e critérios não recomeçam.
- Revisor: 1ª rodada reprovou (planta nova entre nasce e morre + Ctrl+Z deixava erro de validação); corrigido com
  o gatilho acima e teste do cenário.
- Testes: `tests/test_desfazer_modelo.py` (cenário do pedido: pilar, pilar, viga, seção e concreto novos; Ctrl+Z
  tira só a viga). Os testes das janelas de configuração passaram a conferir que o Ctrl+Z não as alcança.
- Pendência: o U (desfazer o último clique do comando, MOD-22) entra na J.2 com o lançamento por cliques.
- Pendência: por essa hipótese, o primeiro OK nos Dados do edifício de um projeto sem Fundação (a janela a
  acrescenta) e qualquer mudança de cota ou repetição também recomeçam o histórico do modelo. Revisor: 2ª rodada
  aprovou; sugestão fina: comparar os lances por campos em vez de `repr`.

VALIDADO por Eng. Rodrigo em 09/11/2026: "aprovo" — especificação do modelo analítico aprovada com as propostas
de Q1 a Q5 (sinais internos com conversão para "positivo traciona embaixo"; eixo da viga no centroide com offset
rígido vertical, D-22; diafragma por inércia lateral elevada no perfil de validação e mestre–escravo como
alternativa; gerador na ordem pórtico → grelha → transferência; pilar nascendo em laje como carga na grelha).

## 09/11/2026 — H.6 [validação]: aceite do G01
- `docs/gates/G01-ACEITE.md`: entregas H.1 a H.5 (IDs, comandos e diferenças, desfazer, pavimento tipo, revisões e
  snapshots, invalidação, especificação do modelo analítico, arquivo `.estr` com gravação atômica, compactar e
  restaurar), com os testes de cada uma e os abertos que não impedem o G02.
- Roteiro de conferência no PC em `docs/TESTAR.md` (H.6), com a medição do arquivo no Predator (passo 6).

AGUARDA VALIDAÇÃO: Eng. Rodrigo aceitar o G01 (roteiro H.6 do `docs/TESTAR.md`) e enviar a medição do passo 6.

## 09/11/2026 — H.5: arquivo de projeto `.estr` (ADR-0004) e compactar/restaurar (G.15, FER-01)
- `estructo/modelo/arquivo.py` (sem Qt): banco SQLite com manifesto (formato, esquema 1, unidades do ADR-0001,
  referencial, norma, revisão), projeto, edifícios, pavimentos, uma linha por elemento físico (tipo, pavimento,
  revisão, dados), diferenças confirmadas e blobs. A leitura monta o dicionário e passa pela leitura estrita do
  `arquivo_provisorio` (campo desconhecido é erro).
- Gravação atômica: temporário na mesma pasta + `os.replace`; número não finito ou ID repetido falha antes de tocar
  o disco. `ArquivoProjeto`: arquivo de trabalho local, `gravar` só as linhas que mudaram numa transação, `salvar`
  por `backup()`; `de_arquivo` copia o arquivo aberto (já migrado) e mantém diferenças e resultados.
  `recuperar` reabre o trabalho depois de queda, inclusive com transação interrompida (journal desfeito).
- Migração: `MIGRACOES` por versão, aplicada numa cópia em memória (abrir não muda o disco); projeto com folha
  emitida pede confirmação. JSON provisório é importado com os mesmos IDs.
- Compactar/restaurar: resultados `*.npy` da pasta `<projeto>-resultados` vão para `blobs` (por nome, com SHA-256);
  restaurar confere todos os hashes e nomes antes de escrever. Menu Ferramentas › Compactar e Restaurar funcionam.
- Extensão `.estr` (escolha do Eng. Rodrigo em 09/11/2026, no lugar de `.estructo`).
- Janela: abrir e salvar no `.estr`; abrir aceita o `.estructo.json` (importa e pede o nome no primeiro Salvar).
- Medição no edifício sintético (10 pavimentos × 20 pilares × 30 vigas × 15 lajes, máquina da nuvem, SQLite 3.53.1):
  salvar 36 ms, abrir 49 ms, gravar uma alteração 10 ms, copiar o trabalho 6 ms, reabrir 12 ms. Falta medir no
  Predator e registrar a versão do SQLite do Python 3.13 do Windows (limite do ADR: 200 ms por alteração).
- Testes: `tests/test_arquivo_projeto.py` (ida e volta por igualdade com cópia profunda; contagens à mão) e o teste de
  compactar/restaurar pela janela em `tests/test_menu_ferramentas.py`.
- Revisor: rodada 1 REPROVADO (caminho com `#`/`?`/`%` quebrava a URI; recuperação falhava com journal pendente; ID
  repetido perdia dados ao salvar; resultados iguais se perdiam no compactar; `de_arquivo` apagava diferenças e
  resultados; numpy usado nos testes sem estar nos requisitos), corrigido.
  Rodada 2 APROVADO.
- Pendências: o `ArquivoProjeto` ainda não está ligado à janela (o salvar da janela reescreve o arquivo inteiro na
  pasta do usuário e a recuperação automática da interface continua em JSON provisório); sem nova tentativa quando o
  OneDrive ou o antivírus seguram o arquivo no `os.replace`; projeto emitido com esquema antigo é recusado na janela
  se o usuário não confirmar (o ADR pede abrir só para leitura; mais conservador); `compactar` migra sem pedir
  confirmação; a coluna `revisao` não é conferida contra os dados; JSON importado não marca o projeto como não salvo.
  Abrir um arquivo com transação interrompida desfaz o journal no próprio arquivo do usuário (é o comportamento
  correto do SQLite, mas é escrita ao abrir); `criar` e `de_arquivo` apagam um trabalho que tenha sobrado de queda (a
  janela terá de oferecer `recuperar` antes); mudança futura de esquema sobe `VERSAO_ESQUEMA` com migração.

## 09/11/2026 — H.4c [validação] (= K.1): especificação do modelo analítico
- `docs/analise/MODELO-ANALITICO.md`: contrato `AnalysisSnapshot` desde o G01, sem código. Referencial (X, Y em
  planta, Z para cima, cota da instância da planta), unidades do ADR-0001, eixos locais da barra (vetor de
  orientação para viga, pilar e inclinada) e convenção de sinais interna, com a conversão para "momento positivo
  traciona embaixo" nos consumidores.
- Nós (centroide do lance do pilar, pontas, cruzamentos e apoios das vigas, fusão por TOL só no mesmo corpo), barras
  (pórtico, grelha, elo rígido; liberações, molas, modificadores ELU/ELS), seções analíticas (J por Saint-Venant,
  Timoshenko & Goodier), offsets e trechos rígidos (P4, T1, T2), vínculos da base por `Pilar.vinculo` (P18),
  diafragma em duas formas (P16 ou mestre–escravo), grelha do pavimento e transferência ao pórtico com balanço
  (ANA-02), origem muitos-para-muitos com intervalo, ocorrência e sentido, IDs estáveis derivados da origem, hash e
  procedência ligados ao `revisoes.Snapshot`, diagnósticos do gerador e a tabela do que já existe no modelo físico
  (nenhum campo novo é preciso no G01; faltam critérios).
- D-22 (DUVIDAS): cota do eixo da viga no pórtico; proposta no centroide com offset vertical (fiel à geometria).
- Revisor: rodada 1 REPROVADO (P18 lia 0 como "livre", o que deixaria o pilar sem apoio vertical; Q2 contradizia a
  regra de nós do pilar; pilares não retangulares e Iyz não tinham como gerar seção; MULAXI por ELU/ELS não
  representa casos com rigidezes diferentes), corrigido com conjuntos de rigidez por caso, offset vertical sem nó
  a mais, Iyz e eixos principais, campo novo de seção do pilar não retangular e 0 do P18 a conferir no CT-C5.
  Rodada 2 APROVADO (ajustes de texto aplicados).
- Pendência: `docs/validacao/parametros-calibracao.md` ainda cita "G01 e G02" para solver e gerador; pelo
  PLANEJAMENTO 16 são G04 e G05.
- Perguntas Q1 a Q5 na seção 12 da especificação.

AGUARDA VALIDAÇÃO: Eng. Rodrigo aprovar a especificação do modelo analítico (H.4c) e responder Q1 a Q5 (sinais, cota
do eixo da viga, diafragma, ordem do gerador, pilar nascendo em laje).

## 09/11/2026 — H.4b (= G.1): diferenças alimentando a invalidação
- `estructo/modelo/invalidacao.py` (sem Qt): cada comando confirmado, desfeito ou refeito pelo `Historico` gera uma
  `Invalidacao` (em `Historico.invalidacoes`): plantas de fôrmas alteradas (para o pilar, todas por onde passa antes e
  depois), se o global é obrigatório (vem do plano do D.2P, pelas assinaturas) e as folhas. Folhas emitidas passam a
  "Atualizar" (PRC-04); as não emitidas entram na contagem de desatualizadas do plano.
- A janela Dados do edifício (`SubstituirEdificio`) também invalida, comparando as assinaturas de fôrmas, e deixou de
  sobrescrever anotações, folhas e o registro do processamento, que ela não edita.
- `montar_plano` conta como "a atualizar" as folhas emitidas e as que já passaram a "Atualizar".
- Hipótese D-21 (DUVIDAS): desfazer também marca as folhas e nunca volta a "Emitida"; o processamento segue a
  equivalência da 8.3 (desfazer até o conteúdo do último global libera o processamento do pavimento).
- Testes: `tests/test_invalidacao.py` (12), plantas e estados esperados escritos à mão.
- Revisor: rodada 1 REPROVADO (plano contava 0 folhas a atualizar depois da invalidação; a janela do edifício não
  marcava folhas; a hipótese do desfazer não estava registrada e o global obrigatório não seguia o plano),
  corrigido; rodada 2 APROVADO.
- Pendências: critérios e biblioteca (`SubstituirCriterios`, `SubstituirPorBiblioteca`) não marcam as folhas (o plano
  acusa pelas assinaturas; entra com o G11A); se `invalidar` falhar depois da confirmação, o erro sobe com o comando
  já aplicado; `Historico.invalidacoes` não é gravada nem lida por tela ainda (será a fonte da marca de prancha
  desatualizada no G11A).

## 08/11/2026 — H.4: revisões e snapshots imutáveis
- `estructo/modelo/revisoes.py` (sem Qt): cada comando confirmado avança a revisão do projeto, e os elementos
  criados ou alterados (inclusive por propagação) recebem essa revisão; desfazer devolve ao elemento a revisão do
  conteúdo de antes, e a do projeto continua subindo.
- `congelar` gera um `Snapshot` congelado (JSON canônico, SHA-256, revisão de origem); `edificio()` e `dados()`
  devolvem cópias novas. A `Procedencia` (revisão e hash) identifica o resultado: com o modelo em r43, um resultado
  de r42 continua r42 e só vale como atual se o conteúdo for equivalente (8.3).
- Hash pela fronteira do D-16 e do `estructo.processamento`: fora a documentação e o registro do processamento
  (`FORA_DA_ASSINATURA`), as revisões dos elementos e a ordem das listas; números iguais (1 e 1,0; 0,0 e −0,0) dão o
  mesmo hash; entram todos os critérios do projeto (igual ao plano do D.2P) e a norma. Materiais, regiões e incêndio
  do projeto ficam fora até o rastreio de dependências (nenhum cálculo os lê ainda).
- `Diferenca.campos_alterados` ignora `revisao`.
- Testes: `tests/test_revisoes.py` (10), contagens de revisão à mão e o caso r42/r43.
- Revisor: rodada 1 REPROVADO (o hash incluía anotações, folhas e o registro do processamento, e um global
  registrado deixaria todo resultado desatualizado), corrigido; rodada 2 APROVADO.
- Pendência do H.2 achada aqui: duas diferenças planejadas sobre o mesmo estado e executadas em sequência; a segunda
  sobrescreve a primeira e o desfazer usa um "antes" velho. Recusar diferença cujo "antes" não bate com o modelo.

## 08/11/2026 — H.3: pavimento tipo com exceções por ocorrência
- `estructo/modelo/pavimento_tipo.py` (sem Qt): o elemento do tipo vale nas N ocorrências sem duplicar dados; editar
  uma ocorrência grava `excecoes["<pavimento_id>#<n>"] = {campo: valor}` no próprio elemento (passa pela diferença,
  pelo rollback e pelo desfazer do H.2). `resolver`, `elementos_da_ocorrencia`, `listar_excecoes` (a lista visível),
  `alterar_ocorrencia`, `remover_excecao` e `ocorrencias_alteradas` (para a planta e o 3D das fases I e J).
- Regras adotadas (hipóteses):
  - campo editado no tipo vale em todas as ocorrências, menos onde uma exceção fixou o mesmo campo;
  - não variam por ocorrência: ID, nome, revisão, relações, nasce/morre e lances; no pilar, também posição, giro,
    inserção, forma, inclinação e apoio da base (mudar isso numa ocorrência seria outro pilar); a seção (`b`, `h`)
    do lance pode variar;
  - planta com uma ocorrência só não tem exceção (edita-se o elemento);
  - repetições reduzidas deixam a exceção órfã como aviso, sem apagar o dado.
- Validação: chave só na forma canônica; elemento resolvido validado em cada ocorrência; relações (abertura na laje,
  apoios, furos) validadas na ocorrência com exceção. Arquivo e cópia de edifício preservam as exceções.
- Testes: `tests/test_pavimento_tipo.py` (15), valor esperado por ocorrência escrito à mão.
- Revisor: rodada 1 REPROVADO (relações não validadas na ocorrência; chaves do arquivo com dígito Unicode ou zero à
  esquerda; geometria da exceção sem normalizar no arquivo), corrigido; rodada 2 APROVADO.
- Pendências: pilar com exceção no Tipo não pode ser encurtado sem antes remover a exceção (a interface do J.4 deve
  oferecer "remover exceções" junto); `copiar` leva as exceções do original para a cópia; erro igual no tipo e na
  ocorrência aparece uma vez só; a marca visual da exceção na planta e no 3D entra nas fases I e J.

## 08/11/2026 — H.2: comandos de domínio com diferença, rollback, desfazer e refazer
- `estructo/modelo/comandos.py` (sem Qt): planejadores `criar`, `alterar`, `mover`, `copiar` e `apagar` devolvem uma
  `Diferenca` (criados, alterados com antes e depois, apagados) sem mexer no modelo; `aplicar` e `reverter` são o
  único caminho de escrita. `apagar` recusa quando há dependentes, ou propaga (tira a referência e apaga as
  aberturas da laje). `copiar` passa as relações internas para as cópias e mantém as externas.
- `Historico` (um por projeto, acha o edifício pelo ID): `executar` é atômico, confere os IDs, guarda um instantâneo
  e restaura em qualquer falha; recusa quando a validação ganha erro novo. Desfazer e refazer avançam a revisão do
  projeto. A revisão do elemento fica para o H.4 (`revisao` não se altera por comando).
- Borda: `ComandoDominio` em `estructo_ui/desfazer.py` liga o histórico ao `QUndoStack`; inserir pilar e inserir viga
  na janela passam pelo domínio e avisam na barra quando recusados.
- Testes: `tests/test_comandos_dominio.py` (20), estados esperados escritos à mão e desfazer comparado com cópia
  profunda do estado anterior.
- Revisor: rodada 1 REPROVADO (rollback não atômico quando a validação quebrava ou a diferença estava obsoleta),
  corrigido; rodada 2 APROVADO.
- Pendências (lista do revisor):
  - depois de um comando fora do domínio empurrado sobre um desfazer, o `refazer` do Historico guarda uma diferença
    que o `QUndoStack` já descartou (sem estado errado nos testes);
  - a janela Dados do edifício (`SubstituirEdificio`) troca os objetos; referência antiga na pilha pode ficar órfã
    (já existia com `InserirNaLista`);
  - o desfazer de `alterar` devolve o mesmo elemento, mas os objetos internos (ex.: `LancePilar`) são cópias;
  - viga copiada sozinha mantém os apoios originais mesmo deslocada (a coincidência geométrica é o J.6);
  - o inspector ainda altera propriedades por `AlterarValor` e `TrocarEstado`, fora do domínio (entra com o J.4);
  - se o `undo()` de um `ComandoDominio` falhar (edifício removido por fora), o índice do `QUndoStack` anda mesmo assim.

## 08/11/2026 — H.1: elementos físicos com ID, revisão e relações por ID
- `estructo/modelo/elementos.py`: campo `revisao` em pilar e viga; viga ganhou eixo em planta (`pontos`) e `apoios`
  por ID; classes novas `Laje` (contorno poligonal, furos, espessura, rebaixo positivo para baixo, `vigas_contorno`)
  e `Abertura` (elemento com ID hospedado numa laje). `Pavimento` ganhou `lajes` e `aberturas`.
- Contrato PhysicalElement (PLANEJAMENTO 8.2): `ElementoFisico` (ID, revisão, tipo, plantas, geometria, fck por
  planta, seção, relações), `elementos_fisicos`, `indice_por_id` e `dependentes` (base do H.2).
- Validação: contorno e furos simples, furo e abertura estritamente dentro da laje, sem sobreposição; eixo de viga
  sem trecho nulo nem cruzamento (viga sem eixo é aviso, lançamento gráfico no G05A); apoio só em pilar que chega à
  planta ou em viga da mesma planta; vigas do contorno da mesma planta; ID único no projeto; revisão inteira ≥ 0;
  referências malformadas no arquivo acusadas sem exceção.
- `estructo/geometria/poligonos.py`: área pelo laço, ponto em polígono, interseção de segmentos com tolerância de
  1 µm em distância, polígono simples, contenção e sobreposição.
- Arquivo provisório, cópia de edifício (todas as relações religadas), janela Dados do edifício e template
  (não leva lajes nem aberturas) atualizados.
- Testes: `tests/test_elementos_fisicos.py` (36), oráculos à mão (área do L por retângulos, cotas do pilar somadas).
- Revisor: rodada 1 REPROVADO (template levava lajes com relações pendentes; tolerância geométrica crescia com a
  razão entre lados e aceitava contorno que se cruza), corrigido; rodada 2 APROVADO (comparação com aritmética exata
  em 200 mil pares sem falso negativo).
- Nova dúvida D-20 (pilar como apoio na planta em que nasce), hipótese conservadora adotada.
- Pendência anotada: `nome` que não é texto vindo do arquivo ainda quebra a validação (pilar, viga, laje, abertura).

## 08/11/2026 — E.10 validado: G00 aceito
- VALIDADO por Eng. Rodrigo em 08/11/2026 ("ACEITO O E.10"): G00 aceito com os abertos da seção 2 do G00-ACEITE;
  ordem G01 → G02 → G05A → G05 com o R1 adiado; ADR-0004 (SQLite) e ADR-0006 (extrusões e `QGraphicsView`)
  aprovados; ADR-0005 aprovado no caminho (ensaio VTK × three.js), com a escolha final depois do I.2; G05 aceito em
  duas partes (K.8); especificação do modelo analítico adiantada para o G01 (H.4c).
- Tag `g00-aceito` a criar pelo Eng. Rodrigo sobre o commit da main deste registro.
- Próximo: H.1.

## 08/11/2026 — Respostas às dúvidas D-05, D-06, D-07, D-14 (parcial), D-15, D-16, D-18 (parcial) e D-19
- VALIDADO por Eng. Rodrigo em 08/11/2026 (D-05): sem o remapeamento de camadas do TQS. Níveis pré-definidos por
  elemento (fôrmas e armaduras) e um arquivo único de configuração que converte nível em cor ou pena impressa e
  camada do DXF na geração da planta e na emissão de PDF e DXF. Registrado em DUVIDAS, PADRAO-DESENHO-ARMACAO
  (3.1 e 9) e no novo item F.5.
- VALIDADO por Eng. Rodrigo em 08/11/2026 (D-06): perdas de 7,5 % como padrão no resumo de aço
  (`PERDAS_PADRAO`). O teste da massa nominal passou a pedir perdas 0 explicitamente (o oráculo não mudou) e
  ganhou o caso padrão com oráculo manual (70 kgf e 29 kgf). 
- VALIDADO por Eng. Rodrigo em 08/11/2026 (D-07): vale a hipótese; sem o campo `RD=`, raio de dobra pela NBR 6118
  por bitola e aço (G03). O F.1 segue aberto só com a D-08.
- D-14 (parcial, 08/11/2026): carimbo 180 × 120 mm e campo "Peças detalhadas" de 160 mm como padrão provisório em
  `CriteriosPranchas` (campo novo `largura_campo_pecas`, na janela e validado contra a largura do selo); acréscimo de
  peso 7,5 % (D-06). Teste com o oráculo do print. O modelo de folha e carimbo do escritório virá depois.
- D-15: vento pela NBR 6123:2023 (texto na pasta privada, fora do repositório); PLANEJAMENTO 6.4 e 22.1 atualizados.
- D-16: qualquer alteração que mude as considerações dos esforços obriga o global, até o nome do edifício, pavimentos e
  pilares novos e critérios. `estructo/processamento.py` passou a comparar nomes, "detalhar", justificativa de
  cobrimento, textos do vento e os critérios do projeto (parâmetro `criterios`, passado pela janela de
  processamento). Testes que diziam "nome não vence o global" foram trocados pela decisão; caso novo para critério.
- D-18 (parcial): critério `grelha_espacamento_macica` = 0,35 m (Análise e Lajes na Central). Nervuradas e treliçadas
  recebem padrão próprio quando esses tipos de laje entrarem; `GRE_redtor` segue para o CT-C3.
- D-19: hipótese aceita (unidade de papel em cm).

## 08/11/2026 — E.3 concluído: ficha do Predator
- O Eng. Rodrigo rodou `tools/sistema.py --nome predator-helios-300` no notebook; arquivo trazido para
  `docs/hardware/predator-helios-300.md` (fim de linha convertido para LF). Windows 11, i7-11800H, 16 núcleos lógicos,
  15,8 GB, Intel UHD + RTX 3070 Laptop, telas 1920 × 1080 a 60 Hz e 144 Hz, Python 3.13.2, PySide6 6.12.0.
- O G00-ACEITE deixa de listar a ficha como aberta.

## 08/11/2026 — E.10 [validação] Aceite do G00 e proposta do G01, G02, G05A e G05
- Pedido do Eng. Rodrigo (08/11/2026): começar o modelador gráfico, o 3D e a geração da grelha e do pórtico espacial.
- `docs/gates/G00-ACEITE.md`: o que o G00 pede, onde está cada entrega, os abertos que não impedem o G01
  (E.9b, ficha do Predator, F.1, F.4, D-16, D-18, D-19) e a mudança de ordem em relação ao D-01 (R1 adiado).
- ROADMAP: fases H (G01), I (G02), J (G05A) e K (G05 sem esforços), cada uma com aceite `[validação]`.
  O H.4 (revisões e snapshots imutáveis) e o H.4c (especificação analítica, antes K.1) entraram por pedido do
  revisor; o G.1 virou H.4b e o G.15 entrou no H.5.
- Revisor: rodada 1 REPROVADO (faltavam snapshots e a especificação analítica no G01), rodada 2 APROVADO.
- ADRs propostos (estado Proposto):
  - ADR-0004: projeto num pacote SQLite com diferenças e revisões; resultados em arrays por hash ao lado;
  - ADR-0005: ensaio VTK × QWebEngine com three.js no Predator, escolha pela medida, inclinação VTK;
  - ADR-0006: sólidos por extrusão em numpy e planta de lançamento em `QGraphicsView`, kernel e motor
    vetorial continuam no G03.
- Sem código novo.
- AGUARDA VALIDAÇÃO: Eng. Rodrigo aceitar o G00 (tag `g00-aceito`), confirmar a ordem G01 → G02 → G05A → G05
  adiando o R1, e aprovar ou corrigir os ADR-0004, ADR-0005 e ADR-0006.

## 08/11/2026 — F.2 e F.3: catálogo de estilos de armação e formatador de ferros (texto puro)
- Ordem do Eng. Rodrigo (08/11/2026, decisão no thread): adiantar F.2 e F.3 enquanto ele processa o CT-17 no TQS.
  O F.1 [validação] continua aberto; nada aqui depende das dúvidas D-05 a D-08.
- F.2: `estructo/desenho/dados/armacao-padrao.json`, com as 20 categorias da tabela 3.2 (níveis TQS e cores
  observados), os 4 tipos de linha (3.3) e 8 estilos de texto em mm de papel (4.1). Leitura e validação estão em
  `estructo/desenho/estilos_armacao.py`. O arquivo do escritório é uma cópia editável. Onde a 4.1 dá uma faixa,
  o padrão é o valor observado nas vigas a 1:50: texto de barras na seção 1,8 mm (9/50) e título 6,8 mm (34/50).
- F.3: `estructo/desenho/ferros.py`, com a chamada de barra (4.2), a tabela de ferros (7.1) e o resumo de aço (7.2).
  - Massa linear = 7850 kg/m³ × π·ø²/4 (NBR 7480).
  - Perdas: campo explícito, zero por padrão (D-06).
  - Oráculos manuais nos testes.
- Revisor, rodada 1: REPROVADO por um achado bloqueante, já corrigido.
  - Os tipos de linha estavam em mm, mas a 3.3 fala de unidade de papel do DXF, que é cm. Agora a tracejada é
    10/−3 mm. Os eixos ficam marcados como hipótese, e a dúvida foi registrada como D-19.
- Também atendidos da lista do revisor:
  - nota por categoria onde a 3.2 tem mais de uma cor ou camada;
  - bitolas conferidas contra a lista nominal da NBR 7480, por aço;
  - booleano recusado no espaçamento e na bitola;
  - perdas sempre à vista no resumo;
  - marca repetida recusada também no resumo;
  - regra de arredondamento do total documentada;
  - validação do padrão de linha;
  - categorias e estilos obrigatórios no arquivo do escritório;
  - teste da massa linear contra valores de catálogo.
- Revisor, rodada 2: APROVADO.
- Observação: no exemplo do TQS, ø10 com 106 m dá 66 kgf. Pela massa nominal dá 65,35 kgf. A diferença deve vir do
  comprimento sem arredondar ou das perdas. Fica para conferir com a D-06 e com uma tabela real, sem ajustar o
  oráculo.

## 08/11/2026 — E.9 Primeiro extrator do TQS: reações de pilares do GREANA01.LST
- `estructo/tqs/__init__.py`: `ValorLido` (valor e casas impressas, `meia_unidade` para o atol de arredondamento da
  TOLERANCIAS 1), leitura de bytes em UTF-8 ou ISO-8859-1, nomes normalizados, `validar_fator` (D-17).
- `estructo/tqs/greana.py`: reaproveitado de `importacao_tqs/greana.py` do CalcPunc (varrido: sem chaves, URLs ou
  dados de cliente). Lê casos, reações (Mx, My, Fz) e a linha Total, detecta a unidade impressa (tf ou kN), descarta o
  cabeçalho do cliente e converte para kN·m e kN com o fator do caso, levando junto o atol de arredondamento. A
  conferência ΣFz = Total usa folga de meia unidade por parcela, em vez dos 0,01 tf fixos do CalcPunc.
- Testes em listagens sintéticas (`tests/test_tqs_greana.py`), com cálculo manual da conversão
  (30,28 tf × 9,80665 = 296,945362 kN). Nenhuma listagem real entra no repositório.
- Revisor, rodada 1: REPROVADO por dois achados, ambos corrigidos.
  - Unidade impressa em formato não reconhecido virava tf. Agora fica marcada como "desconhecida" e a conversão
    recusa. Sem unidade impressa, só converte com `assumir_tf=True`, hipótese a registrar no manifesto.
  - Uma seção LOCAL sobrescrevia a GLOBAL do mesmo caso. Agora vale a GLOBAL, em qualquer ordem.
- Também atendidos da lista do revisor:
  - a tabela sem Total termina na primeira linha que não é dado e não lê outras tabelas;
  - o fator é sempre validado, na faixa de 9,7 a 9,9;
  - as três unidades precisam ser coerentes;
  - o cabeçalho de página repetido é pulado e não vira título nem dado;
  - caso LOCAL não é convertido.
- Os hashes das fontes ficam com o comparador (antes previsto "com o E.9").
- Revisor, rodada 2: APROVADO.
  - Atendidos depois da aprovação: títulos de coluna e unidade repetidos depois da quebra de página são pulados, e a
    seção repetida "(continuação)" se junta à anterior.
  - Fica para o E.9b: unidade dentro do título da coluna, como `Mx(tfm)`, hoje recusada; calibrar com as listagens
    reais.
  - Fica para o comparador: tratar "Total não encontrada" e "ΣFz não confere" como bloqueio do caso.
- Pendência: E.9b. A pasta `C:\TQS\MODELO-PADRÃO-ESTRUCTO` ainda não tem listagens (conferido em 08/11/2026); os
  demais extratores dependem de o Eng. Rodrigo processar o CT-17 e entregar as listagens no `estructo-baselines`.

## 08/11/2026 — Pedidos de interface: cotas pelo pé-direito, botões grandes e ícones próprios
- Pavimentos (pedido do Eng. Rodrigo): o usuário define só o pé-direito; as cotas absolutas se encadeiam sozinhas
  (`cotas_encadeadas` em `estructo/modelo`). Editar a coluna Cota desloca o edifício inteiro (Z global) sem mudar
  nenhum pé-direito; remover ou acrescentar pavimento reencadeia. O botão "Recalcular cotas" saiu. Testes com oráculo
  manual em `tests/test_pavimentos.py`. Captura `docs/capturas/pavimentos-pe-direito.png`.
- Ribbon: aba com até 12 comandos mostra os botões em tamanho grande (`tamanhos_na_tela`), como na aba Modelo.
  `ajustar_grupos` ganhou proteção contra reentrada e o `resizeEvent` só reajusta quando a largura muda.
- Ícones: 158 SVGs novos (63 da etapa Modelo e 95 das demais etapas, da aba Ver e das abas contextuais); o ribbon
  passa de 38 para 184 ícones distintos em 210 comandos. No Dimensionamento, cada elemento tem o seu ícone de
  dimensionar; Resultados, Por quê? e Memorial repetem o ícone entre os elementos (mesmo comando).
- Observação: `test_nenhum_rotulo_do_ribbon_cortado[500]` leva cerca de 75 s na suíte completa também no main
  (sozinho, 0,2 s): o primeiro `qtbot.wait` processa o acúmulo de widgets dos testes anteriores. Não é travamento.
- Central de critérios (pedidos do Eng. Rodrigo, referência: editor de critérios do TQS): árvore à esquerda com os
  critérios por elemento (`CATEGORIAS` e `da_categoria` em `estructo/criterios.py`: Gerais, Análise, Vigas, Pilares,
  Lajes, Fundações, Formas, Armações, Desenho, Plotagem; um critério aparece em cada elemento que afeta). Formas,
  Armações, Desenho e Plotagem ficam vazias até os motores trazerem critérios. "+ Edifício" põe um edifício numa
  coluna ao lado do Padrão com o valor efetivo nele; as diferenças ficam em destaque (`comparar_com_padrao`).
  Testes em `tests/test_criterios_por_elemento.py`. Captura `docs/capturas/criterios-por-elemento-comparacao.png`.
- Suíte: 738 passando.

## 08/11/2026 — E.8 Roteiros dos casos CT-C1 a CT-C5 e CT-01 a CT-04 [validação]
- `docs/validacao/casos/ROTEIROS-E8.md`: avaliação pelo nome dos edifícios de exemplo de `C:\TQSW\USUARIO\TESTE`
  (nenhum aberto; `Pratico_Pronto.TQS` proposto para o CT-17), regras comuns, cinco casos calibradores com rodadas
  que variam um parâmetro do mapa de calibração por vez, quatro casos elementares com oráculo analítico, ordem de
  execução.

- VALIDADO pelo Eng. Rodrigo em 08/11/2026: saídas na pasta ESPACIAL; CT-17 = MODELO-PADRÃO-ESTRUCTO
  (`C:\TQS\MODELO-PADRÃO-ESTRUCTO`); geometria, cargas e ordem aprovadas; cargas em tf (D-17 resolvida, 9,80665).

## 08/11/2026 — E.7 Proposta de tolerâncias [validação]
- `docs/validacao/TOLERANCIAS.md`, versão 1, ainda PROPOSTA. Métrica |E − T| ≤ atol + rtol × escala. O atol soma o
  arredondamento da listagem do TQS e um piso de fração do maior valor do grupo. São 18 grandezas, da geometria
  (exata a 1 mm) aos desenhos.
- Valores centrais propostos: somatórios e soma de reações 0,1 %; reações 1 %; esforços em barras e deslocamentos
  horizontais 2 %; lajes e torção 5 %; γz ±0,01; aço requerido 3 %; comprimentos de barra ±1 cm.

- VALIDADO pelo Eng. Rodrigo em 08/11/2026: tabela aceita; piso do atol pela fração do maior valor do grupo.
  `TOLERANCIAS_APROVADAS` = ("docs/validacao/TOLERANCIAS.md v1",); o aceite de casos fica liberado.

## 08/11/2026 — E.6 Mapa dos parâmetros de calibração do TQS
- `docs/validacao/parametros-calibracao.md`: 20 parâmetros do pórtico, 15 da grelha, 2 de trechos rígidos e os
  arquivos de casos e combinações. Para cada um: chave do TQS, valor padrão da V22 lido na instalação (somente
  leitura), efeito, equivalente no Estructo e caso calibrador. Proposta de CT-C1 a CT-C5 para o E.8.
- Padrões que mais pesam na comparação: flexibilização viga–pilar ligada (LEPMOL 1,5; REDMOL 1,0), MULAXI 3 nos
  casos verticais, divisor de torção 100 nas vigas e 6 nas barras de laje, redutores ELU 0,4/0,8/0,3 e ELS 1,0,
  apoio elástico independente nas grelhas.
- Já existem no Estructo: redutores ELU nos critérios (C.7), divisor de torção, engastes, mesa e vínculos elásticos
  por elemento. O resto é do gerador do pórtico e da grelha (G02).
- D-18 aberta: malha das lajes e `GRE_redtor` em arquivo de posição fixa; o CT-C3 confirma.
- Pendências: nenhum código novo, só documento. Próximo: E.7 [validação], tolerâncias.

## 08/11/2026 — E.5 Protocolo TQS e esquema do manifesto de caso
- `docs/validacao/PROTOCOLO-TQS.md`: papéis, o que fica no repositório privado `estructo-baselines`, configuração
  equivalente (VAL-00) com as decisões do delta (γp 1,2, vento NBR 6123:1988, KL3 = 3), fontes aceitas, organização
  das pastas, estados do caso, comparação e classificação de divergências, ordem dos casos.
- `estructo/validacao/manifesto.py` (sem Qt): manifesto em JSON com validação por estado (rascunho, executado,
  conferido, aceito), perfil 2014 obrigatório em VAL-04 a VAL-07, unidades de origem pelo ADR-0001, fator tf→kN da
  D-17 exigido para fonte em tf, caminhos relativos ao repositório privado, LAYERST recusado, hash canônico do
  manifesto e conferência dos SHA-256 das fontes (baseline imutável).
- Testes: `tests/test_manifesto.py` com manifestos fictícios; oráculo do SHA-256 pelo exemplo "abc" da FIPS 180-4.
- Revisão 1 reprovada e corrigida: tipos do JSON conferidos campo a campo (erro vira ManifestoInvalido, nunca
  TypeError), fator tf→kN inteiro normalizado para float, `fullmatch` no caso e no SHA, registro
  `TOLERANCIAS_APROVADAS` vazio até o E.7 (hoje nenhum caso pode ser aceito, e há teste disso), aceite com o hash do
  conteúdo aceito (editar depois invalida), `build_estructo` exigido no aceite, tipos `modelo_tqs` e `estructo`.
- Pendências: tolerâncias (E.7) e extratores (E.9) entram depois; hashes da extração, dos resultados e do relatório
  entram com o E.9 e o comparador.
- Revisão 2 aprovada. Achados baixos corrigidos: LAYERST com espaço ou ponto final, fonte repetida sem diferenciar
  maiúsculas (e igual à entrada), justificativa vazia, conferência fora de estado, fator enorme, chave repetida no
  JSON. Ficam na lista: aceite com data futura e dicts mutáveis dentro do manifesto congelado.

## 08/11/2026 — E.4 Delta da NBR 6118: expressão de kₑ lida no PDF da 2023 [validação]
- O PDF da 2023 estava na pasta de referências do Eng. Rodrigo (cópia para a pasta privada, fora do repositório).
  Páginas do 19.5.3.2 e 19.5.3.3 lidas: kₑ = 1 + √(20/d) ≤ 2 (d em cm), ρ ≤ 0,02, σcp = (σcp,x + σcp,y)/2 ≤ 3,5 MPa.
  O teto de kₑ reduz τRd1 em lajes com d < 20 cm (17 % com d = 10 cm) em relação à 2014. Delta atualizado; a
  pergunta 4 da validação (kₑ) saiu.
- VALIDADO por Eng. Rodrigo em 08/11/2026: a sapata mínima do perfil do TQS (60/20 → 80/40) vem da NBR 6122.
- Códigos do TQS lidos na ajuda do V22 instalado (só leitura, a pedido do Eng. Rodrigo): vento 0 = NBR 6123 (1988); KL3 = 3 é a ancoragem dos negativos de lajes pela 6118:2014 em boa aderência. Os códigos 4 e 6 do perfil 2023 não constam da ajuda do V22.
- VALIDADO por Eng. Rodrigo em 08/11/2026: γp no perfil 2014 como na norma (1,2 desfavorável, 0,9 favorável); critério de corte aceito (entra no perfil 2014 só o que muda grandeza comparada com o TQS). E.4 concluído.

## 08/11/2026 — E.4 Delta da NBR 6118: reconferência no texto real da 2023 e no PDF da Emenda [validação]
- O Eng. Rodrigo enviou o PDF com texto da NBR 6118:2023 (versão corrigida 2) e o PDF da Emenda 1:2026 (pasta
  privada, fora do repositório), porque a transcrição em Markdown usada antes perdeu equações e trechos.
- A comparação 2014 × 2023 foi refeita contra o texto do PDF da 2023 e as 84 alterações da Emenda foram relidas no
  PDF. As conclusões do delta se mantêm (15.7.3 com Ec, 15.8.1, 19.4.1, 9.6.1.2.1, 17.2.4.3.2, 18.3.6, 20.1, 14.7.7,
  22.6.4.1.2, 22.7.4.1.2 a 22.7.4.1.4, 19.5.3.2 com σcp por direção e 1 MPa, conferidos no texto).
- Correções: 9.5.2.1 inverte a regra do traspasse de diâmetros diferentes (2014: barra de maior diâmetro; 2023: de
  menor); 18.2.4 da Emenda muda os ganchos do estribo suplementar (135° a 180°) e cria a alternativa da figura 18.2 b);
  20.4 da Emenda exige barras de canto com diâmetro ≥ ao do estribo de punção (saiu de "só redação"). Redação mais
  precisa do γp (1,1 só no ato da protensão, 17.2.4.3.1 e 17.2.4.3.2) e do novo 20.6.
- kₑ (19.5.3.2) continua a confirmar: no PDF da 2023 a expressão é imagem.
- AGUARDA VALIDAÇÃO: as quatro perguntas da seção 6 do delta.

## 08/11/2026 — Pedidos do Eng. Rodrigo: corte esquemático, Fundação obrigatória e tipos de pavimento
- Corte esquemático (Dados do edifício): o desenho se ajusta sozinho à área e sem distorção. Um metro na vertical vale
  o mesmo que na horizontal (o esquema tem 18 m de largura), com a maior escala que cabe e o desenho centrado.
  Ocorrências ordenadas pela cota e topo pelo fim mais alto: repetições que invadem o pavimento de cima não jogam mais o
  desenho para fora da tela. Linha sem cota válida fica fora do desenho, em vez de quebrar a pintura; cota inteira
  vinda do código vira número na tabela.
- Todo edifício tem o pavimento Fundação: `garantir_fundacao` (criado com o edifício, a 1 m abaixo do mais baixo, e
  acrescentado na janela a edifícios e templates antigos) e `problemas_fundacao` (tem que existir, ser um só e ser o
  mais baixo; segura o OK na janela). A linha da única Fundação não se remove.
- Tipos de pavimento novos: Subsolo, Garagem, Primeiro, Mezanino, Penthouse, Barrilete, Casa de Máquinas e
  Reservatório. No corte, Penthouse, Barrilete, Casa de Máquinas e Reservatório ficam reduzidos ao vão central, como
  o Ático.
- Testes: 629 passaram. Captura em `docs/capturas/corte-esquematico-08-11.png`.

## 08/11/2026 — E.4 Delta da NBR 6118: comparação com o texto da 2014 [validação]
- O Eng. Rodrigo enviou o texto da NBR 6118:2014 (pasta privada, fora do repositório). Comparação item a item por
  script (cerca de 490 itens em comum) e leitura de todos os itens com diferença e das 84 alterações da Emenda 1.
- `docs/normas/delta-6118-2014-2026.md` reescrito: cada chave do perfil do TQS com o que a norma diz; a punção, os
  pilares (15.7.3 com Ec e 15.8.1 com γn1 só na 2ª ordem) e a suspensão mudam; ancoragem em lajes e sapata mínima
  não estão no texto; γp = 1,2 já na tabela 11.1 da 2014 (o 1,1 é critério do TQS). Itens da Emenda comparados com a
  2014 (vários só repetem a 2014; δ ≥ 0,90 em nós móveis cai). Nova seção com as diferenças 2014 → 2023 fora da Emenda
  (ηc acima de C40, 14.7.7, 22.6.4.1.2, 22.7.4.1.3, 22.7.4.1.4, 18.3.2.4, entre outras). Revisor: rodada 1
  reprovou (17.3.3.2 e 17.5.1.4.1 já estavam na 2014; faltava o 22.7.4.1.3; alcance do 20.1; 18.3.2.4.1; 9.4.6.1);
  corrigido.
- `docs/inventario/NBR6118-2023-EMENDA1.md`: coluna 2014 → 2023 agora com fonte; 15.7.3 corrigido (não é igual).
- AGUARDA VALIDAÇÃO: códigos do TQS (vento 0/4, ancoragem em lajes 3/6) e origem da sapata mínima; γp do perfil 2014
  (1,2 da norma ou 1,1 do TQS); critério de corte do perfil 2014; expressão de kₑ (19.5.3.2), ilegível no texto da 2023.

## 08/11/2026 — E.4 Delta da NBR 6118 2014 → 2023 com a Emenda 1 [validação]
- `docs/normas/delta-6118-2014-2026.md` (nome do PLANEJAMENTO 19.1A): fontes e o que cada uma prova; diferenças dos
  perfis 2014 e 2023 da instalação do TQS conferidas linha a linha (vento, punção, ancoragem em lajes, pilares,
  suspensão, sapata mínima, ponderação da protensão); itens de materiais e durabilidade já aplicados; as 84 alterações
  da Emenda 1, separadas em editoriais e técnicas, com o efeito e a decisão para o perfil 2014. Só números de itens e
  resumos próprios, sem texto da norma.
- O texto da edição de 2014 não está no projeto: nada é afirmado sobre a 2014, a coluna do item na 2014 fica "a
  confirmar" e os itens técnicos entram no perfil 2014 só "se diferirem".
- Achado: a Emenda manda incluir o 20.5.2, mas o texto incluído tem o título 20.6 (armadura inferior em balanços).
- Revisor: reprovado na rodada 1 (contagem da Emenda, grupos 23.3 e 24.6 trocados, afirmações sobre a 2014 sem fonte,
  efeitos de alguns itens); corrigido na rodada 2.
- Sem código novo.
- AGUARDA VALIDAÇÃO: Eng. Rodrigo (1) envia o texto da NBR 6118:2014 para a pasta privada ou indica os itens que
  mudaram em punção, ancoragem em lajes, pilares, suspensão e ponderação da protensão; (2) esclarece os códigos do TQS
  para vento (0/4) e suspensão (1/2) e a origem da sapata mínima 80/40; (3) aprova o critério de corte do perfil 2014
  (entra o que muda grandeza comparada com o TQS; ficam fora editoriais, requisitos, durabilidade nova e concreto
  simples).

## 08/11/2026 — E.3 Hardware de referência
- `tools/sistema.py --nome <máquina>` grava `docs/hardware/<máquina>.md` com sistema, processador, núcleos lógicos,
  memória, placas de vídeo, telas (resolução física, escala e frequência, pelo Qt) e versões do Python e do Qt. Só
  biblioteca padrão, registro do Windows, PowerShell (`Win32_VideoController`) e o PySide6 já instalado: nenhuma
  dependência nova. Não grava o nome do computador nem do usuário.
- A VRAM do WMI satura em 4 GB (0xFFF00000); nesse caso a ferramenta escreve "não identificada" em vez do número errado.
- `docs/hardware/README.md`: como rodar.
- Testes: `tests/test_sistema.py` (11), com oráculos manuais (16 GiB = 17 179 869 184 bytes; leitura de `/proc/meminfo`,
  `/proc/cpuinfo` e do JSON do WMI com uma e duas placas; tabela completa; gravação sem o nome do computador).
- Pendência: o arquivo da máquina de referência só sai rodando a ferramenta no Predator Helios 300 (ver
  `docs/hardware/README.md`). Isso responde também a resolução do monitor que faltava na P5 do PLANEJAMENTO.
- Revisor: aprovado na rodada 1. Ajustes feitos: saída do PowerShell em UTF-8 (nomes de placa com acento), nome
  inválido sai com mensagem do argparse, teste de privacidade na coleta real. Para o aceite do G00: o arquivo do
  Predator e a resolução do monitor (P5) precisam existir.
- Próximo: E.4 [validação].

## 08/11/2026 — E.2 Matriz consolidada de reaproveitamento
- `docs/inventario/README.md`: lista dos inventários com commit e suíte, regras para todo código trazido, matriz por
  gate (origem, veredito, condição), duplicações a resolver (fator tf → kN, sondagem, estacas, flexão de seção, solver
  de placa) e lacunas que bloqueiam o reaproveitamento (oráculos de fundação, D-17, `MACICOS.PY`, suíte do MuroCalc).
- Correção nos inventários do E.1: os gates citados não seguiam a tabela do PLANEJAMENTO 16. Dimensionamento (seção de
  viga, punção, fundações) passou para o G10, detalhamento para o G10A e o G11, pranchas para o G11A, combinações para o
  G06, memorial para o G10, contenções para o G13 (etapa Geotecnia, TIP-02).
- Sem código novo; suíte do Estructo inalterada (608 testes).
- Revisor: reprovado na rodada 1 (uma citação de gate sobrou no CalcPunc e duas linhas da matriz não batiam com o
  inventário: `plate.py` e `sondagem_pdf.py`); corrigido, com os itens menores, na rodada 2.
- Pedido do Eng. Rodrigo: desconsiderar o Nokkentved, que está junto do FundaCalc. `Nokkentved.md` saiu e o conteúdo
  do `blocos/` (leitura do arquivo de esforços, `Convencao`, simultaneidade, combinações e lacuna de oráculo) foi para
  `FundaCalc.md`.
- Próximo: E.3 (hardware de referência).

## 08/11/2026 — E.1 Inventário dos projetos da família
- Um arquivo por projeto em `docs/inventario/`: `FNSvigas.md`, `CalcPunc.md`, `Nokkentved.md`, `SapCalc.md`,
  `FundaCalc.md` e `MuroCalc.md`, todos com as mesmas oito seções (origem e versão,
  módulos, unidades e sinais, testes rodados, dependências e licenças, cópias divergentes, segredos e o que não entra,
  veredito). Os seis repositórios do GitHub foram lidos no commit indicado em cada arquivo.
- BlocoCalc e ProCalc: desconsiderados pelo Eng. Rodrigo em 08/11/2026; ficam fora do inventário.
- Suítes rodadas (Linux, Python 3.13): FNSvigas 408, CalcPunc 1102, Nokkentved 30, SapCalc 653
  passaram; FundaCalc 349 passaram e 20 pulados (falta a pasta de laudos); MuroCalc 5376 passaram, 6 falharam e 3 com
  erro (um teste só de Windows, um que falha isolado e os outros dependem da ordem; registrado no arquivo).
  Os 3 erros não foram identificados.
- Achados principais:
  - O `fundacalc/blocos/` é a versão mais nova do Nokkentved e é a fonte para trazer código.
  - A convenção de sinais do GREANA (D47 do CalcPunc) é a que o extrator do E.9 precisa preservar.
  - Saídas do TQS e memoriais de terceiros que estão nos repositórios da família ficam fora do Estructo.
- Dúvida nova: D-17, o fator tf → kN da leitura dos arquivos do TQS (10 nos apps, 9,80665 no Estructo).
- Sem código novo; suíte do Estructo inalterada (608 testes).
- Pendências:
  - Comparar a pasta de cada projeto no PC (`D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\`, só leitura) com o commit do GitHub antes de
    trazer código dele.
  - MuroCalc: rodar de novo com `-rE` para identificar os 3 erros e conferir `test_unir_posicoes_869` no CI do Windows.
  - Itens menores da revisão: as diferenças de `lote.py` e `arranjos.py` entre o Nokkentved e o `fundacalc/blocos/`, a
    contagem de arquivos que mudam na cópia `apps/calcvigas`, as linhas do `auditoria.py` e o gate das contenções no MuroCalc.
- Revisor: aprovado na rodada 1, com ajustes menores (fator tf → kN citando a D-17, valor do vento marcado como "a conferir",
  licença do CalculiX unificada).
- Próximo: E.2 (matriz consolidada).

## 08/11/2026 — Rótulos cortados (pedido no aceite da D.3)
- Pedido do Eng. Rodrigo ao ver as capturas da D.3: "ajuste os títulos dos cartões que estão cortados".
- Ribbon: em 1366 px a aba Modelo pede 1777 px e o Qt encurtava os rótulos ("Pav…to atual", "Ligar/d…rências").
  Agora os botões não encolhem e, quando falta largura, os grupos da direita viram um botão com o nome do grupo e
  um menu com os comandos (como no Revit e no Office); com tela larga, voltam inteiros.
- Árvore Edifícios sem "…" (recuo menor, coluna do tamanho do texto, rolagem horizontal); caminho da pasta põe as
  primeiras pastas que não cabem num menu "…" (como no Explorador do Windows) e mantém a pasta atual à vista; título da obra na barra azul nunca encolhe (o ambiente "Etapa › Aba" é que encurta, com o
  texto inteiro na dica); mensagem de processamento bloqueado mais curta na barra de estado.
- Testes: `tests/test_rotulos_inteiros.py` (todas as abas de todas as etapas em 1100, 1366 e 1920 px; menu do grupo
  recolhido com marcação e âncora dos menus; árvore; título da obra; caminho da pasta). Capturas da D.3 refeitas com
  configurações limpas (`tools/capturar.py` não lê mais as do usuário). Suíte: 607 testes. Revisor: aprovado na
  rodada 2 (rodada 1 reprovou o caminho cortado no começo).
- No CI (Windows, offscreen) os botões dos grupos recolhidos medem cerca do dobro do Linux; em 1100 px a aba Modelo
  fica com todos os grupos recolhidos e ainda passa da largura. Conferir no PC do Eng. Rodrigo em tela estreita.
- Para a lista: pasta atual mais larga que o painel ainda é recortada sem "…"; largura mínima da janela ~1212 px;
  "em Ocorrências" saiu da mensagem de estado (fica na dica).

VALIDADO por Eng. Rodrigo em 08/11/2026: aceite da interface (Fases A a D) com o ajuste dos títulos cortados acima.
Tag `ui-a-aceito`. Próximo: Fase E.

## 08/11/2026 — D.3 Aceite da interface [validação]
- Roteiro de teste em `docs/TESTAR.md` (seção D.3) atualizado com tudo o que entrou de D.2I a D.2R: corte
  esquemático, modelador pelo pavimento, pilar e viga no painel Propriedades, abas de lançamento, aba Ver e tema
  escuro, menu Ferramentas, área de trabalho maximizada, anotações, compatibilização, emissão, critérios de
  pranchas, tipos especiais, etapas Geotecnia e Protensão, Vento e Processamento. Lista do que ainda falta em
  relação ao Conceito A revista.
- Capturas de todas as janelas, geradas de novo sobre a `main` atual: `docs/capturas/D3/` (51 telas, nomes citados
  no roteiro). Página com as capturas por seção enviada ao Eng. Rodrigo.
- Suíte: 599 testes passando.
- AGUARDA VALIDAÇÃO: Eng. Rodrigo seguir o roteiro D.3 do `docs/TESTAR.md` no PC (atalho `Abrir Estructo.cmd`) e
  aceitar a interface (tag `ui-a-aceito`) ou listar as correções.

## 08/11/2026 — D.2P Janela de Processamento (plano, sem cálculo)
- `estructo/processamento.py` (sem Qt): grupos do global do PRC-01 (fôrmas, grelhas, pórtico espacial, lajes, vigas,
  pilares, fundações, escadas, incêndio, metálicas mistas, outros) e atalhos "Somente esforços", "Esforços e
  armaduras" e "Tudo". `montar_plano` diz o que roda, o que está bloqueado e por quê.
- Regra do PRC-03 no modelo: a assinatura da planta de fôrmas de cada pavimento (cota, altura, repetições, tipo,
  seção e posição das vigas, posição e seção dos pilares com lance na planta; nomes não entram) é gravada a cada
  global em `Edificio.processamento` (`RegistroProcessamento`, no arquivo; o template sai sem registro). Sem global,
  ou com qualquer planta alterada depois dele (inclusive nova ou removida), o processamento do pavimento fica
  bloqueado e o global é obrigatório. O plano conta as folhas emitidas que passariam a "Atualizar" (PRC-04, G11).
  Sem rastreio de dependências (G01), o global sem mudança de forma roda de novo "por segurança" (conservador).
- Janela **Processamento**: global ou só o pavimento (planta escolhida), grupos com atalhos, tabela do plano
  (Roda, Bloqueado, Não escolhido, Só no global) e motivo. F5 e "Processar o pavimento" passam pela consistência
  (MOD-04) e abrem a janela; "Processar" só registra o plano no painel Processamento. Nada é calculado.
- Testes: `tests/test_processamento.py` (cenários montados à mão a partir do PRC-01/03/04: forma muda com geometria e
  não com nome, só a planta afetada muda, global obrigatório até para a planta que não mudou, planta nova/removida,
  arquivo, template, validação, janela); `test_aba_modelo` com a janela.
- Capturas: `docs/capturas/D2P-processamento.png`, `D2P-processamento_pavimento.png`.
- Revisão (1ª rodada): REPROVADO. (1) A assinatura listava só a geometria e deixava passar vínculo, mesa, material,
  modelo estrutural e vento; agora entra tudo, exceto nomes, ids, anotações, folhas, "detalhar" e justificativa de
  cobrimento, e os dados do edifício têm assinatura própria (DUVIDAS D-16). (2) PRC-04 lido errado: o plano contava
  só as folhas emitidas; agora mostra todas as desatualizadas e, delas, as emitidas que vão a "Atualizar". Teste do
  "Processar o pavimento" pela janela principal acrescentado.
- Revisão (2ª rodada): APROVADO. Corrigidos: textos do vento fora da assinatura, docstring do registro, D-16 com os
  dados do projeto (materiais, seções, regiões) como pendência do G01. Ficam na lista: registro gravado antes desta
  versão marca "dados do edifício" como alterados (sem efeito antes do G05).
- Pendência: as caixas desligadas (grupos do global no modo pavimento) aparecem marcadas iguais às ligadas; o tema
  não diferencia o estado desligado da caixa de seleção.

## 07/11/2026 — D.2Q Aba Vento nos Dados do edifício
- `estructo/normas/isopletas.py` (sem Qt): lê o DXF das isopletas (contorno 55, divisas 54, isopletas 56, rótulos
  TEXT), junta os segmentos em polilinhas e casa cada rótulo com uma ponta pela atribuição de menor soma de
  distâncias (método húngaro; o "mais perto de cada ponta" errava no Sul, onde as pontas se juntam). Isopleta com
  pontas de rótulos diferentes recusa o arquivo. `sugerir(ponto)`: as duas isopletas vizinhas e a maior (D-13);
  fora da envoltória do contorno e das divisas, nada (o contorno do arquivo não fecha o Sul, nota na D-13).
- `estructo/modelo/vento.py`: `Vento` (V0, origem do V0, S1, categoria I a V, classe A a C, S3, observação) em
  `Edificio.vento`, com validação, arquivo e template (o template guarda S1, S2 e S3, mas não o V0, que é do local).
- Aba **Vento** nos Dados do edifício: mapa clicável à esquerda (rótulos que se sobrepõem procuram lugar livre), à
  direita V0 ("não informado" em 0), origem, sugestão e **Usar a sugestão** (o V0 só muda ao confirmar), S1,
  categoria, classe, S3 e observação. Nenhuma força calculada (G05).
- Corrigido junto: editar os Dados do edifício perdia as anotações e as folhas do D.2O (`edificio()` montava um
  edifício novo sem elas); e a barra dizia "Nada alterado" com o OK ligado quando só mudavam combos, critérios ou
  vento.
- Testes: `tests/test_vento.py` (contagem de LINE por camada com varredor próprio, mapa sintético com distâncias à
  mão, atribuição 2×2 em que o mais perto erra, validação, arquivo e template, widget, aba e preservação das
  anotações e folhas); `test_dados_edificio` com a aba nova.
- DUVIDAS: nota na D-13 (envoltória e regra das vizinhas) e D-15 nova (edição da NBR 6123 para S2 e S3, antes do G05).
- Captura: `docs/capturas/D2Q-vento.png`.
- Revisão: APROVADO. Corrigidos: docstring da regra das vizinhas, mensagem "Isopletas vizinhas" (o texto "entre" era falso além da isopleta extrema; nota na D-13), resumos próprios das categorias (só o item 5.3 citado), aviso de nome vazio na barra. Ficam na lista: valor do arquivo com mais casas que a caixa (V0 1 casa, S1/S3 2 casas) é arredondado ao abrir e liga o OK; a caixa de V0 aceita de 0,1 a 19,9 m/s (a validação recusa e desliga o OK).

## 07/11/2026 — D.2O.4 (parte 2) Etapas Geotecnia e Protensão
- VALIDADO por Eng. Rodrigo em 07/11/2026: etapas 9 e 10 sempre visíveis (cartão de decisão). ADR-0003 revisão 3:
  limite de 10 etapas, atalhos Ctrl+9 e Ctrl+0.
- Etapa 9 **Geotecnia**: abas Sondagens (sondagem, perfil do solo) e Contenções (muro de arrimo, cortina de estacas,
  verificar, memorial da contenção). Etapa 10 **Protensão**: aba Vigas protendidas (viga isolada, perdas, dimensionar,
  detalhar, memorial). Todos os comandos avisam "em construção" até o G13. A protensão dentro do edifício segue em
  Dimensionamento › Protensão; a etapa 10 usa ids `protensao_isolada.*` (um comando num lugar só).
- Tabela de abas do teste (`tests/test_etapas.py`) e ACESSO-FERRAMENTAS 3.3 atualizadas pela decisão; `test_layout`
  percorre as 10 etapas.
- Capturas: `docs/capturas/D2O4-etapa_geotecnia.png`, `D2O4-etapa_protensao.png` (a barra de 10 etapas cabe em 1366 px).
- Revisão: APROVADO. Corrigidos: TESTAR.md com Ctrl+9/Ctrl+0, nome do teste das etapas, teste do Ctrl+0 pelo teclado.
  Decisão registrada: a pasta Contenções do edifício (contenção que faz parte do edifício) continua levando a
  Dimensionamento › Outros; a etapa Geotecnia é para muros e cortinas tratados como obra própria (TIP-01). Ficam na
  lista: ícones próprios para Geotecnia, muro e cortina; título da obra cortado com nomes de aba longos.
- D.2O concluída.

## 07/11/2026 — D.2O.4 (parte 1) Tipos de edifício especiais
- TIP-01: a lista de uso do edifício ganhou "Muro de arrimo / contenções" e "Somente protensão de vigas isoladas"
  (`USOS_ESPECIAIS`), na mesma janela Dados do edifício. Teste em `tests/test_dados_edificio.py`.
- TIP-02 e TIP-03 (etapas Geotecnia e Protensão): o ADR-0003 aprovado limita a barra a 8 etapas
  (`LIMITES["etapas"]`). Duas etapas novas mudam o ADR. AGUARDA VALIDAÇÃO: Eng. Rodrigo escolher entre etapas 9 e 10
  que só aparecem quando o edifício escolhido é do tipo especial (ou com a funcionalidade Protensão ligada), ou abas
  dentro das etapas atuais (Geotecnia em Modelo, Protensão em Dimensionamento).

## 07/11/2026 — D.2O.3 Critérios de distribuição de pranchas
- Modelo `estructo/modelo/pranchas.py`: `CriteriosPranchas` em `Projeto.criterios_pranchas`, com todos os itens do
  DOC-05 (folha e selo, margens, espaçamentos, caderno com redução de escala, ordenação, relação do aço, resumo do
  aço, curvatura, acréscimo no peso do aço de protensão). Arquivo (antigo abre com os iniciais) e validação (faixas,
  listas fechadas, caderno com folha menor que a da prancha).
- Janela própria em Documentação › Folhas › **Critérios de distribuição**, em seis grupos; OK numa alteração só
  (Ctrl+Z). A distribuição que usa os critérios fica no G11A.
- Valores iniciais são hipótese do Estructo: DUVIDAS **D-14** (pede o padrão do escritório antes do G11A). O teste
  não fixa esses valores.
- Decisão de interface: medidas da folha em mm de papel (única exceção ao ADR-0001, por ser medida do desenho) e
  vírgula decimal nos campos.
- Testes: `tests/test_criterios_pranchas.py` (oráculo: linha DOC-05 de PEDIDOS-07-11-2026). Captura:
  `docs/capturas/D2O3-criterios_pranchas.png`.
- Observação: `tools/capturar.py` às vezes termina com falha de memória ao fechar o Python depois de salvar a imagem
  (acontece também com a tela de camadas, de antes); a captura sai certa.

## 07/11/2026 — D.2O.2 Memorial, Lista de emissão e Criar folha
- Modelo `estructo/modelo/emissao.py`: `Folha` (título, conteúdo, formato A0–A4, planta, status, revisão, data da
  última emissão) em `Edificio.folhas`, com arquivo e validação (aviso se a planta não existe mais). Status do
  DOC-02: Em edição, Aguardando emissão, Emitida, Atualizar. Emitir sobe a revisão (R00 na primeira emissão);
  `marcar_alterada` passa uma folha emitida para "Atualizar" (quem chama é o G11A, quando o modelo mudar).
- **Criar folha** (Documentação › Folhas): conteúdo, planta (a escolhida na árvore ou a de trabalho, ou o edifício
  todo), formato e título sugerido ("Formas — Tipo", numerado se repetir). A folha aparece na pasta Desenhos da planta
  (itens da pasta com formato, status e revisão) e na lista de emissão.
- **Lista de emissão** (Documentação › Emitir e pasta do edifício, com as folhas não emitidas em dia no rótulo): tabela
  com planta, formato, status, revisão e data; filtro por status; trocar status (em edição, aguardando), emitir as
  escolhidas, excluir. OK grava numa alteração só (Ctrl+Z).
- **Memorial** em casca (Documentação › Emitir e pasta do edifício): seis capítulos listados; abre a aba "em
  construção". Conteúdo no G10.
- Decisões de interface: emitir uma folha já emitida em dia não sobe a revisão; "Emitida" e "Atualizar" não se
  escolhem à mão (vêm de Emitir e do G11A); a lista ordena as plantas de cima para baixo e as folhas do edifício no fim.
- Testes: `tests/test_emissao.py` (oráculo: linhas DOC-02, DOC-13 e MEM-01 de PEDIDOS-07-11-2026; revisões pela
  convenção de carimbo R00, R01); `tests/test_navegador.py` com as pastas novas. Capturas:
  `docs/capturas/D2O2-lista_emissao.png`, `D2O2-criar_folha.png`, `D2O2-pasta_desenhos.png`.
- Revisão 1 (reprovada) e correções: duas folhas da mesma planta abriam a mesma aba (a chave da aba agora inclui o
  título da folha; teste com duas folhas); folha já emitida não volta à mão para "em edição" ou "aguardando" (a lista
  avisa quantas foram mantidas); a seleção múltipla se perdia ao remontar a lista; marca do item da folha passa a
  ✓ emitida, ⚠ atualizar, ✎ em edição (não mais "sem cálculo"); palavra de busca do memorial do edifício separada da
  do memorial por elemento. Ficam na lista: aba aberta de folha excluída continua aberta; sugestão de título não volta
  ao apagar o título; data de emissão sem conferência de formato.

## 07/11/2026 — D.2O.1 Anotações e Compatibilização
- D.2O quebrado em quatro sub-itens no ROADMAP (D.2O.1 a D.2O.4).
- Modelo `estructo/modelo/anotacoes.py`: `Anotacao` (título, descrição, categoria, status, autor, data, origem,
  disciplina, elemento, planta, captura, id) guardada em `Edificio.anotacoes`. Disciplina vazia = anotação interna;
  EST × ARQ, HID, ELE, CLI, INC ou FUN = compatibilização. Status Pendente, Em análise, Resolvida, Cancelada (abertas
  = as duas primeiras). Arquivo provisório lê e grava; arquivo antigo sem o campo abre com a lista vazia. A
  validação acusa título vazio, valores fora das listas, campos que não são texto (erro) e planta que não existe
  mais (aviso).
- Árvore: Anotações e Compatibilização no fim do edifício, depois de Pavimentos, com o número de abertas no rótulo
  ("Anotações (2)"). Os itens da pasta Compatibilização são as seis disciplinas; a vista mostra "Abrir lista".
- Janela de lista e ficha (`estructo_ui/janelas/anotacoes.py`): área (internas ou disciplina), filtro por status,
  Nova anotação (autor = 1º autor da obra, data de hoje), Excluir, resumo por status. OK grava tudo numa
  alteração só (Ctrl+Z desfaz). A captura de tela que origina a anotação entra com as vistas (G02).
- Ribbon: Documentação › Anotar ganhou o grupo Revisão com **Anotações**; BIM › Coordenação ganhou
  **Compatibilização**. Ícones `anotacao.svg` e `compatibilizacao.svg`.
- Decisões de interface: pastas depois de Pavimentos para não mudar a ordem do TQS nas pastas de cálculo; o nó
  Pavimentos passa a ser achado pelo dado, não pela posição.
- Testes: `tests/test_anotacoes.py` (oráculo: linhas ANO-01 e ANO-04 de PEDIDOS-07-11-2026, contagens à mão);
  `tests/test_navegador.py` atualizado com as duas pastas novas. Capturas: `docs/capturas/D2O1-anotacoes.png`,
  `D2O1-compatibilizacao.png`, `D2O1-pasta_compatibilizacao.png`.
- Pendências: auditoria final (ANO-02) e relatório para outras disciplinas (ANO-03) seguem no G11A; captura no G02.
- Revisão 1: APROVADO. Menores corrigidos: resumo de status atualiza ao editar a ficha; planta apagada aparece como
  "(planta removida)" e editar a ficha não apaga o vínculo; teste de exclusão com filtro ativo. Ficam na lista: data
  sem conferência de formato, excluir sem confirmação (Cancelar e Ctrl+Z recuperam) e contagem de abertas em cada
  disciplina nos itens da pasta Compatibilização (hoje só no rótulo da pasta e na janela).

## 07/11/2026 — D.2R Área de trabalho maximizada
- Pedido do Eng. Rodrigo com prints do Revit e do TQS (fora do repositório, pasta privada do projeto). Medido em
  1920×1080: a vista central do Revit ocupa cerca de 54 % da tela e a do TQS cerca de 48 %. O Estructo, no modelador,
  ocupava 48 % e passa a 59 % (layout padrão) e a mais de 80 % com F11. Em 1366×768: de 32 % para 45 %.
- Aba **Modificar | Colocar pilar/viga/laje** ao iniciar o comando de criação (como o "Modificar | Colocar" do
  Revit): grupos Selecionar (Modificar, um só comando nas três abas, encerra como o Esc) e Desenhar (modos de
  inserção, "em construção" até o G05A). Ao encerrar volta a aba anterior. ACESSO-FERRAMENTAS 3.5 atualizado.
- Ribbon minimizável: duplo clique numa aba ou Ctrl+F1 deixa só a linha de abas (preferência guardada); a aba
  Colocar abre o painel enquanto o comando está ativo.
- Ver › Interface ganhou **Minimizar ribbon** (Ctrl+F1) e **Área de trabalho máxima** (F11: esconde os painéis e
  recolhe o ribbon; de novo, volta como estava).
- Ocorrências, Processamento e Comandos começam recolhidos; um botão com ⚠ e a contagem no canto direito da barra
  de estado abre e recolhe. A consistência e o processamento bloqueado abrem o painel sozinhos. VERSAO_LAYOUT 5
  (layouts salvos antes voltam ao padrão novo).
- Decisões de interface: laterais do modelador com 240 e 250 px; botões grandes do ribbon com ícone de 28 px e
  rótulo em duas linhas (antes cortava "Pavi…tual" mesmo em 1920 px), ribbon de 122 para 130 px.
- Testes: `tests/test_area_trabalho.py`. Capturas: `docs/capturas/D2R-colocar_pilar.png`, `D2R-area_1920.png`,
  `D2R-area_maxima.png`, `D2R-ribbon_minimizado.png`.
- Nota: os ícones `minimizar.svg` e `maximizar.svg` entraram, por engano, no commit de ajustes da norma (PR #34).
- Revisão 1 (reprovada) e correções: (1) com o comando ativo, selecionar o pilar recém-inserido (Enter) não troca
  mais a aba Colocar, e o Esc volta à aba anterior (ou à do elemento selecionado); o teste D.2K que esperava
  "Modificar | Pilar" logo após o Enter passa a esperá-la depois de encerrar; (2) fechar o programa em F11 sai do modo
  antes de gravar o layout; Restaurar layout padrão encerra o modo F11; (3) "Pilares nos cruzamentos de eixos" na aba
  Colocar é o mesmo comando da aba Pilares (sem id novo); o botão da aba fixa é o de referência em `Ribbon.botoes`;
  dica "Modificar: encerra o comando (Esc)". Testes novos: Enter + Esc, fechar em F11 e reabrir, meta de 1366×768.
- Revisão 2: ao encerrar, a aba de seleção sai sempre da seleção atual (seleção limpa durante o comando não deixa
  "Modificar | Pilar"); a dica do Modificar é posta no próprio ribbon. Testes da seleção limpa e da dica.
- Pendente (menor): ribbon minimizado não abre o painel temporariamente ao clicar numa aba, como o Office.

## 07/11/2026 — Conferência da NBR 6118:2023 com a Emenda 1:2026
- VALIDADO por Eng. Rodrigo em 07/11/2026: aceitas as duas mudanças no perfil 2023 (controle rigoroso não reduz o
  cobrimento, 7.4.7.4; fck entre 50 e 55 MPa aceito, 8.2.5/8.2.8).
- O Eng. Rodrigo enviou o texto da NBR 6118:2023 com a Emenda 1:2026 (cópia fora do repositório). Resumo dos itens
  em `docs/inventario/NBR6118-2023-EMENDA1.md`, só com números de item e palavras nossas.
- Resolvidas: D-01 (materiais), D-03 (fck entre 50 e 55 no perfil 2023), D-04 (padrões dos critérios), D-11 (no perfil
  2023) e D-12 (água: nota c da tabela 7.2, CAA IV). D-02 resolvida, mas com duas hipóteses que continuam.
- Mudanças no cálculo (perfil "NBR 6118:2023 + Emenda 2026"; o perfil 2014 não muda):
  - fct,m acima de 50 MPa = 2,12·ln[1 + 0,1·(fck + 8)] (8.2.5). Oráculo calculado à mão no teste: C60 = 4,3547 MPa
    (era 4,2997 com a expressão da 2014).
  - fck entre 50 e 55 MPa passa a ser aceito, porque a 2023 divide as faixas em ≤ 50 e > 50.
  - O Δc = 5 mm do controle rigoroso (7.4.7.4) não reduz mais o cobrimento, porque na 2023 só vale para estruturas da
    NBR 9062. A origem e a dica da caixa de controle dizem isso.
  - As origens passam a citar "NBR 6118:2023 <item>" no lugar de "2014 … a conferir".
- Ainda não aplicado (hipótese conservadora): a redução de até 5 mm com concreto acima da classe mínima (parágrafo
  depois da tabela 7.2 na 2023). Fica para decisão do Eng. Rodrigo.
- Testes ajustados com o oráculo do texto da 2023: materiais, durabilidade, critérios e validação do pilar e do
  edifício.
- Ajustes da revisão: argumento `norma` obrigatório em `resistencia_tracao_media` e `fck_em_faixa_indefinida`;
  caixa "controle rigoroso" fica cinza no perfil 2023 (com o motivo na dica); material entre C50 e C55 é rejeitado se
  o projeto ou algum edifício usa o perfil 2014; origens sem "2014" onde o valor vale para as duas edições.
- AGUARDA VALIDAÇÃO: Eng. Rodrigo aceitar as duas mudanças de comportamento no perfil 2023 que vêm do texto da norma
  (controle rigoroso deixa de reduzir o cobrimento, 7.4.7.4; fck entre 50 e 55 MPa passa a ser aceito, 8.2.5/8.2.8).

## 07/11/2026 — D.2N Menu superior Ferramentas
- Botão **Ferramentas** na barra superior, ao lado do Arquivo (FER-01). Menu em três blocos: compactar e restaurar
  modelo | editor de folhas e editor de listagens do modelo | modelos de carimbo, modelos de notas e blocos de
  detalhes típicos. Os sete comandos estão no registro (`MENU_FERRAMENTAS` em `estructo_ui/comandos.py`), entram na
  busca da barra superior e informam "em construção" até os gates (G.15 para compactar/restaurar; G.6 e G.10 para os
  editores).
- Ícones novos: ferramentas, compactar, restaurar, listagem, carimbo, notas e blocos.
- Decisão de interface: a busca da barra superior passou de 260 para 220 px para o título da obra e o Processar
  caberem em 1366 px com o botão novo.
- Testes: `tests/test_menu_ferramentas.py`. Captura: `docs/capturas/D2N-menu-ferramentas.png`.

## 07/11/2026 — D.2M Aba Ver no estilo do Revit
- Aba Ver com os grupos Interface (Interface do usuário, que liga e desliga os painéis; Tema claro/escuro; Restaurar layout), Janelas (Vistas lado a lado; Vista 3D em janela separada, "em construção"), Vista (Vista 3D, cortes, isolar, visibilidade, Parâmetros de visualização, Chamada de detalhe "em construção") e Consultar.
- **Tema escuro (VIS-02)**: `CORES_ESCURO` com laterais em azul-aço e vista em azul quase preto; as cores que a folha de estilo tinha escritas à mão viraram tokens. `definir_tema` troca os tokens no lugar e `aplicar_tema(app, tema)` reaplica paleta e folha. Os ícones passaram a ser desenhados por um motor que lê o tema na hora da pintura (o traço escuro dos SVG sai claro no escuro), então a troca vale nos botões e na árvore já abertos. A escolha fica nas preferências (`interface/tema`) e o `app.py` a aplica ao abrir. Contraste AA testado também no escuro.
- **Vistas lado a lado (VIS-03, MOD-05)**: o modelador mostra só planta, planta e 3D (padrão) ou planta e elevação; a escolha fica nas preferências e vale para os modeladores abertos. **Estilo por janela (MOD-06)**: cada janela tem na barra o seu modelo de vista; o fundo segue o modelo.
- **Modelos de vista** (`estructo/vistas.py`, sem Qt): Modelagem (fundo escuro), Fôrmas (cotas, seções e notas) e Verificação, salvos no projeto (`Projeto.modelos_vista`, arquivos antigos abrem com os três). Janela Parâmetros de visualização (também em Modelo › Configurações): lista, duplicar, excluir (fica pelo menos um), fundo, nível de detalhe, elementos visíveis e textos; OK entra no desfazer.
- Testes: `tests/test_vistas.py`, `tests/test_aba_ver.py` e contraste/folha do tema escuro em `tests/test_tema.py`. Capturas `docs/capturas/D2M-aba_ver.png`, `D2M-tema_escuro.png`, `D2M-parametros_visualizacao.png`.
- Revisor: reprovado na 1ª rodada (desfazer/refazer dos parâmetros deixava as janelas abertas com os modelos antigos); corrigido: as janelas acompanham o projeto a cada alteração da pilha, e a que usava um modelo apagado volta ao padrão. O ícone do tema (com preenchimento) também troca de cor.
- Pendências: em 1366 px a aba Modelo (8 grupos) abrevia alguns rótulos (recolher grupos como o Revit fica para o D.3); no escuro, o X de fechar abas é pouco visível e estilos escritos na criação de diálogos já abertos só mudam ao reabrir.

## 07/11/2026 — Licença: uso comercial (decisão do Eng. Rodrigo)
- O Estructo deixa de ser código aberto GPL-3.0 e passa a ser software proprietário de uso comercial. `LICENSE` trocado; README, CLAUDE.md, PLANEJAMENTO (D-02, D-07, nota v0.9), registro de licenças e agentes atualizados.
- Dependências: as em uso (PySide6 LGPL, pytest e pytest-qt MIT) continuam válidas. LibreDWG (GPL) foi descartado; CalculiX e Code_Aster ficam só como programa separado, a confirmar por ADR. Bibliotecas LGPL exigem ligação dinâmica e aviso de licença no instalador.
- Mapa de isopletas digitalizado pelo escritório entra no repositório (`estructo/normas/dados/isopletas-nbr6123.dxf`, DUVIDAS D-13 resolvida).
- O repositório já é privado no GitHub (confirmado pelo Eng. Rodrigo). A tabela de cargas `NBR-6120-2018.DAT` também entra (`estructo/cargas/dados/`, DUVIDAS D-09 resolvida), com teste de leitura (22 tabelas, 534 cargas).

## 07/11/2026 — Títulos dos elementos: próximo disponível e padrão (pedido do Eng. Rodrigo)
- Domínio `estructo/modelo/titulos.py` (sem Qt): `PadraoTitulo` por tipo (Pilar, Viga, Laje, Fundação) com prefixo, sufixo, nota e onde a nota aparece (planta de fôrmas, detalhamento ou os dois); `proximo_titulo` devolve o menor número livre (preenche lacunas), ignorando o título do próprio elemento. Escopo: pilares por edifício, vigas por planta (lajes por planta e fundações por edifício quando existirem). `Projeto.padroes_titulo` salvo no arquivo provisório (arquivos antigos abrem com P, V, L, F) e validado (prefixo obrigatório, sem algarismo colado ao número, sem espaços, tipo repetido).
- Tela: dois botões ao lado do Nome no painel Propriedades (só com um elemento selecionado). "Próximo título disponível" preenche o campo, e o Aplicar confirma (com desfazer). "Padrão de títulos" abre a janela já na linha do tipo, com exemplo ao vivo e erros; OK entra no desfazer. A janela também abre por Modelo › Elementos › Padrão de títulos. Pilares e vigas novos já nascem com o padrão.
- `Propriedade` ganhou `botoes` (ação, ícone, dica); ícones novos `proximo_titulo` e `padrao_titulo`. Mínimo de dígitos (2 → P01), como a identificação de elementos do TQS V25.
- Novidades do TQS V25 e V26 resumidas em `docs/inventario/TQS-V25-V26.md`, com o lugar de cada uma no ROADMAP.
- Testes: `tests/test_titulos.py` e três testes de tela em `tests/test_propriedades_elementos.py`. Capturas `docs/capturas/titulos-propriedades_pilar.png` e `titulos-padroes_titulo.png`.
- Revisor: reprovado na 1ª rodada (o próximo título comparava texto, e com dígitos trocados P01 colidia com P1); corrigido para comparar pelo número, com teste. Teste novo do escopo de viga por planta.
- Isopleta do vento: o DXF enviado pelo Eng. Rodrigo fica fora do repositório (DUVIDAS D-13); a aba Vento entrou no ROADMAP como D.2Q.

## 07/11/2026 — D.2L Abas de lançamento do modelador
- Etapa Modelo reorganizada por elemento, como no modelador do TQS: **Modelo** (pavimentos, planta, elementos, configurações, consistência, visualização, eixos, modificar), **Pilares**, **Vigas**, **Lajes**, **Fundações**, **Instalações** e Ver (7 abas, 8 grupos na aba Modelo, no limite da ADR-0003). As abas Estrutura, Referências e Editar saíram; os comandos foram para as abas dos elementos e para Modelo › Eixos/Modificar. Todos os comandos pedidos em MOD-11 a MOD-14 estão registrados; os que não têm ação avisam "em construção".
- Etapa Cargas: Criar (pontual, distribuída, adicional em laje, por área sobre viga-faixa), Elementos (ler cargas, pilares, peitoris, empuxo, carga móvel, importar concentradas) e **Cobertura e reservatórios**.
- Dados sem cálculo: `estructo/cargas/cobertura.py` (`TipoCobertura`: estrutura metálica, de madeira ou de alumínio; 1, 2 ou 4 águas; telha; inclinação; apoio; carga da biblioteca **ou** informada) e `estructo/cargas/reservatorios.py` (`ItemReservatorio`: tipo, forma circular ou retangular, dimensões, capacidade, carga informada com origem obrigatória; nomes únicos no catálogo). Distribuição de carga fica no G.4 (G05). Ainda não entram no arquivo do projeto: entram com a tela de lançamento.
- O ribbon passou a identificar as páginas pelo objeto da aba (os nomes Pilares, Vigas e Lajes se repetem em Dimensionamento).
- Testes: `tests/test_cobertura_reservatorios.py` (validação, área em planta com cálculo manual, comandos por aba e aviso "em construção") e testes de ribbon ajustados aos nomes novos. Capturas `docs/capturas/D2L-aba_pilares.png`, `D2L-aba_vigas.png`, `D2L-aba_cargas.png`.
- Revisor: APROVADO na 1ª rodada. Observações tratadas: teste do conteúdo das abas, comentário de origem dos comandos, mensagem da inclinação. Fica anotado: unidades de inclinação (%) e capacidade (L) só em comentário, como no resto do código, até aplicar o metadado de unidade da ADR-0001.

## 07/11/2026 — Desnível do topo com ajuda ilustrada (pedido do Eng. Rodrigo)
- "Rebaixo do topo" do pilar virou **Desnível do topo** (`desnivel_topo`), e o DFS da viga ficou "DFS (desnível do topo)": o valor pode ser positivo ou negativo. Convenção do Eng. Rodrigo: **positivo para baixo** (a planta indica −XX cm), **negativo para cima** (+XX cm).
- `Propriedade` ganhou `ajuda` (texto curto) e `figura` (ilustração em `estructo_ui/ajuda/`, SVG). O inspector põe um ícone de informação ao lado do rótulo; ao passar o mouse aparece a dica com o texto e a ilustração `desnivel.svg` (desenho próprio, não cópia da imagem de referência). Fica disponível para qualquer campo que precise de explicação.
- Teste em `tests/test_propriedades_elementos.py`; captura `docs/capturas/D2K-desnivel-ajuda.png`.

## 07/11/2026 — D.2K Propriedades de pilar e viga no painel
- Modelo novo `estructo/modelo/elementos.py` (sem Qt, sem cálculo): `Pilar` (no edifício) com um lance de seção por planta entre a planta em que **nasce** e a em que **morre**, forma, inserção, ângulo, revestimento, trabalha em (compressão, tração e compressão, compatibilização, tirante, escora), vento, inclinado, interferências, pilar-parede, não linearidade, vínculo na grelha com molas e folgas, punção obrigatória, detalhar, cobrimento, exposição e fck diferenciados, altura da fundação, rebaixos, simula cortina, flambagem e pé-direito duplo (MOD-10). `Viga` (na planta) com alinhamento, seção, DFS, excentricidade, mesa colaborante (norma, máxima ou fixa), engastes, peso próprio, trabalha como, divisores de inércia, viga-faixa, transição, interseções, temperatura e retração, detalhar, trava pilares, protendida, cobrimento e exposição, simula cortina e adaptação plástica (MOD-11).
- `sincronizar_lances` mantém um lance por planta ao mudar nasce/morre; `alterar_secao` com escopo "todas as plantas com a mesma seção" ou "só a planta atual", como no TQS. Validação de cada campo em `validar()`; nomes repetidos acusados por edifício (pilares) e por planta (vigas). Arquivo provisório lê e grava os elementos (arquivos antigos abrem sem eles); duplicar edifício religa as plantas dos pilares; template de edifício não leva elementos (decisão: template é configuração).
- Tela: pilares aparecem na pasta Pilares do edifício e vigas na pasta Vigas da planta; clicar mostra o painel Propriedades (descrição declarativa em `estructo_ui/janelas/elementos.py`), com a seção da planta de trabalho e o escopo da alteração. Enter na barra de opções dos comandos Pilar e Viga cria o elemento pelos dados (seção do catálogo, ângulo, inserção, DFS, alinhamento) e abre o modelador; o lançamento na planta continua para o G05A. A seleção da árvore sobrevive à remontagem (o painel não fecha ao aplicar). O inspector ganhou rótulos que quebram linha e listas que não alargam o painel.
- Correção encontrada no caminho: o sinal `aplicado` do Qt devolvia as alterações em ordem alfabética; agora elas são aplicadas na ordem dos campos (o escopo antes das dimensões).
- Revisor: reprovou duas vezes e aprovou na 3ª rodada. Corrigido: editar os dados do edifício apagava pilares e vigas; desfazer seção com escopo "todas" e desfazer nasce/morre corrompiam seções (o desfazer do pilar agora é por instantâneo, `TrocarEstado`); editar o edifício trocava os objetos e quebrava o desfazer anterior (`_atualizar_por_id` mantém a identidade). Pendência anotada: pavimento removido e restaurado pelo desfazer volta como objeto novo; comandos antigos que apontem para ele devem passar a achar o alvo pelo id (fazer junto com o G05A).
- Testes novos `tests/test_elementos.py` e `tests/test_propriedades_elementos.py`, com os cenários da revisão; suíte completa verde. Capturas `D2K-pilar`, `D2K-pilar-plantas` e `D2K-viga`.

## 07/11/2026 — Corte esquemático: estrutura em cinza claro, sem linhas de encontro
- Pedidos do Eng. Rodrigo: lajes, vigas e pilares formam uma só peça preenchida em cinza claro (cor `no_corte` do tema), sem as linhas de encontro entre pilar, laje e viga. Só o contorno externo (união dos andares) e os vãos entre pilares têm linha; o pavimento em edição tem os vãos hachurados.
- Teste novo `test_corte_esquematico_estrutura_em_cinza_sem_linhas_de_encontro` (lê os pixels do nó, do encontro e do vão; falha no desenho antigo). Suíte completa verde. Capturas `D2I`, `C3` e `EDIF-2` refeitas.
- Título do desenho em maiúsculas: "CORTE ESQUEMÁTICO" (pedido do Eng. Rodrigo).
- Teste novo `test_corte_esquematico_preenche_o_encontro_do_pilar_com_a_laje` (lê os pixels do nó e do vão; falha no desenho antigo). Suíte completa verde. Capturas `D2I`, `C3` e `EDIF-2` refeitas.

## 07/11/2026 — D.2J Modelador pelo pavimento e aba Modelo
- Duplo clique num pavimento da árvore abre o modelador daquele pavimento, troca para a etapa Modelo, ativa a aba Modelo e faz dele o pavimento de trabalho (MOD-01). O duplo clique no edifício continua abrindo os Dados do edifício.
- Aba Modelo, a primeira da etapa (MOD-03): Pavimentos (atual, acima, abaixo, regerar), Planta (referência externa, ligar/desligar referências, copiar planta, transformação global), Elementos (renumerar, modos de captura, filtro de seleção), Configurações (parâmetros de visualização), Consistência (consistência da planta, processar o pavimento) e Visualização (modelo 3D). Os comandos saíram das abas antigas, sem duplicar ids.
- Filtro de seleção por tipo (pilares, vigas, lajes, fundações, cargas, cotas e textos) com aviso "Seleção: só …" na barra de estado; modos de captura sincronizados com a barra de estado. Filtro e referências voltam ao padrão quando outro projeto é aberto.
- `estructo.auditoria.consistencia()` separa impedimentos (erros de validação) de observações (avisos e auditoria A-xx). Processar (global ou do pavimento) fica bloqueado enquanto houver erro, com a mensagem no Processamento e na barra de estado (MOD-04); sem erro, o processamento aparece como em construção (D.2P).
- Testes novos em `tests/test_aba_modelo.py`; índices de abas ajustados nos testes antigos; suíte completa verde. Captura `D2J`.
- Revisor: reprovou na 1ª rodada por faltar o grupo Visualização (MOD-03); corrigido junto com o estado inicial do botão de referências e o reinício do filtro ao trocar de projeto.

## 07/11/2026 — D.2I Corte esquemático fiel ao modelo DXF
- `estructo_ui/corte_esquematico.py` refeito pelo modelo `EDIFICIO.DXF` do Eng. Rodrigo (fora do repositório): cada andar com três vãos, pilares e laje no topo; base da fundação mais larga que o edifício (um vão a mais de cada lado), desenhada mesmo sem pavimento Fundação; terreno hachurado à esquerda no nível do térreo; ático e cobertura (e "Outro" acima do último tipo) reduzidos ao vão central; cobertura do topo só como laje final com o nome; nome da planta na primeira ocorrência (com largura ≥ 380 px); linha de cotas com pé-direito girado e nível de cada piso. Mantidos a hachura do pavimento em edição e blocos com estacas ou sapatas sob a base.
- `TIPOS_PAVIMENTO` ganha "Ático".
- Teste novo `test_corte_esquematico_segue_o_modelo_dxf` (com as cotas do DXF); suíte completa verde. Capturas `D2I`, `C3` e `EDIF-2` refeitas.

## 07/11/2026 — Planejamento v0.8: pedidos sobre modelador, vistas, documentação e emissão
- Registrados os pedidos do Eng. Rodrigo de 07/11/2026 (tarde) em `docs/interface/PEDIDOS-07-11-2026.md`, com códigos MOD, VIS, ANO, MEM, BIM, PRC, DOC, TIP, FER e COR, e o resumo da emissão de pranchas do Eberick (artigos 360063736073 e 360039699473 do suporte AltoQi).
- PLANEJAMENTO 0.8: seções 3.2, 3.4, 4.4, 5.1, 7.4, 7.5, 8.3, 13.6, 14.1, 15.2 e histórico.
- ROADMAP: itens de interface D.2I a D.2P (antes do aceite D.3) e fase G com o que depende de motor, cada item ligado ao seu gate.
- As telas de referência do TQS, Revit e Eberick e o DXF do corte esquemático ficaram fora do repositório.
- Próximo: D.2J.

## 07/11/2026 — D.2H Início com edifícios recentes e escolha no Novo edifício
- Sem projeto aberto, a aba Início mostra "Recentes" (`estructo_ui/recentes.py`): uma miniatura 3D esquemática por edifício (com o número de andares), obra e data; classificar por data, edifício ou obra; busca; Novo projeto e Abrir projeto. Duplo clique abre o projeto e seleciona o edifício no Início. A lista (até 24) fica nas configurações do usuário e é atualizada ao abrir e ao salvar; arquivo apagado sai da lista.
- Novo edifício começa pelo diálogo "Novo edifício" (`estructo_ui/janelas/novo_edificio.py`), como o Novo projeto do Revit: template de partida (nenhum, os da pasta de bibliotecas e os usados recentemente, ou Procurar…) e Criar novo: Edifício ou Template de edifício. Só então abrem os Dados do edifício.
- Testes: `tests/test_inicio_e_novo_edificio.py` (8). Capturas `INICIO-1` e `EDIF-3`.

## 07/11/2026 — D.2G unidades do projeto e pastas novas na árvore
- Janela "Unidades do projeto" (Projeto › Dados › Unidades, `estructo_ui/janelas/unidades.py`): categorias à esquerda (Geometria, Armadura, Força, Cargas, Material, Adimensionais), unidade e casas decimais por grandeza, base TQS (tf) ou SI (kN) aplicada a todas, exemplo de formatação e busca. Desfazer em um passo.
- `Projeto.unidades` e `Projeto.casas_decimais` (vazio = perfil e casas de cada campo), validados e gravados no arquivo. `estructo.unidades`: `CATEGORIAS_UNIDADES`, `tabela_de_unidades`, apresentação ativa (`definir_apresentacao`, `casas_de_apresentacao`); campos e tabelas passam a mostrar na unidade e nas casas do projeto aberto.
- Árvore: pavimento ganha Elementos especiais, Reservatórios, Plantas, Listagens, Desenhos, Dados e Critérios; edifício ganha Contenções e Piscinas. Dados abre os Dados do edifício; Critérios abre a janela de critérios; as demais trocam a etapa (Dimensionamento ou Documentação).
- Testes: `tests/test_unidades_projeto.py` (7) e pastas novas em `tests/test_navegador.py`.
- Capturas: `D2G` (nova) e as do shell refeitas.

## 07/11/2026 — D.2F Dados do edifício
- Pedidos do Eng. Rodrigo (07/11/2026): corte esquemático na criação do edifício, critérios próprios por edifício, uso em lista, auditoria, modelo IV/VI, todos os parâmetros na criação, norma por edifício, templates e etapas sem número.
- `estructo/modelo`: `Edificio` ganha `fundacao`, `modelo_estrutural`, `norma`, `fck`, `fck_pilares`, `fck_fundacoes`, `caa`, `controle_rigoroso`, `cobrimentos_usuario`, `justificativa_cobrimento`; `Pavimento` ganha `fck` e `fck_pilares` (em branco = do edifício). `USOS_EDIFICIO`, `TIPOS_FUNDACAO`, `MODELOS_ESTRUTURAIS`, `CLASSES_FCK`. Funções `edificio_padrao`, `adicionar_edificio` (cria o conjunto de critérios do edifício, cópia do escritório ou do padrão), `duplicar_edificio`, `completar_criterios_dos_edificios` (projetos antigos, ao abrir), `uso_da_lista`.
- Cobrimento "em contato com a água": hipótese conservadora D-12 (tabela 7.2, viga/pilar na CAA IV).
- `estructo/auditoria.py`: A-01 uso não informado, A-02 cargas de garagem com uso sem garagem, A-03 vários pavimentos sem vento. Os avisos entram em Ocorrências. Cargas de laje e vento ainda não existem no modelo: A-03 aparece em todo edifício com mais de um pavimento até o vento ser declarado.
- `estructo/modelo/template_edificio.py`: salvar e ler template (`.estedf`, JSON provisório), criar edifício com ids novos e critérios do template.
- Interface: `JanelaEdificio` virou "Dados do edifício" em abas com o corte esquemático à esquerda (`estructo_ui/corte_esquematico.py`); botões "Criar com base em template…" e "Salvar como template…"; comando Novo edifício (Projeto › Dados); o assistente de projeto novo abre os Dados do edifício logo depois de criar. Faixa de etapas sem número (o atalho Ctrl+1…8 continua).
- Testes: `tests/test_dados_edificio.py` (17). Suíte: 424 passando.
- Capturas: `C3` (Pavimentos, blocos), `EDIF-2` (Cobrimentos, sapatas) e as do shell refeitas.
- Pendências: D.2G (unidades por categoria e casas decimais); fundação desenhada é esquema fixo; critérios por pavimento não vão para o template (dependem dos ids).

## 07/11/2026 — D.2E ajustes do estudo Estructo × TQS
- O Eng. Rodrigo adotou as recomendações do estudo (Claude Doc "Estructo × TQS: estudo do layout da tela inicial"): decisões 1a a 5a e os 7 ajustes. ADR-0003 ganhou a Revisão 2; ACESSO-FERRAMENTAS 3.2 e TESTAR D.3 atualizados.
- `estructo_ui/navegador.py` reescrito: `Alvo`, `Produto`, `Secao`, `produtos_da_pasta`, `etapa_da_pasta`; `PainelItens` (seções, busca, caminho, estado ✓ ⚠ ✎ ○, miniaturas de 72 px); `VistaPrincipal` só para ver, com botão "Abrir no …" e duplo clique; `EditorEmConstrucao` para as abas de editor.
- Janela principal: centro em abas (Início + editores), árvore Edifício › Espacial, Pilares, Fundações, Pavimentos › pavimento › Vigas, Lajes, Escadas; clique do usuário numa pasta troca etapa e aba; perfis de área (Início: Itens da pasta e barra de navegação; editor: Propriedades, linha de comando, XYZ, capturas, agora permanentes na barra). `VERSAO_LAYOUT` = 4.
- Preferências: "Fundo escuro nas vistas" (`vista_escura`), tokens `fundo_vista_escuro` e `texto_vista_escuro`.
- Testes ajustados à árvore nova e 20 testes em `tests/test_navegador.py`. Suíte: 408 passando.
- Capturas: `D2E-1` (nova, editor em aba), `NAV-1`, `B2`, `B6`, `D1`, `D2B-1-2`, `D2B-3` refeitas.
- Pendência: as seções de produtos ficam vazias até haver cálculo e desenho; miniaturas seguem esquemáticas até o renderer (G02).

## 07/11/2026 — D.2D ajuste: itens da pasta em coluna, como no TQS
- O Eng. Rodrigo mandou a captura do Gerenciador do TQS: os itens da pasta ficam numa coluna ao lado da árvore, um por linha, com a miniatura e o nome.
- Novo painel "Itens da pasta" (`painelItensPasta`) à direita do painel Edifícios, com título da pasta mostrada; `PainelMiniaturas` em lista vertical. Cores continuam as do tema (Conceito A), não o cinza escuro do TQS. `VERSAO_LAYOUT` = 3.
- Teste novo em `tests/test_navegador.py` (coluna ao lado, lista vertical, título da pasta). Suíte: 402 passando. Capturas `NAV-1`, `B2`, `B6`, `D2B-1-2`, `D2B-3` refeitas.

## 07/11/2026 — D.2D Tela inicial revista (ADR-0003 rev. 1)
- Pedido do Eng. Rodrigo (captura da tela do D.3): não gostou da barra de etapas na lateral; quer a tela inicial com o 3D da estrutura escolhida na árvore de edifícios, o elemento escolhido (viga, pilar, laje, formas) na tela principal, a lateral com a árvore e miniaturas dos itens da subpasta, e o clique na tela abrindo o editor gráfico ou o modelador (formas). As etapas vão para a parte superior.
- `estructo_ui/navegador.py` (novo): `alvo_do_item` (o que a vista mostra e qual editor o clique abre), miniaturas esquemáticas por tipo, `PainelMiniaturas`, `VistaPrincipal`.
- `janela_principal.py`: barra de etapas horizontal entre a barra azul e o ribbon; painel "Edifícios" com árvore (Edifícios › Edifício › Pavimento › Formas, Pilares, Vigas, Lajes) e miniaturas embaixo; a divisão Planta/3D saiu e o centro é a vista principal única; clique na vista troca para a etapa do editor (Modelo ou Armaduras) e avisa "em construção". `VERSAO_LAYOUT` = 2 (o layout salvo antes volta ao padrão).
- Pilares ficam em cada pavimento por enquanto (como pedido: viga, pilar, laje, formas); Fundações entram com os elementos.
- ADR-0003 ganhou a "Revisão 1"; ACESSO-FERRAMENTAS 3.2, 3.11 e 8, PLANEJAMENTO 3.2 e TESTAR D.3 atualizados.
- Testes: `tests/test_navegador.py` (11) e ajustes de posição nos testes de etapas, árvore, vistas e painéis. Suíte: 401 passando.
- Capturas: `NAV-1` (nova), `B2`, `B6`, `D2B-1-2`, `D2B-3` refeitas.
- Pendência: o D.3 continua aguardando o aceite do Eng. Rodrigo, agora com esta tela.

## 05/11/2026 — Correção: tema claro com o Windows em modo escuro
- Relato do Eng. Rodrigo (captura): no assistente "Novo projeto" o fundo das páginas ficou escuro e os rótulos (Cidade, UF, Endereço) ficaram ilegíveis. Causa: com o Windows em modo escuro, o Qt entrega a paleta escura do sistema; o Fusion pinta com ela o que a QSS não cobre (páginas do QWizard), e a QSS põe texto escuro por cima.
- `estructo_ui/tema/qt.py`: `aplicar_tema` força o esquema claro (`styleHints().setColorScheme(Light)`, que também clareia a barra de título) e aplica `paleta_clara()`, montada com os tokens do tema.
- Teste `tests/test_tema_modo_escuro.py`: paleta a partir dos tokens; assistente aberto num processo novo com a paleta escura do sistema simulada, fundo e centro das 3 primeiras páginas claros e texto escuro (falhava antes da correção: luminância do fundo 0,17).
- Captura `docs/capturas/C2.png` atualizada. Testes: 390 passando.

## 05/11/2026 — D.3 Aceite da interface [validação]
- Roteiro de aceite em `docs/TESTAR.md` (seção D.3): shell e etapas, projeto, critérios, aba contextual e barra de opções, busca, funcionalidades, preferências, camadas e cargas, com a captura de referência de cada parte, e a lista do que ainda falta em relação ao Conceito A.
- Capturas refeitas com o shell novo e o perfil "NBR 6118:2023 + Emenda 2026" (B1, B2, B6, C2, C4 a C7, D2B-1-2, D2B-3, D2B-5); as demais não mudaram.
- A tag `ui-a-aceito` só é criada depois do aceite.
- AGUARDA VALIDAÇÃO: Eng. Rodrigo seguir o roteiro D.3 do `docs/TESTAR.md` no PC e aceitar a interface (ou listar o que corrigir); também seguem abertas as dúvidas D-01 a D-05, D-09 e D-11.

## 05/11/2026 — Revisão do lote D.2B
- Revisor independente: REPROVADO na primeira rodada, 8 achados, nenhum de cálculo. Todos corrigidos com teste:
  1. Enter na busca caía no cabeçalho do grupo e não fazia nada; agora a lista começa no primeiro resultado e escolher um cabeçalho executa o primeiro. O teste novo digita de verdade.
  2. "Editar pavimentos/edifício" chamado pela busca sem seleção quebrava; agora abre o primeiro edifício. "Pavimento de trabalho" sem seleção avisa.
  3. Abrir ou criar outro projeto não cancelava o comando ativo (seções e unidades do projeto anterior); cancela.
  4. Arquivo com `funcionalidades` de tipo errado quebrava a validação; agora é recusado ao abrir, e validar e `ligadas` toleram.
  5. Com Incêndio desligada, o TRRF continuava editável pela Durabilidade; o bloco de incêndio sai da janela, e o valor do projeto fica como está.
  6. Na Central, trocar de "Alterados" para "Todos" deixava o título errado; e o filtro "Alterados" não acompanhava sobrescrita nova ou removida. Corrigido.
  7. Atalho personalizado gravado com id antigo (`vigas.lancar` etc.) se perdia; agora migra para o id novo.
  8. Cota no seletor de pavimento com "m" fixo; usa a unidade de comprimento do perfil.
- Testes: 388 passando.

## 05/11/2026 — D.2C Biblioteca de cargas
- `estructo/cargas/biblioteca.py` (sem Qt): leitura estrita do formato de tabela de cargas do TQS (`[tabela],unidade,var`, `{categoria}`, `descrição=valor` com o último `=` como separador). Erro com número da linha para linha sem `=`, valor não numérico, negativo ou não finito, unidade desconhecida, var diferente de 0/1, cabeçalho malformado, carga fora de tabela ou de categoria, tabela repetida ou vazia. Windows-1252 com UTF-8 aceito.
- Unidades do arquivo viram grandezas internas (ADR-0001): kN/m3 peso específico, kN/m2 por área, kN/m e N/m linear, kN concentrada. `N/m` entrou em `estructo/unidades.py` (1 N/m = 0,001 kN/m). O valor e a unidade do arquivo ficam guardados para a origem e para exportar de volta (`para_texto`, ida e volta testada).
- Faixas da tabela de divisórias sem posição ("1,0 < peso próprio < 2,0") viram dado estruturado. Aviso só quando uma categoria de faixas tem linha fora do padrão; um "<" em descrição comum ("h < 2,2 m") não é faixa.
- Conferência com o arquivo real (fora do Git): 22 tabelas, 78 categorias, 534 cargas, 9 tabelas permanentes, 3 faixas, nenhum aviso; teste opcional roda só com o arquivo presente. O cabeçalho do arquivo pede 79 colunas, mas há linhas de 122; o importador não impõe o limite (TABELA-CARGAS.md atualizado).
- `estructo_ui/janelas/tabela_cargas.py`: árvore tabela › categoria, busca sem acento, valores na unidade do perfil (tf/m², tf/m, tf, tf/m³ no TQS), aplicação e natureza, origem completa da carga selecionada, avisos da leitura, importar e remover. Modo de escolha devolve a carga e a origem (a entrada de cargas no modelo usa quando existir). Gravada por usuário (QSettings), fora do projeto e do repositório (DUVIDAS D-09). Comando Projeto › Bibliotecas › Tabela de cargas.
- Captura `docs/capturas/D2C.png` (arquivo sintético com valores fictícios). Testes: 376 passando.
- Próximo: D.3 [validação].

## 05/11/2026 — D.2B.6 Funcionalidades por projeto
- `estructo/funcionalidades.py` (sem Qt): catálogo da seção 3.12 (concreto armado, sempre ligado; incêndio, protensão, fundações profundas, lajes nervuradas e treliçadas, pré-moldados, alvenaria estrutural, sismo, instalações, mista aço-concreto). `Projeto.funcionalidades` guarda as opcionais ligadas; projeto novo começa com incêndio (o projeto já pede TRRF). Arquivo salvo antes recebe o mesmo padrão ao abrir. Validação: funcionalidade desconhecida, obrigatória na lista ou repetida é erro. Com incêndio desligado, o TRRF não informado deixa de ser cobrado (o TRRF inválido continua erro).
- Ribbon: abas e botões declaram a funcionalidade (Protensão no Dimensionamento, Instalações no Modelo, Incêndio no Projeto). Com projeto aberto, o desligado sai do ribbon; sem projeto, tudo fica à vista. Ligar ou desligar mantém a aba em que o usuário estava.
- Registro: comando de funcionalidade desligada não executa, nem por atalho; a janela pergunta se quer ligar, liga (com desfazer) e executa. A busca mostra esses comandos com "<funcionalidade> desligada: escolha para ativar" (regra 3.1.3).
- `estructo_ui/janelas/funcionalidades.py`: uma caixa por funcionalidade com descrição; concreto armado travado; funcionalidade desconhecida do arquivo é preservada. Comando Projeto › Funcionalidades.
- Os critérios ainda não dependem de funcionalidade (nenhum do catálogo é de protensão, sismo etc.); quando houver, a Central esconde os da funcionalidade desligada.
- Captura `docs/capturas/D2B-6.png`. Testes: 350 passando.
- D.2B concluída. Próximo: revisão independente do lote D.2B; depois D.2C.

## 05/11/2026 — D.2B.5 Busca universal
- `estructo_ui/busca.py`: `buscar(texto, registro, projeto)` com resultados agrupados na ordem Comandos (com caminho e atalho), Critérios (por nome, chave, grupo ou item da norma), Pavimentos, Materiais e Seções; até 8 por grupo; sem acento e sem caixa; várias palavras precisam aparecer todas. Elementos, vistas, casos e ajuda entram quando existirem.
- Barra superior: o campo vira "Buscar comando, critério, pavimento… (Ctrl+F)"; a lista é refeita a cada tecla, com cabeçalho por grupo (não selecionável) e 520 px de largura. Escolher um comando executa; um critério abre a Central filtrada nele; um pavimento é selecionado na árvore e vira o pavimento de trabalho; material e seção são selecionados na árvore (a aba contextual aparece). Enter sem escolher usa o primeiro resultado.
- Captura `docs/capturas/D2B-5.png` (a lista da busca foi desenhada por cima da janela pela ferramenta de captura, porque sem gerenciador de janelas ela não se posiciona sozinha). Testes: 342 passando.
- Próximo: D.2B.6.

## 05/11/2026 — D.2B.4 ⚙ por grupo e Central de critérios filtrada
- `estructo/criterios.py`: `ETAPA_DO_RESULTADO` liga cada resultado afetado a uma etapa do fluxo (combinações → Cargas; esforços, γz e 2ª ordem → Análise; dimensionamento e flechas → Dimensionamento) e `etapas_invalidadas(chaves)`. Só a invalidação direta; o que vem depois (armaduras, documentação) segue a invalidação por dependência do PLANEJAMENTO 8.3 quando houver cálculo. Teste confere que todo resultado do catálogo tem etapa.
- Ribbon: todo grupo que declara critérios ganha o ⚙ no canto (ex.: Análise › Estabilidade, Cargas › Combinações, os Processar do Dimensionamento). O ⚙ abre a Central de critérios filtrada nos critérios do grupo. Comando novo "Alterados do padrão" na aba Critérios.
- Janela de critérios vira a Central: filtro Todos, Alterados do padrão (critérios com sobrescrita), ou só os critérios do grupo. Filtrar só esconde linhas; nada é perdido. O título das sobrescritas e o aviso de invalidação dizem também as etapas.
- Captura `docs/capturas/D2B-4.png` (Central aberta pelo ⚙ de Estabilidade). Testes: 333 passando.
- Próximo: D.2B.5.

## 05/11/2026 — D.2B.3 Aba contextual e barra de opções
- `estructo_ui/ribbon.py`: abas contextuais declaradas para edifício, pavimento, material e seção (comandos reais) além de viga, pilar e laje (em construção). `Ribbon.mostrar_contexto(tipo)` põe `Modificar | <tipo>` à direita, em verde-petróleo, e a deixa à frente; sem seleção, a aba sai e o ribbon volta à aba em que o usuário estava. A aba sobrevive à troca de etapa. Seleção de tipos diferentes ou de nó de grupo não tem aba (os "comandos comuns" de 3.5 ficam para quando houver elementos).
- Comandos contextuais: Editar edifício, Editar pavimentos, Pavimento de trabalho (liga a árvore ao seletor da barra superior), Editar materiais, Editar seções.
- `estructo_ui/barra_opcoes.py`: barra de opções do comando ativo, entre o ribbon e as vistas, com os campos da B.5 na unidade do perfil do projeto. Viga (seção do catálogo, DFS, referência, carga linear), pilar (seção, ângulo, inserção), laje (h obrigatório, carga). Enter aceita (campo inválido ou vazio recusa e diz qual), Esc cancela; os valores ficam guardados por comando enquanto o programa está aberto. Nenhum padrão é critério de norma: zero para DFS e cargas, h da laje em branco. O clique na planta entra com o G02; por enquanto aceitar registra "opções aceitas" no painel Comandos.
- Esc só é atalho da janela enquanto há comando ativo, para não roubar o Esc das tabelas.
- Captura `docs/capturas/D2B-3.png`. Testes: 327 passando.
- Próximo: D.2B.4.

## 05/11/2026 — D.2B.1 e D.2B.2 Registro por etapa e barra de etapas
- D.2B quebrada em seis sub-itens no ROADMAP. Estes dois foram feitos juntos porque a declaração por etapa sem a barra deixaria o ribbon sem como trocar de etapa.
- `estructo_ui/ribbon.py`: declaração `ETAPAS` (8 etapas da tabela 3.3, abas da tabela 3.4), `ABA_VER` comum, `CONTEXTUAIS` (viga, pilar, laje; mecanismo na D.2B.3) e `LIMITES` da seção 5. Grupos declaram os critérios do ⚙ e itens declaram palavras-chave. Dimensionamento gera as seis abas com os mesmos grupos (Processar, Resultados, Relatório). O ribbon monta todas as páginas uma vez e `mostrar_etapa` troca as que ficam à vista.
- `estructo_ui/comandos.py`: `Comando` ganha `etapa`, `etapa_nome`, `contexto`, `criterios`, `palavras` e `caminho` ("Modelo › Estrutura › Criar"); busca por rótulo, caminho e palavras. Ids da fila antiga mantidos; `vigas.lancar`, `pilares.lancar`, `lajes.lancar` e `fundacoes.lancar` viraram apelidos dos criadores da etapa Modelo. Novo, Abrir, Salvar e Preferências (antes "Configurações") ficam no menu Arquivo; Capturas, na barra de estado.
- Comandos novos sem ação (ex.: Mover, Vento, Diagramas, Dimensionar, Exportar) avisam "em construção", como os demais.
- Janela principal: barra de etapas vertical à esquerda (Ctrl+1 a Ctrl+8; estado ⚠/✖/✓ fica para quando houver cálculo); abre na etapa Modelo; o texto do ambiente mostra "Etapa › Aba". Barra superior ganha o botão ≡ Arquivo, o seletor de pavimento (de cima para baixo, com a cota; mantém a escolha ao reconstruir) e Processar (F5, em construção). Trocar de etapa preserva seleção da árvore e pavimento.
- Captura `docs/capturas/D2B-1-2.png` (etapa Dimensionamento com projeto de exemplo). Testes: 315 passando.
- Próximo: D.2B.3.

## 05/11/2026 — D.2 Tabelas de camadas (LAYERST)
- `estructo/desenho/camadas.py` (sem Qt): leitura estrita do `LAYERST.DAT` (`NOME,nível,campo3,cor`; CRLF, linhas vazias e última linha sem quebra aceitas; campo errado, cor fora do ACI 1–255, nome inválido e nível repetido são erro com o número da linha). Tabela por tipo de desenho (formas, armaduras) e `converter(tabelas, tipo, nível)`, nunca global. campo3 guardado como veio (DUVIDAS D-05).
- Conferência com os arquivos reais (fora do Git, `/mnt/project-files/estructo/privado/`): formas 59 regras e 50 camadas de destino (DESNIVEL recebe 60–69; SECVIGA2 é o único com campo3 = 2); armaduras 10 regras, 10 camadas. O PLANEJAMENTO 13.5 dizia 58 regras nas formas: corrigido para 59.
- `estructo_ui/janelas/camadas.py`: aba por tipo com nível, camada, cor (amostra para ACI 1–9) e campo3, resumo, origem, importar e remover; nota de que a de armaduras vale para a prancha (níveis 1–14). Tabelas gravadas por usuário (QSettings), não no projeto nem no repositório. Comando "Camadas CAD" no grupo Programa.
- Captura `docs/capturas/D2.png` (dados sintéticos). Testes: 298 passando.
- Próximo: D.2B (reorganizar o shell pelo ADR-0003; quebrar em sub-itens).

## 05/11/2026 — D.1 Configurações (e revisão de C.6 a C.8)
- Revisão independente de C.6–C.8: sem erro de cálculo; normas e itens conferidos (tabelas 7.1, 7.2, 11.1, 12.1, 13.3; 7.4.7.4; 15.5.3; 15.7.3). Corrigidos no commit anterior: alvo de critério trocava de edifício com nomes repetidos (agora nome de edifício repetido é erro e o id original é mantido); sobrescritas fora da tela eram apagadas; biblioteca aplicada sem validação e com id repetido; TRRF fora da lista virava "não informado"; pilar junto à fundação ≥ 45 mm (nota da tabela 7.2, DUVIDAS D-11). Fica para depois: checagem de tipo dos campos ao abrir arquivo provisório (hoje só nomes).
- `estructo_ui/preferencias.py`: preferências do programa em QSettings (perfil de unidades de projetos novos, idioma, tema, pastas de projetos e bibliotecas, recuperação automática com intervalo e pasta); leitura tolerante (valor inválido volta ao padrão).
- `estructo_ui/janelas/configuracoes.py`: abas Geral (perfil com a tabela de unidades de cada grandeza; TQS = tf, tf·m, tf/m³, cm, como `docs/inventario/TQSW.md` 2.3), Pastas e recuperação, Atalhos (edição, conflito bloqueia, troca entre comandos permitida, restaurar padrão). Idioma só pt-BR e tema só claro por enquanto.
- Janela principal: comando Configurações; assistente de novo projeto usa o perfil das preferências; diálogos de arquivo partem das pastas padrão; cópia de recuperação periódica só com alterações não salvas, apagada ao salvar ou ao descartar; aviso em Ocorrências se há cópias ao abrir o programa.
- Captura `docs/capturas/D1.png`. Testes: 282 passando.
- Próximo: D.2.

## 05/11/2026 — D.0 Perfil "NBR 6118:2023 + Emenda 2026"
- `PERFIS_NORMA[0]` passa de "NBR 6118:2026" para "NBR 6118:2023 + Emenda 2026" (DUVIDAS D-10). Origens dos valores, docstrings, aviso da janela de critérios e textos de D-01, D-02 e D-04 acompanham.
- Compatibilidade: `NOMES_ANTIGOS_NORMA` traduz o nome antigo ao abrir projeto provisório; no modelo em memória o nome antigo continua sendo erro de validação. Testes novos para os dois casos.
- As capturas C4, C6 e C7 ainda mostram o nome antigo; são refeitas no D.3. Testes: 262 passando.
- Próximo: D.1.

## 05/11/2026 — Edição da NBR 6118 (decisão do Eng. Rodrigo)
- VALIDADO por Eng. Rodrigo em 05/11/2026: a edição vigente é a NBR 6118:2023; a de 2026 é emenda. DUVIDAS D-10 resolvida. CLAUDE.md, agente engenheiro-estrutural, PLANEJAMENTO (4.2, 19.1A, 22.1, histórico), ROADMAP E.4 e novo D.0 (renomear o perfil no código, com compatibilidade dos projetos salvos). Código ainda não alterado.

## 05/11/2026 — Inventário da instalação do TQS (pedido do Eng. Rodrigo, fora da fila)
- Explorada `C:\TQSW` (só leitura, só arquivos de texto). Novo `docs/inventario/TQSW.md`: perfis de norma (2014 × 2023), árvore de critérios, unidades, desenho de armação e formas, cores e plotagem, casos e combinações, catálogos, edifícios de exemplo. Cópias dos arquivos lidos fora do repositório.
- Confirmados os níveis do desenho de armação (PADRAO-DESENHO-ARMACAO 3.1); andamento em D-05 e D-06; nova D-10 (edição da NBR 6118). ROADMAP: notas em D.1, E.4, E.6 e E.8. PLANEJAMENTO 13.6: saída BVBS. Sem código.

## 05/11/2026 — Tabela de cargas NBR 6120 (pedido do Eng. Rodrigo, fora da fila)
- Recebido `NBR-6120-2018.DAT` (tabela de cargas do TQS; 22 tabelas, 534 cargas). Guardado fora do repositório (transcreve tabelas da ABNT).
- Novo `docs/cargas/TABELA-CARGAS.md` (formato, conteúdo, comportamento, testes); PLANEJAMENTO 4.4 [v0.7]; ROADMAP D.2C; DUVIDAS D-09. Sem código.

## 05/11/2026 — Padrão de desenho de armação (pedido do Eng. Rodrigo, fora da fila)
- Lidos os DXFs de exemplo do TQS V22 em `Estructo_v0.1\REF-TQS\DXF EXEMPLOS` (79 arquivos, 38 a fundo). Os DXFs **não** foram commitados (saída do TQS, com número de obra e código de desenho).
- Novo `docs/desenho/PADRAO-DESENHO-ARMACAO.md`: formato, dois sistemas de camadas (elemento 200–255, prancha 1–14 = `LAYERST-armaduras`), categorias semânticas, tipos de linha, alturas de texto em papel, chamada de barra, cotas e símbolos, conteúdo por elemento, tabela de ferros e resumo, prancha e carimbo por variáveis, perfil de exportação "compatível TQS".
- Pilar: conteúdo e arranjo seguem a referência Eberick (lembrete do Eng. Rodrigo em 05/11/2026); do TQS só a linguagem gráfica.
- PLANEJAMENTO v0.7 (13.5 e histórico), ROADMAP (nota no D.2 e Fase F), DUVIDAS D-05 a D-08. Sem código, sem testes novos.
- AGUARDA VALIDAÇÃO: conferência da especificação e respostas às dúvidas D-05 a D-08 (item F.1).

## 05/11/2026 — D.2A validada
- VALIDADO por Eng. Rodrigo em 05/11/2026: ADR-0003 aprovado com as dez decisões da seção 8 de `docs/interface/ACESSO-FERRAMENTAS.md`, sem ajustes. D.2B entra na fila depois de D.1 e D.2.

## 05/11/2026 — Acesso às ferramentas (pedido do Eng. Rodrigo, fora da fila) [validação]
- Inventário de 40 telas do TQS V22 salvas pelo Eng. Rodrigo em `Estructo_v0.1\REF-TQS` (Gerenciador, abas de cada sistema, as 17 abas do Modelador, diálogos de pilar, viga e fundação, editor de critérios, tabela de cargas, processamento global, listagem de combinações). As telas e a listagem ficam fora do repositório (dados de obra e saída do TQS).
- `docs/interface/ACESSO-FERRAMENTAS.md`: inventário, o que levar do SCIA e do Revit, proposta "fluxo + contexto + busca", mapa TQS → Estructo, regras de crescimento e como medir.
- `docs/decisoes/ADR-0003-acesso-ferramentas.md` (Proposto). PLANEJAMENTO v0.6 (3.2, 3.3, 3.4, 20.3, histórico). ROADMAP: D.2A [validação] e D.2B.
- Só documentação; nenhum código mudou. D.1 continua o próximo item da fila.
- AGUARDA VALIDAÇÃO (D.2A, não bloqueia D.1 e D.2): Eng. Rodrigo aprovar ou ajustar o ADR-0003.

## 05/11/2026 — Pausa (sessão na nuvem trocada a pedido do Eng. Rodrigo)
- Próxima sessão começa por: (1) revisão independente de C.6 a C.8 (não chegou a terminar; C.6 já está na main sem revisão); (2) D.1.
- D.1 em andamento, fora do repositório: `/mnt/project-files/estructo/wip/D1-configuracoes-em-andamento.patch` (aplicar com `git apply`). Tem `estructo_ui/preferencias.py` (Preferencias em QSettings, leitura tolerante), `estructo_ui/janelas/configuracoes.py` (abas Geral, Pastas e recuperação, Atalhos com conflito detectado) e a ligação na janela principal (comando programa.configuracoes, temporizador de recuperação, `salvar_recuperacao`, `arquivos_de_recuperacao`, perfil padrão no assistente de novo projeto). Falta: importar QTimer na janela principal, usar as pastas padrão nos diálogos de arquivo, apagar a cópia de recuperação ao salvar, avisar na abertura se há cópias, testes, captura D1.

## 05/11/2026 — C.8 Bibliotecas do escritório
- `estructo/modelo/biblioteca.py`: biblioteca = materiais + critérios de escopo escritório (os de edifício e pavimento dependem de ids e não viajam). Arquivo `*.estructo-biblioteca.json` provisório, gravação atômica, leitura estrita (campo desconhecido, versão diferente ou critério fora do escopo escritório é erro). `comparar` lista novo/substitui/igual; `aplicar` devolve listas novas: material com o mesmo nome é substituído mantendo o id do projeto, os que a biblioteca não traz ficam.
- `estructo_ui/janelas/biblioteca.py`: janela de antes/depois (unidades do perfil do projeto) com os resultados que serão invalidados; Aplicar só habilita se algo muda; um passo de desfazer. Grupo "Biblioteca" no ribbon (Aplicar biblioteca, Salvar como biblioteca).
- Captura `docs/capturas/C8.png`. Testes: 260 passando.
- Pendência: pasta padrão das bibliotecas entra nas configurações (D.1).
- Próximo: D.1.

## 05/11/2026 — C.7 Critérios como objeto
- `estructo/criterios.py`: catálogo com padrão, faixa, unidade, item da norma, escopos permitidos e resultados afetados (γc, γs, γf, redução de rigidez de pilares, vigas e lajes, limite de γz para nós fixos, flecha visual l/250). `valor_efetivo` segue padrão → escritório → edifício → pavimento → elemento, com texto de origem (escopo, alvo, autor, data). `afetados` lista o que é invalidado. Padrões da 2014 também no perfil 2026 (DUVIDAS D-04).
- Domínio: `Criterio` passa a ser a sobrescrita (chave, valor, escopo, alvo, autor, data); validação acusa chave desconhecida, escopo não permitido, valor fora da faixa, alvo inexistente e sobrescrita repetida.
- `estructo_ui/janelas/criterios.py`: lista com valor efetivo, padrão, faixa, item e de onde vem; sobrescritas do critério selecionado por escopo; "Ao aplicar, serão invalidados: ..."; norma do projeto com aviso quando o perfil 2014 (só validação) é escolhido. Comando Critérios do ribbon e duplo clique no nó; o nó mostra quantas sobrescritas há e ganha o filho "Durabilidade e incêndio".
- Escopo "elemento" existe no domínio e no cálculo do valor efetivo, mas a tela só oferece escritório, edifício e pavimento até haver elementos no modelo.
- Captura `docs/capturas/C7.png`. Testes: 252 passando.
- Próximo: C.8.

## 05/11/2026 — C.6 Durabilidade e incêndio
- `estructo/normas/durabilidade_6118.py`: CAA I a IV, cobrimento nominal por elemento (laje, viga/pilar, em contato com o solo; concreto armado e protendido) pela tabela 7.2, Δc = 5 mm com controle rigoroso (7.4.7.4), classe mínima de concreto pela tabela 7.1. Valores da 2014 também no perfil 2026 (DUVIDAS D-02); concreto protendido em contato com o solo usa hipótese conservadora marcada na origem.
- Domínio: `RegiaoDurabilidade` (CAA, controle rigoroso, cobrimento do usuário por elemento com justificativa obrigatória) e `Incendio` (TRRF, origem do TRRF, método). Validação: região sem nome, CAA desconhecida, cobrimento alterado sem justificativa (erro); concreto abaixo da classe mínima da pior CAA, TRRF ausente ou sem origem (aviso). Arquivo provisório lê e grava os dois.
- `estructo_ui/janelas/durabilidade.py`: tabela de regiões, cobrimento da norma com o item e campo "substituir por", TRRF com origem, faixa dizendo que a verificação em incêndio (NBR 15200) ainda não existe. Comandos Durabilidade e Incêndio do ribbon e duplo clique em "Critérios" abrem a janela; OK com um passo de desfazer.
- Correções da revisão de C.4/C.5 (commit anterior): origem "usuário" em material novo editado, troca de forma limpa overrides e guarda parâmetros, unidades da seção pelo perfil do projeto, Eci marcado como referência com Ecs do usuário, 50 < fck < 55 rejeitado (DUVIDAS D-03); oráculos novos para fctk, fronteira C50/C55, Iy/Iz/J da seção L e J da T.
- Captura `docs/capturas/C6.png`. Testes: 225 passando.
- Pendências: conferência humana dos números transcritos das tabelas 7.1 e 7.2 (D-02) e da decisão sobre fck 50–55 (D-03).
- Próximo: C.7.

## 05/11/2026 — C.5 Seções
- `estructo/geometria/secoes.py`: formas retangular, T, L e circular; área, centroide, Iy, Iz e Iyz por fórmulas de polígono (exatas); J de retângulo pela fórmula de Roark (tab. 10.7, erro < 1 %), de círculo exato, de T e L pela soma de retângulos, marcada como aproximada. Oráculos à mão: retângulo 20×60 (A 0,12 m², Iy 0,0036, Iz 0,0004, J 0,00126434 m⁴), quadrado frente a 0,1406·a⁴ (Saint-Venant), círculo d 40, T (A 0,18, zc 0,216667, Iy 0,00615, Iz 0,0046 m⁴) e L (Iyz −0,0015 m⁴).
- Unidades novas `area_secao` (cm²) e `inercia` (cm⁴) nos perfis de apresentação.
- `estructo_ui/janelas/secoes.py`: lista de seções, forma com só os parâmetros dela, prévia desenhada em escala com centroide, propriedades calculadas e campo "substituir por" com origem identificada; OK com um passo de desfazer. Nó "Seções" na árvore.
- Captura `docs/capturas/C5.png`. Testes: 190 passando.
- Próximo: C.6.

## 05/11/2026 — C.4 Materiais
- `estructo/normas/materiais_6118.py`: Eci e Ecs (8.2.8, com αE por agregado e αi), fct,m, fctk,inf e fctk,sup (8.2.5), Es (8.3.5), pesos específicos (8.2.2 e 8.3.3), categorias CA-25/50/60. Fórmulas da NBR 6118:2014; no perfil 2026 a origem avisa que falta conferir (DUVIDAS D-01). Oráculos à mão: C30 granito Eci 30672,46 e Ecs 26838,40 MPa; C25 basalto Eci 33600 MPa; C60 Eci 41611,9 MPa; fct,m C30 2,896 e C70 4,586 MPa.
- Domínio: `Material.agregado`; validação acusa fck fora de C20 a C90 (8.2.1), agregado desconhecido e nome repetido.
- `estructo_ui/janelas/materiais.py`: tabela de materiais (γ em tf/m³ no perfil TQS), quadro de valores efetivos com a origem de cada valor, módulo em branco = norma, valor digitado vira "usuário"; biblioteca padrão (C25 a C40, CA-50, CA-60) só com o que falta; OK com um passo de desfazer. Árvore lista os materiais; duplo clique abre.
- Captura `docs/capturas/C4.png`. Testes: 172 passando.
- AGUARDA (não bloqueia): DUVIDAS D-01, conferir na NBR 6118:2026 os itens 8.2.2, 8.2.5, 8.2.8 e 8.3.5.
- Próximo: C.5.

## 05/11/2026 — C.3 Edifício e pavimentos
- Domínio: `Corpo` e `Junta` (ENT-02) no edifício; `Edificio.instancias()` expande as repetições (repetição k na cota c + (k−1)·h, oráculo manual no teste); `instancias_de()` diz quais ocorrências mudam com o tipo (ENT-03); `encadear_cotas()`; validação acusa pavimento que invade o de cima (erro) e vão entre pavimentos (aviso), corpos repetidos e juntas inválidas.
- `estructo_ui/janelas/edificio.py`: janela com nome e uso, tabela de pavimentos de cima para baixo (nome, tipo, cota, altura, repetições), quadro "Instâncias" do pavimento selecionado, adicionar acima, remover, recalcular cotas, corpos e juntas. Edita uma cópia; OK aplica com um passo de desfazer (`SubstituirEdificio`, mantém IDs).
- Árvore: nó Pavimentos lista edifícios e pavimentos (com ×N); duplo clique ou Projeto > Edifício/Pavimentos abre a janela.
- Arquivo provisório lê corpos e juntas (campos novos com padrão; arquivos antigos continuam abrindo).
- Captura `docs/capturas/C3.png`. Testes: 155 passando.
- Próximo: C.4.

## 05/11/2026 — C.2 Novo projeto, salvar e abrir
- `estructo_ui/janelas/projeto.py`: assistente "Novo projeto" em 4 páginas curtas (identificação e primeiro edifício; local; unidades, norma, norte, origem e cota de referência; resumo com pendências). Tudo pode ficar em branco: o projeto nasce incompleto e o resumo mostra o que falta.
- Descrição declarativa do projeto (ENT-01) para o inspector, ligada ao domínio por `estructo_ui/adaptador.py` (chave → caminho do atributo, com conversão de lista de autores).
- Janela: Novo (Ctrl+N), Abrir (Ctrl+O) e Salvar (Ctrl+S) funcionam pelo registro de comandos; título com `*` quando há alteração não salva; pergunta antes de descartar (novo, abrir, fechar); arquivo inválido mostra o motivo e não troca o projeto aberto.
- Barra de estado e painel Ocorrências mostram as pendências da validação ("Projeto incompleto • N pendência(s)").
- Testes rodam com as caixas de diálogo neutralizadas (`tests/conftest.py`), para nunca travarem.
- Captura `docs/capturas/C2.png`. Testes: 143 passando.
- Próximo: C.3.

## 05/11/2026 — C.1 Modelo de domínio mínimo
- `estructo/modelo/`: Obra, Projeto, Edifício, Pavimento, Material, Seção e Critério como dataclasses, em unidades internas (m, MPa, kN/m³, rad); IDs UUID persistentes; `Projeto.revisao` com `registrar_alteracao()`; `validar()` devolve problemas (erro ou aviso) com o caminho do campo; projeto com erro é "incompleto", mas pode ser salvo.
- `estructo/modelo/arquivo_provisorio.py`: JSON identificado como provisório (`formato`, `versao_formato`, aviso), leitura estrita (campo desconhecido ou versão diferente = erro claro) e gravação atômica.
- Critério guarda só o item da norma em `referencia`, nunca o texto.
- Testes: 19 novos (validação campo a campo, ida e volta pelo arquivo, arquivo estranho recusado). Total 135.
- Próximo: C.2 (assistente Novo projeto, ligando salvar/abrir na janela).

## 05/11/2026 — Revisão do lote B (B.1 a B.6)
- Revisor independente; corrigido:
  - leitura de números: "1.500" e formas iguais (podem valer 1,5 ou 1500) agora são recusadas com pedido de esclarecimento; "1_000", "1,234.5" e milhar fora do lugar são inválidos;
  - redigitar o valor exibido (10 kN mostrado como "1,02 tf") não conta como alteração nem regrava 10,003 kN (campo e tabela comparam o que se vê);
  - atalhos de uma tecla (P, V, L) só valem com o foco nas vistas, para não roubar digitação em tabelas e listas;
  - escolha sem valor ou com valor fora das opções mostra "(não definido)" ou "(X fora das opções)" em vez de quebrar o inspector;
  - campo misto apagado volta a "(vários)"; tabela aceita célula numérica vazia (exceto coluna obrigatória); `sync()` ao restaurar atalhos; ícones claros em 2× para alta densidade; abas de vista sem botão de fechar até existirem vistas reais.
- Fica para a D.1: os campos seguirem o perfil de unidades escolhido no projeto (hoje usam o padrão TQS).
- Testes: 116 passando.

## 05/11/2026 — B.6 Inspector genérico
- `estructo/propriedades.py` (domínio): `Propriedade` e `DescricaoObjeto` declarativos (texto, número com grandeza, escolha, calculado), com validação da descrição e `valores_comuns` para seleção múltipla.
- `estructo_ui/inspector.py`: monta grupos recolhíveis, campos da B.5, valores calculados como texto não editável e Aplicar/Cancelar a partir da descrição; nenhuma tela por objeto.
- Janela principal: a seleção na árvore aparece no inspector; Aplicar grava pela pilha de desfazer (um passo por aplicação) e atualiza árvore, título e barra de estado. Hoje só o nó do projeto tem propriedades (nome e unidades de apresentação, provisório até a C.1); os demais nós avisam que os dados entram na Fase C.
- Pendência: trocar o perfil de unidades muda a barra de estado, mas os campos ainda usam o perfil padrão (TQS). A troca em todos os campos entra com as configurações (D.1).
- Lição: `qtbot.keyClicks` aborta com caracteres fora do ASCII (assert do QtTest); testes com acento usam `setText` + `textEdited`.
- Captura `docs/capturas/B6.png`. Testes: 103 passando.
- Próximo: C.1 (revisão do lote B.4 a B.6 antes).

## 05/11/2026 — B.5 Componentes de entrada
- `estructo/unidades.py` (domínio, sem Qt): grandezas com unidade interna do ADR-0001, fatores de conversão (tf→kN com g = 9,80665), perfis de apresentação "TQS" (padrão: tf, tf·m, tf/m, tf/m², seções em cm) e "SI"; leitura e escrita de números no padrão brasileiro. Testes com oráculos calculados à mão (1 tf = 9,80665 kN; 1 kgf/cm² = 98,0665 kPa; 300 kgf/cm² = 29,41995 MPa).
- `estructo_ui/entrada.py`: `CampoNumerico` (unidade fora do campo, conversão na borda, mínimo/máximo e validação extra, erro com ícone e texto, "(vários)" para seleção múltipla), `CampoEscolha` (com estado misto), `BarraAplicarCancelar` (Aplicar só com tudo válido e algo alterado, motivo escrito), `TabelaEditavel` (colunas declaradas, unidade no cabeçalho, célula inválida com ícone, fundo e dica).
- Hipótese registrada: "30.672" é lido como 30672 (ponto de milhar, padrão brasileiro); "2.5" e "0.125" como decimais.
- Amostra atualizada; captura `docs/capturas/B5.png`. Testes: 94 passando.
- Próximo: B.6.

## 05/11/2026 — B.4 Sistema de comandos
- `estructo_ui/comandos.py`: registro central (id, rótulo, ícone, aba, grupo, atalho). Ribbon, botões da barra superior, pesquisa e atalhos passam por `RegistroComandos.executar`; comando sem ação avisa "em construção".
- Pesquisa na barra superior (Ctrl+F) com sugestões; Enter executa o primeiro achado; a pesquisa ignora acento e caixa ("consistencia" acha "Consistência do modelo").
- Atalhos padrão: Ctrl+N/O/S, Ctrl+Z/Y, Ctrl+F, P (pilar), V (viga), L (laje). Configuráveis por usuário (`QSettings`, chave `atalhos/<id>`), com recusa de conflito e "restaurar padrão". A tela de edição dos atalhos fica na D.1.
- `estructo_ui/desfazer.py`: `AlterarValor` sobre `QUndoStack`; alterações do mesmo alvo num mesmo gesto se fundem (arrastar contínuo = um desfazer). Botões desfazer/refazer habilitam conforme a pilha.
- Testes: 47 passando.
- Próximo: B.5.

## 05/11/2026 — B.3 Painéis acopláveis e layout salvo
- Painéis movíveis, flutuantes, fecháveis e redimensionáveis (`QDockWidget`). Layout (geometria e estado) salvo ao fechar, por usuário do Windows (`QSettings`, registro HKCU\\Software\\EstructoCalc\\Estructo), e restaurado ao abrir. `VERSAO_LAYOUT` descarta layouts de versões antigas.
- Aba Projeto, grupo Programa: "Painéis" (mostrar/ocultar cada painel) e "Restaurar layout padrão".
- Trocar de aba do ribbon não mexe na seleção da árvore (teste).
- Os testes usam configurações temporárias (`tests/conftest.py`), para nunca sobrescrever o layout real.
- Testes: 34 passando.
- Próximo: B.4.

## 05/11/2026 — B.2 Janela principal
- `estructo_ui/janela_principal.py`: barra superior azul-marinho (obra, ambiente atual que acompanha a aba, salvar, desfazer, refazer, pesquisa de comandos), ribbon, painel Projeto com árvore (Critérios, Materiais, Pavimentos, Vistas, Ações, Modelo analítico, Resultados, Pranchas), duas áreas de vistas lado a lado (Planta e 3D, vazias com aviso âmbar "em construção"), Propriedades à direita, Ocorrências/Processamento/Comandos embaixo, barra de estado (estado do modelo, linha de comando, coordenadas, unidades tf·m·cm, capturas).
- `estructo_ui/ribbon.py`: ribbon próprio (ADR-0002) montado de uma descrição declarativa; abas na ordem do PLANEJAMENTO; comandos grandes e pequenos em até 3 linhas por coluna, grupos com nome e separador. Comando ainda sem ação registra "em construção" no painel Comandos e na barra de estado.
- Comparação com `design/conceitos/estructo-modelagem-clara-v01.png`: mesma composição. Diferenças conhecidas: a barra de título do Windows continua nativa (a faixa azul-marinho fica logo abaixo dela); ícones próprios mais simples; abas das abas Vigas a BIM têm só um grupo por enquanto.
- Captura `docs/capturas/B2.png`. Testes: 28 passando.
- Próximo: B.3.

## 05/11/2026 — B.1 Tema visual
- `estructo_ui/tema/`: tokens de cor, tipografia e espaços amostrados de `design/conceitos/estructo-modelagem-clara-v01.png`; folha de estilo Qt gerada só dos tokens; 38 ícones SVG de traço fino desenhados para o projeto (sem dependência externa); `tema/qt.py` aplica o tema (estilo Fusion + QSS).
- Desvio do Conceito A: o verde-petróleo do botão principal passou de `#24928A` para `#1E7F78`, porque texto branco sobre a cor original tem contraste 3,8:1, abaixo de 4,5:1 (WCAG 2.1 AA). O sublinhado da aba e a seleção nas vistas mantêm as cores da imagem.
- Página de amostra `python -m estructo_ui.amostra_tema`; captura `docs/capturas/B1.png` (gerada por `tools/capturar.py`, Qt offscreen; no Windows a fonte será Segoe UI).
- Testes: 19 passando (tokens, contraste com oráculo WCAG, ícones SVG válidos, QSS só com tokens, amostra abre).
- Próximo: B.2.

## 05/11/2026 — A.3 validada
- VALIDADO por Eng. Rodrigo em 05/11/2026: ADR-0001 e ADR-0002 aprovados, com o ajuste pedido de apresentar força em tf como no TQS (núcleo continua em kN).
- Próximo: B.1.

## 05/11/2026 — A.3 Decisões que a interface precisa [validação]
- `docs/decisoes/ADR-0001-unidades.md` (Proposto): kN, m, kN·m, kPa internos; MPa para resistências e módulos; mm para armadura e detalhamento; rad internos; apresentação configurável (cm, tf, kgf, kgf/cm², graus) convertida só nas bordas, com teste dimensional; tf→kN com g = 9,80665.
- `docs/decisoes/ADR-0002-toolkit-interface.md` (Proposto): PySide6 com Qt Widgets (LGPL-3.0), ribbon próprio alimentado pelo registro de comandos, `QDockWidget` e `QUndoStack`; renderer 3D fica para o G02.
- `docs/inventario/LICENCAS.md`: dependências em uso e candidatas com licença e compatibilidade com GPL-3.0.
- Sem código novo; suíte continua com 3 testes passando.
- AGUARDA VALIDAÇÃO: Eng. Rodrigo aprovar (ou corrigir) o ADR-0001 (unidades) e o ADR-0002 (PySide6 + ribbon próprio).

## 05/11/2026 — A.2 Atalho de teste
- `Abrir Estructo.cmd` chama `iniciar.ps1`: confere Git e Python 3.13 (`py -3.13` ou `python`), faz `git pull --ff-only` se não houver alterações locais, cria o `.venv` na primeira vez, reinstala dependências só quando o hash de `requirements*.txt` muda, roda a suíte e avisa em vermelho se falhar, abre o app com `pythonw`. Opção `-Versao <tag|main>` e `-SemTestes`.
- Roteiro em `docs/TESTAR.md`.
- **Pendência:** os scripts PowerShell não puderam ser executados na sessão na nuvem (Linux, sem PowerShell). A conferência real é o primeiro duplo clique do Eng. Rodrigo; qualquer erro volta como correção.
- Próximo: A.3.

## 05/11/2026 — A.1 Esqueleto do repositório
- Pacotes `estructo/` (domínio, `__version__ = 0.1.0.dev0`) e `estructo_ui/` (janela principal vazia), `app.py`, `pytest.ini`, `requirements.txt` (PySide6-Essentials 6.12.0) e `requirements-dev.txt` (pytest 9.2.0, pytest-qt 4.5.0), CI em `windows-latest` com Qt `offscreen`.
- Testes: 3 passando (versão, janela abre, `estructo/` não importa Qt). Executado na sessão na nuvem (Linux, Qt offscreen); o CI confirma no Windows.
- Escolhido `PySide6-Essentials` (sem os módulos extras de 3D e web) até o ADR do renderer no G02.
- Próximo: A.2.

## 05/11/2026 — Preparação dos agentes
- Criados `CLAUDE.md`, `docs/ROADMAP.md` (ordem: interface primeiro, decisão do Eng. Rodrigo em
  05/11/2026), `.claude/agents/` (dev-interface, engenheiro-estrutural, integrador, revisor),
  `.claude/commands/avancar.md`, `.claude/settings.json` e `rodar-agente.ps1`.
- Referências de interface do Conceito A copiadas para `design/conceitos/` com descrição em
  `design/conceitos/README.md`.
- Próximo item: A.1 (esqueleto do repositório).
