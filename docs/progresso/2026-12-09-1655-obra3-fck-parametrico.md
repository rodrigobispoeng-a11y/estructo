## 09/12/2026 — OBRA-3 R02: fck paramétrico no pé da folha das vigas protendidas

- Pedido do Eng. Rodrigo: o fck das notas é paramétrico, dos dados do edifício. O típico `VIG-PROT-PE-DA-FOLHA`
  (biblioteca particular) tem os campos `{FCK_PROTENDIDOS}` e `{FCKJ_PROTENSAO}`; `gerar_folhas.campos_das_protendidas`
  os preenche com `Edificio.fck_protendidos` e o critério `protensao_fckj` ao pôr o típico na folha
  (`_com_campos`, cópia; a biblioteca não muda). Teste em `tests/test_vigas_protendidas_tqs_09_12.py`.
- Achado: a OBRA-3 importada sai com fck dos protendidos 35 MPa (padrão), a entrega diz C40.
- Corrigido: `tqs.edificio_pasta.fck_dos_protendidos_do_tqs` — com viga protendida importada, fck_protendidos = fck das vigas e lajes (o TQS não separa a classe; ESTRIB.LST da Superior FCK = 400 kgf/cm²).
