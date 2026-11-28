## 28/11/2026 — Flechas da grelha do pavimento (lajes e vigas)

Pedidos do Eng. Rodrigo (28/11, 12h59 a 13h08 Cuiabá): botão na grelha para verificar as flechas de lajes e vigas; vista
em planta ou perspectiva com isolinhas e escala de cor; deformada nas lajes; laje sólida ou com transparência ajustável;
ponto máximo; combinações típicas (quase permanente, alvenarias etc.); reta entre dois pontos com a distorção e a
flecha relativa.

- `estructo/analitico/flechas_grelha.py`: grelha não linear na QP com a armadura das vigas, três verificações da
  Tabela 13.3 (visual ℓ/250, vibração ℓ/350, alvenarias ℓ/500 ≤ 10 mm), flecha das lajes (balanço com 2ℓ), campo de
  cada laje para as cores e a reta entre dois pontos. Hipóteses na D-721.
- Visualizador (grupo «Flechas»): Flechas, Visual/Vibração/Alvenarias, Planta/Perspectiva, Isolinhas, Reta,
  deslizantes da deformada e da transparência das lajes; esfera e valor no ponto máximo, valor de cada laje, tabela
  com todas as lajes e vãos de viga (o que não passa em vermelho). Ícones novos: flechas_grelha, isolinhas,
  reta_flechas.
- Testes: `tests/test_flechas_grelha.py` (oráculos à mão: αf, largura mínima, limite com teto, balanço, combinações,
  reta sobre parábola e plano; janela no edifício-exemplo).

Pendências: conferir com o TQS (flecha da laje relativa ou absoluta) e as escolhas da D-721.
