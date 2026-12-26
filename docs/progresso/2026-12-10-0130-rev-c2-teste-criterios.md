## 10/12/2026 — Revisão C2: teste dos critérios por elemento confere a regra, sem lista copiada à mão

Lote 1 da revisão do código (item C2), aprovado pelo Eng. Rodrigo em 10/12 04h13 UTC.

- `tests/test_criterios_por_elemento.py` guardava a lista inteira dos critérios de Pilares e de Análise e as
  contagens «Vigas (81)», «Pilares (84)» (com um comentário de 3 mil caracteres numa linha). Todo PR que cria um
  critério editava as mesmas linhas (43 commits em 14 dias) e dois PRs na fila colidiam.
- Agora o teste confere a regra: cada categoria mostra exatamente os critérios do catálogo que a declaram, na ordem
  do catálogo, sem repetir; chave única no catálogo; a árvore da janela mostra «Categoria (n)» com n do catálogo.
  Âncoras de norma mantidas (γc/γs em vigas e pilares, redução de rigidez dos pilares em Pilares e Análise, γf e ψ
  em Análise). Não é oráculo de engenharia, é lista de tela.

Pendências: nenhuma. Critério novo não precisa mais mexer neste teste.
