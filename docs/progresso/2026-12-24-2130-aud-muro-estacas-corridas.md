## 24/12/2026 — AUD: muro sobre estacas com menos estacas e menos aço corrido que o calculado

- Número de estacas: o cálculo admite uma estaca a cada s em cada linha; o detalhe punha ⌊L/s⌋. Num trecho de 5,90 m com
  s = 2,00 m saíam 2 por linha, cada uma com 47 % a mais que a carga calculada; em 3,90 m, 1 (95 % a mais). Agora ⌈L/s⌉,
  a L/n uma da outra, com aviso quando ficam a menos de 2,5·Ø. Trecho múltiplo de s não muda.
- Corridas da base: a verificação da viga longitudinal pede barras próprias (T1 de 40 cm: 6,00 cm² por face em 1,00 m) e a
  prancha só tinha a distribuição (Ø6,3 c/10 = 3,12 cm²). Agora as corridas adotadas na verificação vão à prancha, ao 3D,
  ao quantitativo e à memória (`ArranjoMuro.corrida_bloco`); documento gravado antes abre como estava.
- Testes: estacas à mão; As da viga longitudinal à mão contra as barras desenhadas em cada metade e face, quatro casos.
- Capturas: `tools/bench/capturar_muro_estacas.py`. Espera o ok visual do Eng. Rodrigo.
- Rever: todo muro sobre estacas (corridas da base) e, nos trechos que não são múltiplos do espaçamento, o número de estacas.
- Limite: o Ø e o número das corridas são os do motor (Ø da base inferior e espaçamento da distribuição), que podem passar
  do necessário.
