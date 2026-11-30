## 27/11/2026 23h45 — Ponte TQS: decisões D-655, D-658 e D-680 aplicadas

- Item: decisões do Eng. Rodrigo por cartão (27/11, regra nova: toda dúvida vai num cartão com a recomendação).
- D-655 item 3, «cobrar também os momentos»: `comparar_pilares` passa a cobrar os momentos do caso 1 (item 8), o par
  de cada lance pelo valor (maior com maior), piso físico = 1 % do maior |M| do edifício no TQS; `NormalLance` e
  `LanceEstructo` ganham `m_maior`/`m_menor` (|Mx|, |My| globais nas pontas, verticais característicos).
- D-658, «vento desligado, modelo IV»: o script de montagem da V26 força `PORTICO_HORVER` e zero casos de vento
  antes de salvar o edifício (`--manter-criterios` desliga).
- D-680, «cobrar posição absoluta»: a conferência da montagem não desconta mais a translação comum; só avisa.
- Testes: `tests/test_tqs_resultados_pilares.py` (+1 com oráculo à mão, + simetria no pórtico da fatia),
  `tests/test_tqs_montar.py` (D-658), `tests/test_tqs_conferir_ida.py` (posição absoluta).
