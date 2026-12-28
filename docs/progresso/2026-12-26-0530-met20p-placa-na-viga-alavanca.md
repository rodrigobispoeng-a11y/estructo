## 26/12/2026 — MET.20p: placa de base e chumbadores na viga alavanca

- O detalhe da viga alavanca mostra o perfil, a placa e os chumbadores do pilar metálico, com o aviso do chumbador que bate na armadura e da placa que passa da viga (D-3556).
- Sob P2 metálico, a viga vai até a borda de fora da sapata dele.
- O cálculo da base usa a largura e a altura da viga quando ela é mais alta que a sapata. Antes usava a sapata inteira, contra a segurança.

Testes: `tests/test_placa_na_viga_alavanca_met20p.py`, com medidas contadas à mão.

Capturas: `docs/capturas/MET.20p-*.png`, por `tools/bench/capturar_met20p.py`.

Pendência: a sapata de divisa nasce na face do pilar, e a placa do P1 passa dela (MET.20s).
