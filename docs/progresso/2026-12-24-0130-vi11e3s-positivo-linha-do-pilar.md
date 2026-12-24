## 24/12/2026 — VI.11e3s: positivo da linha do pilar da laje lisa como o TQS (D-2644, D-2645)

- A linha do pilar onde faltam cubetas leva barras próprias junto dos apoios; em volta do capitel, o momento dela entra na região maciça. As
  nervuras vizinhas deixam de recebê-lo: de até +12 % para até +1,1 % do momento do TQS.
- Corrigido o momento da nervura que passa por um pilar, que saía baixo (14,1 em vez de 17,7 kN·m).
- Mínima do positivo do capitel inteira (4,5 cm²/m), como nas maciças.
- Barras em x embaixo nas bidirecionais, como nas maciças (D-2645).
- Planta: a chamada das barras curtas da linha do pilar fica ao lado, com linha de chamada, sem encostar na da outra direção.
- Cisalhamento: mesmo cortante; onde a nervura em x passou de 1 ø 16 para 2 ø 10, o grampo vira estribo fechado, e o espaçamento acompanha
  a altura útil da nova ordem das camadas.
- Placar com o FAP: 78 de 80 faixas a até 2 %; 2 acima, na barra que segue de apoio a apoio com o maior momento.

Testes: `test_laje_nervurada_linha_do_pilar_d2644.py`, com os valores do FAP. Roteiro: `tools/bench/positivo_faixas_tqs.py`.

Pendência: carga nos cruzamentos da faixa junto da viga (VI.11e3s1).
