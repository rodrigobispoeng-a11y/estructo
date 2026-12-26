## 26/12/2026 — MET.21m, vento em duas águas pela figura da Tabela 7

- NBR 6123:2023, Tabela 7, conferida no PDF da norma: a faixa de barlavento do vento ao longo da cumeeira vai até 2h, h vai até a ponta do beiral e a sucção
  local das terças usa o cpe médio de cada zona. Antes valiam a faixa sem limite, a terça mais baixa e o valor mais nocivo da linha.
- Correção junto: a altura relativa h/b usa b entre as paredes. Antes b tinha os beirais, e o telhado com beiral podia cair numa linha mais branda da tabela.
- Quem muda ao processar de novo, só no edifício metálico com vento na cobertura:
  - duas águas com 1° ou mais: a sucção local das terças, quase sempre menor. Num galpão de 10 × 20 × 5 m, a terça do beiral leva 10 % menos do acréscimo;
  - duas águas ou telhado plano com max(b/3; a/4) acima de 2h: também os pórticos, no vento ao longo da cumeeira, com menos sucção;
  - duas águas ou telhado plano com beiral, quando h/b passa de um lado para o outro de 0,5, 1,5 ou 6: a linha da tabela muda nos pórticos e nas terças, para
    mais ou para menos. Com b sem os beirais, o comum é subir de linha e a sucção aumentar;
  - duas águas com os beirais em cotas diferentes: h passa da mais baixa para a mais alta;
  - duas águas de inclinações diferentes: a sucção local de cada uma pela sua inclinação, que pode subir na mais abatida;
  - arco com flecha abaixo de 1/10 do vão, que usa também o telhado plano: a faixa de barlavento, pelo mesmo limite de 2h.
- Uma água, os outros arcos e as paredes não mudam. O que falta neles virou a MET.21n.
- Testes: `tests/test_vento_duas_aguas_met21m.py`, com as resultantes à mão. Dois oráculos da MET.21e mudaram porque eram os da coluna mais nociva em todo o
  beiral; os novos são os da figura.
- Células vazias da tabela: D-3982. Beirais desiguais ou longos e cumeeira na menor dimensão: D-3983. As duas a favor da segurança.
- Revisão independente: apontou o b com beirais, as águas desiguais e a cumeeira na menor dimensão, corrigidos com teste.
