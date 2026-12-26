## 22/11/2026 — Lajes, fatia 5: treliçada no padrão das pranchas 015 e 016 do escritório

Pedido do Eng. Rodrigo (10h08, Cuiabá): detalhamento idêntico às pranchas 015 (positiva) e 016 (negativa) de laje
treliçada do escritório; vigotas em linha dupla ou tripla = justapostas do modelador (10h14).

O que mudou:
- `estructo/aplicacoes/trelicada_desenho.py` reescrito com as medidas tiradas dos DXFs das pranchas: planta «Armadura
  positiva» (vigota entre faces, apoio em 4 linhas dentro da viga, tipo em cada vigota), «Projeto de fabricação de
  vigotas treliçadas», «Relação de blocos de enchimento» e «Estimativa de consumo de blocos», «Tabela de Vigotas
  Treliçadas» no formato da 016, tabela de aço das vigotas e resumo (pelo `tabela_aco`), detalhe e resumo da tela
  soldada. Ordem na folha: as da 015, a negativa, as da 016.
- `lajes/trelicada.py`: DE = DD = 10φ arredondado ao cm e C = Ltot + 2·10φ (oráculo: tabela da 016); aço da adicional
  (φ5 60B); kg/m da treliça (TR12645 pela 016, demais pelos fios, D-449); vigotas justapostas lado a lado (D-447).
- Critério novo `lajes_trelicada_tela` (Q61 padrão, D-448). `tabela_aco.linhas_resumo` aceita a treliça (sem bitola).
- `laje_desenho._deslocar_titulos_das_vigas` evita também os tipos das vigotas.
- Testes do item (oráculos das pranchas e cálculo à mão): `tests/test_fatia_laje_trelicada.py` (16).

Pendências: kg/m do catálogo das treliças além da TR12645; bloco cortado junto da viga em vez de vigota (regra de
13/11 mantida, D-449 item 6); marcas do corte A da tela sem preenchimento.
