## 10/12/2026 — M1 (resto): o modelo do trecho da cortina usa os construtores do muro

Revisão do código, última sobra do M1. Depois do #1220, os módulos de cálculo (`secao`, `estacas`, `bloco_estacas`,
`ancoragem`, `esforcos`, `estabilidade`, `dimensionamento`, `empuxo`, `unidades`, `armadura`) já eram um só, e η1/η3/Eci
passam pelo ponto único (#1186, #1216). Medido de novo nesta rodada (comparação por AST de toda função e classe de mesmo
nome em `fundacoes/muros` × `fundacoes/cortinas`): a única cópia que restava era o modelo do trecho, `cortinas/motor/
project.py` × `muros/motor/trecho.py`. As demais funções de mesmo nome tratam de coisas diferentes (pré-dimensionamento
da cortina × do muro em L, esforços da estaca × do fuste) e ficam.

- `cortinas.motor.project` importa do trecho do muro os construtores iguais (`exigir_muro`, `new_key`, `new_drainage`,
  `new_reinforcement`, `new_foundation_soil`, `new_foundation`, `new_piles`, `new_materials`, `new_travamento`) e as
  tabelas e padrões iguais (bitolas, fyk, Tab. 7.1 e 7.2, posições de armadura, Ø e comprimento padrão da estaca, solo à
  frente, γ do solo, canto agudo, formato). Os comentários com a norma e a decisão de cada padrão passam para o trecho.
- Ficam no `project` da cortina: `new_criteria` e `new_segment` (acrescentam o bloco `cortina` e leem os nomes do próprio
  módulo, que os testes trocam por `monkeypatch`), a cortina, a planta e a validação do projeto inteiro.
- Medido: impressão digital do `project` (todas as constantes, todos os construtores sem argumento, `example`,
  `projeto_inicial`, `validate` deles, os exemplos L-INT, L-EXT e cortina validados e `analisar_cortina` do exemplo da
  cortina): 133 itens iguais caractere por caractere antes e depois.
- Testes: `tests/test_motor_cortina_usa_muro_m1.py` confere que os nomes são o mesmo objeto e que o trecho da cortina é o
  do muro mais o bloco `cortina`. Suítes do muro e da cortina (não lentas): 2157 passam.

Sem divergência real nova: não houve dúvida a registrar. O M1 fica fechado.
