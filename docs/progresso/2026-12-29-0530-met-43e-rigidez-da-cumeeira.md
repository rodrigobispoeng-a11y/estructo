## 29/12/2026 — MET.43e, rigidez calculada da cumeeira no pórtico

- A cumeeira entra na comparação, no botão «Levar a rigidez ao pórtico», nos avisos da Central e em «Repetir até estabilizar», com uma mola só entre as duas águas (D-4494).
- A classe usa as duas águas somadas, de joelho a joelho. Uma emenda no meio da água usa o mesmo vão.
- Testes: pórtico de duas águas pelo método das forças, à mão, com quatro rigidezes e a mola em qualquer das vigas; altura variável; ordem de lançamento; viga já articulada.
- Pórtico de 20 m, elementos finitos com malha de 80 mm: com chapa de 12,5 mm a cumeeira sai semirrígida. O momento nela caiu de 62,3 para 58,6 kN·m, em 2 repetições.
- Tela conferida em `docs/capturas/met43e-*.png` (`tools/bench/capturar_met43d.py <pasta> cumeeira`).
- Fila: vão da ponta de viga de apoio a apoio (MET.43f).
