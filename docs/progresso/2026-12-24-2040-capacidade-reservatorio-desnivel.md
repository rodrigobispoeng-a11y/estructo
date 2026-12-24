## 24/12/2026 — AUD: capacidade do reservatório com fundos em desnível no memorial

- Erro: a tabela «Células» do memorial usava a lâmina até o fundo mais baixo em todas as células; com fundos em cotas diferentes o
  volume saía maior que o real (no teste, 53,28 m³ no lugar de 45,36 m³).
- Correção em `piscinas/memoria_piscina.py` (`capacidade`): cada célula com a lâmina até o fundo dela, somando por laje.
- As cargas de água, a armadura e os desenhos já usavam a cota de cada laje: nada a recalcular. Reemitir só o memorial dos
  reservatórios com fundos em desnível.
- Teste à mão: `test_capacidade_na_memoria_com_fundos_em_desnivel`.
