## 25/12/2026 — MT.1a: ligação por elementos finitos com Cholesky em frentes

- A tangente da análise da ligação é simétrica, e a fatoração usada não aproveitava isso. Agora cada folha e cada separador da dissecção é uma matriz
  densa fatorada pelo LAPACK (método multifrontal, Duff e Reid, 1983). Onde a matriz não é definida positiva, vale a fatoração de antes.
- As posições da matriz que nunca deixam de ser zero (a direção normal com as transversais, nos parafusos e no contato) saíram do padrão.
- Chapa de topo W 410 × 60 em HP 250 × 62, um caso, na nuvem: 42,4 s para 28,4 s. Deslocamento máximo e cinco fatores de flambagem iguais em todos os
  algarismos mostrados.
- Oráculos: solução direta da matriz cheia; a mesma chapa em balanço, além do escoamento, com a fatoração de antes; e os testes da MET.12, inclusive os
  três contra o programa de referência, sem mudança.
- O perfil inteiro (`perfil_mef.py`) segue com a fatoração de antes: perto da flambagem a matriz deixa de ser definida positiva.
- Medida: `tools/bench/medir_ligacao_mef.py`.
- Pendência: os casos de carga ao mesmo tempo, depois do MET.29c, que mexe no mesmo trecho.
