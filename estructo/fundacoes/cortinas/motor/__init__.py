"""Motor de cálculo da cortina de estacas do MuroCalc (mesmo autor; `rodrigobispoeng-a11y/murocalc`, commit c02aea7 de
14/11/2026), copiado para o Estructo (P.6h2; PLANEJAMENTO, seção 9: o reaproveitamento é de motores de cálculo e
testes; lição 6 do HANDOFF: nunca recalcular à mão o que o app já faz).

Cópia fiel do pacote `murocalc/` no fecho de imports de `cortina.verificacao`, `cortina.detalhamento`,
`cortina.quantitativo`, `cortina.armadura_auto` e `cortina.entradas`, só com os imports trocados (`murocalc` →
`estructo.fundacoes.cortinas.motor`); nenhuma fórmula, padrão ou critério foi mudado. Ficaram fora a interface
Streamlit, a memória em PDF, o IFC e o DXF do app (o desenho no Estructo é o `aplicacoes/cortina_desenho`, no padrão
de detalhe do app, D-124 do MuroCalc). O `project.py` vem inteiro porque o motor lê o trecho no formato dele
(`new_project`/`new_cortina`/`validate`).

Por que uma cópia separada da de `fundacoes/muros/motor` (commit c4b71cf): aquela cópia mutilou os ramos de cortina
(ver o docstring dela) e é de outro commit; juntar as duas é trabalho de otimização registrado no PROGRESSO (D-600).
Os testes do app vieram junto (`tests/test_cortina_motor_*.py`, oráculos de livro e à mão do MuroCalc, intactos),
menos os de interface (AppTest), os do IFC/3D/PDF/DXF e três desatualizados no próprio app (listados no PROGRESSO).
Antes da cópia: varridos chaves, URLs privadas e dados de clientes.
Atualizar a cópia: só com o motor do app já validado lá, trazendo os testes dele junto.
"""

__version__ = "1.2.0"   # versão do MuroCalc de origem
