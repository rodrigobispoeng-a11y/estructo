## 23/12/2026 — N.4e: objetos paramétricos guardados no projeto

- A janela dos objetos paramétricos ganhou o grupo «Neste projeto». «Guardar no projeto» copia o objeto escolhido para
  dentro do .estr, e ele abre em outro computador sem a biblioteca do escritório; «Levar ao escritório» faz o caminho
  contrário. Novo, Editar e Apagar agem na biblioteca do objeto escolhido.
- Projeto antigo abre sem objetos. Um objeto que não lê não impede o projeto de abrir: a janela avisa e não o troca.
- IA: `listar_objetos_parametricos` devolve os do projeto e os exemplos, prontos para o `inserir_parametrico`.
- Testes: `tests/test_parametricos_projeto_n4e.py`. Captura: `docs/capturas/N4e-parametricos-projeto.png`
  (`tools/bench/capturar_n4e.py`). Fecha o N.4 e aplica a recomendação da D-105.
