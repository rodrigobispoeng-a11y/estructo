## 24/11/2026 — Revisão de otimização, item 4: a protensão usa o motor de vigas de `estructo/vigas`

Fila do diagnóstico de 23/11 (itens 4 a 11 liberados pelo Eng. Rodrigo em 24/11, em sequência, um PR por item).

- `estructo/protensao/vigacalc` deixa de ter a sua cópia do motor do VigaCalc: saem `flexao.py`, `cortante.py`,
  `torcao.py`, `els.py`, `parametros.py` e `detalhamento.py` (1 971 linhas), e também `viga.py` e `furos.py` (2 272
  linhas), a página de cálculo do app, que nada no Estructo chamava além de duas funções da passiva. `protensao_calculo`
  e `protensao_passiva` importam `flexao`, `parametros`, `els` e `detalhamento` de `estructo/vigas/`, o mesmo porte que
  as vigas de concreto armado usam (lição 51: um elemento, um motor). `_juntar_iguais` e `_secao_no_corte` passaram
  sem mudança para `protensao_passiva`.
- Comparação de código (AST, sem docstrings) antes de apagar: cortante e torção idênticos; flexão igual, a de vigas só
  tem `md_knm`/`mrd_knm` e as bordas em kN·m a mais; ELS igual, exceto o piso de 3 Hz da vibração (Emenda 1:2026, 23.3),
  que a protensão não usa; arranjo igual com `vibrador` = 0 (D-540, desligado por padrão). `parametros` das vigas não
  tem `kn_por_tf`: a conversão tf → kN do app (10, D2 do VigaCalc) virou `protensao_calculo.KN_TF`, usada também por
  `estructo/protensao/processamento`.
- Resultado: o processamento das protendidas do caso dos testes W.1 (biapoiada 10 m e 14 m, contínua de 2 vãos) deu a
  mesma saída, campo a campo, antes e depois (só mudam ids de objeto). Nenhum valor esperado de teste mudou; nos testes
  do VigaCalc só o import de `flexao` passou para `estructo.vigas`.
- Testes: `tests/test_protensao_motor_unico.py` (guarda: as cópias não voltam e os módulos importam o motor das
  vigas). Rodados os do item: `tests/protensao_vigacalc`, `tests/test_protensao_*.py` e `tests/test_viga*`, todos
  passando. Suíte completa só depois do ok do Eng. Rodrigo (PR rascunho).

Pendências: itens 5 a 11 da fila.
