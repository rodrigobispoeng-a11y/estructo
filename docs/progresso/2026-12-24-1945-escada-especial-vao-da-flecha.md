## 24/12/2026 — Revisão do código (escadas especiais): vão do limite da flecha em L e em U

Leitura inteira de `estructo/escadas_especiais`, da armação, do desenho e do 3D delas. Corrigido:

- com a borda de fora do patamar apoiada, o limite ℓ/250 usava a escada inteira, como se não houvesse esse apoio (contra a
  segurança: 3,17 cm no lugar de 1,82 cm numa escada em L de 12 + 12 degraus). Agora vale o maior vão, do lance até a borda apoiada;
- sem esse apoio, o vão do U deixava de fora o comprimento do patamar (limite menor que o da hipótese da D-2726, a favor da segurança);
- a altura útil da rigidez fixava 10 mm para a barra que passa por fora, mesmo com ø12,5 ou ø16 ali. Agora vale a bitola real, com
  10 mm no mínimo.

Teste com os vãos e a altura útil à mão em `tests/test_escadas_especiais_flecha.py`. Nas cinco escadas comparadas a flecha
passa nos dois limites.
