## 26/12/2026 — MT.2e e MT.2f: layers na planta, conjuntos e «Peças e conjuntos» mais rápidos

- Medido no notebook com a MT.1b/1c: trocar perfil 46 a 54 ms, apagar 47 a 57, lançar na vista 31, lançar no 3D 43, clicar 29 a 36. Acima de 50 ms ficaram
  escolher tudo (71), selecionar conjunto (77), isolar conjunto (89), layers no modelador (72 a 93), «Peças e conjuntos» (395) e mover a viga que toca 16 lajes
  alveolares (68).
- Layers: a planta só esmaece, volta, esconde ou mostra o que mudou (`planta/enchimentos.py`, `planta/desenho.py`); a caixa de layers troca só o ícone que mudou.
- Conjuntos: as peças que cada parafuso prende ficam lidas na vista de trabalho até o modelo mudar; escolher tudo não procura peça por peça no edifício.
- «Peças e conjuntos»: vértices da marca calculados em bloco, soldas de fábrica separadas por peça principal, arestas do prisma repetido e aço do perfil guardados.
- Na nuvem, sem placa de vídeo: bloquear layer 85 para 50 ms, escolher tudo 174 para 55 a 80, selecionar conjunto 150 para 65 a 85, isolar 210 para 70 a 90, abrir
  «Peças e conjuntos» 600 para 312.
- O resultado é o mesmo: 186 comandos de layer sorteados com a imagem e os itens da planta refeita inteira; a fabricação do galpão com todas as macros igual campo a
  campo, com as 1.576 chaves de conjunto iguais. Testes: `tests/test_layers_fluidez_mt2e.py` e `tests/test_conjunto_fluidez_mt2f.py`.
- Notebook, 26/12 03h20: layers 72 a 93 ms para 34 a 44; escolher tudo 71 para 51; selecionar conjunto 77 para 64; isolar 89 para 67 a 78; «Peças e conjuntos» 395 para 250.
- Depois dessa medida: ao selecionar e isolar o conjunto, a vista de trabalho mostra o quadro primeiro e a janela principal se atualiza em seguida, como no clique. A medida
  também contava a escolha da peça junto com o comando; separada, na nuvem os dois ficam em 34 a 41 ms.
- Fica acima de 50 ms abrir «Peças e conjuntos» (250 ms): é a fabricação inteira do galpão de 812 barras, calculada ao abrir a janela.
