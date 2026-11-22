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

## Pendências
- Validação visual do Eng. Rodrigo (sem prancha de nervurada do escritório: D-500).
- Estribos nas nervuras (V > VRd1), capitel/região maciça, intereixo > 65 cm, tela na capa (D-500 itens 5, 8, 11).
