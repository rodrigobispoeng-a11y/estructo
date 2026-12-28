## 26/12/2026 — MET.21n, vento em uma água e nas paredes pelas figuras das Tabelas 8 e 6

- Uma água (NBR 6123:2023, Tabela 8): a sucção local das terças usa o cpe médio de cada zona, com o beiral alto e o baixo separados. Antes valia −2,0 em toda
  a borda. h vai até a ponta do beiral baixo.
- Paredes (Tabela 6): a faixa de maior sucção das paredes laterais vai até 2h, nas duas direções do vento. Antes não tinha limite.
- Correção junto, nas paredes: h ia só até o último piso. Com o telhado acima dele, vai até o beiral, como manda a nota 1 da tabela.
- Correção junto, na uma água abaixo de 5°: a nota 2 manda usar a Tabela 7 em 0°, que com h/b acima de 0,5 é mais nociva que a linha de 5° a sotavento.
- Correção junto, no arco com flecha abaixo de 1/10 do vão (apontada pela thread da ferramenta de vento): o telhado plano da Tabela 7 era lido com h/ℓ2, ou com
  os beirais em b. Agora usa o menor lado entre paredes.
- Quem muda ao processar de novo, só no edifício metálico:
  - uma água com vento na cobertura: as terças dos beirais, com menos sucção local a partir da distância b do oitão ou com inclinação acima de
    10°. Com menos de 5° e h/b acima de 0,5, também os pórticos, com até 0,1 a mais de sucção a sotavento (0,2 com h/b acima de 1,5);
  - uma água com beiral e altura perto de duas vezes a largura: h/b agora usa a largura entre paredes e pode sair da tabela. O telhado fica sem vento, com
    aviso;
  - vento nas paredes, com max(b/3; a/4) ou b/2 acima de 2h: os pilares e as longarinas das paredes laterais, com menos sucção;
  - vento nas paredes, com o telhado acima do último piso: pilares e longarinas, em geral com mais sucção.
  - arco com flecha abaixo de 1/10 do vão, mais curto que o vão ou com beirais: terças e pórticos, com mais sucção quando h/b passa de 0,5 ou 1,5.
- Duas águas e os outros arcos não mudam. O texto da linha «Só as terças» ficou por zona também nas duas águas.
- Revisão independente: apontou o h curto das paredes e a uma água abaixo de 5°, corrigidos com teste.
- Testes: `tests/test_vento_uma_agua_met21n.py`.
