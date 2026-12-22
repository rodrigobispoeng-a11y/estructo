## 10/12/2026 — M1 (resto): a cortina usa os módulos do motor do muro

Revisão do código, sobra M1. Depois de unidades, armadura e empuxo, mais sete módulos da cópia da cortina viram o
módulo do muro por troca em `sys.modules` (mesmo objeto, `monkeypatch` vale nos dois caminhos): `secao`, `estacas`,
`bloco_estacas`, `ancoragem`, `esforcos`, `estabilidade` e `dimensionamento` (cerca de 5,6 mil linhas a menos).

- A cópia do muro era a da cortina mais as peças no topo (P.6c9c) e os esforços externos (P.6c9b), que não agem sem
  esses dados. Voltaram para ela os ramos que tinha cortado: o peso dos contrafortes na estabilidade e na armadura
  (`cortinas.motor.contrafortes`, só a cortina os tem) e a troca de tipologia para cortina em `secao`
  (`cortinas.motor.project` e `cortina.predimensionamento`).
- Medido: impressão digital do motor da cortina antes e depois (exemplos L-INT, L-EXT e cortina; quantitativo,
  detalhamento, estabilidade, tensões, esforços, dimensionamento; muro com contrafortes; muro em estacas; troca para
  cortina). Tudo igual caractere por caractere, menos uma chave nova e informativa, `natureza`, nos dados da base
  devolvidos por `esforcos_trecho` (os valores são os mesmos).
- `tests/test_motor_cortina_usa_muro_m1.py` confere os dez módulos e o ramo dos contrafortes.

Ficam como cópia própria da cortina: `project`, `contrafortes`, `detalhamento`, `quantitativo` e o resto do pacote,
que o muro não tem.
