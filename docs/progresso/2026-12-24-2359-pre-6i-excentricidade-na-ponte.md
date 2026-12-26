## 24/12/2026 — PRE.6i: excentricidade do trecho da viga na ponte com o TQS

- **Ida:** cada trecho leva a excentricidade dele, medida do eixo da viga; antes ia zero, e o trecho ficava centrado no eixo.
- **Volta:** a excentricidade entra na comparação por trecho, e a atualização não apaga mais a excentricidade nem a inércia própria.
- **Testes:** `tests/test_tqs_ponte_exc_trecho.py`, com o «EXC» do LDF e a viga guardada nos dois sentidos.
- **Conferido no TQS (EST-EXC, V25, `tools/tqs_ponte/rodada_exc_trecho.py`):** o trecho de 25 cm saiu no LDF com EXC −5,00 na V1
  (guardada para +x) e +5,00 na V2 (guardada para −x), os dois do lado +y, como no Estructo; a volta deu «CONFERE», sem diferença.
- **Pendências:** nenhuma.
