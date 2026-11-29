## 28/11/2026 — S.11d Deslocamentos horizontais de serviço pelo vento (ELS)

### O que mudou

- `estructo/analitico/estabilidade.py`: `verificar_deslocamentos` (limites da 13.3, Tabela 13.3: topo H/1700, entre
  pavimentos hi/850) e `deslocamentos_els` (o caso de vento no conjunto ELS do pórtico, inércia bruta, E = fator·Ecs,
  × ψ1 = 0,3; deslocamento do piso = o maior do nível; relativo = o maior na mesma prumada). `do_edificio` põe um
  `DeslocamentosEls` por caso de vento no relatório; `explicar_deslocamentos` dá a árvore por piso, em cm.
- Critério novo `els_fator_modulo` (Análise global, padrão 1,0 = Ecs), hipótese conservadora da D-371 diante do 1,1·Ecs
  do pórtico de ELU (D-261).
- Janela «Estabilidade global»: terceira tabela «Deslocamentos de serviço pelo vento», com topo, H/d, H/1700, o pior
  piso (relativo e hi/850) e a situação; a explicação abre ao selecionar.
- Testes: `tests/test_estabilidade_els.py` (IBRACON 12.7.7, Tabelas 12.4 e 12.5; balanço à mão com a mola da base;
  bordas; explicação) e `tests/test_janela_estabilidade.py` (tabela e explicação).

### Oráculos

- IBRACON vol. 2 (2024), 12.7.7: diferenças entre pisos e limites das duas direções. Deslize do livro registrado no
  teste: o texto diz 0,0027 m no topo em X, a tabela 0,0024 m.
- Pilar em balanço à mão (Timoshenko & Gere) com Ecs, inércia bruta e a translação da mola horizontal da base.

### Pendências

- D-371 aberta: conferir no TQS o módulo e a base do deslocamento de serviço.
- Captura em `docs/capturas/S11d-deslocamentos.png` (Residencial Alfa: topo 0,394 cm contra 1,369 cm, pior entre pisos 0,082 contra 0,339 cm); aguarda o ok visual do Eng. Rodrigo.
- Topo = o maior deslocamento entre os pisos (D-371, hipótese 6): o último nível do Alfa desloca menos que o de baixo.
- Próximo: S.11e (P-Δ).
