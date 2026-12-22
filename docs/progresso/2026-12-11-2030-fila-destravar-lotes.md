## 11/12/2026 — destravar a fila de lotes

Pedido do Eng. Rodrigo (11/12/2026, 20h10 UTC): destravar os ~40 PRs `pronto` para mesclarem em lote o mais rápido
possível.

Medido (rodadas do `testes.yml` de 11/12): os lotes levavam 15–20 min até as 16h UTC e 35–55 min depois. Causas:
- `tests/test_pilar_opcoes.py` contava os critérios de pilares com `==`: o #1436 somava um critério sem mexer na conta
  e o #1440 somava dois com a conta nova; juntos derrubaram os lotes das 17h27, 18h44 e 20h03 UTC («61 == 60»,
  «59 == 58»). Cada lote vermelho custa as rodadas «fila falhas» de todos os membros e, para quem já foi inocentado,
  a suíte inteira um a um (8 partes): os 20 jobs hospedados ficaram cheios e as partes dos lotes esperavam até 35 min
  por um runner;
- o `apt-get update` do Linux hospedado saiu com 100 (403 do `packages.microsoft.com`, «no longer signed») no
  pré-teste do #1394 e nas rodadas «fila PR #1422» e «#1427», sem rodar teste;
- o pré-teste do #1329 estava vermelho desde as 05h por conflito com a main, sem `fila-conflito`: a pilha
  #1329 → #1331 → #1340 ficou parada sem aviso;
- a main de lentos estava vermelha desde o #1314 (D-1760): `test_calculadora_escolhe_canto_maior_mais_leve` foi montado
  com o piso «≥ M1d,A» na seção intermediária, que passou a ser opcional (padrão sem).

O que mudou:
- contagem dos critérios de pilares como piso (`>= 58`), a mesma linha no #1436 e no #1440;
- `testes.yml`: o repositório da Microsoft sai da lista do apt e o `update` tenta de novo uma vez; pré-teste com
  conflito com a main põe `fila-conflito` no PR;
- teste das bitolas mistas com `intermediaria_alfa_b=False` (o caso como foi montado; oráculo igual);
- #1329 e #1331 receberam a main por merge (só o VI.10b3h1 e o VI.10b3h2 ficam); o #1340 tem conflito de código com a
  D-1964 da main e voltou à frente com `fila-conflito`.
