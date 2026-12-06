## 06/12/2026 — PB.7b: reações das lajes da cortina e pilar «Simula cortina» na ponte TQS

Fila da ponte completa e sem perda (T.13), sequência da PB.7. D-1176.

O que mudou:
- `estructo/tqs/ida_muros.py`: `reacoes_das_cortinas` — as reações das lajes que travam a cortina integrada
  (`cortina_portico.forcas_da_cortina`, P.6h7b) por planta, repartidas pelos centros dos pilares da planta como corpo
  rígido (`repartir`, D-685); menos de dois pilares → a resultante na linha de ação; planta repetida → a maior.
- `estructo/tqs/ida.py`: chama a repartição depois dos pilares; o pilar leva «cortina» e «solo».
- `tools/tqs_ponte/montar_no_tqs.py`: cargas concentradas só com FX/FY no caso EMPU (o EMPU liga também só com
  cortina); op `pilar_cortina` (`ColumnDetailing.isCurtain`, `columnExposure`).
- `estructo/tqs/importar_ldf.py`: «CORTINA»/«EMCONTSOL» na linha do pilar → `simula_cortina`, ambiente «Solo».
- `estructo/tqs/atualizar_original.py`: «simula cortina» e contato com o solo do pilar na fusão de três vias.
- `tools/tqs_ponte/rodada_pb7b.py`: preparar/conferir EST-PB7B (CE1 no Piso 2 travada pelo Piso 2 e pelo Piso 1, P15
  cortina). Esperado no caso EMPU: FY −224,66 tf (Piso 1 −287,91, Piso 2 +63,26).
- `tests/test_tqs_ponte_pb7b.py`: 11 testes com oráculo à mão (estática: F/4 por pilar no caso simétrico; força e
  momento conservados no assimétrico, fórmula do corpo rígido no P2).

Pendências: rodada EST-PB7B no TQS (hipóteses 1, 2 e 4 da D-1176); achado da cortina em CAA III; PB.8.
