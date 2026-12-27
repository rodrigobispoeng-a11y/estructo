## 26/12/2026 — MET.25i: chapa de topo do pilar e mísula na força das mesas

- A chapa de topo do pilar a até 50 mm da mesa de cima da viga é verificada como enrijecedor: a chapa, a solda e o painel de alma (D-3924). Antes o nó saía «Não verificada».
- A chapa de topo que só fecha o pilar fica «Sem esforço». Antes a solda dela levava o momento inteiro do nó e saía «Não atende».
- Com mísula, a força chega ao pilar pelas duas mesas de fora, e a mesa da viga que fica no meio leva a parte dela na seção composta (D-3925). O quadro «Força das mesas das vigas nos
  pilares» marca essas linhas com «(mísula)», e os avisos da Central dizem «na mesa da mísula de…».
- O enrijecedor do pilar na altura da mesa da mísula recebe a força dela. Antes saía «Sem esforço».

Revisão independente: reprovada na 1ª rodada (chapa sem um dos cantos saía «Atende» com resistência negativa; no pilar tubular a força sumia da solda). Os achados foram corrigidos, com
teste, e a 2ª rodada aprovou. A mísula sem mesa ou sem solda agora avisa também quando há enrijecedor na mesa da viga.

Testes: `tests/test_topo_e_misula_met25i.py`, com as contas à mão. Capturas: `docs/capturas/met25i-*.png`, por `tools/bench/capturar_met25i.py`.

Obras já processadas: processe de novo as «Estruturas metálicas». Nós com mísula ou chapa de topo que saíam «Não verificada» podem sair «Não atende».

Pendências: macro que lança a chapa de reforço no 3D; resistência da solda da mesa inclinada da mísula, que continua «Não verificada».

Tela aprovada pelo Eng. Rodrigo em 26/12/2026.
