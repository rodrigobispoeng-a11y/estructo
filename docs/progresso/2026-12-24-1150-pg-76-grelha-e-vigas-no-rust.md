## 24/12/2026 — PG.76: trechos da grelha e linha neutra das vigas no núcleo em Rust

- **Pedido:** item 5 da auditoria de 24/12: passar ao Rust, com resultado idêntico, as contas do global que ainda pesam em Python.
- **Onde estava o tempo** (OBRA-7 sem pilares, perfil na nuvem): `grelha._intervalos`, que corta as linhas da malha na borda e nos
  furos de cada laje, com ~30 % do tempo somado dos processos (312 s). A bissecção da linha neutra das vigas pesa bem menos.
- **O que mudou:** `grelha_dentro`, `grelha_intervalos` e `flexao_linha_neutra` no núcleo. As funções em Python ficam como
  referência: respondem sem o núcleo ou quando algum número não é float do Python.
- **Medida na nuvem:** na planta 06-LAZER da OBRA-7, os trechos de 16,9 para 1,8 s, com o mesmo hash e as 32.384 chamadas pelo
  núcleo. No global da OBRA-7 sem pilares (3 processos,
  uma rodada de cada, máquina livre), 656 → 533 s (−19 %), sem o PG.74 nos dois lados, e as 408 vigas com o mesmo hash (e66721069edd).
- **Testes:** `test_grelha_rust_pg76.py` e `test_flexao_rust_pg76.py`, bit a bit contra a referência, também no job do núcleo
  (Linux e Windows).
- **Revisão independente:** aprovada, sem diferenças.
- **Roteiro:** `tools/bench/intervalos_grelha_pg76.py`.
- **O que sobra na OBRA-7 sem pilares:** `analitico/cargas.py` (`_Geometria.trecho`, `_projecao`, `_pontuais_na_grelha`). No
  edifício-exemplo, `desenho/chamadas_tipicos.py` (~18 s somados nos processos). Notebook não medido.
