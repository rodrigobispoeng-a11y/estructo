## 23/12/2026 — VI.11e3j: estribos das nervuras só onde V > VRd1

Junto do furo, a nervura levava estribos da face do apoio até o furo (2 m). Agora só no trecho em que V > VRd1, como o TQS (D-2611).

- L5: os 8 trechos junto do furo são os do .FAT do TQS, com até 5 cm a mais em cada ponta.
- Critério `lajes_nervurada_estribo_trecho` para voltar à regra antiga.
- Planta: o número de cada faixa afastada do apoio tem linha de chamada; as linhas de chamada não se cruzam.
- Nas bidirecionais do modelo de lajes nada mudou.

Capturas: `docs/capturas/VI.11e3j-*.png`. Testes: `test_laje_nervurada_estribo_trecho_d2611.py`.

Pendências: VI.11e3k, estribos nas nervuras de borda das bidirecionais, que o TQS não pede.
