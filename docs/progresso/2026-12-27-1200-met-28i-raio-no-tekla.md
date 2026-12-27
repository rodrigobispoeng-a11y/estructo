## 27/12/2026 — MET.28i: raio do canto do recorte no envio ao Tekla

- Data: 27/12/2026. Item: MET.28i.
- O corte das mesas na ponta da viga vai ao Tekla com o canto de dentro arredondado, no raio que o 3D, a prancha e o CNC já tinham. Vale para a chapa simples, as cantoneiras
  e a chapa de topo em viga com viga, nas duas pontas e na barra virada.
- O corte leva `raios`, um por ponto do contorno; `PonteTekla.cs` os lança como `CHAMFER_ROUNDING`. Sem raio, o envio é o de antes.
- A volta não muda: os vértices do corte são os mesmos, e a marca da peça não conta os cortes.
- Testes com conta à mão: canto a 90 mm da face da alma e na borda cortada dela; o corte redondo tira (400 − 100π) mm² menos que o vivo.
- Revisão independente, corrigido: na ponta inclinada ou oblíqua o raio ia para o canto de fora. No mesmo trecho, dois erros antigos do envio: ali ficava um toco de mesa,
  porque o corte não chegava à ponta alongada da peça; e o recorte mais fundo que meia altura entrava 20 mm a mais na alma.
- Tekla 2025, EST-TEKLA-01, uma rodada sem salvar: 17 de 25 certas. No W 200 × 15,0 (0° e 180°) as mesas saem e a alma acompanha o arco (3981,6 mm; conta 3981,3). No
  U 200 × 75 × 4,75 as 8 leituras falharam: a mesa de cima ficou inteira. Na ponta final o contorno é o mesmo da rodada de 26/12, que deu certo com o canto vivo; só o raio mudou.
- Por isso o raio só vai no I com pelo menos 4,5 mm entre o fim do arco e a mesa, a condição que passou (4,8 mm). No resto o canto vai vivo, como antes.
- Pendência (MET.28k): a causa no Tekla e o raio nos outros casos; pede outra rodada, que confere também esta correção.
