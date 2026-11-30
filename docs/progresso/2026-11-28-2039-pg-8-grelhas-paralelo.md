## 28/11/2026 — PG.8: grelhas e vigas das plantas em paralelo

- `execucao_global`: com 3 processos ou mais e mais de uma planta com vigas, a grelha e as vigas de cada planta
  (`vigas.processamento.processar_pavimento(servico=False)`, a mesma chamada do serial com processos) vão aos
  processos de trabalho, junto com o pórtico; os resultados entram na ordem das plantas, e as protendidas e as flechas
  seguem como antes. Cancelamento checado a cada meio segundo.
- Achado ao conferir: `ArmacaoViga.marcas` é chaveada pelo id() das peças; a armação que volta de outro processo
  (pickle) ou é copiada (deepcopy) ficava com marcas que não acham as peças. `__getstate__`/`__setstate__` levam cada
  marca pelo lugar da peça (lista e índice) e religam ao id da peça recriada, na mesma ordem.
- Testes: `test_grelhas_dos_pavimentos_em_paralelo_dao_o_mesmo_resultado` (esforços, dimensionamento, armação,
  flechas e o N de cada peça iguais ao serial) e `test_marcas_da_armacao_sobrevivem_ao_pickle_e_a_copia`.

Guilherme-Anna, nuvem, 3 processos: impressão digital igual à do serial (ids normalizados); vigas 29 → 22 s.
