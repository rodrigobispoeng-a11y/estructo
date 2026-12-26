## 05/12/2026 — LP.1b editor de lajes protendidas (modo Planta)

- `estructo_ui/janelas/lajes_protendidas.py`: janela do editor de lajes protendidas de UM pavimento (vinculada a ele),
  com as abas do EAGLPRO (Geral, Planta, Elevação, Cabos); o que é de fatias futuras fica desligado com a dica da fatia.
- Modo Planta: Dados de RPU (abas Geometria, Inserção, Ancoragem e Cabos, como a janela do TQS), Criar RPU (pontos da
  linha; Enter ou botão direito conclui), Alterar (duplo clique), Apagar (Delete), Inserir RTE (pontos do contorno, ou
  «C» e clique numa RPU), Divisão de esforços e ângulo de projeção, Verificar RTE e Consistência («000 aviso(s) / 000
  erro(s)»). Tudo por comandos de domínio, na pilha de desfazer do pavimento.
- Desenho da RPU como no TQS: faixa, linha tracejada, hexágono na ponta ativa e triângulo na passiva (D-1151), «1/2»
  ou «1» com linha de chamada em cada borda lateral.
- Ribbon: Dimensionamento › Protensão › «Lajes protendidas» abre o editor no pavimento atual.
- Teste: `tests/test_lajes_protendidas_editor.py`. Capturas para o ok visual na pasta do projeto.
