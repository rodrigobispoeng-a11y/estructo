## 10/12/2026 — EO.6 OBRA-2: protendida do TQS sem cabos sai como viga comum (D-1542)

- `elementos.protendida_detalhada_como_armada` e `viga_protendida_no_detalhe`: a viga PROTENDIDA do TQS com o desenho
  de armadura do TQS e sem cabos do TQS é processada e detalhada como as vigas comuns (vigas.processamento,
  protensao.processamento, vigas_do_modelo), com aviso.
- OBRA-2 Cobertura: a V123 sai na folha das vigas comuns com a armadura do TQS, como a entrega (020); a folha
  «Vigas protendidas» só com a V123 deixa de existir.
- Teste: tests/test_protendida_sem_cabos_do_tqs_d1542.py.
