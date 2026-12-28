## 26/12/2026 — AS.1e: conferir os chumbadores lidos de IFC e o parafuso novo em peça lida

- «Conferir modelo» confere os chumbadores que vieram de um IFC: placa, furo, rosca livre, borda, distância e espaço da porca e da chave (D-3485).
- O parafuso lançado no modelo que prende chapa lida de um arquivo já não sai como «prende só uma peça», e avisa quando a peça do arquivo não tem o furo.
- Medida: obra com 654 chumbadores lidos e 4.718 parafusos, 23 s; 8 casos novos, todos de chave sem espaço nos chumbadores de 3/4" ao pé das escadas.
- Testes: `tests/test_conferencia_dos_chumbadores_lidos_as1e.py`, com contas à mão.
