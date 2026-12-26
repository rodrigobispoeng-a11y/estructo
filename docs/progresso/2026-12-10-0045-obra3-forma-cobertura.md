## 10/12/2026 — OBRA-3 R02: planta de fôrmas da Cobertura em 1:50 e títulos de lajes fora dos pilares

- Folha 023 (= entrega 021) saía em 1:75. Causa: o rótulo da tabela de consumo, «PAVIMENTO COBERTURA», é escrito na
  altura do cabeçalho (2,8 mm), mas a primeira coluna era medida na altura dos valores (2,5 mm); o texto passava da
  coluna e da tabela para a esquerda, ficava na planta ao separar a tabela e a planta crescia 3,4 m para a direita.
  `quantitativos_planta.tracos_da_tabela` mede o rótulo na altura em que ele é escrito. A folha volta a 1:50.
- L314 (contorno em «U») tinha o centróide fora da laje, junto do P18: `planta.ponto_do_titulo_da_laje` usa o ponto
  mais longe das bordas quando o centróide cai fora ou a menos de 15 cm da borda (só a L314 muda na OBRA-3).
- L306 (faixa de 46 cm) tinha o título sobre o P9: na plotagem `planta.afastar_titulos_de_lajes` escorrega ao longo
  da laje o título que encosta na seção de um pilar até o lugar livre mais perto (sem pilar nem título de pilar).
  Encostar só no título do pilar não move (nas lajes pequenas do Superior o lugar «livre» caía sobre vigas e cotas);
  a folha 014 do Superior, aprovada, sai igual pixel a pixel.
- Testes: `tests/test_quantitativos_planta.py` (rótulo longo), `tests/test_titulos_lajes_10_12.py` (polo de
  inacessibilidade com oráculo à mão; título escorregando na faixa).
- Pendências: colisões de títulos de vigas com pilares e níveis (V320 × P12, V319 × nível da L308, V304 × P101),
  ordem dos típicos (a entrega põe os dois «Corte das lajes» no alto).

### Pedidos do Eng. Rodrigo na revisão da 023 (10/12/2026)

- Face oculta das vigas invertidas com o traço da camada VIGAINV do TQS (ESTILO_TQS_0001, 7 mm/3 mm no papel); o DASHED
  do ezdxf saía como linha cheia no PDF. As platibandas seguem como o TQS e a entrega: face interna tracejada, borda cheia;
  a VP201 tracejada nas pontas 19/50 (fundo rente à laje).
- Pilar que morre em cinza escuro no PDF (critério `cor_pilar_morre_planta_pdf`, #727272 lido na entrega 021).
- Pilar inclinado na planta com a seção b × h no lugar do lance (sem o esticamento do corte da D-576, que fica no 3D e
  nos volumes) e título com « (INC)»; P801 dentro do P108.
- Títulos de pilares afastados: o pilar no mesmo lugar conta como o próprio e o lugar novo não cai sobre o título de
  uma viga (P801 (INC) acima do P108, fora da V314).
- V320 «invertida»: a última ponta importada saía 0,6 mm torta e a direção geral (90,005°) mandava o título para a
  ponta de cima, lido de cima para baixo; até 0,5° da vertical a viga é vertical, e trecho de ponta < 5 cm não dá o
  ângulo do título.
- Cortes rebatidos lidos da prancha de fôrmas do TQS (`estructo/tqs/cortes_rebatidos_dxf.py`, camada SECVIGA): a linha
  de cada seção é achada pelo desenho (horizontal/vertical nas coordenadas dos vértices, a seção do modelo que cobre o
  contorno do TQS a até 5 cm); entram como `CortePlanta` «local» na importação. OBRA-3 Cobertura: 17 de 17. Seção
  cinza #CCCCCC no PDF (critério `cor_corte_rebatido_planta_pdf`, medido na entrega 021).
- `tests/test_vigas_protendidas_tqs_09_12.py` (2 testes do pé das protendidas) já falhavam neste contêiner sem estas
  mudanças (biblioteca de típicos local).
- Corte rebatido (Eng. Rodrigo, 10/12 01h15–01h17 UTC): laje com vazios entra com capa e nervuras
  (`solidos_da_laje_na_vista`: no EPS a espessura da capa, na nervura a seção cheia); a ponta cortada da laje fica
  aberta, sem a linha de fechamento e sem o símbolo de interrupção (substitui o contorno que seguia a interrupção, de
  23/11); contorno com a pena da seção dos cortes (0,381 mm, SECVIGA da entrega) no PDF.

### Encaixe dos cortes rebatidos pela laje desenhada (10/12/2026)

O EPS importado já estava na posição do TQS (conferido bloco a bloco na L304 e na L305). A diferença da capa × nervura
no rebatido da V306 vinha da linha do corte: o encaixe com o DXF do TQS usava o prisma cheio da laje, e uma linha 4 cm
ao lado (sobre uma vigota da L305) passava na tolerância. Agora o encaixe é primeiro pela laje como é desenhada (capa e
nervuras, `cortes_rebatidos_dxf.encaixe`) e só volta ao prisma cheio quando o TQS traça a laje cheia (L304: o TQS
simplifica e desenha os 20 cm, o Estructo mostra capa e nervura, pela regra do Eng. Rodrigo). 17 de 17 cortes na
Cobertura; V306 em x = 5,24 m como o TQS. Teste `test_encaixe_pela_capa_antes_da_laje_cheia`.
