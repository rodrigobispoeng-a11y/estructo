## 28/11/2026 — Piscina: pendências B6 a B9 da revisão do PS.3b

- **B6:** o fundo com abas sob o aterro tem a face superior em contato com o solo nas abas. A face tem um cobrimento
  só, e vale o maior, o do solo (NBR 6118, tab. 7.2). É a favor da segurança. Isso vale no dimensionamento
  (`dimensionar`), na armação (dobra do U do fundo e `ArmacaoPiscina.cobrimento_sup`) e no desenho.
- **B8:** já resolvido no PS.4b/PS.5f. A memória mostra As,retração por face.
- **B9:**
  - `Parede.fck` já era lido pelo tradutor (o menor fck governa).
  - A escada da piscina, que é carga no fundo (D-819), não vira mais escada lisa no detalhamento
    (`escada_lisa.documentos`).
  - Apagar uma parede, laje, escada ou enchimento tira o id da piscina, no mesmo comando e com desfazer
    (`comandos.apagar`).
- Testes: `tests/test_piscina_b6_cobrimento_abas.py`, com a dobra de 15 cm à mão com abas e 16 cm sem abas.
- B7 (oráculo do cortante pelo caminho do `dimensionar`) fica na lista.

### Ajuste (28/11/2026 16h09 Cuiabá): descrição só no croqui e faixa de distribuição na parede

Pedidos do Eng. Rodrigo: «A descrição do ferro só aparece no croqui»; «E na parede aparece a faixa dos ferros de
distribuição».

- Os cortes da piscina não têm mais texto de ferro (fundo e paredes).
- As horizontais de cada face da parede ganham a faixa de distribuição por fora da face, com a seta aberta e
  «14 N5». É a mesma linha dos corridos do muro (`muro_desenho._linha_de_faixa`).
