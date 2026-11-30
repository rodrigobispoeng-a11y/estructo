## 29/11/2026 — T.4e1 Faces e pontas das vigas e bordas livres das lajes na conferência da fôrma com o TQS

Pedido (coordenador, 29/11/2026): no Guilherme-Anna, 13 vigas tinham barras 2 a 6 cm além da ponta direita, porque a
viga do LDF termina antes da do TQS; fazer a ponta bater com a do TQS na importação e na conferência da fôrma.

O que achei:
- Com o T.5N2d (#812: `VigaEntrada.pontas`, a viga em canto ou balanço vai até a face de fora da viga da ponta, e a
  origem do x do TQS pelas faces dos apoios), nenhuma barra das 20 vigas do 02-TERREO passa da viga. Sobra 1 mm de
  arredondamento no começo ou no fim da faixa de estribos (V201, V202, V212, V219), dentro da tolerância de 1 mm.
  A ponta de cada viga do Estructo cai numa linha vertical da elevação do TQS (até 0,1 cm) nas 20 vigas. Medido com
  um roteiro fora do repositório, na cópia de trabalho da nuvem (edifício do escritório).
- A conferência da fôrma não olhava a camada VIGAS: uma ponta errada não aparecia.

O que mudou:
- `tqs/formas_dxf.py`: `FormasTQS.faces_vigas` (VIGAS) e `bordas` (237). `_faces_das_vigas`: cada linha que a planta do
  Estructo desenha para a viga (`Figura.arestas`) coberta pelas linhas paralelas da camada VIGAS a até 1 mm (D-798), e
  cada linha VIGAS pelas do Estructo; o trecho que sobra é uma diferença da viga mais próxima, com o comprimento e onde
  fica («V1: 3.0 cm de face da viga só no Estructo ...»). `_bordas_das_lajes`: o contorno da laje fora das vigas e dos
  pilares tem de estar numa linha 237, VIGAS ou BURACO, e cada 237 num contorno de laje. Não contam trecho dentro ou
  sobre pilar, sob viga e a divisa entre duas lajes sem viga. Contagens novas em `ConferenciaForma.conferidos`
  («faces de vigas», «bordas de lajes»); a janela «Conferir a fôrma» não muda (as diferenças entram na lista).
- `tests/test_tqs_formas_dxf_t4e.py` (11 testes, contas à mão no cabeçalho e junto do caso das lajes);
  `test_tqs_formas_dxf_t4b.py::test_cota_ate_a_face_de_viga_deslocada`: a fôrma sintética ganha as bordas 237 da L1
  (sem V1 e V2, os dois lados são bordas livres que o TQS desenha).

Pendências:
- T.4e2: rodar na FOR0004 real do 02-TERREO (só no PC do Eng. Rodrigo, `C:\TQS`), para ver se o desenho do TQS
  tem casos que o caso sintético não cobre (faces que passam por cima de cruzamentos, vigas de fundo diferente).
- D-798 em cartão ao Eng. Rodrigo (1 mm; desnível da V209 por trecho, recomendado guardar por trecho).

## 29/11/2026 — T.4e2 FOR0004 real do 02-TERREO

A ponte TQS copiou a FOR0004 (DXF e DWG de 25/07, SHA-256 conferido com o `C:\TQS`). `conferir_edificio` no
Guilherme-Anna (cópia da nuvem):
- Achado: a planta parte a viga nos encontros (um contorno por pedaço) e a conferência usava só o primeiro; a borda
  da laje sob os outros pedaços saía como livre (14 diferenças falsas). Agora usa todos os contornos (teste novo).
- Lajes: 14 conferidas, nenhuma diferença.
- Vigas: 24 conferidas, 62 diferenças. Nenhuma ponta de viga termina antes da do TQS. Grupos:
  1. Encontro em T ou L em que a viga que segue se apoia na que chega (V201 × V215, V216, V219; V204 × V220;
     V202 × V213; canto da V201 com a V213; V211 × V212): o Estructo desenha a de apoio por cima e parte a outra
     (J.2c, 09/11: «o acabamento dá o canto à viga que recebe»); o TQS desenha inteira a viga que segue e para a que
     chega na face dela. Regra de desenho, a decidir pelo Eng. Rodrigo (cartão).
  2. Degraus de 1 a 3 cm: canto V213/V203 (1,3 cm), V208 (2,8 cm, oblíqua), PAR3 (2,7 cm), V212 junto dos pilares
     circulares (6 a 7 cm), V209 × V212 (1 mm).
  3. V209: 9,4 cm da face esquerda (o trecho S1 com DFS 20; D-798, PR #826).
  4. V904 (viga do patamar): o TQS não a desenha na camada VIGAS.

## 29/11/2026 — Encontro em T como o TQS (decisão do Eng. Rodrigo, cartão de 29/11, 18h36 Cuiabá)

`planta.acabamento_dos_encontros`: no T, a viga que segue recebe sempre no desenho e a que chega para na face dela,
mesmo quando a que segue se apoia na que chega (J.2c dava o encontro à viga de apoio). O apoio escolhido continua no
cálculo. Guilherme-Anna × FOR0004: diferenças das vigas de 62 para 34 (sobram cantos em L com degrau, V212 nos pilares
circulares, V209 e V904). Teste `tests/test_planta_encontro_t_como_tqs.py` (áreas à mão). Capturas antes × depois em
`estructo/importar-tqs/t4e/` da pasta do projeto (edifício do escritório). Espera o ok visual.
