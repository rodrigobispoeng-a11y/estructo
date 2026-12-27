## 26/12/2026 — REV: editor de lajes protendidas

Leitura linha a linha de `estructo_ui/janelas/lajes_protendidas.py` e `lajes_protendidas_dialogos.py`. Corrigido:

- Desfazer e refazer do editor agiam no pavimento escolhido na janela principal. Com outro pavimento lá, o Ctrl+Z do
  editor desfazia a modelagem dele. Agora as ações e o desfazer são sempre do pavimento do editor, com a conferência do
  J.22 antes.
- A grelha ficava guardada enquanto a janela estivesse aberta: mudar carga, laje ou critério na janela principal não
  chegava aos diagramas, à elevação nem aos cabos. Agora é refeita quando o modelo muda; editar só a protensão não a refaz.
- Propriedades da RPU e «Dados do cabo» com OK sem edição gravavam as medidas arredondadas da tela, e as da RPU apagavam o
  hiperestático calculado. Trocar só o nome também apagava.
- Os comandos do perfil arredondavam a abscissa ao centímetro: a excentricidade de um ponto em 3,125 m criava outro ponto ao
  lado em vez de mudar o escolhido.
- Clique e Delete não alcançam mais RPU, RTE, linha ou cabo de camada ou direção escondida.

Teste: `tests/test_rev_lajes_protendidas_tela.py` (6, todos falhavam antes).
