## 19/12/2026 — QT.1: fôrma das treliçadas e das laterais das vigas como o TQS

- Pedido do Eng. Rodrigo: o consumo de fôrmas da planta (lajes principalmente) não batia com o TQS.
- `desenho/quantitativos_planta.py`: treliçada sem fôrma de fundo; a viga desconta a espessura total da laje que
  encosta (não só a capa), também na viga mais alta que a laje (D-2370).
- Piso 2 da OBRA-14: lajes 260,68 → 12,43 m² (TQS 12,43), vigas 190,39 → 159,18 (TQS 157,67). OBRA-3 R02: lajes
  161,62 → 10,05 (TQS 10,05), vigas 169,14 → 148,63 (TQS 142,94).
- Testes: `tests/test_quantitativos_planta.py` (treliçada sem fôrma; viga com laje de enchimento, oráculo à mão).
- Pendência: V111 da OBRA-14 (laje rebaixada, o TQS não desconta) e pilares com 0,3 a 0,9 m² a mais (D-2370).
