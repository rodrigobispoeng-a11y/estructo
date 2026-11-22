## 22/11/2026 — Q.9h: blocos de contorno não retangular (triangular, 5 estacas, hexágono)

Pedido do Eng. Rodrigo (pela coordenação, thread «Fluxo completo blocos»): fatia dos blocos de contorno não
retangular em PR rascunho, com as dúvidas registradas e a hipótese conservadora.

O que mudou:
- `fundacoes/blocos/poligonal.py` (novo): contorno recuado, cordas, malha ∩ + U de comprimento variável, tirantes por
  lado em camadas, cinta em anel, posições 3D.
- `armacao`: `Peca.variaveis` (C=VAR), `Lado` e `lados_tirantes` (tirantes da treliça agrupados por reta);
  bloco de 3 ou mais estacas fora de retângulo vai para `poligonal.armar_poligonal`.
- `arranjos`: tipo `POLIGONO` e pentágono de 5 estacas no catálogo.
- `bielas._diagonais_poligono`: escoras entre estacas no pentágono e no hexágono.
- `aplicacoes/bloco_poligonal_desenho.py` (novo): planta, cortes A-A e B-B, croquis, cinta e tabelas VAR no padrão do
  B2=B3=B22; `ferro_desenho` imprime «C=VAR»; `blocos_do_modelo` e `colocacao` ligados.
- Teste novo `tests/test_blocos_poligonais.py` (contorno com oráculo manual, medidas do modelo com tolerância escrita,
  escoras, 3D sem choque grave). Testes de blocos, colisão e prancha: passaram.
- Capturas `docs/capturas/q9h-triangular-3-estacas.png`, `q9h-5-estacas-3-2.png`, `q9h-pentagono-5-estacas.png`,
  `q9h-hexagono-6-estacas.png`.

Pendências: D-481 (perguntas a–e), caso do hexágono com Vx em h = 0,75 e o BLO-06 de ancoragem.

(22/11 17h56 UTC) D-481 respondida: camadas, retos, ø6,3 e hexágono retangular confirmados; regra da cinta em aberto.
