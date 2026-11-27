"""Motor de cálculo do MuroCalc (mesmo autor; `/home/user/murocalc`, commit c4b71cf de 14/11/2026), copiado para o
Estructo (P.6c8a; PLANEJAMENTO, seção 9: o reaproveitamento é de motores de cálculo e testes):

- `secao`, `empuxo`, `estabilidade` e `unidades`: cópias do app, só com os imports trocados para este pacote; os
  ramos de contrafortes e de fundação em estacas, que o modelo de muro do Estructo não tem, recusam o trecho
  (ValueError) em vez de importar os módulos do app que ficaram fora;
- `trecho`: os construtores do trecho (o `dict` que o motor lê) de `murocalc/project.py`, só o muro em L com
  fundação direta, e `validar_trecho` com as regras do `project.validate` que o motor pressupõe.

P.6c8b trouxe `esforcos`, `dimensionamento`, `ancoragem`, `armadura`, `predimensionamento` e `armadura_auto_muro`,
também só com os imports trocados, salvo: o `predimensionamento` ganhou `bitolas_permitidas` (as bitolas do escritório
restringem as candidatas) e usa `trecho.validar_trecho`; o `armadura_auto_muro` só importa o bloco sobre estacas com
estacas.

P.6c10 (17/11/2026) trouxe `estacas` (binário das estacas, item 6.2a do app) e `bloco_estacas` (bloco corrido sobre
as duas linhas, itens 6.2b e 8.67), do mesmo commit, só com os imports trocados; `trecho.validar_trecho` passou a
aceitar a fundação em estacas com as duas normalizações que o motor pressupõe (eixos derivados, D-148, e o estribo do
bloco padrão, D-193). Os testes de estacas e do bloco vieram junto (`tests/test_muro_motor_estacas*.py`,
`..._bloco_estacas.py`, `..._cortante_bloco_d218.py`), sem os do detalhamento, da memória e do DXF do app.

Diferenças conhecidas em relação ao app (revisão do P.6c8a):
- os ramos de CORTINA em `secao` (troca de tipologia e camadas da cortina, D-64, D-109, D-111 e D-162 do MuroCalc)
  ficam mortos: o Estructo não lança cortina por este caminho (a cortina de estacas é outro elemento);
- `validar_trecho` só recusa: não normaliza o trecho como o `project.validate` do app (que completa e corrige campos);
  o adaptador `fundacoes.muros.estabilidade` monta o trecho já completo a partir do `new_segment`.

Os testes do app vieram junto (`tests/test_muro_motor_*.py`, oráculos de livro e à mão do MuroCalc, intactos), menos
os de estacas, da memória em PDF e da estabilidade global (texto da memória do app). Antes da cópia: varridos chaves,
URLs privadas e dados de clientes (só referências de livro e apostilas públicas nos comentários).
Atualizar a cópia: só com o motor do app já validado lá, trazendo os testes dele junto.
"""
