## 10/12/2026 — OBRA-3 R02, fôrma do Ático (folha 030 = entrega 029)

- Título de viga que não cabe no trecho livre entre pilares (`planta.rotulo_da_viga_cabe`): na plotagem, o nome fica
  e a seção (com o círculo do desnível) vai para o outro lado da viga, sem tocar pilares, títulos de pilares
  (2 mm de papel; 1 mm num vão curto), de lajes, de outras vigas nem seções já postas, e sem sair da estrutura
  (`desenho._secao_da_viga_do_outro_lado`). V403/V404/V408 do Ático como a entrega; melhora V101/V103/V105/V108 da
  014 e V302/V303/V308/V309 da 023.
- Laje pequena com desnível (L401): o círculo vai à direita do nome quando a marca de nível não cabe embaixo
  (`_circulo_da_laje_ao_lado`, `planta.cabe_abaixo_na_laje`).
- Planta encartada sem tabela própria (Cob. Hall na 014) volta sem a tabela ao ser refeita (`planta_folha.trocar_dxf`):
  a caixa crescia 7 m e a folha travava.
- Testes: tests/test_forma_atico_10_12.py. Pendente: ok visual do Rodrigo (muda 014 e 023, já aprovadas).
