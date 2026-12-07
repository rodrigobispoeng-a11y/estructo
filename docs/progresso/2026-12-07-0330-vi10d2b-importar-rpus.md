## 07/12/2026 — VI.10d2b: RPUs do TQS no editor de lajes protendidas

Continuação da VI.10d2a (leitor dos binários das RPUs), pedido do Eng. Rodrigo de 07/12 («decifre esses arquivos
binários»), para comparar as lajes protendidas da OBRA-4.

O que mudou:
- `estructo/tqs/importar_rpus.py`: na importação pela pasta do TQS (`edificio_pasta.importar`), as RPUs vivas de cada
  planta entram em `pavimento.rpus` com nome «RPU n», eixo e largura (m), alinhamento central (conferido pelos cantos
  do registro), direção, número de cabos, cordoalhas por cabo, ancoragem e o perfil do cabo (x, z, θ).
- Hipóteses na D-1261 (z = CG + e, θ por diferença, lado da ancoragem). O pavimento não é marcado protendido; RTE e
  cabos em planta não vêm.
- Testes sintéticos em `tests/test_tqs_rpu_dat.py` (2 novos).

OBRA-4: 127 RPUs em 8 plantas importadas. No 07-ROOFTOP (4) e na 09-COBERTURA (5) a consistência do editor acusa RPU
fora das lajes: a importação traz só 3 lajes nessas plantas (achado para a VI.10d3/T.10).
