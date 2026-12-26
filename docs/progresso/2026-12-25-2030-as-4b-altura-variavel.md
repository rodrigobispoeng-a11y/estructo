## 25/12/2026 — AS.4b: perfil I soldado de altura variável

- Série nova «I soldado de altura variável» no lançamento, só como barra (coluna e viga de pórtico entram como barra). Não há tabela: o botão
  «Medidas…» e o painel Propriedades pedem as alturas no início e no fim, a mesa e as espessuras. O nome guarda tudo: `IV 300/600 × 200 × 8 × 12,5`.
  Nenhum campo novo no arquivo.
- Com o perfil encostado na linha (posição do perfil, MET.32), a mesa de fora fica reta e só a de dentro inclina.
- 3D, vistas, perspectiva e pranchas com as mesas inclinadas; a prancha cota a altura das duas pontas. Peso e pintura pela altura média. A mesma peça
  lançada ao contrário dá a mesma marca. IFC com a seção do início e a do fim.
- Pórtico: a barra é partida em pelo menos 8 trechos, com o eixo e o peso próprio acompanhando a altura.
- Verificação pelo Anexo G da NBR 8800:2024 (D-3503). «Otimizar perfis» troca as espessuras e mantém as alturas.
- Corrigido também: a mão-francesa da viga de alma cheia deslocada da linha parava no meio da alma, e não na mesa de baixo.
- Testes: `tests/test_altura_variavel_as4b.py`: flambagem contra a solução fechada, resistências à mão, flecha contra a integral.
- Pendências: ligações deste perfil e as chapas no CNC (D-3504, AS.4e); perfil curvo (AS.4c). Quando o dividir e o unir de barras entrarem na main,
  as alturas das metades precisam ser recalculadas.

VALIDADO por Eng. Rodrigo em 26/12/2026 (visual ok no PR 2470).
