## 25/12/2026 — MET.9i Transpasse da terça no 3D e nas edições da barra

- No 3D e no IFC, a terça com transpasse sai com um perfil por vão, no comprimento de fabricação, sobrepostos nos apoios. Os perfis alternam o lado, afastados a
  espessura da alma. As mesas de um e do outro se cruzam nessa espessura no desenho (na obra, encaixam por folga); não entra em conta nenhuma.
- Mudar as pontas da barra (alterar, mover o nó no quadro 3D) mantém cada transpasse no lugar dele no espaço e tira o que ficou fora. Antes, ao encurtar a
  linha pelo início, os transpasses ficavam nas abscissas antigas, fora dos apoios. Invertida, os dois lados de cada transpasse trocam.
- Achados da revisão, corrigidos: levar a terça de lado, uma ponta de cada vez, tirava os transpasses dos apoios (agora a linha que muda de direção guarda a
  proporção entre os apoios, exata com as tesouras em planos paralelos); «Atualizar pelo Tekla» não os levava; invertida ou encurtada junto com desvio
  lateral; o pincel de propriedades copiava os transpasses para outra terça; ponta mal escrita em `alterar` é recusada com a causa.
- Testes: `tests/test_transpasse_no_3d_met9i.py`, com comprimentos e abscissas somados à mão.
- Pendências: ok visual. Dividir e juntar barras estão no #2379, ainda fora desta base: quando entrar, os pedaços e a barra unida precisam usar
  `transpasses_na_nova_posicao`. O envio ao Tekla continua com uma viga por barra.
- Capturas: `docs/capturas/met-9i-*.png` (roteiro `tools/bench/capturar_met9i.py`).
