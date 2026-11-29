## 28/11/2026 — P.6d7: punção do pilar girado (D-492)

- O que mudou: `angulo_do_pilar`, `girar_esforcos` e o giro nas funções de posição, furos e faces com viga
  (`estructo/puncao/do_modelo.py`); o pilar retangular ou em L girado entra no sistema dele.
- Testes: 4 novos (ângulo normalizado, momentos girados à mão a 90° e 30°, P5 girado 30° e 120° sem colisões, P1 de
  canto girado 10° com as bordas certas). Punção do modelo: 26 passaram.
- Pendências: ok visual do detalhe no sistema do pilar (D-492 item 6); U e T.
