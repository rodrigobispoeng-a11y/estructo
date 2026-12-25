## 25/12/2026 — MET.29c: ajustar sozinho a ligação que não atende

Pedido do Eng. Rodrigo: engrossar chapa, solda e parafuso até a ligação passar.

- «Ajustar até passar» na calculadora «Ligação metálica» e na lista «Ligações do projeto». Na lista, vale para as escolhidas ou para todas as que não atendem ou ainda não têm resultado.
- Só cresce o que a análise por elementos finitos reprova (`aplicacoes/ajustar_ligacao.py`, D-3264). A aba «Ajuste» mostra cada medida, antes e depois, e o motivo.
- Sem solução, o detalhe fica como estava e a tela diz o que segura: perfil, bloco ou parafusos que faltam.
- Os casos que já passam só voltam na análise final. A rigidez, que pede uma análise à parte, também.
- Não muda o cálculo da ligação, nem desenho de concreto armado, protendido ou pré-moldado.

Testes: `tests/test_ajustar_ligacao_met29c.py` (a análise refeita do zero sobre o detalhe entregue e cada passo à mão) e as telas em `tests/test_calculadora_ligacao_metalica_janela.py` e
`tests/test_ligacoes_do_projeto_tela_met29.py`. Todos os tipos da calculadora foram ajustados também com a malha de 35 mm dela, na mão.

Tempo na nuvem, malha de 35 mm e um caso: base 10 a 25 s, chapa simples 37 s, cantoneiras 70 s, emenda com chapa de topo 104 s, chapa de topo 2 a 5 min.

Ao juntar com a MET.14d, a calculadora devolvia os parafusos do banzo em todos os tipos e a ligação aberta parecia mudada: esses campos só valem no nó de treliça com banzo parafusado (#2401).

Pendência: MET.29b no roadmap.

Revisão independente feita: cinco defeitos corrigidos, com teste (placa de cisalhamento fina, chumbador recusado que gastava análises, bloco menor que a placa, medidas mínimas demais e o cancelar que apagava o resultado).
