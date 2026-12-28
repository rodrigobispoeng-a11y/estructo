## 28/12/2026 — MT.2h: laje alveolar perto da meta e volta das chapas e parafusos ao 3D

- Mover viga e mudar a capa: os contornos das vigas saem sem as faces vistas e os apoios, que a planta calcula depois do quadro; os painéis de lajes retangulares se distribuem por
  mínimos e máximos; o que cada laje toca sai de uma consulta só; menos cópias. Quando o comando só muda a capa, o primeiro quadro troca só o título da laje.
- Peças exatas: corpos, apertos, pegas, formas dos nós e sólidos ficam guardados pelo valor de tudo de que dependem. Depois de uma edição só se refaz o que mudou.
- Notebook (RTX 3070, 27/12, antes `27a2dd4`, depois `2b75b87`), medianas por rodada: mover a viga de 16 lajes 84 a 97 para 54 a 57 ms; capa de 48 lajes 68 a 76 para 48 a 52 ms; prédio
  de 495 vigas, chapas e parafusos aparecem em 16 a 17 s (eram 20 a 21) e voltam 5 s depois da última edição (eram 18 a 19). Trocar o perfil: sem mudança que se separe da variação
  entre rodadas (51 a 77 ms). Um job do CI rodou junto nas medidas da laje.
- Depois do quadro, a 2ª etapa da viga subiu de 150 para 165 ms: parte da conta das vigas passou para lá. A da capa caiu de 148 para 130.
- Limite: a venv do notebook não tem o `manifold3d`, então os sólidos dos painéis alveolares ficaram fora do 3D.
- O resultado é o mesmo: a obra metálica, o 3D, o modelo e o desfazer de cerca de 860 testes, comparados valor a valor com a versão anterior; 13.900 lajes sorteadas com a mesma
  distribuição. Testes: `tests/test_fluidez_mt2h.py`.
- Duas revisões independentes. A primeira achou uma chamada que quebrava um teste existente; a segunda, árvores antigas presas na memória. Corrigidas as duas.
- Lição: o que se guarda no objeto some na cópia funda, porque quem copia fundo pode mexer nele (`Corpo.__deepcopy__`); e guardar por árvore pede limite de árvore, não de laje.
