## 22/12/2026 — VI.11e3e1: nervurada unidirecional na ponte com o TQS e modelo de validação

- `ida._nervura`: a peça inteira da fôrma unidirecional leva o comprimento do bloco (antes ia com largura zero).
- `montar_no_tqs._formas`: numa direção só, o tamanho vai em cada fôrma, como na treliçada.
- `ida._vazios_fora_dos_pilares`: na fôrma a 90° as medidas do vazio são giradas; antes a fileira junto da viga saía à toa.
- Modelo EST-OP-LAJES-UNI (`python -m tools.obra_padrao_lajes_tqs --uni`): Piso 1 com seis lajes unidirecionais, nervuras
  alternando em x e em y, 56 peças em cada laje, nenhuma perdida na ida.
- Testes com conta à mão em `tests/test_tqs_montar.py`; testes `test_tqs_*` e da obra-padrão passaram.

**Pendências:** a ponte ainda não rodou no TQS com esta fôrma (e2). O FABNER.DAT de fábrica não tem fôrma unidirecional: a
genérica bidirecional leva a inércia tabelada dela, a conferir na rodada. O Estructo ainda não dimensiona a laje
nervurada unidirecional (e3).
