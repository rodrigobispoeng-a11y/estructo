## 28/11/2026 — Somatório de reações no visualizador de esforços (TQS × Estructo, captura 12)

- `estructo/analitico/somatorio_reacoes.py` (sem Qt): F = Σf e M = Σ(m + (p − o) × f) das reações dos apoios, por
  combinação ou caso; origem dos momentos na D-727.
- Visualizador de esforços: botão «Somatório» no grupo «Vínculos» (ícone novo `somatorio_reacoes.svg`). Ligado,
  escreve o painel no canto superior direito da vista (Fx…Mz em tf e tf·m, como o TQS) e a tabela lista a reação de
  cada apoio pelo nome do elemento, com a linha Σ. Na envoltória o painel pede uma combinação ou um caso.
- Testes: `tests/test_somatorio_reacoes.py` (viga biapoiada com carga concentrada e engaste, cálculo à mão) e
  `tests/test_somatorio_reacoes_janela.py` (balanço: Fy = −1,4·Q·L na tela e Σ da coluna = linha Σ).
- Captura: `docs/capturas/somatorio-reacoes.png`.

Pendências: D-727 (ponto e sinal dos momentos no TQS), conferir com o edifício-exemplo no TQS.
