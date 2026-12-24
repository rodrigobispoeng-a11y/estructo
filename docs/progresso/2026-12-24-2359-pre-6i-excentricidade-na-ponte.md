## 24/12/2026 — PRE.6i: excentricidade do trecho da viga na ponte com o TQS

- **Ida:** cada trecho leva a excentricidade dele, medida do eixo da viga; antes ia zero, e o trecho ficava centrado no eixo.
- **Volta:** a excentricidade entra na comparação por trecho, e a atualização não apaga mais a excentricidade nem a inércia própria.
- **Testes:** `tests/test_tqs_ponte_exc_trecho.py`, com o «EXC» do LDF e a viga guardada nos dois sentidos.
- **Pendente:** rodada EST-EXC no TQS, por `tools/tqs_ponte/rodada_exc_trecho.py`, para conferir o sinal pela API (D-2927).
