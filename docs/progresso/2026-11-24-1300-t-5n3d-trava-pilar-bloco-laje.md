## 24/11/2026 13h00 — T.5N3d: trava da armadura do TQS no editor do pilar, do bloco e das lajes

**O que mudou**
- `tqs/trava.py` (sem Qt): `armadura_do_detalhe` acha o dono da armadura importada pelo detalhe (viga pelo
  `viga_id`; pilar pelo nome do detalhe, «P1», «P1 Lance 2», «P1=P2»; bloco pelo nome na planta do detalhe; lajes
  pela face da planta de armação) e `lajes_sem_a_face`.
- Editor (`folha/edicao_documento.py`): a trava e o aviso valem para todo detalhe com armadura do TQS; grupo «TQS»
  com «Liberar armadura do TQS» no ribbon do pilar, da fundação e das lajes; as ferramentas do grupo «Pilar» que mudam
  barras (alojamento, grampo, ferro em corte, barras em círculo, estribo circular) entram na trava.
- Janela principal (`principal/tela_inicial.liberar_armadura_tqs`): viga, pilar e bloco pelo comando `alterar`; nas
  lajes só a face do detalhe sai de `Pavimento.armadura_lajes_tqs` (AlterarValor, com desfazer); depois o detalhe é
  refeito pelo cálculo.
- Correção achada no teste: o estribo ø5 da estaca (só CA-60 na NBR 7480) ia como 50A e a validação recusava o
  «Detalhar» do edifício importado do TQS; agora vai como 60A. O mesmo nas malhas ø5 do TQS nos blocos B6 e B9
  (`bloco_desenho.aco_da_bitola`, usado nos quatro desenhos de bloco).

**Testes**: `tests/test_tqs_trava_elementos.py` (dono por detalhe, face da laje, bloco travado e liberado no editor),
`tests/test_tqs_trava_editor.py` (viga), `tests/test_estaca_fundacalc_q9g2.py::test_estribo_de_5_mm_vai_como_ca60`.

**Pendências**
- T.5N2c (conferência lado a lado TQS × Estructo).
