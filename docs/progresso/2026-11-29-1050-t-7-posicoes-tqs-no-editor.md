## 29/11/2026 — T.7: posições do TQS conferidas viram barras do editor

Pedido (coordenador, 29/11/2026): próxima fatia da Fase T depois do #777 e do #789.

- `estructo/tqs/editor.py`: `levar_ao_editor(edificio, ids=None)` devolve uma `Diferenca` (um desfazer) e o relatório
  por detalhe. Só o detalhe com armadura do TQS e com a tabela de ferros dele; a posição conferida (T.6) vira ferro livre
  com `Ferro.origem = "tqs"`; a divergente (`conferencia.posicoes_divergentes`) fica travada; sem tabela ou sem nenhuma
  posição conferida, recusa.
- `DocumentoDesenho.tqs_editor` (tipo, elemento, face, posições, travadas) e `documento.posicao_travada`: o `editaveis`
  não entrega o ferro nem os textos/faixas (pelo conjunto «N3») da posição travada; gravação estrita valida o campo.
- Trava de cálculo: o detalhe passa a «Editada» (P.7j), que o Detalhar não refaz; o levado também não sai quando o grupo
  de iguais se divide. `refazer_pelo_calculo` limpa a marca.
- Tela: TQS › «Levar ao editor» (ribbon, dica, relatório na janela de consulta). No editor, `trava_tqs(id)`: as
  ferramentas só de desenho (`LIVRES_TQS_NO_EDITOR`) ficam livres; as que refazem a viga/pilar pelo cálculo seguem
  travadas, e o detalhe levado não se liga à viga/pilar do modelo (`_viga_do_detalhe`/`pilar_do_detalhe` = nenhum).
  Mensagem ao abrir com as posições livres e as travadas; «Origem: importado do TQS» nas propriedades e no título da
  janela do ferro.
- Testes: `tests/test_tqs_editor_t7.py` (10; oráculo S1 N1 9 ø10 C=138 e N2 9 ø10 C=147 contra tabelas escritas à mão).
- Guilherme-Anna (cópia da nuvem): 27/27 sapatas levadas (54 posições, nenhuma travada); 12 vigas do 02-TERREO levadas
  (57 posições, 13 travadas, depois da D-1010). Detalhar de novo: nenhum levado refeito nem apagado.
- Captura: `docs/capturas/T.7-sapata-N2-travada.png` (as do Guilherme-Anna, edifício do escritório, ficam fora do
  repositório, em `estructo/importar-tqs/t7/` da pasta do projeto).

Achados (pendências, não deste item):
- T.5N2d: vigas importadas com as marcas do TQS trocadas no detalhe e posições faltando; V204 e V215 (estribos de dois
  aços, ø5 CA-60 e ø6,3 CA-50) derrubam o Detalhar das vigas (`Posicao`: ø6,3 não é bitola do 60A).
- D-1010 DECIDIDA (Eng. Rodrigo, cartão de 29/11): o estribo com o C do Estructo (D-524) menor que o do TQS em até
  2 × 5ø confere com ressalva (`tabela_ferros.c_do_estribo_aceito`, teste com a V203).
- Abrir o Guilherme-Anna na janela principal falha no 3D (`encontros.recortar_encontros`: «polígono não triangulável»).
