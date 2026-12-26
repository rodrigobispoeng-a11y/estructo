## 06/12/2026 — LP.2a: diagramas em planta no editor de lajes protendidas

Frente «Lajes protendidas» (thread «Mostrar diagramas das lajes protendidas»). Decisões do Eng. Rodrigo de 05/12/2026:
os diagramas em planta do editor seguem o padrão já implementado no Estructo (19h19), não o do TQS. Cores: as do
editor de armaduras de lajes (positivo ciano, negativo vermelho, valores em verde), escolha de 06/12/2026 01h20 UTC no
lugar do verde do positivo pedido em 05/12 19h18.

- Geral › Visualizar › «Diagramas» ligado: `lajes.visualizar.diagramas` (o mesmo do editor de armaduras de lajes)
  sobre a planta do editor, com as barras de laje da grelha do pavimento na direção ativa (Principal = barras em x,
  Secundária = em y, como o EAGLPRO), envoltória de ELU por metro, um valor por trecho de mesmo sinal, em tf·m/m.
- `lajes.visualizar.diagramas` ganhou opções, todas desligadas por padrão (o editor de armaduras segue igual): cores
  do positivo e do negativo, texto na cor do sinal (sem uso por ora), omitir valores que arredondam a 0,00 e afastar o texto da linha
  (1,5 mm de papel, `AFASTAMENTO_TEXTO_LAJE_MM`, regra de 22/11). O editor de protendidas liga só as duas últimas.
- A grelha se resolve uma vez por janela, fora da linha da interface (`em_segundo_plano`). Trocar a direção redesenha;
  as RPUs e RTEs ficam por cima.
- «Máximo/mínimo» por barra (o do editor de armaduras) ficou fora: na malha da laje os valores se encavalam.
- Combinação HIPER: só depois do hiperestático (LP.4). Isovalores: fila.

Teste: `tests/test_lajes_protendidas_editor.py::test_diagramas_em_planta_pela_direcao_ativa` (mesmos
trechos, valores e cores do editor de armaduras, afastamento, direção). Capturas em
`lajes-protendidas/capturas-estructo/lp2-*.png` na pasta do projeto. Pendente: ok visual.

Ajustes do Eng. Rodrigo (06/12/2026 01h20 UTC): diagramas nas cores do editor de armaduras de lajes (cartão de
decisão) e seleção de RPU/RTE sem o ciano: a peça escolhida fica na cor dela e ganha um brilho branco, mais largo, por
baixo do contorno (`Sobreposicao.linhas` aceita a largura em px como 3º elemento). Teste
`test_rpu_selecionada_com_brilho_branco_no_contorno`.
