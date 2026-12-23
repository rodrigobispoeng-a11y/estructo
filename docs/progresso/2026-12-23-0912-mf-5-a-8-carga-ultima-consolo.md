## 23/12/2026 — MF.5 a MF.8: concreto armado, exemplos do livro, SAP2000 e consolo

- MF.7: a casca fina passou à formulação do SAP2000; elemento a elemento a diferença é 1e-12 e nos oito modelos prontos, 0,000 % em
  deslocamentos, reações e esforços. Com a troca, os testes da análise mudaram de sinal dos momentos (o do SAP2000), de malha
  na viga-parede em balanço e no tubo de Lamé e de leitura do cortante na borda; os oráculos não mudaram. D-2651 e D-2652.
- MF.5: abas «Armaduras» (barra a barra, malha de aço nas áreas, tabela, γ e aço) e «Carga última»: a combinação cresce até a peça
  não resistir, com um passo por posição do controle; compressão no concreto, aproveitamento, fissuração, bielas e tensão no aço em
  cores, curva carga × deslocamento, tabelas, CSV e memorial. Só no modelo 2D no plano.
- MF.6: exemplos com teste. Diferença da carga última: viga-parede com abertura −1,7 % do livro; viga T −0,9 %; vigas ensaiadas TA9 a
  TA12 de +1 a +6 % do livro; dente Gerber +10 % do ensaio (posição das barras suposta); consolo duplo de 16 a 18 % abaixo do livro e −6 % do
  ensaio no S1 (o livro passa de fc na área da placa; aqui esse limite se mantém).
- MF.8: botão «Ver tensões» na calculadora de consolos. O consolo padrão resiste a 1,41 vez o ELU, de 1,37 a 1,43 com a malha
  de 2,5 a 5 cm. D-2653.
- Pendências: ok visual do Eng. Rodrigo; MF.9. A carga última perde a convergência com malha fina demais em zona sem armadura: a tela avisa.
- Revisão independente: reprovada na 1ª rodada; os 13 pontos foram corrigidos, com teste nos de cálculo e de tela (aço CA-60 sem encruamento, texto de resultado antigo na
  lateral, combinação ao reabrir o consolo, passos com carga de referência pequena, malha de aço na divisa de áreas, aviso de estribo
  abaixo da taxa crítica). Junto, dois erros de memória da janela: a tabela apagava a célula em edição e o diálogo de materiais não era liberado.
