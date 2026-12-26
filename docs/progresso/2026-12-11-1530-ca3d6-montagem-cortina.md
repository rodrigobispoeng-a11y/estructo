## 11/12/2026 — CA3D.6 choques da cortina no «Ferros em 3D» (D-783)

- `colisao/montagem_cortina.py`: a viga de coroamento e as longarinas contornam o que não se move (gaiolas das estacas,
  barra e tubo de proteção do tirante): estribo desliza em X, barra interna de camada em Y, barra de face em Z, canto
  fica; o menor deslocamento com 1 mm de folga além dos envolventes, até 50 mm, respeitando as vizinhas (18.3.2.2).
- `colocacao.barras_cortina`: ajuste na peça inteira antes do recorte da caixa deslizante (igual em qualquer janela);
  barras da estaca com o cobrimento da estaca dentro da viga e da longarina.
- C12, janela 0–5 m: C1 entre peças 56 → 0 (44 arranque × viga, 12 tirante × longarina); C3 graves estaca × longarina
  6 → 0. Restam 15 C3 de 44,5 < 45 mm no pé das longitudinais da estaca (ponta inclinada no cone, 3D de toda estaca).
- Testes: `test_cortina_d783_montagem` (oráculos à mão) e 3 no `test_cortina_p6h8e_3d`. Desenho 2D sem mudança.
- Pendente: ok visual do Eng. Rodrigo (capturas antes × depois); nota de montagem nas pranchas a decidir (D-783).
