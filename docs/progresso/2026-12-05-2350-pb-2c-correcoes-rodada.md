## 05/12/2026 — PB.2c: correções da rodada PB.2b no TQS

Fila da ponte completa e sem perda (T.13). Rodada PB.2b no TQS V26.8 (notebook, edifício de teste `--sem-perda`):
VA1 numerada passou no FXEXTME; bloco de 3 estacas em triângulo saiu certo no formato 1 (D-1117 confirmada); a
vigia fechou as duas caixas do FCARPIL/PESPLER em menos de 1 s e o lote foi até o fim (as caixas vêm de programas
que faltam na instalação do TQS; não param o processamento).

O que mudou:
- `estructo_ui/comandos_modelador.py`: «Enviar ao TQS» copia para a pasta da ida o `montar_no_tqs.py` e os módulos
  que ele importa (`janelas.py`, `ler_do_tqs.py`; `ARQUIVOS_DA_PONTE`). Na rodada, sem eles a montagem quebrava e
  a volta não era gravada.
- `tools/tqs_ponte/montar_no_tqs.py`: numa pasta de ida antiga, sem o `janelas.py`, monta sem a vigia e avisa.
- `tools/tqs_ponte/ler_do_tqs.py`: casos adicionais pela lista do TQS e pelos prefixos «EST<k>» que a ponte cria
  (`prefixos_adicionais`); na rodada a lista veio vazia e os EST5/EST6 não voltaram. Docstring sem escape inválido.
- D-1116, D-1117, D-1118 com os resultados da rodada.
- Testes: `tests/test_tqs_ponte_pb2c.py`; lista de arquivos da ida em `tests/test_tqs_ida.py`.

Pendências: PB.2d, FXEXTME da Fundação para com um só tipo de fundação (só sapatas + VA1, ou só blocos); ler o
ERROS.TXT dessas variantes na próxima rodada.
