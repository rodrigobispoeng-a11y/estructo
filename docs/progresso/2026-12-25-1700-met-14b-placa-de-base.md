## 25/12/2026 — MET.14b e MET.10b: placa de base com chumbadores

- `aco/base_pilar.py`: concreto sob a placa, chumbador, cortante por atrito, arruelas soldadas ou placa de cisalhamento e as disposições da Tabela 18 (NBR 8800:2024, 6.6.5 e 6.7).
- Análise: ligadores à terra em `mef/ligadores.py`; o bloco é apoio só à compressão e os chumbadores são tirantes (D-3056).
- Calculadora: modelo «Placa de base com chumbadores», com o bloco transparente no 3D, a vista «Pressão no concreto» e as tabelas de chumbadores e concreto.
- Provas à mão: fórmulas da norma, equilíbrio, placa rígida contra a solução fechada e pressão uniforme sob compressão centrada.
- Pendências: comparar com o CYPE Connect (D-3056); nó de treliça (MET.14c).
- Revisor: achou o atrito contado sobre a alavanca da placa em base tracionada; agora vale a menor compressão que o equilíbrio pede. Também entraram a distância à mesa e o limite de 4 a 8 chumbadores.
