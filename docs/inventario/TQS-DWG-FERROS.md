# DWG nativo do TQS e o «Ferro Inteligente» (IPOFER)

Estudo de 23/11/2026 (Fase T, T.5N), só leitura, sobre os desenhos de vigas do edifício-exemplo Mod-Padrão do TQS V22
(`Tipo\VIGAS\0003000N.DWG`, 10 vigas), conferido contra a listagem RELGER e contra as capturas da V1 e da V8 enviadas
pelo Eng. Rodrigo. Nenhum arquivo do TQS vai para o repositório; os testes montam arquivos sintéticos
(`tests/test_tqs_dwg_ferros.py`). Leitor: `estructo/tqs/dwg_ferros.py`.

## Arquivo

- Assinatura `AC1006` (DWG R10, formato anterior ao R13). Cabeçalho: em 0x14 o início e o fim da seção de entidades
  (int32). A seção de blocos vem vazia nas vigas; a maior parte do arquivo é a tabela de camadas (256 × 0x140 bytes).
- Entidades comuns: `[tipo u8][flags u8][tamanho u16][camada u16][opções u16]` e os dados. Vistas nas vigas: linha (1,
  4 doubles x1 y1 x2 y2), texto (7: x, y, altura, u16 tamanho e o texto em cp1252; com opções & 1, a rotação em
  radianos depois do texto), inserção (14), polilinha (19), vértice (20: x, y), fim de sequência (17).
- O caractere `{` nos textos é o ø da fonte do TQS.
- Entidades próprias do TQS: tipo 22 com tamanho 264 e o nome da aplicação em +8 (`IPOFER` = Ferro Inteligente TQS,
  `IPOCOT` = cotagem associativa); depois do cabeçalho, int32 com o tamanho do bloco de dados e o bloco. Nas vigas não há
  entidade com tamanho fora do padrão (a varredura das 10 vigas fecha exatamente no fim da seção).

## Bloco do IPOFER

Começa com dois textos com tamanho (`TQS Modelador Estrutural`, `IPOFER Ferro Inteligente TQS`); o cabeçalho do ferro
vai até 0x1BC e depois vêm registros encadeados `[próximo deslocamento int32][tamanho int32][dados]`.

| Deslocamento | Tipo | Campo | Conferência |
|---|---|---|---|
| 0x4C | int32 | ordem de criação no desenho | não é a posição (V1: 1, 2, 3, 4 para N3, N1, N2, N4) |
| 0x50 | int32 | tipo: 0 reto com dobras ortogonais, 2 estribo, 3 grampo, 4 poligonal (estribo e grampo do pilar), 5 linha de distribuição sem posição (faixas do pilar) | N12 da V8 é grampo (Eng. Rodrigo); 4 e 5 nos 12 pilares do Mod-Padrão |
| 0x54 | int32 | número da posição (N) | V1 e V8 batem com o desenho |
| 0x58 | int32 | quantidade | V1 N4 = 30 (15 + 15 nas duas faixas) |
| 0x5C | int32 | multiplicador («4x1») | V8 N12 = 4 |
| 0x60 | double | bitola, mm | |
| 0x68 | double | espaçamento do ferro distribuído, cm (laje) | ARP0003H N3 16 ø6,3 c/20 |
| 0x90 | int32 | 1 = face de cima (dobras para baixo) | negativos 1, positivos 0 |
| 0x94 | double | trecho reto, cm | V1 N1 = 620 |
| 0x9C, 0xA4 | double | dobra no início e no fim, cm | V1 N1 15 e 25 → C = 660 como no TQS |
| 0x100 | double | 16 em todos (provável pino; não usado) | |
| 0x108 | double | cobrimento, cm (2,5) | estribo 14/35 desenhado 9 × 30 na V1 e V8 |
| 0x120, 0x128 | double | seção do estribo b e h, cm (14/35) | |
| 0xAC, 0xB4 | double | 2ª dobra na ponta da dobra do início e do fim, cm, com sinal ao longo de x (D-1012) | V202 N4 da OBRA-5: −15 em 0xB4, C=110 = 9 + 43 + 43 + 15 |
| 0x11C | int32 | estribo: 0 = 2 ramos, 1 = 4 ramos (D-1011) | V212 da OBRA-5: 56 peças C=121 na tabela |
| 0x178 | int32 | grampo: +1 no começo da viga (vão à direita), −1 no fim, 0 sem trecho reto | 7 grampos da OBRA-5: C = 2·⌈reto⌉ + dobra nos dois sinais (V204 N9 −1, 75,5 e 14 → 166) |
| 0x17C, 0x184 | double | grampo: reto e dobra, cm (V8 N12: 63 e 9) | |
| 0x1B8 | int32 | quantidade de comprimentos variáveis (C=VAR); os doubles vêm a partir de 0x1BC | lajes e blocos de bordas inclinadas |
| 0x1BC (+ 8 por comprimento variável) | int32 | número de faixas de distribuição | |

- Faixa: registro de 156 bytes declarados com x1, y1, x2, y2 e o ponto do texto (6 doubles), a lista de textos e o
  espaçamento em cm 0x88 bytes antes do fim do registro (o `próximo`). Na viga isso cai a 0x134 do início (V8 N13:
  c/10, c/12, c/18, c/12, c/10, igual ao desenho); na faixa do pilar (tipo 5, 5 textos) o registro é maior que o
  declarado e só a conta pelo fim acerta (P1: c/12 em todos os lances; P3: c/14, c/7 no traspasse, c/14). O `próximo`
  leva à faixa seguinte.
- TQS V26 (29/11/2026): a faixa declara **160** bytes. Os 4 bytes a mais são um int32 = 0 logo antes do `próximo`:
  os dois últimos int32 são (0, N) no V22 (609 de 609 faixas de estribo do EST-CT-D6-LU) e (N, 0) no V26 (867 de 867:
  284 de estribo, 112 de pilar, 469 de laje, 2 de bloco); N não decifrado. O começo da faixa (coordenadas, ponto do
  texto, lista de textos) não muda; contado do fim tudo anda 4, e o espaçamento fica em `próximo − 0x8C`. Na laje e no
  bloco esse campo vale 0 e o espaçamento é o do ferro (0x68: 15 e 12,5 no ARN0006/ARN0003 do EST-TESTE-VALIDACAO);
  no estribo de viga (278 de 284) e de pilar (112 de 112) o 0x68 é 0 e vale o da faixa (V1 do EST-ENC-CANTOS: c/18,
  c/28, c/28, iguais ao ESTRIB.LST). O leitor lê `próximo − 0x8C` e, se der 0, usa o 0x68. Com isso os 44 ferros do
  ARN0006 e os 51 do ARN0003 saem sem aviso (antes, 0). A escala da linha do ferro (+40 do registro de 68) sai sem
  sentido no V26 (~1e-312); não é usada.
- Depois das faixas: int32 com o número de linhas do ferro e os registros de 68 bytes (x, y, ângulo, —, escala). A
  primeira é o ferro desenhado abaixo da elevação; as demais são as representações dentro da elevação (camada 239).
- Lista de textos: `[próximo][4][quantidade]` e registros de 36 bytes (x, y, altura de plotagem, ângulo em graus).
- Ferro poligonal (tipo 4): depois da marca int32 `220, −1, −1` vêm a quantidade de vértices e registros de 36 bytes
  `[próximo][36][x][y]...` (cm, referencial da seção). O vão dos vértices é a medida externa: P1 20/50 com c = 2,5
  tem o estribo (−1, 1), (−1, −14), (44, −14), (44, 1) = 45 × 15 e o grampo (0, 14), (0, −1) = 15. O bloco não é
  alinhado em 4 bytes, por isso a marca é procurada byte a byte.
- Seção do pilar (T.7j): o estribo (4 vértices) e o grampo (2 vértices) são postos primeiro no croqui (o estribo, tantas vezes
  quantas o multiplicador; o grampo, uma) e depois na seção, no lugar de cada um. Cada barra da seção é uma inserção de bloco (entidade
  14 do R10: uint16 do bloco em +8, x e y em double a partir de +10) no centro dela. O grampo inclinado tem os vértices inclinados.

- Ferro com texto próprio (ARN0003V N6 do Mod-Padrão): o registro `[próximo = +12][4]` de 0x1A8 anda (15 bytes no
  exemplo) e os campos de 0x1B8 em diante andam junto; o leitor procura o registro byte a byte a partir de 0x1A8.

## Lajes (`<planta>\ARP<nnnn>H/V`, `ARN<nnnn>H/V`)

- Positivos (ARP) e negativos (ARN), barras horizontais (H) e verticais (V); cada desenho numera a partir de N1.
- Coordenadas da planta em cm, as mesmas do LDF (L2 de x = −617 a −302; o N3 da ARP0003H corre de −622 a −297).
- Linha do ferro: ponto de início e ângulo (0° ou 90° no Mod-Padrão); faixa de distribuição com x1, y1, x2, y2.
- A ARN0003H tem o N15 12 ø5 C=1140 desenhado abaixo da planta, sem faixa (D-526).

## Pilares (`<edifício>\PILAR`)

- Desenho do pilar `<projeto><ll><nn>.DWG`: `ll` é o lance em que o desenho começa e `nn` um número de ordem. O pilar
  é o do título dentro do desenho («P1 Lances 1 - 4», «P102=P110 … (X2)», «P301-P307»); o número do `NUMPIL.DAT` (pares
  número / nome) só serve de reserva. Quando há vários desenhos do mesmo pilar, um por lance, entram todos
  (T.7c).
- Os textos «1:N» do desenho dão as escalas; a razão entre a maior e a menor converte a altura da elevação em cm.
- As marcas de piso podem pular um piso que não corta o pilar, e a faixa de estribos pode vir partida no piso 0.
- Elevação em escala própria (1:35 numa folha 1:20: 300 cm de lance = 171,4 no desenho). As linhas de distribuição
  (tipo 5) dão os lances: uma ou mais faixas por lance, de baixo para cima, começando em y = 0 no pé do primeiro lance;
  as faixas abaixo de 0 são os estribos dentro da fundação.
- Cada posição tem uma representação por lance em que aparece (linha do ferro com o y do pé); o reto abaixo de 0 é o
  arranque (P1 N2 6 ø10 C=81).

- Seção (T.7f): em verdadeira grandeza, 1 unidade = 1 cm. O contorno é uma polilinha fechada, desenhada duas vezes. Cada
  barra longitudinal é um bloco inserido (entidade R10 tipo 14, 50 bytes, na camada 224): u16 índice do bloco em +8, x e y
  (doubles) em +10 e +18, as escalas em +26 e +34. Nos 82 desenhos de pilar em L e em U das obras OBRA-4 e OBRA-7, o número
  de blocos dentro do contorno é o das barras do lance; o símbolo da legenda fica fora.
- Estribo e grampo (código 4): a primeira inserção é a cópia ao lado da seção, e as outras, as peças na seção. A posição é a
  inserção mais o polígono girado do ângulo da inserção. Na U, as duas abas são duas inserções do mesmo estribo («2 ×»).
- Origem do x na viga (D-1014): eixo do primeiro apoio; com balanço no começo, a ponta livre (V202 da OBRA-5).
- Faixa de estribos pode vir da direita para a esquerda (V207 N3: 129,9 → 29,9 c/28 = 4 estribos).

## O que ainda não está lido (D-524)

- Fórmula do `C=` do estribo e do grampo no TQS (V1 N4 C = 93 com 14/35; V8 N12 C = 135 com reto 63 e dobra 9).
- Raio de dobra mostrado como «R=8» e a posição da chamada de texto do ferro.
- Ferros genéricos (formato qualquer) e padronizados, que não aparecem nas vigas do Mod-Padrão.

## Sapatas (T.5N3e, 28/11/2026)

`<edifício>\FUNDAC\NOMSAPF.DAT` tem o formato do NOMBLOF.DAT (versão, quantidade, pares número / nome); o desenho da
sapata é `<projeto>S<nnn>.DWG` (S901 para a SB1). Nas 27 sapatas da OBRA-5 (V22) o desenho tem dois retos
(código 0) com as dobras para cima, um por direção; a faixa de distribuição é perpendicular às barras (faixa vertical:
barras paralelas a x). O campo de «cobrimento» do registro é a altura da barra (3 na camada de baixo, 3 + 2ø na de
cima), não o cobrimento lateral. O texto `$DIMS 0 0 Xsap Ysap altura ExcX ExcY Xpil Ypil H0x H0y` guarda a geometria.
Conferido com a DIMSAP.LST (D-790).

## Fôrma (T.4g, 29/11/2026)

O `FOR<nnnn>.DWG` da planta é o mesmo R10. Lido por `estructo/tqs/formas_dwg.py`:

- O campo de 2 bytes em +4 da entidade é o NÚMERO do nível do TQS (o do `LAYERST.DAT`). O DXF exportado pelo TQS usa o
  nome do nível quando tem (VIGAS 1, PILNASC 2, PILARES 3, PILMOR 4, NOMEVIGA 8, NOMEPIL 9, NOMELAJE 10, DIMVIGA 11,
  DIMPIL 12, DIMLAJE 13, TITEIXOS 29, EIXOS 205, BURACO 206, COTAS 221, SAPATAS 227, INSPIL 242) e o número quando não
  tem («237»).
- CIRCLE (tipo 3): x, y, raio. TEXT: o diâmetro gravado como «{» (o DXF do TQS exporta «%%c»); rotação em radianos
  depois do texto com o bit 0 das opções.
- POLYLINE (19) com o bit 0 das opções: 1 byte de bandeiras, bit 1 = fechada. VERTEX (20): x, y. SEQEND (17).
- Cotagem associativa (IPOCOT, tipo 22; T.10, 06/12/2026): o cabeçalho de 264 bytes traz «IPOCOT» no byte 8; o bloco
  (375 bytes no FOR0004) começa com dois textos com o tamanho em int32 na frente («TQS Modelador Estrutural»,
  «Cotagem Associativa») e três int32 (0, 375, 100). A partir daí (base `o`): pontos medidos A e B e o meio da linha de
  cota (6 doubles, cm); em `o + 64` o ângulo da medida em graus (0, 90, 326,71…); em `o + 248` o ponto de inserção do
  texto (2 doubles, cm); em `o + 272` o ângulo de novo (rotação do texto); o símbolo «TICK» mais adiante. O valor
  escrito não está no bloco: é a medida com uma casa, sem «.0». Conferido no FOR0004 do edifício de conferência: as
  117 cotas iguais às do DXF exportado pelo TQS (texto, pontos, texto e linha de cota). No DXF ela vem explodida em LINE
  e TEXT na camada COTAS (linha de cota, chamadas e tiques antes do TEXT, e dois LINE de comprimento zero depois).
- Conferido no FOR0004 do edifício de conferência (fora do repositório): nas camadas que a conferência usa, as mesmas
  entidades do DXF exportado pelo TQS (só «{» × «%%c» diferia) e as mesmas 62 diferenças na conferência.
