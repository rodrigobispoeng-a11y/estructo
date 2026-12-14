## 10/12/2026 — EO.6 vigas preenchem os vãos da folha quando poupa folha (D-1546)

- `montagem.montar(preencher_vaos=)`; `arvore_detalhes.puxar_com_continuacao` monta as folhas de vigas nas duas
  formas e fica com a de menos folhas.
- OBRA-1 Superior 3 → 2 folhas (entrega 2); OBRA-2 Cobertura 8 → 7.
- Teste: tests/test_vigas_preencher_vaos_d1546.py.
