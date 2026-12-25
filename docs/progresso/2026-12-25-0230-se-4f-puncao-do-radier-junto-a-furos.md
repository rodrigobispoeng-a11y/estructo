## 25/12/2026 — SE.4f: punção do radier junto a furos

- Causa do u = 0 no C″: nenhum contorno dispensava armadura e a busca seguia até a 30ª linha, a 13 m do pilar, fora da laje. A busca agora para ali, e a
  verificação mostra o contorno mais favorável e o motivo (`calculo.dimensionar_armadura`; D-2852). Vale também para a laje lisa.
- C″ que dispensa armadura antes do mínimo de três linhas não é mais trocado pelo de uma linha além do bordo oposto, que reprovava o pilar.
- Teste: `tests/test_puncao_contorno_fora_da_laje_se4f.py`, com o contorno integrado ponto a ponto no próprio teste. Passaram também `tests/calcpunc` e os
  testes de punção e de radier.
- Reprocessar: radiers e lajes lisas reprovados pelo C″. O do exemplo com furos segue sem atender, por 3,6 % no P1 e 16 % no P5.
- Pendência: canto reentrante do contorno do radier.
