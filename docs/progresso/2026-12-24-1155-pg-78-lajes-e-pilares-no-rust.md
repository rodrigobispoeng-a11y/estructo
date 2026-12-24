## 24/12/2026 — PG.78: momentos das lajes e espaçamento das barras do pilar no núcleo em Rust

- **O que mudou:** a leitura dos picos de momento da laje em todas as estações e combinações (`esforcos.momentos`) e o menor
  espaçamento livre entre as barras do pilar (`verificacao._menor_livre`, chamado em cada arranjo do `menor_arranjo`) são feitos no
  núcleo. As referências em Python continuam.
- **Medida na nuvem:** momentos das 20 lajes do edifício-exemplo de 2,87 para 1,32 s; na amostra de 36 lances da OBRA-7, o
  espaçamento de 1,08 para 0,09 s em 10 mil arranjos, de ~13 s da amostra. O resto do `menor_arranjo` já estava no núcleo ou
  espalhado em partes pequenas: não compensa portar.
- **Testes:** `test_lajes_pilares_rust_pg78.py`, bit a bit contra a referência; os 323 testes de lajes e pilares que usam essas
  funções passam.
- **Revisão independente:** aprovada; versão antiga contra a nova sem diferença em valor, tipo e ordem.
- **Roteiro:** `tools/bench/momentos_lajes_pg78.py`.
