## 26/12/2026 — AS.1c: conferir os parafusos lidos de IFC e dizer na emissão o que ficou fora

- «Conferir modelo» confere os parafusos que vieram de um IFC de fabricação: pega, comprimento, furo que falta na peça, borda, distância entre furos, choque
  e espaço da chave (D-3483). O caso desenha em vermelho o parafuso e a chapa, que a vista de trabalho não mostra.
- Os sólidos do arquivo com o mesmo canto escrito duas vezes, ou com um vértice no meio da aresta vizinha, agora fecham. Nas duas obras lidas, 194 formas de
  peça ficavam fora da conferência; agora fica 1. Com isso e com os parafusos, 165 «Encontros sem ligação» falsos de uma delas sumiram.
- Medida: obra com 4.718 parafusos lidos, 22 s (5 s antes, sem conferir nenhum), com 2 casos: um vão de 3,6 mm entre chapas em 4 lugares de cada ligação.
  A de 388 parafusos, 6 s: 68 furos a cerca de 10 mm da borda e um calço sem furo.
- A pergunta da emissão e a Central dizem os nomes das peças que ficaram fora. Só com peças fora, sem erro, a emissão segue e o aviso sai na barra de baixo.
- Testes: `tests/test_conferencia_dos_parafusos_lidos_as1c.py`, com contas à mão. Capturas: `tools/bench/capturar_as1c.py`.
- O Eng. Rodrigo decidiu não abrir furo na laje em volta do pilar de aço (D-3484). Pendente: chumbadores lidos e parafuso do modelo em chapa lida (AS.1e).
