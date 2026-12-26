## 14/12/2026 — Grelha: giro sem rigidez preso no nó de barras colineares sem torção (OBRA-7)

Thread «Alinhar os padrões de cálculo às escolhas do TQS». A regressão foi achada pela frente «Reaproveitar o global
quando nada mudou».

**O sintoma:** depois do #1563, o global da OBRA-7 parava no pórtico e na grelha da 01-TOPO-FUND1 com «grau de
liberdade sem rigidez… RY».

**A causa:**

- O erro vinha da grelha da 07-TIPO-01, carregada no pilar que nasce.
- Com a malha do capitel da nervurada como o TQS (`grelha_capitel_malha_tqs` = 1, D-1076/D-1082), a linha da célula
  sem fôrma tem a seção sem torção (fJ = 0, como a «s8» do TQS).
- Na L505, essa linha fica partida num nó sem barra transversal. O giro em torno da linha não tem rigidez.
- Desligar um a um os outros cinco padrões do AT.1 não muda o erro.

**A correção:**

- `_Gerador.giros_sem_rigidez`: num nó só com barras colineares, todas sem torção e sem vínculo de giro, o GL de giro
  em torno delas (RX ou RY) fica inativo.
- Esse giro não tem rigidez nem recebe momento das barras, então nada muda no resto. Modelos que já resolviam não
  tinham esse nó, porque o solver parava.
- Os padrões continuam como o TQS.

**Teste:** `test_grelha_giro_sem_rigidez.py`, com o nó detectado e a viga de 2 barras sem torção resolvendo com a
flecha à mão P·L³/(48·EI).

**Na OBRA-7:** a grelha da 07-TIPO-01 resolve, com 1 nó preso em (6,406; 4,35).
