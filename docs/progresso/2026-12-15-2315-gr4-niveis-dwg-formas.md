## 15/12/2026 — GR.4 Leitor da fôrma em DWG com a tabela de níveis

- Conferido no notebook (só leitura, EST-EDIFÍCIO-EXEMPLO-3D e EST-OBRA-…): a tabela de níveis do DWG do TQS é a
  identidade quando tem os 256 níveis (vigas, fôrma antiga de 12/11); a do V26 de 29/11 é compactada (FOR0005/FOR0002:
  157 níveis, 122 → 221, 123 → 222, 143 → 242, 145 → 244; ARN/ARP0005: 253 níveis, 241 → 242).
- `estructo/tqs/formas_dwg.entidades_dwg` lê o nível pelo nome da tabela (`dwg_r10.tabela_niveis`): antes, as cotas
  (221 COTAS) e o INSPIL (242) da fôrma compactada saíam com a camada do índice. `dwg_ferros` e os leitores de armação
  não usam o nível.
- Teste: `tests/test_tqs_dwg_niveis_gr3.py::test_forma_com_tabela_compactada_le_o_nivel_pelo_nome`.
- Pendência: GR.5 (cores na tela dos níveis 12 e 234).
