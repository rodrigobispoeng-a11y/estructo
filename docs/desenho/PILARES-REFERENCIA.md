# Referência de desenho de pilares (U.1)

Versão 1 • 12/11/2026 • Fase U, D-231. Especificação escrita a partir de duas pranchas de pilares do escritório
do Eng. Rodrigo (DXF, enviados em 12/11/2026), que **substituem a referência Eberick** (decisão de 12/11/2026).
Os arquivos ficam na pasta privada do projeto (`privado/pilares-referencias/`) e **não** entram no repositório;
aqui só a descrição, sem dados de obra nem nome de escritório. É a referência de aceite do U.13 e do P.6f.

## 1. Unidades e linguagem gráfica

- Prancha em **cm de papel** (extensão de cerca de 118 × 89, A1); medidas cotadas no desenho em **cm** de obra
  (nota 1 da prancha).
- Linguagem do TQS: camadas numeradas da prancha (1 a 14, mesma tabela `LAYERST-armaduras` do F.5: 1 textos e
  contornos, 2 barras em corte e estribos, 3 hachuras e preenchimentos, 6 linhas de cota e chamada) e as camadas de
  elemento 200–241 definidas mas vazias; fonte ROMANS em todos os textos (estilo Standard).
- Alturas de texto (cm de papel): 0,20 corrente (chamadas, cotas, tabela); 0,23 números de cota da seção; 0,25
  nível ("10o.TETO"), nome do pilar na tabela e títulos de linha; 0,30 nome do pavimento na lateral (rotacionado
  90°) e cabeçalhos; 0,35 títulos de quadro; 0,40 título do pilar.
- Barra em corte: círculo de raio 0,05 (1 mm no papel), preenchido; barras maiores e símbolos com raios próprios.
- Escalas escritas junto de cada vista: **seção 1:25, elevação 1:50**.

## 2. Arranjo da prancha

- **Uma coluna por pilar ou grupo de pilares iguais** (título "P112=P116"), lado a lado, com **todos os lances
  empilhados** de baixo (bloco, "T.BLOCO", e piso do subsolo) para cima até o último teto. Entre lances, a linha do
  nível com o nome ("1o.TETO", "2o.TETO"...) e o pé-direito; à esquerda, rotacionado, o nome do pavimento
  ("SUBSOLO 02", "PILOTIS", "1o.PAVIMENTO TIPO"...).
- No alto, faixa de **detalhes construtivos** em quadros:
  - detalhe dos ganchos (cobrimento, estribo, armadura longitudinal, ganchos) e nota de dobra no corte e dobra;
  - **Det. A**: disposição das barras longitudinais no traspasse (barra do pilar superior por dentro, barra do
    inferior por fora, folga e > 3 cm);
  - **Det. B**: variação de seção com engarrafamento das longitudinais (tabela do valor do engarrafamento por bitola);
  - **Det. C**: variação de seção com ancoragem das longitudinais de cima para baixo;
  - **Det. D**: estribo alternativo na interseção com vigas (aberto em duplo "U");
  - quadro de **notas** gerais (unidades, espaçamento livre mínimo nas emendas, engarrafamento obrigatório das barras
    que continuam, estribos não interrompidos na interseção com vigas, norma de projeto, reprodução e alteração);
  - aviso de que a posição das emendas só muda com autorização do projetista.
- À direita: **tabela de ferros** por elemento (elemento com multiplicador "(x2)", posição, bitola, quantidade,
  comprimento unitário e total) e **resumo de aço** por categoria e bitola com peso; **tabela de cobrimentos**
  (fundações, pilares/vigas, lajes nervuradas e maciças; controle rigoroso) e a lista dos elementos detalhados.

## 3. Cada lance

- **Seção 1:25**: contorno com cotas das duas dimensões; barras em corte; estribo principal e estribos suplementares
  ou grampos desenhados; chamadas das longitudinais pela ordem do F.3 (`n N# ø#`), com marca da barra que passa ou
  que morre (símbolos ◆ e ●) quando muda a armadura entre lances.
- **Estribo rebatido** abaixo da seção, com cotas internas e chamada `n N# ø# C/esp C=comp`; grampo rebatido ao lado
  com `nxN#` (quantidade por camada).
- **Elevação 1:50** na faixa vertical à direita do lance: barras longitudinais corridas com a emenda por traspasse
  acima do nível, arranque no bloco no primeiro lance, cotas do traspasse e das esperas; chamadas rotacionadas 90°
  (`n N# ø# C=comp`, estribos `C/esp`); marca "DET. A OBRIGATÓRIO" junto da emenda; caixa de nota vertical quando há
  variação de seção ou detalhe especial; quantidade de estribos por lance cotada.
- Pilares iguais usam o mesmo desenho com o título que junta os nomes; a tabela multiplica.

## 4. Consequências para o Estructo

- O desenho de pilar é a **aplicação "pilares" do editor (P.6f)**, com o ferro inteligente da Fase P; nada desta
  prancha vem do TQS como arquivo.
- Novidades em relação ao que a Fase P já tem: (a) layout em coluna de lances com níveis e pavimentos; (b)
  **engarrafamento** como forma de barra paramétrica (desvio na emenda, valor por bitola: critério); (c) símbolo de
  barra que passa e barra que morre; (d) estribo em duplo "U" na região da viga como variante; (e) quadro de detalhes
  construtivos e notas como **detalhes típicos** da biblioteca (J.20); (f) agrupamento de pilares iguais com
  multiplicador na tabela.
- O caso de aceite do U.13 é um pilar sintético com bloco, subsolo, mudança de seção e vários tipos, desenhado nesta
  linguagem e conferido contra a prancha de referência pelas tolerâncias do P.6 (D-149).
