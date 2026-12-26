## 21/12/2026 — RR.11b: teste da 1ª pintura da Central de critérios sem espera por relógio

- `tests/test_rr11_abrir_janelas.py::test_cartoes_restantes_so_depois_da_primeira_pintura` derrubou os lotes
  #1876/#1878 (20/12 20h11 UTC) e #1892/#1893 (21/12 10h02 UTC) com «waitUntil timed out in 10000 milliseconds»; os
  PRs passaram sozinhos depois.
- Causa medida: depois da 1ª pintura, a janela de 30 000 px monta os ~680 critérios em ~70 voltas da tela (10 linhas
  por volta, JA.11), e cada volta refaz o layout e a pintura de ~33 000 px. Parado, o teste levava 3 a 9 s; com a CPU
  ocupada (6 processos girando) levou 11,8 s e caiu, como no CI com 4 processos. O docstring já dizia «oráculos sem
  número de tempo», mas a espera de 10 s era um.
- Correção: só a 1ª pintura espera pelo relógio (offscreen: Show + 300 ms). A montagem do resto anda por voltas
  contadas: cada volta pede a seguinte por `QTimer.singleShot(0)`, que no Qt 6 é evento postado, então um
  `processEvents()` = uma volta; o limite é 2 × (linhas que faltam / LINHAS_POR_VOLTA + 1) + 10. Mesmas asserções
  (nada antes de mostrar, tudo montado sem rolar, mesmo conjunto que `linhas`), agora também exige que cada volta
  ande. Com a CPU ocupada, 9,4 s e verde.
- Sem mudança de código do programa nem de desenho.
