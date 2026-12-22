## 16/12/2026 — IU.F128: textos da planta com caixa e caneta prontas

Frente do modelador (metas avançadas: comando ≤ 50 ms com a trava depois). Base na main (pós #1727), LAZER da OBRA-7,
n = 20: «depois» mover viga 54, apagar 49, grip 42, mover pilar 45 ms; totais já na meta.

**Pintura da 2ª etapa medida** (`medir_modelador` TEXTOS=1 PORTIPO=1, novos): região 835×391 px em ~30 retângulos,
42–51 ms. Textos Romans ~9 ms (181 textos, todos de 1 px na planta), caixas Python dos textos ~4 ms (1.179 chamadas de
`boundingRect`), fundo e grade ~5 ms, caixas das figuras ~2,5 ms; o resto é C++ (cubetas: ~2.600 `_ItemFigura` e
~2.500 linhas de cubeta na região). O índice da cena custa só 2–4 ms. A 1ª pintura custa o mesmo que repintar a região.

**O que mudou:** `TextoCad` guarda a caixa (`_caixa_pronta`, apagada em `setText`/`setFont`; a conta antiga ficou em
`_caixa_conferida`) e a caneta dos traços (`_caneta_pronta`, conferida pela identidade dos traços e da espessura,
apagada em `setBrush`). Caixa 1,88 → 0,54 µs por chamada; pintura 24,1 → 17,6 µs por texto. CPU do paintEvent da
planta inteira da OBRA-7 (A/B com cópia da main): 65,9/46,3 → 51,6/40,0 ms; arrasto 28,8/20,9 → 18,1/18,9 ms. As séries
de comandos ficaram dentro do ruído da nuvem (±15–30 %). Roteiro novo: `tools/bench/pintura_planta.py`.

**Prova:** `tests/test_texto_pronto_iu_f128.py` (caixa = conta de antes, cópia devolvida, apagada nas trocas; imagem
igual à de um texto novo depois de trocar pincel, texto, fonte, espessura ou centrar). Mutação: sem apagar a caneta no
`setBrush`, o caso «pincel» falha.

**Largados (com dados, não repetir):**
- Pintar a caixa da região em vez dos retângulos: mais lento (mover pilar 17 → 28 ms; a área conta mais).
- Guardar na cena os itens iguais aos da figura refeita: correto, sem ganho. O que é grande muda de verdade (hachura da
  laje ajustada, vigas longas); os iguais são títulos e apoios pequenos; o estilo da seleção troca caneta e pincel
  depois do desenho; a comparação custa 4–8 ms na volta do desenho. A sonda REFEITOS=1 compara só a assinatura grossa
  e superestima os iguais (72 «iguais», ~25 de fato).
- Intervalo de 16 ms entre as voltas da 2ª etapa e a pintura: sem diferença fora do ruído.

Pendências (fila): vizinhos com o 3D à vista ~19 ms (24 mil prismas), refs do snap no 1º movimento 8–16 ms, custo C++
das cubetas na pintura (milhares de itens), grade em lote de linhas.
