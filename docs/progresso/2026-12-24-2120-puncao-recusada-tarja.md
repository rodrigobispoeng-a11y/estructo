## 24/12/2026 — Punção recusada: só a geometria e a tarja (auditoria)

- O pilar com a biela esmagada no contorno C (τSd > τRd2) saía na prancha com a armadura de C′ desenhada, só com o aviso «NÃO atende»; o que não tinha
  solução de armadura não saía. Agora os dois saem pela regra dos elementos recusados (07/12/2026): seção do pilar, sem armadura, com a tarja
  «IMPOSSÍVEL DIMENSIONAR» (`puncao_desenho.documento_recusado`). O mesmo no radier, em que o recusado não se junta mais aos armados iguais.
- O cálculo não muda. A calculadora de punção continua como estava.
- Teste: `test_puncao_recusada_sai_sem_armadura_e_com_a_tarja` e `test_radier_nao_junta_a_puncao_recusada_com_as_armadas`.
- Reemitir: pavimentos com laje lisa e radiers em que a Central ou o aviso acusa punção que não atende.
- Pendência: ok visual do Eng. Rodrigo.
