## 10/12/2026 — Bloco de 5 estacas do TQS com os cantos pelo SX (D-1604)

OBRA-7: os blocos de 5 estacas (B1, B6…) saíam com as estacas do canto a ±149,9 cm, fora do contorno de 310 cm; a
entrega e o LDF (SX 212, DisF 49) dão ±106. Correção em `tqs/importar_ldf._blocos`: no quincôncio, o SX também como
espaçamento entre as estacas do canto, e vale o arranjo que fecha com a DisF. Teste com os números do B1 em
`tests/test_tqs_blocos_ldf.py`; testes da ponte de fundações passam. Pendência: ok visual.
