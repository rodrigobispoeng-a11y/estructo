## 30/11/2026 — S.5d3 grelha da treliçada como a do TQS

- Rodada da PONTE com a treliçada lançada pela API no Piso 3 do edifício de teste do CT-D4 (TQS V26). Com o .GRE à
  mão, a grelha da treliçada do Estructo passa a seguir o TQS (D-190 respondida):
  - só as vigotas, sem barra transversal interna (`grelha_trelicada_transversais`, padrão 0);
  - ponta da vigota sobre a viga e na face do pilar com barra de 0,01 m e flexão ÷ 200
    (`grelha_divisor_plastificacao_trelicada`, `grelha_comprimento_plastificado_trelicada`);
  - alma da vigota retangular com a largura de cima (`grelha_trelicada_alma_retangular`);
  - torção da vigota ÷ 100 (padrão de `grelha_divisor_torcao_trelicadas` de 200 para 100).
- Edifício de teste: `--blocos-trelicada` distribui os blocos de EPS de 1,20 m na treliçada, como o modelo do TQS (sem
  eles o peso próprio é o de maciça, com aviso).
- Testes: `tests/test_grelha_trelicada_s5d3.py` (oráculos à mão: inércia da vigota, inércia equivalente da ponta pelas
  flexibilidades em série, nó a 0,01 da face do pilar). Os testes da S.5a usam a fixture `trelicada_antes_da_s5d3`, sem
  mudar o oráculo.
- Efeito no Piso 3 (razões Estructo/TQS; números em privado/tqs-rodadas-30-11/S5d-trelicada): flecha 0,90/0,93;
  M− da vigota sobre a viga de 4,0/6,0 para cerca de 1,05/1,6; M+ da vigota interna por volta de 0,95.
- Pendência: a linha da faixa maciça de borda que o TQS põe junto da viga paralela às vigotas.
