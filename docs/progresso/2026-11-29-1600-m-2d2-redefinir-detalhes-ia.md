## 29/11/2026 — M.2d2: a IA redefine os detalhes típicos inseridos

O que mudou:
- `redefinir_detalhes(detalhe_id, inseridos)`, no nível Modelagem. É o envelope do ADR-0008 para o comando de domínio
  da P.2c. O detalhe sai da biblioteca do escritório pelo ID e entra nos inseridos dele: todos, ou só os pedidos. O
  nome do inserido, o ponto e o ângulo ficam, e um desfazer volta todos.
- `listar_detalhes_tipicos`, no nível Leitura: id, nome e categoria de cada detalhe da biblioteca, quantos estão
  inseridos no edifício e quantos mudariam.
- Sem a biblioteca do escritório conhecida (ela é aberta com o Estructo), as duas ferramentas são recusadas com o
  motivo.
- Guia da IA (`docs/interface/IA-MCP-GUIA.md`) e ROADMAP: M.2d dividido em M.2d2 (feito) e M.2d3, a latência no
  Predator, que fica aberta porque precisa da máquina.

Testes: `tests/test_mcp_m2d2.py` (3), com o oráculo à mão do caso da P.2c (linha de 1 m para 2 m nos três inseridos
do Gancho, pontos e giro mantidos, o Outro igual). Passam todos os `tests/test_mcp_*.py` e o
`tests/test_detalhes_tipicos.py`.

Pendência: M.2d3, a latência medida no Predator.
