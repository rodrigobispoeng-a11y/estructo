## 23/12/2026 — VI.11e3l: nenhum estribo de nervura dentro da região maciça

A nervura que atravessa um capitel levava estribos por dentro dele. O .FAT do modelo-padrão de geometria especial mostra que o TQS não põe
nenhum ali. Agora a região maciça vale como apoio (D-2613).

- Achado na mesma comparação: o cortante da nervura saía errado onde a malha muda de largura, em um caso 38 % abaixo do TQS. Agora é o
  da própria barra da grelha (D-2614).
- 12 faixas do .FAT conferidas, junto dos capitéis e das vigas: V da barra a até 1,5 %.
- A revisão achou a parcela da linha do pilar perdida onde as malhas não coincidem; agora é interpolada.
- Largura maciça da borda com fileiras de cubetas retiradas corrigida (D-2612).
- Muda a planta positiva das nervuradas com capitel: menos estribos, e nenhum por cima do pilar nas nervuras que cruzam o capitel.

Capturas: `docs/capturas/VI.11e3l-*.png`. Testes: `test_laje_nervurada_estribo_regiao_macica_d2613.py`. Roteiro:
`tools/bench/cisalhamento_lajes_tqs.py --geometria`.

Pendências: onde a nervura leva metade da linha do pilar, e ao lado do capitel, o VSd ainda passa do TQS, a favor da segurança.
