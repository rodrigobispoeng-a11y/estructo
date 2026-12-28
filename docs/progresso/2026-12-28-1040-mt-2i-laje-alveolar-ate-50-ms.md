## 28/12/2026 — MT.2i: laje alveolar perto dos 50 ms e menos acabamento depois do quadro

- Conta: na laje retangular com vigas em volta, a distribuição dos painéis, a posição da peça e o que a laje toca saem por mínimos e máximos; o GEOS fica com o contorno inclinado,
  recortado ou no limite dos 2 cm. O contorno das vigas sai sem o título, e o ajuste das lajes confere só os títulos dentro da caixa do painel. Menos cópias no comando e no desfazer.
- Desenho: a planta mantém na cena os painéis das lajes que não mudaram, na mesma ordem de desenho; mudar a capa troca só o texto da espessura.
- Notebook (28/12, antes `0b6dba79`, depois `4a832b1a`, 3 rodadas de 9 voltas, CI parado, Tekla e CYPE abertos e ociosos), mediana das rodadas até o quadro, e depois dele:

  | Caso | Até o quadro | Depois do quadro | Voltas até 50 ms, de 27 |
  |---|---|---|---|
  | Só planta, viga de 16 lajes | 60,3 para 50,6 ms | 192 para 118 ms | 0 para 12 |
  | Só planta, capa de 48 lajes | 55,5 para 47,9 ms | 157 para 127 ms | 6 para 18 |
  | Planta e 3D, viga de 16 lajes | 63,0 para 45,9 ms | 201 para 127 ms | 3 para 20 |
  | Planta e 3D, capa de 48 lajes | 57,0 para 44,3 ms | 161 para 123 ms | 4 para 22 |

- Limites: a venv do notebook não tem o `manifold3d`, então o 3D estava aberto sem os sólidos dos painéis. Na nuvem, com eles: viga 50,9 para 33,6 ms e capa 48,5 para 33,0. A viga só na
  planta fica em cima da meta, e a primeira volta dela segue a pior (81 a 129 ms; eram 93 a 169). As duas coisas são a MT.2j.
- O resultado é o mesmo, comparado com a versão anterior: 39.000 lajes sorteadas na distribuição, 56.000 pares de contorno por rodada no que a laje toca, 48 sequências de 45 comandos na
  tela, a vista e a ordem de desenho. Testes: `tests/test_fluidez_mt2i.py`.
- Revisões independentes: a primeira achou a ordem de desenho trocada com cargas na planta; a da segunda passada, o que a laje toca guardado antes de a conta acabar (uma falha no meio
  deixava a laje sem vigas em volta). Corrigidas as duas, com teste.
- Vistos e não mexidos, já na main: com uma carga de região na planta, o X de uma abertura nova sai por cima da carga; e, em sequências ao acaso de vigas movidas para longe, a
  conferência `ESTRUCTO_CONFERIR_PLANTA` acusa diferença entre as vigas refeitas por partes e a conta inteira.
