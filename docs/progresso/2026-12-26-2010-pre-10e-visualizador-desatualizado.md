## 26/12/2026 — PRE.10e: o visualizador de esforços avisa que o resultado ficou desatualizado

- O botão das etapas (PRE.10d) vale para todos os modelos da lista: pórtico espacial, com a fundação, etapas e grelhas. Ele aparece quando muda o que a análise lê
  (`chave_do_portico`); desfeita a mudança, some. A etapa de montagem alterada só desatualiza os modelos das etapas. A parede indicada nas flechas não desatualiza nada.
- Recalcular mantém a combinação e refaz as flechas, as tensões no solo e os recalques que estiverem na tela. Escolher na lista um modelo guardado de antes da mudança
  também o recalcula: pórtico e grelha não ficam de modelos diferentes. Se o cálculo falha, a tela, a lista e o aviso ficam como estavam.
- Achados da revisão, corrigidos com teste: flechas, tensões ou recalques ligados sobre esforços velhos ficavam na tela depois de desfazer (agora os esforços se recalculam
  antes); o modelo guardado voltava sobre as peças e os nomes de outra versão; a parede indicada e desfeita acendia o aviso; sem sapatas, o botão das tensões ficava preso.
- Segunda revisão: «Piso inicial» e «Piso final» se refazem ao recalcular (os pisos novos ficavam sem diagrama), a mensagem de erro sai quando o cálculo dá certo e
  a grelha que falha nunca troca a lista.
- Custo: o conteúdo só é conferido quando os comandos param por uma volta do relógio e, se levar mais de 50 ms, só com o visualizador em uso. 15 ms num edifício de 8 × 6 vãos;
  não medido na OBRA-7.
- Testes em `tests/test_visualizador_desatualizado_pre10e.py`: recalculado = janela aberta de novo sobre o modelo mudado. Capturas e GIF no PR, pelo `tools/bench/capturar_pre10e.py`.
