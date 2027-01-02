## 02/01/2027 — V.8h: As de cima no degrau do topo e nos apoios da viga protendida

- Degrau do topo: a barra do lado baixo entra no lado alto até somar um ℓb inteiro, trecho a trecho, com a aderência de cada um (D-4556). Corrige falta real (4,33 de 5,80 cm² num
  balanço rebaixado) e tira os avisos falsos da Central e do editor de armaduras.
- Viga protendida: os lados de apoio passam a ter a As pedida e a conferência das vigas de concreto armado (D-4557). Corrige falta sem aviso: 1,01 de 1,23 cm² num apoio interno e 1,01 de
  3,19 no apoio extremo em viga.
- Protendida de altura ou largura variável: a mínima passa a ser a da seção de cada lado (1,57 de 3,27 cm² no lado 35/100 junto de um 25/60).
- Medida: 340 vigas com degrau, 7 com falta antes e nenhuma depois, aço igual; 80 protendidas, 10 antes e nenhuma depois, +0,9 % de aço passivo.
- Medidor novo: `tools/bench/sortear_protendidas_apoios.py`; `sortear_vigas_conferencia.py` ganhou `degraus` e `n=`.

Pendências (V.8i): trecho negativo no meio do vão da protendida sem a mínima; degrau perto da ponta da viga; avisos a mais do editor com degrau; e os restos do sorteio que já estavam na fila. As obras reais não
foram medidas de novo.

Detalhe de viga já gravado só muda ao ser refeito. Teste: `tests/test_apoios_v8h.py`. Capturas: `docs/capturas/V.8h-degrau.png` e `docs/capturas/V.8h-protendida.png`.
