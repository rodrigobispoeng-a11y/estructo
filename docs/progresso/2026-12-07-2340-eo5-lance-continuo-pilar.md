## 07/12/2026 — EO.5a Lance contínuo do pilar que atravessa um nível sem travamento

- Item: EO.5a (thread «Unir lances de pilar sem travamento»; decisão do Eng. Rodrigo no cartão do EO.5, 07/12/2026
  19h59 UTC: «Um lance só, no modelo e no desenho»). D-1360 decidida, D-1361 hipótese.
- O que mudou:
  - `estructo/modelo/travamento_pilar.py` (novo, sem Qt): `travado_no_nivel` (viga ou laje da planta encostada no
    contorno do pilar), `grupos_de_trechos` (lances consecutivos separados por nível sem travamento e com a mesma seção
    viram um grupo) e `mapa_de_lances` (id do lance de baixo → id do lance contínuo, o de cima, D-590).
  - Critério `pilares_unir_lances_sem_travamento` (Pilares, Sim por padrão; edifício, planta ou elemento).
  - Dimensionamento (`pilares/dimensionamento.unir_lances_sem_travamento`): no processar e nos esforços que vão ao
    detalhe, os esforços dos lances do grupo viram os do lance contínuo (base do de baixo, topo do de cima, o nível
    solto como estação intermediária); o comprimento e o ℓe = β·ℓ (15.6) vão de um nível travado ao outro.
  - Detalhe de partida (`pilares_do_modelo.lances_do_pilar`): um `LanceArmacao` por grupo, com o nome do nível de cima.
  - Armadura importada do TQS (`tqs/armadura_pilares.armacao_importada`): os níveis do desenho do TQS casam com os
    lances do Estructo na ordem quando o nome do pavimento não fecha (P1 da OBRA-3: piso 3 do desenho = COBERTURA).
- Conferência na OBRA-3 (material privado, privado/OBRA3-EMISSAO/eo5): os 24 pilares que o Estructo junta no 03-HALL são
  os 24 com altura de viga 0 no PILAR\0001.DAT do TQS; P21, P22, P109 e P23, P24 ficam separados nos dois.
- Testes: `tests/test_travamento_pilar.py` (ℓ = 2,25 + 1,00 = 3,25 m, λ = 59,25 e 37,53 à mão; viga, laje ou seção
  diferente mantêm os lances; esforços do lance contínuo; partida; armadura do TQS em ordem). Ajustados os inventários de
  critérios (`test_criterios_por_elemento`, `test_pilar_opcoes`, `test_fatia_pilar_2`) e o teste do pilar inclinado,
  cujo modelo não tem viga no Térreo (junção desligada lá).
- Pendências: D-1361 (muro/cortina/parede como travamento; seção que muda num nível solto); edifício-modelo sem pilar
  nessa situação (nada muda nele).
