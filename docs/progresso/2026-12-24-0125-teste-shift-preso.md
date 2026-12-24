## 24/12/2026 — CI: a tecla Shift de um teste não vaza para o seguinte

- `keyClick`/`mouseClick` com Shift deixavam o Qt com a tecla apertada; no mesmo processo, o `selectRow` das listas de seleção múltipla não escolhia a
  linha (três testes de `test_emissao.py` depois de `test_pedidos_11_11_noite.py`; derrubou o pré-teste do #2107).
- `conftest.mouse_solto_ao_fim` agora solta também a tecla modificadora. Teste: `tests/test_teclas_soltas_entre_testes.py`.
