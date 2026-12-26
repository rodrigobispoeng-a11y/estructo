## 25/12/2026 — BP.1: central de perfis e materiais

- Botão «Perfis e materiais» na aba Projeto. A biblioteca padrão aparece por categorias (laminados, soldados, dobrados, tubos e compostos), com
  busca, ordenação por qualquer propriedade, a seção desenhada e as propriedades com que o cálculo trabalha.
- Perfil de fábrica: tira-se de uso (some das listas e da busca do mais leve) ou copia-se para editar. Os da tabela publicada não mudam (D-3570).
- Perfis e aços do escritório em categorias próprias, com as medidas conferidas ao digitar. Entram nas listas do lançamento, das macros, das
  calculadoras, dos critérios e da otimização, e nos compostos (dupla cantoneira e caixão).
- Ficam em `perfis-e-materiais.estructo-aco.json`, na pasta de bibliotecas das Configurações. O projeto leva os que usa e abre igual em outra
  máquina. O que está em uso não troca de medida: a nova entra com outro nome, com a opção de trocar nas peças.
- Parafusos, eletrodos, chumbadores, concretos e armaduras aparecem na aba Materiais só para consulta.
- O tema passou a apagar o texto do botão desabilitado, em todas as janelas.
- Testes: `tests/test_biblioteca_aco_bp1.py` (contas à mão, tabelas publicadas e a cópia de cada perfil de fábrica) e
  `tests/test_central_perfis_bp1.py`.
- Revisão independente: área publicada que sobrava ao mudar a mesa, nome igual ao de um caixão, biblioteca trocada com o projeto aberto, desfazer
  depois da Central, processo que recebe o projeto e ordenação da tabela; corrigidos com teste.
- VALIDADO pelo Eng. Rodrigo em 26/12/2026: telas da Central (PR 2485).
- Pendências: BP.2 a BP.4 em `docs/roadmap/56-bp.md`.
