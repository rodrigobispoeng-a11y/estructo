## 29/12/2026 — AS.9z2: fechamento por retângulo ou poligonal, no plano de trabalho

Pedido do Eng. Rodrigo de 29/12/2026: inserir o fechamento por um retângulo ou poligonal fechada, contido no plano de trabalho.

- No painel do fechamento, a forma: «Retangular» (dois cantos) ou «Poligonal» (vértices, Enter ou clique no primeiro fecha). «Marcar de novo» refaz a parede que já existe, com os mesmos
  valores.
- As longarinas, montantes e correntes seguem o contorno: degrau, borda inclinada e pé mais alto. A telha e o vento também (D-4133).
- «Afastar do pilar»: da face do pilar à longarina. A parede marcada num plano fora do eixo dos pilares recebe esse valor do próprio plano.
- A vista de trabalho mostra a longarina no plano em que o perfil está, e não só no da linha de cálculo.

Testes: `tests/test_contorno_da_parede_as9z2.py`, com áreas, encontros na borda inclinada, peso e faixas de vento à mão. Capturas e GIF: `tools/bench/capturar_as9z2.py`.

Revisão: duas correções, com teste (o vento nas longarinas a mais de 25 cm do pilar; a parede marcada a poucos centímetros do eixo).

Pendente: a abertura num comando só e os arremates escolhendo as telhas.
