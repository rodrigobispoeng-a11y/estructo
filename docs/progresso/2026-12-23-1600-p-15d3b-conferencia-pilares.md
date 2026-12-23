## 23/12/2026 — P.15d3b: conferência da armadura adotada × calculada nos pilares

- O detalhe do pilar guarda o As pedido em cada lance e no arranque, e os estribos e grampos de cada faixa (`aplicacoes/conferencia_pilar.py`).
- O As pedido é o necessário contínuo do lance (`pilares/as_necessario.py`). Onde a 2ª ordem depende da própria armadura (N-M-1/r e método geral),
  com torção ou com as faixas do pilar-parede, o pedido é o arranjo do cálculo inteiro.
- Barra trocada por uma mais grossa conta pela fração do traspasse e da ancoragem que tem; o lance pede o número mínimo de barras (18.4.2.2), e
  o estribo se confere de novo com as bitolas longitudinais do desenho (18.4.3).
- Cada ferro cobre a parte dele: a sobra de um não paga a falta do outro. Barra quebrada vale se as peças têm o traspasse do lance.
- Estribos e grampos em cm²/m por ramo, com o espaçamento máximo e a bitola mínima do cálculo, na altura toda do lance.
- Mesma tabela, confirmação ao gravar e ARM-01 dos blocos e das vigas. Na barra lateral, o nome comprido da posição quebra em duas linhas.
- `as_necessario` procura primeiro com as seções mais solicitadas e confere todas no fim: mesmo resultado, em menos tempo.
- Os desenhos não mudam.

Medida: sem edição, nenhuma falta nas 472 posições do edifício de ensaio com pilares em L e em U (108 lances, na prumada inteira e no lance
isolado). Com o núcleo compilado a conta leva 1,8 s para os 108 lances, com 153 mil seções verificadas.

Os pilares em L, U e T passam a levar o id do lance na armação (`armacao_modelo.lances_de_armacao`), que vinha vazio.

Nas vigas, a obra-padrão de transição também acusa faltas sem edição na V5 (apoio P8 e Vão 3): segundo caso das dúvidas D-2703 e D-2704.

Revisão: três rodadas. A última reprovou o traspasse com as esperas do lance de cima; foi corrigido com teste e conferido com o caso do revisor,
sem uma quarta rodada. O item fica aberto no roadmap até o aceite.

Os detalhes de pilares gravados antes não têm a exigência: os editados ou verificados saem como desatualizados uma vez.

Limitações: a altura útil e a posição das barras na seção não são conferidas; barra acrescentada pelo engenheiro só vale como peça de uma barra
quebrada; mover o desenho inteiro em y desloca os lances; na emenda alternada, o traspasse do pé é o da barra de baixo mais curta para os dois grupos; no
lance isolado, a barra engrossada não volta a contar inteira, porque a do outro lance não está no desenho. Pilar inclinado, com a armadura de partida ou importada do TQS e o desenho
anterior (engarrafamento fora do modelo do escritório) ficam sem a tabela.

Teste: `test_conferencia_pilares_p15d3b.py`. Captura: `docs/capturas/P.15d3b-conferencia-pilares.png`.

Pendência: ao mudar o espaçamento da faixa no editor, a chamada do estribo na seção do pilar continua com o espaçamento antigo.
