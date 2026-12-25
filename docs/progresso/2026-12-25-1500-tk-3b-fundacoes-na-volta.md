## 25/12/2026 — TK.3b: fundações na volta do Tekla

**O que mudou**
- «Importar do Tekla» traz sapatas retas e chanfradas, blocos e estacas, com os pilares que nascem neles e o concreto das fundações. Vale também para as
  feitas no Tekla.

**Oráculo** (`tests/test_tekla_fundacoes.py`): as oito sapatas e os três blocos do edifício-exemplo, enviados e lidos de volta, com e sem a identificação.

**Pendências**
- D-3213: altura da borda pelo volume; embutimento de 5 cm quando a peça não diz; divisa volta como isolada.
- «Atualizar pelo Tekla» ainda não compara as fundações (TK.3d).
