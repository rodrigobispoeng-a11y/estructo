## 30/11/2026 — S.5d4 faixa maciça de borda da treliçada como o TQS

Item: S.5d4 (D-1057), pendência da S.5d3.

O que mudou:
- `estructo/analitico/grelha.py`: na treliçada com os blocos, a vigota encostada por fora da fileira da ponta saiu. A
  região da face da viga à fileira vira linha(s) na direção das vigotas (`faixas_de_borda`), com o retângulo largura ×
  espessura total. A torção é a da vigota, e a ponta sobre a viga e na face do pilar tem o divisor próprio
  (`divisor_da_ponta` por linha). A vigota vizinha fica com a T do intereixo.
- Critérios novos: `grelha_trelicada_faixa_borda` (1), `grelha_trelicada_largura_faixa_borda` (0,5 intereixo) e
  `grelha_divisor_plastificacao_borda_trelicada` (20).
- `tools/edificio_teste_tqs.py`: `--blocos-trelicada` gera os blocos com a arrumação do gerador da ponte
  (`_blocos_como_ponte`): bordas iguais nos dois lados e peças a partir da face, o mesmo número de blocos do TQS.
- Testes: `tests/test_grelha_trelicada_s5d4.py` (6, oráculos à mão) e
  `test_blocos_da_trelicada_como_o_tqs_s5d4`.

Comparação com o TQS no Piso 3 (pasta privada; aqui só as razões Estructo/TQS):
- malha da treliçada: igual à do TQS, linha a linha;
- carga direto nos nós de pilar: G de 0,17 para 0,70 e PP de 0,18 para 0,53;
- vigota: M+ 0,96/0,96;
- flecha: 0,89/0,91.

Pendências:
- barras transversais de borda do TQS (D-1057);
- linha de borda da nervurada;
- S.11b.
