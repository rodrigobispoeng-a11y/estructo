## 25/12/2026 — AS.1b: conferir o aço com o concreto, com as peças de IFC e na emissão

- «Conferir modelo» agora compara as peças de aço e os parafusos com o concreto: pilares, vigas, fundações, escadas, muros, consolos e paredes. A
  laje só com barras livres inclinadas que a cruzam (D-3482).
- As peças lidas de um IFC de fabricação entram com o sólido do arquivo, com as chapas soldadas nelas, no lugar do perfil do modelo. Peça com sólido aberto fica
  de fora, e a janela diz qual.
- Parafuso em viga de aço inclinada tem a pega e a borda conferidas (a viga virou prisma também neste caso, só na conferência).
- A Central ganhou uma linha com a contagem de casos abertos (ACO-10). Ao emitir folha da estrutura metálica com casos abertos, o programa pergunta: emitir assim
  mesmo, abrir a conferência ou cancelar. Encontros por ligar não contam, porque o lançamento passa por eles.
- A Central guarda o resultado enquanto o modelo não muda, e um erro da conferência vira aviso, sem parar o processamento. Laje com furo na borda ou
  fora do contorno e elemento sem geometria não interrompem a conferência. Tempo: 1.184 peças de aço com lajes, 3 s; 225 peças com 400 ligações, 6 s.
- Testes: `tests/test_conferencia_do_aco_as1b.py`, com a parte em comum contada à mão. Capturas: `tools/bench/capturar_as1b.py`.
- Fora: parafusos lidos de IFC, viga de eixo quebrado, furo da laje em volta do pilar (AS.1c).
