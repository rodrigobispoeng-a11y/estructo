## 23/12/2026 — SE.2: capacidade de carga na interação solo-estrutura

- `estructo/fundacoes/interacao/capacidade.py`: estaca (solo, concreto e catálogo), base de sapata, radier e tubulão, verificação com
  vento e recalque. Critérios do FundaCalc ganham a escolha de um só método; sem escolha, nada muda nas calculadoras.
- K30 das argilas com as faixas do padrão do TQS (D-2791), no lugar das do #2091.
- Testes com contas à mão em `tests/test_interacao_capacidade_se2.py`. Nenhuma tela nem o pórtico usam ainda. D-2794 aberta.
- Revisão independente: critérios de fora com Teixeira devolviam Aoki e Velloso, e o vento nas estacas contrariava a D-201; corrigidos, com
  os avisos que faltavam. Corrigido também um defeito antigo do texto da sapata: «σadm ≈ 250 kPa» saía «25 kPa» na memória (só o texto).
