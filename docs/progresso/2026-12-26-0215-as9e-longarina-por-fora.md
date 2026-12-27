## 26/12/2026 — AS.9e Longarina por fora do pilar

- O fechamento metálico encosta as longarinas na face de fora dos pilares, com o montante alinhado e as correntes, vergas, peitoris e ombreiras no lugar
  delas (D-3585). Reaproveita a posição do perfil da MET.32 (#2443), que entra neste ramo com os conflitos com a pilha das telhas resolvidos.
- Parâmetro «Longarinas» na macro; parede gravada antes fica no eixo. Trocar o perfil do pilar ou da longarina encosta tudo de novo, no mesmo desfazer.
- Telha da parede, cantos, telhado e rufos seguem a longarina. O oitão acompanha a inclinação até a ponta.
- Cálculo: linha e vãos iguais; o peso da parede chega fora do eixo do pilar, com aviso no pórtico. Oráculo: 5,4 kN de telha × 0,228 m.
- Testes: `tests/test_encosto_as9e.py`. Os da AS.9a e da AS.9c, com contas a partir do eixo, passaram a pedir «No eixo dos pilares».
- Capturas: `docs/capturas/AS.9e-*.png` (`tools/bench/capturar_as9e.py`).
- Revisão independente: reprovou o lado de fora pelo centro de todos os pilares (planta em L, segundo galpão) e a janela em paredes empilhadas. Corrigidos,
  com um teste para cada.

Pendências: AS.9b (prancha de telhamento) e AS.9d (aberturas na cobertura). O suporte da longarina entra com o suporte da terça (MET.9m).
