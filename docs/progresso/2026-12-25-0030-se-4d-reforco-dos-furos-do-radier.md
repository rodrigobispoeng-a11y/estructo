## 24/12/2026 — SE.4d: reforço em volta dos furos do radier

- `estructo/fundacoes/radier_furos.py`: a armadura que cada furo interrompe é reposta dos dois lados dele, por face e direção, com a regra das lajes
  maciças adaptada à laje grossa (D-2852). Conta com furo junto da borda, furos próximos e furo redondo.
- O reforço de momento que encontra um furo deixou de reprovar o radier: vai até a face, com gancho, e a parte cortada entra na reposição.
- Prancha: um detalhe por furo em 1:25, com título de 4 mm, medidas, barras e chamadas; furos iguais saem num detalhe só. Na planta fica o nome do furo,
  e os textos procuram lugar livre em volta dele. As barras entram na relação de aço.
- Memória e janela: verificação «Reforço em volta dos furos», tabela por furo e figura.
- Testes: `tests/test_radier_furos_se4d.py`, com as contas à mão (áreas, número de barras, comprimentos, borda, conjunto de furos).
- Capturas: `docs/capturas/SE.4d-radier-furos.png`; roteiro `tools/bench/capturar_radier.py <saída> 0.80 1.0 furos`.

Pendências: canto reentrante do contorno (D-2818); punção com furo por perto e contorno aberto no bordo (D-2852).
