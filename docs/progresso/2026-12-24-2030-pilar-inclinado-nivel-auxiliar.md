## 24/12/2026 — Pórtico: viga de nível auxiliar no pilar inclinado

Auditoria linha a linha (pedido do Eng. Rodrigo de 24/12/2026), `estructo/analitico/portico.py`.

- **Erro:** a viga de um nível auxiliar (patamar a meia altura) procurava o pilar inclinado pela seção da **base do lance**,
  e não pelo corte na cota dela (D-576). A viga que chega ao pilar ficava solta dele, e a que passa sobre a base ligava a um
  pilar que não está ali. O nó do pilar já saía na cota certa; só o corte estava errado.
- **Correção:** o corte é o da cota do nível auxiliar (`corte_em`). No pilar vertical é a mesma seção de antes, então
  nenhum edifício sem pilar inclinado muda e os placares contra o TQS não são afetados.
- Teste à mão: `tests/test_pilar_inclinado_nivel_auxiliar.py` (os dois casos falham sem a correção).
- **Reprocessar:** edifício com pilar inclinado que recebe viga de nível auxiliar.
