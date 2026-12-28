## 26/12/2026 — MET.28g: filas de parafusos não alinhadas em vigas de alturas muito diferentes

- Calculadora «Ligação metálica», chapa de topo em viga com viga: W 310 de um lado e W 150 do outro deixam de ser recusadas. As filas são comuns onde as duas chapas se cobrem, e cada viga tem as suas no resto (D-4200).
- Cantoneiras: as da viga alta sobem ou descem até uma fila caber na alma da baixa. O furo na alma da viga baixa passa a respeitar a borda do parafuso maior.
- No 3D, «Importar ligações» leva as filas de cada lado. A macro com as filas no automático se acerta pela que já está do outro lado da alma, e a tela avisa quantos parafusos sairiam na chapa vizinha sem furo.
- Testes com conta à mão em `tests/test_filas_nao_alinhadas_met28g.py`; capturas por `tools/bench/capturar_met28g.py`.
- Pendências: comparar com o CYPE Connect a chapa de topo e a cantoneira soldada em viga com viga (MET.28g2).
