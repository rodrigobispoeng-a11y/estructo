## 26/12/2026 — MET.25k: solda da mesa inclinada da mísula

- A solda da mesa da mísula tem resistência verificada nas duas pontas: no pilar ou na chapa de ligação e na mesa da viga. Antes saía «Não verificada», com «as duas peças não se encostam».
- A ponta no esquadro só toca numa quina. A conta usa os cordões que cabem ali (AWS D1.1, 60° a 120°, com a fresta descontada) e a nota da solda diz qual ficou de fora (D-3928).
- A mesa leva M/d + N/2 ao longo dela, a mesma força da MET.25i. Vale no joelho, na cumeeira e com mísula dos dois lados (D-3929).

- Com a mesa da mísula reconhecida, a solda da alma dela pode passar de «Não atende» a «Sem esforço» (D-3929).

Revisão independente: reprovada na 1ª rodada. Corrigidos, cada um com teste: a viga que passa pelo pilar lia a força na ponta livre; numa solda só, a mísula ia para a viga oposta; um suporte
inclinado longe do apoio aumentava o braço; a mísula acima de 45° era lida como do pilar. Na 2ª, a emenda da viga dentro da mísula, que lia a força na barra errada,
e o enrijecedor diagonal, que passava a contar com uma ponta solta. As reproduções do revisor passam; não houve
3ª rodada.

Obras já processadas: processe de novo as «Estruturas metálicas». Mísulas com filete podem sair «Não atende»; aumente a perna ou use penetração total.

Testes: `tests/test_solda_da_misula_met25k.py`, com as contas à mão. Capturas: `docs/capturas/met25k-*.png`, por `tools/bench/capturar_met25k.py`. A tela não mudou.

Pendências: chapa de ligação da largura exata da mesa lançada pelo meio da espessura, que lê o contato dos lados e reprova sem motivo (a macro não lança assim); ponta da chapa em bisel no modelo; solda da alma da mísula, que continua «Sem esforço»; mísula na altura automática da chapa de reforço.
