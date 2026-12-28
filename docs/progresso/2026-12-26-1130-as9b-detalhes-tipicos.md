## 26/12/2026 — AS.9b Detalhes típicos do telhamento pelo manual

- O Eng. Rodrigo pediu ajuste na prancha e mandou o manual «Desenho de Estruturas Metálicas» (SENAI, 1979), para completar o projeto de exemplo.
- «Detalhes do telhamento» ganha a disposição das telhas (a água ou a parede inteira em corte, com terças, balanços, comprimentos, recobrimentos e inclinação), a
  seção da telha com as larguras útil e total e o recobrimento lateral com a costura.
- Os cortes passam a 1:5, com os parafusos no apoio e nos arremates, as interrupções e as cotas da emenda. O pé e o topo da parede vão até a longarina.
- A folha avisa quando a telha passa mais de 300 mm da última terça e quando acaba em cima da terça da cumeeira, sem lugar para o parafuso.
- Código novo em `estructo/aplicacoes/metalica_telha_detalhes.py`. Convenções e fontes na D-3587. Nenhum cálculo mudou.
- Testes: `tests/test_prancha_telhamento_as9b.py`. Capturas: `docs/capturas/AS.9b-*.png`.

Pendências: calha, condutor e pingadeira (manual, parte 2, p. 73 a 81); duas terças junto à cumeeira na macro das terças; suporte da terça e da longarina nos cortes.
Pendência fina: na ombreira, quando a aba de 150 mal alcança a onda alta, o corte sai sem o parafuso de costura; falta a nota.
