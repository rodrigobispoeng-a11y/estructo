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

(22/11 18h20 UTC) Cinta em duas barras abertas transpassadas nos lados vizinhos ao maior, em todos os poligonais
(pedido do Eng. Rodrigo com o croqui do 3-2 e o manual de boas práticas). Pentágono com faces regulares. Malha y
desviada das pernas da malha x nos cantos. 3D sem choque grave no triângulo, no 3-2, no pentágono e no hexágono.
Testes novos: `test_cinta_em_duas_barras`, `test_cinta_curta_no_lado_maior_de_baixo`, `test_pentagono_de_faces_regulares`,
`test_tres_d_sem_ocorrencia_grave_nos_outros`. Capturas refeitas.

(22/11 18h30 UTC) Croquis da cinta na posição da planta (a curta embaixo da longa quando o lado maior é o de baixo), pedido com croquis do triângulo, pentágono e hexágono; teste `test_croquis_da_cinta_na_posicao_da_planta`.

(22/11 18h45 UTC) D-481 f respondida («face toda»): as duas barras da cinta cobrem as faces vizinhas inteiras; pontas a 3ø do eixo da outra barra (no canto de 108° do pentágono 2ø encostava).

(22/11 19h05 UTC) Rodrigo mudou a D-481 f: perna da barra curta só com o traspasse (40ø), a longa cobre a face vizinha.

(22/11 19h UTC) APROVADO pelo Eng. Rodrigo («ok, aprovado»); item marcado [x].
