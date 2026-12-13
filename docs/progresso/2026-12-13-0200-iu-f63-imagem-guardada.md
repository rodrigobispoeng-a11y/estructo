## 13/12/2026 — IU.F63 (M1a): imagem guardada da planta e camada transitória

Frente «Modelador sem travar» (meta do Eng. Rodrigo: mover viga/pilar/laje e trocar de pavimento abaixo de 100 ms).
Item M1a do 2º diagnóstico de desempenho (RANKING-DESEMPENHO-2026-12-12), com as regras de aceite do plano diretor
(séries repetidas com P50/P95 até o quadro na tela, todos os pavimentos, nenhuma imagem velha depois de edição,
desfazer, estilo, zoom, DPI ou redimensionar). Empilhado no IU.F62 (M2b, cena por pavimento).

## O que mudou

- `estructo_ui/desenho2d/imagem_guardada.py` (novo, mistura `ImagemGuardada` do `_Canvas` da planta):
  - o viewport passa a `MinimalViewportUpdate` e o quadro pintado fica guardado numa imagem, copiada da tela da janela
    (`backingStore().paintDevice()`) depois do `QGraphicsView.paintEvent` só da região que falta. O caminho do Qt é
    mantido de propósito: as regiões pintadas que ele guarda para a atualização parcial só andam dentro do próprio
    `paintEvent` (pintar por `render` deixava a tela velha);
  - região válida da imagem: qualquer mudança da cena principal (vigiada pelo evento de chamada adiada que a cena
    posta ao mudar) repinta a região pedida inteira; tamanho, DPI, zoom, rotação, cena e fundo (cor, grade, plotagem,
    eixos: `chave_do_fundo` da vista) zeram a imagem;
  - camada transitória (`CamadaTransitoria`, cena sem vista): marcador do snap, elástico, linha de erro, prévias
    (inclusive a da IA), caixa de seleção e leitura. Pintada por cima da imagem a cada quadro; mexer nela só pede a
    região do item (antes e depois). Itens de tamanho fixo na tela (textos, marcador) avisam pelas classes
    `ItemCaminhoCamada`, `ItemRetanguloCamada` e `ItemTextoCamada`, porque o sinal `changed` do Qt não os vê;
  - pan por passo inteiro de pixel: a imagem é deslocada e só as faixas expostas são pintadas; 250 ms depois do último
    passo, um quadro inteiro (o Qt recorta a linha antes de tracejar: a fase do tracejado muda com a rolagem);
  - se a tela da janela não for uma imagem (plataforma sem backing store em memória), a imagem guardada se desliga
    sozinha e a planta volta ao caminho de sempre.
- `estructo_ui/planta/vista.py`: os itens acima vão para a camada; `chave_do_fundo()`. `desenho.py`: `_itens_fixos()`
  ficou só com brilho e grips (os da camada nunca trocam de cena com a cena por pavimento).
- `estructo_ui/desenho2d/vista.py`: `arrastar` não pede mais o viewport inteiro com a imagem ligada (o Qt rola e pede
  só as faixas); a grade desenha uma linha a mais de cada lado.
- Testes: `tests/test_imagem_guardada_m1a.py` (a tela igual ao quadro pintado do zero SEM a imagem em 25 passos: mouse,
  brilho, seleção, Esc, caixa, Mover, comando e desfazer, zoom, pan, redimensionar, grade, troca de pavimento; mexer
  só na camada não repinta a cena; dois pixels por ponto). Conferido que o teste falha com a imagem velha de propósito
  (48.840 pixels velhos). `tests/test_cena_por_pavimento_m2b.py`: a caixa de seleção mora na camada.

## Medidas (OBRA-7, janela real no xvfb, só planta, 14 pavimentos, mesma base com e sem o IU.F63)

Roteiro `privado/DESEMPENHO/m1a/bench.py` (séries de 20–30 gestos por pavimento, do gesto ao quadro pintado);
`velha.py` confere a tela contra o quadro do zero em 26 situações: 0 pixels velhos.

| Gesto (por movimento ou passo) | Antes P50 (faixa) / P95 pior | Depois P50 (faixa) / P95 pior |
|---|---|---|
| Arrastar caixa de seleção | 0,1–59,3 / 61,8 ms | 0,0–0,5 / 1,1 ms |
| Arrastar caixa grande | 10,1–58,4 / 59,7 | 1,3–2,0 / 3,2 |
| Mover as vigas do pavimento (prévia) | 17,4–82,2 / 153,1 | 6,9–21,4 / 30,9 |
| Prévia do pilar | 7,9–29,5 / 89,7 | 5,4–10,4 / 21,6 |
| Prévia da viga | 0,1–74,0 / 129,9 | 0,1–13,6 / 23,2 |
| Pan | 7,6–52,5 / 61,3 | 8,7–23,1 / 24,0 |
| Passar o mouse | 0,3–16,5 / 109,8 | 0,4–15,9 / 82,3 |
| Selecionar pilar + Esc | 6,5–262 / 961 | 6,5–167 / 372 |
| Selecionar viga + Esc | 30–244 / 1.019 | 13–147 / 826 |
| Zoom | 7,1–58,1 / 60,1 | 11,3–58,7 / 62,4 |
| Quadro inteiro | 9,3–59,0 / 61,0 | 10,5–57,8 / 59,1 |

- Selecionar: a pintura caiu (P50 ≤ 15 ms), o resto é o trabalho da seleção (propriedades, 3D): M7.
- Zoom e quadro inteiro continuam ~60 ms no pavimento mais cheio: pintar tudo de novo é o M1c (placa de vídeo).

## Pendências

- Windows: a tela da janela no Windows também é uma imagem em memória (raster), mas não foi medida aqui; medir no
  notebook do Rodrigo (se não for, a imagem se desliga sozinha, sem erro).
- Zoom com a imagem escalada enquanto o quadro novo não sai (só com o M1c ou com pintura em segundo plano).
