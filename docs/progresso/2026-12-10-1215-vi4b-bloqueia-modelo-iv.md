## 10/12/2026 — VI.4b: pilar nascendo em laje no modelo IV bloqueia o processamento

- Pedido do Eng. Rodrigo (10/12/2026 12h08 UTC): o C-12 da VI.4 deixa de ser aviso e passa a erro grave, como o TQS
  (só o modelo VI aceita pilar nascendo em laje). O pilar continua lançado (`comandos.ERROS_QUE_NAO_RECUSAM`); o
  processamento não roda até trocar o modelo estrutural para VI.
- Teste `tests/test_aviso_modelo_iv_vi4.py` atualizado.
