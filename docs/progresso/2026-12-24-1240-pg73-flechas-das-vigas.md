## 24/12/2026 — PG.73: flechas das vigas e leitura das lajes em matrizes

- **Problema:** as flechas das três maiores plantas da OBRA-7 levam de 13 a 34 s cada. Antes de cada uma, o processo principal
  lê as lajes da planta em série, e a da maior levava 12 a 17 s.
- **O que custava, fora a solução do sistema:** somar os incrementos da grelha não linear tupla a tupla, o hash do snapshot final
  (que as flechas não leem), os deslocamentos estação a estação e, nas lajes, os esforços estação a estação e caso a caso.
- **Correção:** `tabela.combinar` soma as matrizes; `combinacoes.deslocamentos_das_estacoes` e `esforco_nas_combinacoes` usam as
  contas em bloco do visualizador (VE.6 e VE.11). O que elas não aceitam segue pelo caminho de antes, com o mesmo erro.
- **Medida na nuvem** (vigas das 14 plantas lidas do arquivo, um fio de álgebra, main e ramo ao mesmo tempo): flechas 158 → 132 s
  e lajes 25 → 15 s, somadas; as seis plantas maiores, sozinhas, 25 % menos. As 14 têm o mesmo hash da main em flechas e
  lajes. O global completo e o notebook não foram medidos.
- **Testes:** `test_flechas_em_matrizes_pg73.py` compara em bytes e no tipo com a conta um a um.
- **Revisão independente:** aprovada; dela vieram não guardar estações que não voltam e a laje sem barras.
- **O que sobra nas flechas:** duas fatorações por incremento (~20 % do tempo da maior planta), que são da própria conta.
- **Achado da revisão, anterior a este item:** no método do TQS, a verificação «Alvenarias» das vigas não sai na tela de flechas
  (aviso «resultado de outro snapshot»); fica para item próprio.
- **Roteiro:** `tools/bench/flechas_vigas_pg73.py`.
