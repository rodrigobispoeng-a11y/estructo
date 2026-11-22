## 22/11/2026 — Lajes, fatia 5: laje treliçada do modelador à emissão

Pedido do Eng. Rodrigo (fila de lajes): depois da maciça, a treliçada até a prancha emitida.

## O que mudou
- `estructo/lajes/trelicada.py`: treliça pela designação TR (NBR 14862), escolha pela altura do enchimento, seção T da
  vigota (14.6.2.2), flexão e mínima pelo motor de vigas, adicional (1 ou 2 barras, 10φ além das pontas), cortante
  VRd1 (19.4.1), tipos VT1A/VT1B pelo agrupamento %M1/%M2 do TQS, vigotas entre as fileiras de blocos, negativos na
  capa pela nervura (D-445 a D-448).
- `lajes.processamento`: a treliçada entra na cadeia; continuidade entre treliçadas; `painel._vizinha` por tipo.
- `lajes.memoria`: memória da treliçada (seção, treliça, cada tipo, cortante, negativos).
- `aplicacoes/trelicada_desenho.py`: planta de montagem e tabelas de vigotas e de enchimentos (D-449); a planta
  negativa é a da maciça.
- Critérios `lajes_trelicas` e `lajes_trelicada_bitolas_adicional`.

## Testes
`tests/test_fatia_laje_trelicada.py` (10): designação e escolha da treliça, bf, flexão da T e cortante à mão,
adicional, negativo na nervura, vigota contra q·i·l²/8 na grelha, vigotas entre blocos, agrupamento, processamento de
duas treliçadas contínuas. `test_janela_criterios` (181).

## Pendências
- Validação visual do Eng. Rodrigo; prancha/DXF de treliçada do escritório (D-449).
- Títulos de vigas e pilares que encostam nas vigotas da borda (deslizar o título, como nas plantas de armação).
- Grelha seguindo a posição real dos blocos (D-447, item 1); treliçada bidirecional (S.5b); armadura de distribuição.
