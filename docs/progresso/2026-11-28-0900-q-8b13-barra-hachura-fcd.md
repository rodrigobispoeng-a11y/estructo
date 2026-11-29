## 28/11/2026 — Q.8b13 Barra de cores com hachura, fcd e «mostrar todas»

Pendências do Q.8b12 (comparação com o All-Block), depois do ok do Eng. Rodrigo no #698.

- Faixas apagadas da barra hachuradas a 45° (cinza), desenhadas em 2D sobre o retângulo real da barra
  (`GetScalarBarRect`), refeitas quando a barra muda.
- Marca do fcd = fck/1,4 (NBR 6118:2023, 12.3.3) na barra da compressão (σ3 e von Mises), com o rótulo «fcd X»; acima
  da escala, nota «fcd X: acima da escala». Hipótese registrada em D-699 (o All-Block marca o fcm do ensaio).
- Botão «Mostrar todas as faixas» ao lado da linha de leitura, só quando há faixa apagada; o seletor da janela volta a
  «Todas as faixas».

Testes: `tests/test_blocos_campo_barra.py` (4; oráculos: fcd = 5/1,4 na altura linear da escala; hachura dentro da
faixa e a 45°), mais os do campo, da leitura e do B5 (24 passando).
