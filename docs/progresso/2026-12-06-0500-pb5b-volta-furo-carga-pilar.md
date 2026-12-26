## 06/12/2026 — PB.5b: furo de viga na volta, carga cortada no pilar, pilar inclinado

Rodada PB.5 no TQS V26 (EST-PB5, EST-PB5-INC) e diagnóstico pela API:
- A carga linear de 2 a 8 m da V2 voltou em 200–485 e 515–800 cm: o TQS tira o pedaço sobre o P12. A volta junta
  os pedaços do mesmo caso e valor separados só por um pilar da planta (`_apoios_na_viga`).
- O P8 inclinado: as seções criadas por `ColumnCreateSection` vêm com inserção pelo canto; o TQS leu o ponto como
  canto, o pilar andou meia seção e o FXEXTME parou na Cobertura. A montagem põe a inserção pelo centro em cada seção.
- Furo de viga: não está no LDF. `ler_do_tqs.py` (e a montagem, no volta.json) lê os furos do modelo; a volta os
  prende à viga pelo ponto e os compara pela fusão de três vias (D-1173). F2 no cruzamento V5×V9 não foi criado:
  a montagem avisa e a rodada passou o F2 para 6,5 m.
- `janelas.py`: em segundo plano o comando perdia a saída; agora ela vem por um tubo.

Testes: `tests/test_tqs_atualizar_pb5.py` (+7). Pendente: rodada da PB.5b; PB.5c volta do pilar inclinado.
