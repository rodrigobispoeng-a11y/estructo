## 27/12/2026 — MET.29w: nó de treliça na cumeeira

- O banzo de duas cantoneiras ou de dois U que acaba no nó, na cumeeira ou onde muda de inclinação, tem cálculo: as duas metades param com a folga entre elas, e a chapa passa a força inteira (D-4460).
- As ligações do projeto acham o nó, com as normais de todas as barras e o cortante e o momento da outra metade lidos no pórtico. Vale também com a alma em tubos.
- Calculadora: «O banzo acaba neste nó», nas barras. A outra metade entra na lista com o perfil do banzo, e os casos ganham V e M dela.
- Detalhe: a chapa sai de pé pela bissetriz, com medidas de 5 em 5 mm, e a furação igual das duas metades aparece uma vez.
- 3D: a mesma macro de nó de treliça, com a geometria em `geometria/no_que_quebra.py`.
- Testes em `test_no_na_cumeeira_met29w.py` (contas à mão dos parafusos com excentricidade, momento e cortante, simetria da chapa, 3D contra a análise e equilíbrio com o pórtico) e
  `test_no_na_cumeeira_tela_met29w.py`. A tesoura dos testes passou de 13 para 14 nós com cálculo.
- Pendências: o nó no apoio (MET.29x). A seção líquida do banzo com estes furos continua na verificação da barra.
