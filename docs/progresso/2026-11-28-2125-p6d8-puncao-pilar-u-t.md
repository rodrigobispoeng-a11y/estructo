## 28/11/2026 — P.6d8: punção dos pilares em U e em T (D-493)

- O que mudou: `geometria.SecaoPoligonal` (envoltória convexa com as arestas de reentrância, peças da reentrância,
  profundidade, retângulos, faces com nomes únicos); `calculo.Pilar(secao=..., forma=...)` com `com_reentrancia`
  (L, U e T pelo mesmo caminho do L); `_conferir_poligonal`; detalhe com várias quinas reentrantes
  (`_geometria_reentrancias`), faixa e alinhamento na boca do U (`_bocas`, `_faixa_boca`), cruzamento de leques
  (`_cruzamento`), cadeia de cotas sem texto sobre perna e cotas de todos os níveis das faces;
  `do_modelo.secao_ortogonal` reconhece o U e o T do modelo (8 vértices, 2 quinas reentrantes); memória de punção
  com a seção.
- Testes: `tests/calcpunc/test_calcpunc_pilar_u_t.py` (16: CG e polígono circunscrito à mão, C′ pela soma de
  Minkowski montada no teste, u, Wp e τSd do U pelas fórmulas do retângulo, D35, borda na alma e no topo da mesa,
  recusas, colapso pelas 8 faces, L pela seção poligonal igual à SecaoL, faixa da boca e folgas do pente) e 7 no
  modelo (U e T nos três estilos sem colisões, reconhecimento). L, retângulo e circular: os 703 testes de punção
  passaram sem mudança.
- Capturas: `docs/capturas/P6d8-pilar-em-U.png`, `-T.png`, `-U-pente.png`, `-T-pente.png`.
- Ok visual do Eng. Rodrigo em 28/11/2026 16h30 (Cuiabá), D-493 item 4 aceito.
- Pendências: U e T na calculadora isolada depois do #723; a fila do #759 espera o #745.
