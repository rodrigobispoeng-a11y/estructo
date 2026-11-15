## 15/11/2026 — P.7 ajustes: suplementar preto, tique na faixa e faixa de estribos constante (D-356)

- Pedido do Eng. Rodrigo (15/11/2026 13h10 Cuiabá), em quatro partes:
  - estribo suplementar preto no gabarito;
  - cota de faixa com o símbolo de tique inclinado;
  - faixa de estribos constante, sem aumento no traspasse, como critério;
  - com o critério ativo, o texto do estribo sobre a linha da faixa, com quebra de linha.
- O que mudou:
  - `pilar_desenho`: o laço do suplementar na seção vai para o nível do contorno do estribo (preto).
  - `pilar_desenho`: a faixa usa o espaçamento da armação.
  - `pilar_desenho`: com «Mais estribos no traspasse», o trecho tem tiques nas pontas e o texto «8 c/11.7» / «no
    traspasse» em pé, à direita da linha.
  - `ferro_desenho.tique`: no formato do escritório, as pontas da faixa têm um tique de 45° (2 mm) no lugar do círculo.
  - `armacao.armar_pilar(estribos_traspasse=…)`: na faixa constante, o lance com emenda mantém o espaçamento dele, sem
    adensamento e sem os 2 a mais (resposta do Eng. Rodrigo à D-356, 13h42 Cuiabá).
  - Critério `pilares_estribos_traspasse` (Pilares: armadura transversal), com o padrão «Faixa constante no lance».
    É passado por `pilares_do_modelo` e pela prancha do edifício-modelo.
- Testes mudados pela regra nova:
  - `test_pilar_desenho`: o texto do traspasse agora sai em duas linhas;
  - contagens de critérios: Pilares passa de 18 para 19 e de 33 para 34.
- Teste novo: `tests/test_pilar_traspasse_constante.py`, com o oráculo de ⌈300/12⌉ = 25.
- Capturas: `capturas-P7/ajustes-pilares-faixa-constante.png` e `ajustes-pilares-criterio-mais-estribos.png`.
- Pendências: o padrão de `armar_pilar` continua «Mais estribos» para os oráculos da frente Pilares.
- Depois (15/11/2026 13h56 Cuiabá), «verifique setas sobrepostas e setas sobrando»: a marca em V de cada nível saiu da
  elevação, porque as setas do pé-direito já chegam na linha do nível e ficavam sobrepostas a ela. Captura:
  `capturas-P7/ajustes-pilares-niveis-sem-v.png`.
- Mescla da main (seção L/U e bitola de canto, frente Pilares): o laço do suplementar usa as barras intermediárias
  (`di`). O teste da seção em L conta mais 2 textos «15», que são a medida dos croquis dos grampos.
- Pedido de 15/11/2026 14h16 Cuiabá, «diminua a distância horizontal entre a cota do pé-direito e a linha do ferro»: as
  barras foram de 101 para 85 mm e as faixas de 106 para 90 mm, e a coluna do pilar ficou mais estreita. O teste
  `test_elevacao_nas_cotas_do_edificio` mudou os x (4,25 e 4,15 m) por essa regra nova.
- Na mesma revisão:
  - no lance baixo com lance embaixo, quando os croquis vão ao lado da seção, os grampos ficam à direita do estribo e
    não invadem mais o lance de baixo;
  - a escala «1:25» vai abaixo das chamadas dos croquis (`Desenho.caixa_croqui`).
- Captura: `capturas-P7/ajustes-pilares-cota-perto-do-ferro.png`.
