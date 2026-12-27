## 25/12/2026 — MET.33: perfis com a geometria real

Pedido do Eng. Rodrigo: «Sempre represente os perfis com geometria real incluindo as curvas no encontro da alma e mesa em perfis laminados».

- `perfis_metalicos.contorno` e `vazio` passam a dar a seção real: raio entre alma e mesa nos W, HP, U e cantoneiras, mesa inclinada do U, ponta
  arredondada e dobras dos perfis de chapa. `contorno_vivo` guarda a seção de cantos vivos, para comparar com a V25 do TQS. `geratrizes` diz
  quais vértices viram linha: o raio não ganha riscos. Soldados continuam com cantos vivos.
- Vale no modelador, nas vistas 3D, nas vistas e nos cortes, nas folhas de fabricação, no CNC, no IFC (raios e inclinação paramétricos) e nas
  calculadoras. Na ligação metálica a malha é de chapas: as curvas entram só no desenho (`aco/concordancia.py`), no 3D, na deformada e no DXF.
- O recorte da mesa da viga apoiada vai até o fim do raio da viga de apoio.
- Testes: áreas contra as publicadas, centro e inércias do U, tangência, raios tabelados, IFC e o corte da ligação com a área da tabela.
- Fluidez (`tools/bench/medir_perfis_reais.py`, galpão de 265 barras): a barra reta triangula uma vez por perfil, e refazer o modelo não ficou
  mais lento em CPU. Girar, com OpenGL por software, passa de cerca de 115 para 150 ms; medir no notebook.
- Pendência: tesouras paramétricas da cobertura (`trelicas_cobertura`) ainda com cantos vivos, e, na calculadora de ligação, a mesa
  do U com espessura constante e as pontas das abas retas (MET.33b); raios do fabricante (D-3450).

VALIDADO por Eng. Rodrigo em 25/12/2026: desenho aprovado.

## Junção com o MET.30c e o MET.14 (26/12)

O ramo recebeu o #2422 e o #2407. Com o recuo da viga pelo raio real, a espessura da chapa da segunda ponta saía da subtração como
15,999999999999998 mm e a chapa igual ganhava outra marca (TP2), o que abria um corte a mais no conjunto. `fabricacao._redondo` agora
arredonda também a espessura; os testes dos cortes não mudaram.
