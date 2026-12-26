## 26/12/2026 — AS.9j Prancha da laje de steel deck refeita pelo exemplo

- O Eng. Rodrigo pediu ajustes na prancha e a comparação com o exemplo dele. Os cortes passam a 1:5, com o perfil real da chapa, tela, barras, pinos,
  fixações, contenção do concreto, cinta e cotas. A emenda das chapas ganha o corte E.
- Na planta, as chapas iguais saem em grupos («6x PN1-1», «MF75-9270») e a seção da fôrma vai cotada junto dos quadros. Os pinos ganham planta própria,
  «Pinos da laje de steel deck», com espaçamento, quantidade por viga e legenda.
- Folha nova «Detalhes típicos da laje de steel deck»: viga mista em perspectiva, fixação do pino, costura das chapas e fôrma no pilar.
- O código dos cortes e típicos fica em `estructo/aplicacoes/metalica_deck_detalhes.py`. Nenhum cálculo mudou.
- Testes: `tests/test_prancha_steel_deck_as9j.py`. Capturas: `docs/capturas/AS.9j-*.png` (`tools/bench/capturar_as9j.py`).

- O comprimento das chapas sai ao milímetro na lista e na prancha, com o agrupamento da AS.9b (#2572); antes a chapa de 9.275 mm saía com 9.270.
- A planta dos pinos avisa quando os pinos não cabem na mesa da viga ou quando a laje acaba antes da face do pino.
- Revisão independente: aprovada, com sete pontos menores, corrigidos.

Pendências: as fixações (parafusos, cinta, solda bujão, fixador a pólvora) são típicas de montagem, sem cálculo, e a folha manda conferir com o
fornecedor. A verificação da viga mista ainda não confere se os pinos de uma nervura cabem na mesa: só a prancha avisa.
