## 09/12/2026 — fck exclusivo das vigas protendidas nos dados do edifício

- DECISÃO do Eng. Rodrigo (09/12/2026 17h12 UTC): «Um fck exclusivo para vigas protendidas, nos dados do edifício».
- `Edificio.fck_vigas_protendidas` (padrão C35): a viga marcada protendida no modelador usa esse (`fck_protendido`,
  processamento da protensão); `fck_protendidos` fica para a planta marcada «Protendido» (lajes protendidas).
  Dados do edifício › Materiais: «Concreto de vigas protendidas». Arquivo de antes: o campo vem do `fck_protendidos`.
- Importação do TQS: com viga protendida, `fck_vigas_protendidas` = fck das vigas (OBRA-3 C40). Pé da folha das vigas
  protendidas: `{FCK_PROTENDIDOS}` com esse fck.
- Testes: `tests/test_vigas_protendidas_tqs_09_12.py`, `tests/test_protensao_w0.py` (regra D-530 atualizada).
