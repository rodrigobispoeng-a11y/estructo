## 23/12/2026 — VI.11e3k: cortante da nervura de borda com a largura maciça

Nas nervuradas bidirecionais o Estructo punha estribos em 22 apoios de nervuras junto das vigas; o TQS, em nenhum. O cortante era o da faixa
maciça de borda (36 cm), comparado com o VRd1 da nervura de 12,5 cm. Agora o VRd1 usa a largura maciça real (D-2612).

- EST-OP-LAJES, Piso 1: 22 → 0 apoios com estribo, como o .FAT. Unidirecionais (UNI2 e UNF): sem mudança, continuam como o .FAT.
- Muda a planta positiva das bidirecionais: saem os estribos da borda e, sem nenhum, o quadro deles.

Capturas: `docs/capturas/VI.11e3k-*.png`. Testes: `test_laje_nervurada_borda_cortante_d2612.py`.

Pendências: VI.11e3l, estribos contados dentro da região maciça.
