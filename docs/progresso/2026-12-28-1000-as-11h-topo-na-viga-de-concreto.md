## 28/12/2026 — AS.11h: topo da escada de longarina central na viga de concreto

- Com 1,0 kN/m no corrimão, o topo na viga de 20 cm passava de três vezes o limite. Agora atende (D-4447): chapa mais larga, de 12,5 mm, com os chumbadores no meio da altura da viga.
- A ponta da viga, a metros da escada, não entra mais na ruptura da borda do concreto (EN 1992-4, 6.2.2.2). Vale para as chapas de escada na face do concreto; as bases de pilar não mudam.
- Testes: `tests/test_topo_no_concreto_as11h.py`, com a borda do concreto à mão. No teste da AS.11f, a escada na viga de concreto passa a ter de atender; antes o teste esperava que ela não atendesse (limite da D-4445).
- Capturas: `docs/capturas/AS.11h-*.png`, feitas por `tools/bench/capturar_as11h.py`.

Pendências: escada espelhada (AS.11i, depois da D-4243); viga de 40 cm de altura, viga de 15 cm e último degrau abaixo do piso continuam sem atender e aparecem na verificação.
