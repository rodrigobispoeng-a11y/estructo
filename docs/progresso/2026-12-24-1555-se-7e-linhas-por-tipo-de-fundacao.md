## 24/12/2026 — SE.7e: linha das tabelas por tipo de fundação e na capacidade de carga

- Cada camada da sondagem tem linhas separadas para sapatas, tubulões e estacas, como no editor de sondagens do SISEs. Nas estacas entrou o solo de Aoki e Velloso,
  que muda a capacidade de carga (D-2892). A tensão admissível das bases sai do NSPT e não tem linha.
- Na aba «Fundações e solo», as camadas ganharam as abas Sapatas, Tubulões e Estacas. A aba acompanha o tipo da fundação escolhida. O relatório lista as linhas por tipo.
- Sem linha fixada nada muda: nenhuma obra precisa ser recalculada. A linha única gravada com a SE.7b é separada na abertura do arquivo, com o mesmo resultado.
- Testes: `test_linhas_por_tipo_se7e.py` (oráculo: Aoki e Velloso, σ₀ e n_h à mão, e o edifício com o solo trocado) e `test_elementos_interacao_se7b.py`. Capturas:
  `tools/bench/capturar_se7b.py`.
- D-2890 corrigida: no TQS a sondagem é escolhida por elemento, não por tipo.
