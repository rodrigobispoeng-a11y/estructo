## 22/11/2026 — Lajes, fatia 6: laje nervurada bidirecional do modelador à emissão

Pedido do Eng. Rodrigo (fila de lajes, escolhido no cartão da thread da treliçada): a nervurada com cubetas até a
prancha emitida.

## O que mudou
- `estructo/lajes/nervurada.py`: seção T das nervuras das duas direções (14.6.2.2), barras por nervura (1 ou 2, lado a
  lado ou empilhadas, 18.3.2.2), flexão e mínima pelo motor de vigas, cortante VRd1 (19.4.1), negativos na capa pela
  nervura (D-448), positivos por nervura com faixas da primeira à última nervura (D-500).
- `lajes.processamento`: a nervurada entra na cadeia; continuidade entre nervuradas; `painel._tipo` aceita Nervurada.
- `lajes.memoria`: memória da nervurada (seções, cada nervura com Md, As, arranjo e cortante; negativos).
- `lajes.armacao.PosicaoLaje.por_nervura` e `ferro_desenho.Ferro.por_nervura`: chamada «C/NERV» (TQS).
- `aplicacoes/laje_desenho.py`: faixa entre as nervuras das pontas, barras por nervura em `grupos`, cubetas nas duas
  plantas.
- Critérios `lajes_nervurada_bitolas` e `lajes_nervurada_barras_por_nervura`.

## Testes
`tests/test_fatia_laje_nervurada.py` (11): seção T e bf, arranjo das barras e d, flexão da T à mão, VRd1, grelha das
nervuras contra a placa ortótropa de Huber (Timoshenko, 10 %), processamento e posições, memória, capitel, continuidade,
«C/NERV» e cubetas na planta, detalhar e emitir. `test_janela_criterios` (+2 critérios).

## Ajustes pedidos na validação (22/11/2026 19h00–19h22 Cuiabá)
- Chamada de ferro comprido em uma linha, centrada no ferro, e o comprimento do trecho reto também centrado
  (`laje_desenho._centrar_chamadas_longas`; vale para todas as lajes); a chamada só sai do centro se uma linha cruzar o
  próprio texto (folga de 1 mm).
- Positivos por nervura de lajes vizinhas no mesmo alinhamento: a barra vai para a nervura ao lado; na faixa de uma
  nervura só, fica dentro da nervura deslocada 0,3·bw.
- Cubeta acima de 60 cm: armadura de mesa em tela soldada, a mesa dimensionada à flexão (placa apoiada de lado =
  intereixo, Timoshenko §30) e a tela sugerida = a menor quadrada que atende (critérios
  `lajes_nervurada_mesa_intereixo` e `lajes_nervurada_tela` «Automática»); detalhe da tela na prancha; D-500 item 11.

## Aprovação
Positiva aprovada às 19h23 e negativa e tela às 19h25 (22/11/2026, Cuiabá).

## Pendências
- Estribos nas nervuras (V > VRd1), capitel/região maciça, intereixo > 65 cm (D-500 itens 5 e 8).
- Textos centrados podem cruzar as linhas da viga comum (oferecido interromper as linhas sob o texto; sem resposta).
