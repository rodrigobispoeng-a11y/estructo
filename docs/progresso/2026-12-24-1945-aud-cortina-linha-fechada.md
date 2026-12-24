## 24/12/2026 — AUD: cortina com linha fechada, ponto repetido e areia fofa saía sem cálculo

**O que mudou** (leitura a fundo de `cortinas/motor/project`, `detalhamento`, `referencia_planta`, `validacao_planta`, `sondagem_projeto`)
- Cortina fechada (contorno do subsolo) ia ao motor como linha aberta e era recusada («os trechos se cruzam ou se tocam»): ficava sem ficha, armadura
  e prancha. Agora vai como fechada, e a estaca do fechamento conta uma vez na planta e no 3D.
- Ponto repetido na linha dava «Número de trechos incoerente». Agora o trecho nulo é ignorado, como no resto do modelo.
- Furo com areia fofa (φ' da correlação menor que o δ do empuxo; N ≤ 3 com δ = 23,3°) era recusado. Agora o δ fica no menor φ' das camadas, com aviso.
  O δ menor aumenta o Ka de Coulomb; o passivo usa mín(δ, φ'/3), então nunca aumenta.

**Oráculos** (`tests/test_cortina_linha_fechada.py`): cada lado do anel com a ficha e o Md do lado lançado sozinho; número de estacas do anel = número de vãos,
à mão; φ' = √(20·3) + 15 = 22,7°.

**Recalcular:** as cortinas que apareciam «Não verificado» por um desses motivos. As que já calculavam não mudam.
