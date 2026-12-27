## 26/12/2026 — REV: telas de blocos, sapatas e tubulões sem perder nem arredondar dados

Leitura linha a linha de `estructo_ui/blocos`, `estructo_ui/sapatas` e `estructo_ui/tubuloes` inteiros.

- **Editar um bloco lançado** (dois cliques) refazia as estacas só com posição e diâmetro: o comprimento, a inclinação, as
  rigidezes e as cargas admissíveis lidos do TQS ou do Tekla sumiam, e o detalhe e as molas passavam a usar o comprimento do
  critério. As estacas agora guardam esses dados (`modelo.blocos.manter_dados_das_estacas`); com outro diâmetro, a carga
  admissível e as rigidezes saem, porque eram da estaca antiga.
- **«Aplicar» sem mudar nada** arredondava em 1 cm as medidas da sapata (base centrada na resultante, alturas quebradas), da
  viga alavanca e do bloco (o espaçamento em diâmetros movia as estacas), e em 1 mm os eixos do bloco livre.
- **Bloco livre**: posição ilegível numa linha lançava o bloco sem aquela estaca; agora trava o «Aplicar» e diz qual é.
- **Calculadora de sapata**: um esforço ilegível apagava a tabela inteira no Calcular; «Abrir no editor» com a entrada mudada
  abria a sapata anterior; o Calcular fazia a conta duas vezes; a faixa de resultado ficava verde com verificação que não
  atende. A sapata do modelo aberta depois de o modelo mudar diz «Desatualizado» na faixa.
- **Calculadora de bloco**: a treliça editada na tela sumia no Calcular seguinte e não ia ao detalhe em DXF; «1.100» valia
  1,1 kN sem aviso.
- **Sólido 3D do bloco**: ao trocar a combinação, a comparação com grelha e placa, a de armaduras e a topologia ficavam na tela
  com os números da combinação anterior; as reações da grelha e da placa saem na unidade da tela (estavam em kN).
- Testes em `tests/test_rev_fundacoes_telas.py`, todos falham com o código anterior.

Conferir: blocos importados do TQS ou do Tekla que foram editados pela janela do bloco (comprimento das estacas) e sapatas
editadas pela janela sem intenção de mudar as medidas. Reemitir o detalhe só onde o comprimento ou a medida mudou.
