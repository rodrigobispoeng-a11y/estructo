## 10/12/2026 — Revisão M1 (1.ª parte): ancoragem e Eci da cortina pelo ponto único

Lote 1 da revisão do código (item M1, primeira parte), aprovado pelo Eng. Rodrigo em 10/12 04h13 UTC.

- `fundacoes/cortinas/motor/ancoragem.eta3` passa a chamar `concreto.ancoragem.eta3` (como o muro já fazia); a
  fórmula (132 − φ)/100 escrita à mão saiu.
- `fundacoes/cortinas/motor/cortina/deslocamento.modulo_elasticidade`: Eci e αi por `normas.materiais_6118`
  (8.2.8), em vez da fórmula copiada.
- `tests/test_materiais_ponto_unico.py`: os padrões que procuram cópias das fórmulas não pegavam «5600.» nem «132.»
  (ponto sem zero), por isso as duas cópias da cortina passaram; agora pegam (falhava na main com o padrão novo). O
  teste dos motores portados confere fbd, η3 e Eci/Ecs da cortina contra o ponto único, para fck 25 a 90.
- Resultado igual: as suítes da cortina (`tests/cortina_motor`, não lentas) passam sem mexer em valor esperado.

Pendências: o resto do M1 (a cortina importar o motor do muro arquivo por arquivo) é o item 10 da fila.
