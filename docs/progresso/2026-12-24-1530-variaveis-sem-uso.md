## 24/12/2026 — Limpeza: variáveis calculadas e nunca usadas (item 7 da auditoria)

- `ruff check --select F841,RUF034 estructo estructo_ui` zerado (parte do #2170, que já tirou três). Saíram contas e
  nomes sem uso nas escadas especiais, nos motores de cortina, muro, sapata, punção e protensão e no mapa de tensões
  dos blocos. Nenhum resultado muda: tudo o que saiu não era lido por ninguém.
- Falso alarme mantido: `anterior_corte` em `analitico/portico.py` é lido na volta seguinte do laço (o pilar que muda de
  seção, D-1812); só ganhou a inicialização ao lado de `anterior_topo`. A correção automática do ruff o apagaria e
  derrubaria o pórtico dessas obras.
- PRs parados (item 6): o #619 (T.12a) e o #1118 já estavam na main; o que faltava do #1315 vai num PR próprio.
- Testes: os dos módulos tocados (445 arquivos).
