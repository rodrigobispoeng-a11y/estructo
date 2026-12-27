## 26/12/2026 — MET.22f2: chapas e parafusos do 3D aparecem mais cedo

- Edifício com 4.718 parafusos, 1ª vez que se liga, logo depois de abrir a obra, na nuvem sem placa de vídeo: do clique ao quadro 22 → 6,2 s
  (mesma medida, antes e depois). O desenho é o mesmo.
- O preparo das folhas, que ninguém espera, disputava o interpretador com a conta: agora para até as peças aparecerem
  (`prioridade.pedir_a_vez` e `largar_a_vez`, no máximo 60 s).
- A escala escolhida de cada desenho é lida sem montar os 227 documentos da obra (`documentos_sob_demanda.campos`).
- Os cantos e a espessura das peças dos nós são contados de uma vez por corpo, as peças de cada base saem em bloco e o produto vetorial é
  o `vista_de_solidos.cruz`, bit a bit o do numpy. A conta sozinha: 11,3 → uns 5 s.
- Conferido contra o código de antes: os 1.303 sólidos do edifício iguais bit a bit e os 283 desenhos (galpão e edifício) iguais.
- Testes: `tests/test_pecas_exatas_rapidas_met22f2.py`.
- Revisão independente: aprovado; acertados a vez largada entre duas contas e o teste da tela.
- Pendências: medir no notebook. O ramo `mt1` da frente de fluidez muda `vista_de_solidos.normal` à mão: ao juntar, fica uma das duas.
- Tela da MET.22f (chapas, parafusos e nomes dos nós no 3D) aprovada pelo Eng. Rodrigo em 26/12 08h28 UTC.
- Junção com a main do meio-dia: os pedaços da barra cortada da tesoura levam o id dela (`Peca.donos`), o pilar soldado a uma chapa do modelo fica
  com os chumbadores da base típica dele, e os parafusos lançados são marcados (`Parafuso.do_modelo`) para não se repetirem no 3D. Com testes.
