## 28/11/2026 — PS.2 (revisão) e PS.3a: correções do dimensionamento e piscina no modelo

Revisão independente do PS.1/PS.2 (agente `revisor`): REPROVADO com 10 achados; corrigidos:
- A1: σs da armadura de 17.3.5.2.2 pela igualdade com a barra escolhida, com σs ≤ fyk e wk ≤ limite (D-818).
- A2: fct,ef = máx(fctm; 3 MPa).
- A3: cobrimento por face, 5,0 cm nas faces com solo (critério `piscinas_cobrimento_solo`).
- A5: cortante elemento a elemento, com o Nd (+|nab|) do próprio elemento.
- A6: d com o Ø real da outra direção, iterado.
- A4: oráculos novos (Wood e Armer, VRd1 com tração, escolha da barra, combinações, fct,ef acima de C32).
- A7: `tracoes_no_solo` aponta a tração na mola bilateral; A8: lajes sobrepostas recusadas; A10: frentes de Pareto
  no lugar dos 40 piores pares; tolerância da flutuação apertada para 1e-9 (volume exato pela linha média).
- Decisão do Eng. Rodrigo (cartão, 28/11/2026 14h38): wk da estanqueidade pela razão altura d'água/espessura
  (EN 1992-3, tab. 7.105), critério `piscinas_wk_pela_altura` (D-817).
- A9 (critérios da Central lidos pelo cálculo) fica para o PS.3b, com o processamento.

PS.3a: `Parede` e `Piscina` em `estructo/modelo/piscinas.py` (listas do pavimento, arquivo, comandos genéricos,
validação); `ObjetoVolumetria.peso_especifico` para os enchimentos; tradutor `estructo/piscinas/modelo.py` (região da
água pelo Clipper, base da parede na laje, nível pelo extravasor, cargas de enchimento e escada, D-819).
Testes: `tests/test_piscina_ps3_modelo.py` (o tradutor chega à geometria feita à mão e aos mesmos esforços).
