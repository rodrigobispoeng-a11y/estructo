# TQS: PNUCRIG.DAT da pasta PILAR (formato estudado em 02/01/2027, U.11d4)

Lido só para leitura em duas obras do V22 e conferido com o modelo isolado do lance (`P<n>L<lance>.POR` da pasta ESPACIAL e
`estructo.pilares.torcao_laminar`, D-1553). Nada é gravado na pasta do TQS. O Estructo não lê este arquivo: refaz o modelo.

Binário sem compressão, little-endian, com números reais de 8 bytes e inteiros de 4 misturados, fora do alinhamento de 8. Unidades: tf, m.

Um registro por lance de cada pilar com torção laminar («DSC 1»), de baixo para cima, com o número do lance num inteiro. Em ordem:
- comprimento do lance, E (o do .POR × 1,1) e G = E/2,4;
- contorno de cada faixa: 5 pontos (x, y), o último igual ao primeiro, nos eixos do edifício;
- Mz: o torsor que dá giro unitário ao topo do modelo isolado;
- por faixa, 6 valores para esse giro: normal, duas cortantes, torção própria e dois momentos; cada um é o maior em módulo na
  altura (numa aba do núcleo em L, o momento na espessura é o do primeiro nível, não o da base). O sinal não segue uma estação só.

Dois lances de 2 faixas seguidos distam 388 bytes; cada faixa a mais, 148 (80 do contorno, 48 dos esforços e 20 de inteiros não identificados).
No primeiro lance de cada pilar o intervalo tem blocos com zeros, não identificados.

Conferência: parede de 2 faixas, todos os valores a 0,1 % ou menos; núcleo em L de 4 faixas, normal e momentos a 0,5 % ou menos.
