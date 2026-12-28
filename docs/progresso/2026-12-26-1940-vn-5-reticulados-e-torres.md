## 26/12/2026 — VN.5, vento em barras, reticulados e torres

- Três tipos novos na calculadora de vento: barra, fio ou cabo (12 seções de faces planas, circular e 4 fios e cabos); treliça ou reticulado plano, também
  em planos paralelos; e torre reticulada de seção quadrada ou triangular, por trechos de altura.
- Resultados: forças por barra e por metro, arrasto do conjunto com a proteção entre planos, arrasto por trecho, momento no nível do terreno e a parte de cada face da torre.
- Tabelas 26 a 30 e Figuras 12 a 18 da NBR 6123:2023 em `estructo/cargas/vento_reticulados.py`. Figura em `estructo_ui/janelas/croqui_vento_aberto.py`.
- O teste de nomes de obras passou a conferir também o SHA-256 da lista de municípios.
- Testes: `tests/test_calculadora_vento_reticulados_vn5.py`, com contas à mão. Capturas: `tools/bench/capturar_vn5.py`.
- Hipóteses: D-4091. Pendente: comparar com o Notus na tela.

Revisão independente (26/12/2026): reprovou a primeira versão, corrigida com teste. O momento da torre punha a força no meio do trecho, contra a segurança quando a área cresce para o
topo; e faltava o aviso de vórtices nas barras de faces planas, nos cabos e nas torres.

Telas aprovadas pelo Eng. Rodrigo em 26/12/2026.
