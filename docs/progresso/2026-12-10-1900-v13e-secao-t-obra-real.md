## 10/12/2026 — V.13e Seção T das vigas × TQS numa obra real (VT.1)

- Item: V.13e (thread «Ligar a seção T nas vigas do edifício»). D-1631 revista, D-1632 conferida.
- Obra: OBRA-2 do material privado (3 plantas, 123 vigas, fck 30; Ático com laje de 12 cm). Rodada de validação
  inteira (`tools/validar_obra.py`) com a main (8d41215) e com o ramo; números só no material privado.
- Resultado:
  - Flexão das vigas: 176 → 189 grandezas dentro da tolerância (44 → 31 fora); cisalhamento igual.
  - Mesa de cada vão do Estructo (a da grelha) × «BCs» do RELGER: bate (0,257 × 0,26; 0,545 × 0,55; 0,607 × 0,61;
    0,532 × 0,52); V209 com 0,514 contra 0,55/0,61 (regra das abas da grelha, fora deste item).
  - D-1632: o «M[-]Min» do TQS é a T inteira com o W0 da fibra de cima (5 vãos a 0,4–1 %): hipótese mantida.
  - D-1631: o TQS dá a cada ponta de vão a mínima com a T do próprio vão; o apoio passa a usar a MAIOR mesa dos vizinhos
    (`VigaEntrada.mesa_apoio`). Na comparação por ponta de vão, a ponta do vão de mesa menor fica acima do TQS (a barra
    do apoio é uma só e cobre a maior, como a do TQS).
  - Detalhe: as 123 vigas da OBRA-2 saem com o mesmo DXF (textos iguais) na main e no ramo; o aço a menos no positivo e
    a mais na mínima do negativo ficam abaixo das barras mínimas dessas vigas.
- Fica: V141 da Cobertura (capa de 4 cm, TpS 8): a mínima do negativo do TQS fica entre a retangular e a T; o Estructo
  usa a T, a favor da segurança (D-1631).

AGUARDA VALIDAÇÃO: aceite da comparação da seção T com a OBRA-2 (V.13e).
