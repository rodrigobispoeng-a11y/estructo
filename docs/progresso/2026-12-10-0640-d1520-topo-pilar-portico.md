## 10/12/2026 — D-1520: topo do pilar no pórtico como o TQS (VI.5, FERNANDO)

- `estructo/analitico/portico.py`: `_Gerador.rebaixo_do_topo`; o topo do último lance no pórtico desce só pelo rebaixo
  próprio do pilar («DFT»); o desnível que só acompanha as vigas e a laje (T.10h) fica na planta, aviso K2-TOPO-PLANTA.
  Oráculo: FOR0001.POR do TQS do FERNANDO (P206 barra 921 até 7,30; P102 «DFT 25» até 3,83; P101 até 4,08).
- Teste `tests/test_portico_topo_pilar_d1520.py` (3 casos; falham no código antigo). 346 testes do pórtico, da
  transferência, da T.10h e da PB.8b passam.
- Medição nas obras reais (N e maior |M| do lance de cima, verticais característicos, × CARPIL caso 1): no PR.
- D-1521 (mesmo PR): a viga que chega a pilar com topo na planta vai ao pórtico sem o DFS (nós a planta − h/2), sem
  o braço rígido de até DFS + h/2; WELINGTON M 60 % → 21 % de erro médio, FERNANDO 91 % → 84 %, REGIANE 134 % → 22 %.
  Mais 2 testes; 54 arquivos de teste do pórtico, transferência, T.10h, PB.8b, Modelo VI e DFS passam.
- Todas as vigas sem DFS no pórtico (o TQS) medido nas 7 obras: igual à regra da D-1521 (±2 pontos); fica a regra
  só nas vigas que chegam ao pilar com topo na planta.
- FERNANDO (D-1522, aberta): o resto do erro é do Modelo VI (P2xx sobre a L1, deriva 2× e giro do topo 40 % menor sob
  as verticais, N do P12 5×); separado pelos deslocamentos das pontas × FOR0001.RSX. Fechar com o FERNANDO em Modelo IV
  no TQS ou com o Estructo em VI (VI.2b/VI.3).
