## 26/12/2026 — MET.32b: encostar também a viga metálica do pavimento

**O que mudou**
- «Encostar noutra peça», na janela «Posição do perfil», aceita a viga de aço do pavimento, sozinha ou junto com barras. O apoio é qualquer peça de aço: viga, pilar, barra ou chapa.
- Em cima e embaixo mudam o rebaixo da viga; à direita e à esquerda, o alinhamento e a excentricidade. A linha lançada não muda.
- Vale para a viga inclinada, a de eixo quebrado e a do pavimento que se repete (D-3391).
- O comando da IA `encostar_perfis` aceita as mesmas peças.

**Testes:** `tests/test_posicao_perfis_met32.py` e `tests/test_janela_posicao_perfis_met32.py`, com as faces calculadas à mão (viga em cima de outra: de 4,00 a 4,246 m; rampa 3-4-5
medida na normal; sobre apoio perpendicular e a 45°, nos dois sentidos de lançamento; carga dos pilares igual com a viga em cima e no nível).

**Revisão:** as duas primeiras rodadas acharam a viga inclinada fora do lugar sobre apoio oblíquo ou quase paralelo; o contato passou a sair do corte do apoio pelo
plano a prumo da viga. A repetição com só uma ponta em desnível próprio é recusada, também em «Posição», porque mudaria de inclinação.

**Pendências:** Suporte de terça no lugar do encosto é da MET.22b e da MET.9m.

VALIDADO por Eng. Rodrigo em 26/12/2026: aprovado como nas capturas (cartão, 09h49 de Cuiabá).
