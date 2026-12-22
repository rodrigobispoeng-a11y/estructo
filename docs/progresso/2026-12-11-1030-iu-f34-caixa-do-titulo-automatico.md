## 11/12/2026 — IU.F34: caixa do título automático sem repetir os vizinhos

- `titulos_planta.caixa_das_plantas` chamava `figuras_da_planta` de cada pavimento com os vizinhos: as lajes e vigas de
  cada pavimento entravam de novo em cada planta vizinha. Agora: as figuras de cada planta sem vizinhos e, uma vez por
  pavimento vizinho, `_figuras_lajes` + `_figuras_vigas` na camada dele (os contornos não dependem da camada não
  ativa: `_figuras_vigas` volta antes da parte só do ativo). Mínimo e máximo iguais (a ordem e a repetição não
  contam): caixa idêntica (repr) no OBRA-7 e nos 5 edifícios de exemplos/.
- OBRA-7: 1,08 → 0,69 s. Com a main de 11/12 10h (#1339/#1342/#1343) e IU.F27–F33 juntos, o título automático no
  OBRA-7 foi de 11,6 para 3,5 s; mover viga 7,6 → 2,6 s; salvar 23,4 → 4,8 s.
- Teste: `tests/test_caixa_titulo_automatico_iuf34.py` (a conta de antes como oráculo).
