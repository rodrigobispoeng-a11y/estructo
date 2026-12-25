## 25/12/2026 — VI.10e6 Motivo certo nas lajes que ficam sem armadura

- L201, L202 e L601 da OBRA-7 são protendidas (RPUs sobre elas); L101 e L2 do tipo são patamares de escada sem viga nem pilar. O TQS não arma nenhuma delas como laje comum (D-2919).
- A recusa passa a dizer isso, no lugar de «só a laje retangular…» e «nenhuma barra da laje na grelha». A planta não muda.
- Testes: `tests/test_lajes_sem_armadura_motivo_d2919.py`. Conferido na OBRA-7 (03-TOPO-FUND2, 04-TÉRREO e 08-TIPO-03).
- Pendências: VI.10e8 (patamar com a escada), VI.10e9 (passiva das RPUs na planta) e VI.10e10.
