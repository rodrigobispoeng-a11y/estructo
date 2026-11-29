## 29/11/2026 — T.11f: «Trazer do TQS» aceita o processamento feito à mão no TQS

- Na 1ª rodada na V26, o .bat gravou `processado: false` porque o processamento parou nos cruzamentos. O Eng. Rodrigo
  definiu os cruzamentos e processou no próprio TQS, mas o «Trazer do TQS» só olhava a marca do json e parava em
  «montado sem processar».
- Agora o «Trazer do TQS» também considera processado o edifício que tem algum .LDF de planta mais novo que o
  tqs_edificio.json, desde que não haja ERROS.TXT na raiz depois do último LDF (`conferir_ida.processado_no_tqs`).
- Teste: `tests/test_tqs_conferir_ida.py::test_processado_no_tqs_depois_da_montagem`, com oráculo pelas datas dos
  arquivos.
- D-991 (cartão do Eng. Rodrigo, 29/11/2026 00h38): no cruzamento em X sem apoio escolhido, a viga mais alta recebe
  a mais baixa (empate: maior b·h³; vigas iguais ficam pendentes), para o ciclo automático rodar sem parar no TQS.
  Testes em `tests/test_tqs_montar.py`.
