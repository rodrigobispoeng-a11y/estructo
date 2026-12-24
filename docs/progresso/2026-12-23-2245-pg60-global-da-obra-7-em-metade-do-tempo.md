## 23/12/2026 — PG.60: o global da OBRA-7 em metade do tempo

- **Problema:** o global da OBRA-7 até as vigas levava 2.773 s na nuvem (3 processos), 2.172 s deles no pórtico (Modelo
  VI: 110.815 nós, 187.091 barras, 9 casos de carga). O tempo não estava na fatoração, e sim em refazer a mesma conta.
- **Casos juntos** (`analitico/solver/casos.py`, `ResolvedorDeCasos`): cada caso de carga montava de novo os elementos, a
  rigidez e a fatoração, ~20 s por caso. Agora uma montagem serve a todos: os 9 casos em 82 s. As cargas somam na mesma
  ordem de antes, então os números saem iguais bit a bit.
- **γz em vetores** (`analitico/gama_z_em_vetores.py`): a 2ª ordem das vigas percorria as 774 mil cargas em Python a cada
  combinação (462 s). As 32 somas saem em 35 s. Só acima de 20 mil cargas; abaixo, a conta de antes.
- **Uma volta só no Modelo VI:** a 2ª volta do pórtico existe para a normal da transferência entrar nas reações das lajes. No
  Modelo VI as lajes já estão no pórtico, e a 2ª volta montava e resolvia o mesmo pórtico (mesmo hash). Saiu (~790 s).
- **Texto do hash** (`analitico/contrato.py`): o texto de cada barra e mola é escrito direto, sem passar pelo JSON genérico, e os
  hashes intermediários que ninguém lia saíram. A montagem de uma volta foi de 182 para 95 s, com o mesmo hash.
- **Medida** (nuvem, 16 GB, 3 processos, sem detalhamento): 2.773 → 1.341 s; pórtico 2.172 → 753 s; pico somado 8,6 → 8,4 GB.
  As 408 vigas são idênticas às da main (`a73166023ed5`), sem erros. No notebook ainda falta medir.
- **A seguir:** os blocos (~37 min em série na mesma obra) e os ~185 s entre as flechas e o fim do global.
- **Testes:** `test_casos_juntos_pg60.py`, `test_gama_z_em_vetores_pg60.py`, `test_texto_direto_pg60.py` e um caso novo em
  `test_rr27_segunda_volta_do_portico.py` (oráculo: a conta de antes, bit a bit); os arquivos de teste dos módulos
  afetados passaram.
