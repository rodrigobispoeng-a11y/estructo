## 26/12/2026 — REV: calculadora de bloco e sapata corrida entram em tf

- **Calculadora de bloco sobre estacas**: os esforços por caso e as cargas admissíveis das estacas entravam em kN e kN·m, com as
  reações e as forças da treliça em tf. Agora entram na unidade do projeto (tf e tf·m por padrão), como na sapata e no bloco lançado.
- **Sapata corrida**: a carga da parede e a σadm entram em tf/m e tf/m² (antes kN/m e kPa). O modelo continua guardando kN.
- **Bloco de abertura**: a tela abria com o vento tracionando o pilar, e o «Detalhe DXF» recusava o próprio exemplo, porque o detalhe
  com arranque tracionado precisa das barras do pilar (Q.5d3). O exemplo novo mantém o pilar comprimido em todas as combinações.
- A tabela dos casos de carga mostra os quatro casos sem rolagem e o número inteiro («112,35» aparecia como «1...»); vírgula decimal
  nos campos das duas telas.
- Testes em `tests/test_rev_fundacoes_unidades.py`.
