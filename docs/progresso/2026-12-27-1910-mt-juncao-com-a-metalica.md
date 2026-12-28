## 27/12/2026 — MT.1: junção com os grupos 1 e 2 da metálica

- A leitura do que o comando tocou passa a servir à peça curva, à chapa dobrada, chanfrada, com furo oblongo ou escareado, à barra chata e à grade.
- O furo da chapa depende agora do que o parafuso aperta: a barra, a chapa ou o parafuso que muda relê também as chapas em volta desses parafusos.
- A peça vizinha que muda sem alterar a pega nem o furo não refaz mais o sólido do parafuso e da chapa.
- Perfis do catálogo que mudam esvaziam os guardados e fazem a leitura inteira.
- Conferido contra a main num galpão de 812 barras: os sólidos em 28 comandos sorteados (com dobra, bisel, oblongo, escareado e peça curva) e as 2.011
  ligações geradas em 10 estados são iguais. Gerar as 2.011 em lote, na nuvem: 3,0 a 3,4 s na main, 1,8 a 2,5 s aqui.
- Teste ajustado: em `test_edicao_direta_iu_tm3.py`, o substituto de `_pintar_fundo` aceita o pintor que a função agora recebe; o que ele confere não mudou.
- Segunda junção, com a escada em L e em U e o piso metálico. A chapa vista de frente mostra os recortes dela, também na leitura do que o comando tocou, e a
  grade segue sem furo. Num mezanino com piso xadrez, em grade e com requadro, tira curvada, guarda-corpo e escada em U, 32 comandos: os sólidos são os da main,
  e o contorno das peças nas vistas também; as arestas diferem no máximo no arredondamento de 0,01 mm.
- Os furos sem parafuso, o diâmetro de furo escolhido e o grupo que fura só algumas peças também entram na leitura do que o comando tocou: 64 comandos no
  mesmo mezanino, com os sólidos da main.
- Quarta junção, com o degrau de madeira, a viga inclinada recortada no esquadro e o perfil curvo no Tekla: 60 comandos no mezanino e 23 no galpão, com os
  sólidos da main.
