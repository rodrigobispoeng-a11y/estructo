## 28/11/2026 — U.15r3 Anexo de auditoria no memorial (M.8b)

O que mudou:
- `aplicacoes/memorias.auditoria_do_memorial(registro, memorias)`: seções do anexo pelo registro do último
  processamento global: revisão e data; conferência de cada grupo das memórias (número de elementos, pior situação,
  assinatura curta, aceite do engenheiro: aceito, resultado mudou desde o aceite ou não conferido); avisos da Central
  só dos elementos do memorial. Sem registro, uma linha dizendo que o memorial saiu do cálculo da sessão.
- `desenho/memorial_pdf.py`: «Anexo A — Auditoria do processamento» em folha nova depois das observações, no sumário,
  em todos os níveis.
- `aplicacoes/memorias.py`: duas correções de estilo do ruff (RUF046, ISC004) sem mudança de comportamento.
- `tests/test_memorial_m8_auditoria.py` (5).

Com isso a M.8 (U.15q, U.15b, U.15r) fecha. Pendências da frente: U.15e (corte esquemático), U.15m, U.15p.
