## 26/12/2026 — REV: isolinhas e traços das tensões principais do sólido do bloco

- **Isolinhas da planta do sólido 3D**: no quadrado em sela (cantos opostos altos e baixos) os dois ramos saíam trocados, e a
  curva se cortava onde devia contornar o canto. Com um nó exatamente no valor do nível, a curva se interrompia. Só o traço na tela;
  nenhum valor calculado muda.
- **Traços das tensões principais**: com o corte ligado, os traços da parte cortada continuavam no ar. Agora ficam só os da parte
  que o corte deixa.
- Testes em `tests/test_rev_campo_bloco.py`, com as curvas conferidas à mão. Os da sela, do nó e do corte falham com o código anterior.
