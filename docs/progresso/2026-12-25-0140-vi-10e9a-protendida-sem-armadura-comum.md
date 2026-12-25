## 25/12/2026 — VI.10e9a Laje protendida não sai armada como laje comum

- A L203 e a L206 da OBRA-7 saíam na planta com armadura de concreto armado comum, sem contar a protensão. Agora levam a tarja «NÃO DETALHADA» e o motivo, como a L201 e a L202 (D-2919).
- É protendida a laje com mais da metade da área sob as RPUs. As vizinhas com só a ponta ou a borda sob elas seguem armadas. Treliçada protendida (OBRA-15) sai com aviso.
- O detalhe «BORDA LIVRE» (e os de shaft e de estribos) fica abaixo de todas as lajes da planta, também das não armadas.
- A laje comum ao lado da protendida leva o negativo inteiro dela, ancorado na viga entre as duas.
- Pavimento com laje não armada e armação importada do TQS: a planta negativa sai também quando nenhuma laje foi armada.
- Testes: `tests/test_lajes_sem_armadura_motivo_d2919.py`. Pendência: VI.10e9 (passiva das RPUs na planta).
