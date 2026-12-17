## 16/12/2026 — VE.13: coleta de lixo completa só pela regra do próprio Python

Pedido do Eng. Rodrigo (16/12, 12h06 Cuiabá): «continue cortando tempos do visualizador até atingirmos metas que tornem
a manipulação e controles da vista quase instantâneos».

A coleta completa (geração 2) percorre tudo o que vive fora do projeto congelado (M11): os resultados guardados do
global e do visualizador. Com os de 4 × (pórtico + 04-TÉRREO + 06-LAZER) da OBRA-7 (2,5 milhões de objetos), cada uma
para a tela ~0,8 s na nuvem. O temporizador da linha da interface (`coleta_lixo.coletar_se_preciso`, 28/11) imitava
só os limiares do coletor do Python e fazia a completa a cada 10 coletas da geração 1; o coletor automático do CPython
ainda exige que os objetos que chegaram à geração mais velha desde a última completa passem de 25 % dos que lá estavam
(«long_lived_pending > long_lived_total / 4», gcmodule.c).

O que mudou (`estructo_ui/coleta_lixo.py`): a mesma regra. `_longas` = objetos da geração mais velha depois da última
completa; `_pendentes` = os sobreviventes das coletas da geração 1 desde então (os jovens antes da coleta menos os
achados como lixo). Sem a regra cumprida, sai a coleta da geração 1 (se o contador dela passou), como no Python.
Teste novo: `test_completa_so_quando_os_novos_passam_de_um_quarto_dos_antigos`.

Medida (nuvem; `tools/bench/medir_coletas.py`, sessão simulada de 1500 gestos com 600 objetos que ficam a cada um):

| | antes | depois |
|---|---|---|
| Coletas completas | 5 | 4 |
| Tempo parado nas completas | 3,9 s | 2,9 s |

Ganho pequeno: a 1ª completa depois de carregar os resultados é inevitável e as seguintes dependem do quanto a sessão
cresce. O que tira a parada de ~0,8 s é tirar os resultados guardados das coletas de ciclos, como o projeto (VE.14).

No visualizador aberto como no app (projeto congelado, `medir_visualizador_esforcos.py`), nenhuma completa durante os
gestos; a maior coleta parcial logo depois de abrir caiu de 199 para 76 ms na 06-LAZER com o VE.12 (menos objetos por
troca).
