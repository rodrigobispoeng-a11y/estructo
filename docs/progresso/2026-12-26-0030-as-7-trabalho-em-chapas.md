## 26/12/2026 — AS.7: trabalho em chapas

**Pedido do Eng. Rodrigo (25/12/2026):** ferramentas para ajuste de perfis e chapas como no Advance Steel. Esta é a parte das chapas.

**O que mudou**
- Barra «Chapas» na vista de trabalho, no plano e no 3D, com prévia no desenho e um Ctrl+Z por comando.
- **Dividir** por uma paralela a um lado, por dois pontos ou pelo plano do SCU, com folga. Furos e soldas ficam na parte de cada um.
- **Juntar** chapas encostadas. As que se encontram em ângulo viram uma chapa dobrada.
- **Dobrar:** aba num lado, com recuo nas pontas, ou dobra numa linha. A aba nova fica só na parte plana clicada, e assim se faz a caixa de quatro abas.
- **Chanfro:** canto reto, arredondado ou côncavo, e chanfro de solda com ângulo, nariz e face.
- **Furo oblongo** pela NBR 8800:2024, Tabela 14, ou pelo comprimento. **Ampliar ou encolher** o contorno.
- A folha traz a chapa aberta com a linha de dobra em cota, o ângulo, o lado, o raio e a seção; o CNC leva a dobra, o chanfro e o oblongo; o IFC e o 3D levam a
  forma dobrada. Chapas iguais, viradas ou giradas, têm a mesma marca.
- Nove comandos da IA, de `dividir_chapas` a `ampliar_chapas`.

**Ajuste pedido pelo Eng. Rodrigo (26/12/2026):** a linha de chamada da cota para 1 mm (no papel) antes do desenho, nas folhas das chapas, na seção da dobra, nos
conjuntos soldados e nos cortes deles (`FOLGA_MM`). As outras folhas da metálica já tinham a folga.

**Testes:** `tests/test_trabalho_em_chapas_as7.py` (contas à mão da linha média, dos cantos e dos furos) e `tests/test_chapas_na_tela_as7.py`.

**Pendências:** AS.7b: furo escareado, grupo circular de parafusos, furo livre num ponto, oblongo no perfil e em chapa de ligação, seção do desenho com dobras
não paralelas. Dúvidas D-3530 a D-3532.

- VALIDADO por Eng. Rodrigo em 26/12/2026 (08h49, Cuiabá): ok visual da barra «Chapas» e das folhas com a cota interrompida antes do desenho.

- Junção no topo da pilha (#2582, #2480), 26/12/2026: a assinatura das marcas fixas leva as dobras, os chanfros e os oblongos só na chapa trabalhada, e a marca
  da chapa simples não muda. A chapa dobrada não vai ao Tekla, com aviso; a que tem chanfro de solda ou furo oblongo vai sem eles, também com aviso. A cantoneira
  de ligação é recusada pelas ferramentas de chapa.

- Junção com a main, com o #2655 e com o #2605, 26/12/2026: este PR leva os três. O que os testes da junção acharam e ficou corrigido:
  - o suporte da longarina, a chapa de nó e a base em que só uma das peças recebe a escada marinheiro ou o guarda-corpo juntam as combinações das outras com as dela;
  - a força do travamento das peças usa a combinação com a escada comprimindo a peça;
  - a terça contínua que apoia escada ou guarda-corpo sai «não verificada», com o motivo;
  - as ferramentas de chapa recusam a chapa que a macro da escada criou, a grade e a barra chata;
  - no I de mesas diferentes, a chapa da terça conta com a mesa em que assenta; onde a escada e o guarda-corpo não têm conta para ele nem para o T, sai aviso.
