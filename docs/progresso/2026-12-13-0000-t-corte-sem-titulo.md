## 13/12/2026 — Importação TQS: corte rebatido sem título bloqueava o processamento

Pedido do Eng. Rodrigo (13/12/2026): «ao importar uma obra do TQS, aparece um erro dizendo que o corte não tem nome
definido no pavimento» (erro grave, bloqueia o processamento).

Causa: `tqs/cortes_rebatidos_dxf.py` (10/12/2026, OBRA-3 R02 folha 023) criava cada corte rebatido lido da prancha de
fôrmas com título vazio; a validação do modelo (`_problemas_de_cortes`) acusa «<planta>: corte sem título.» como ERRO.
Toda obra importada cuja prancha de fôrmas tem seções rebatidas (SECVIGA) caía nisso.

O que mudou:
- `modelo.nomear_cortes_sem_titulo`: corte rebatido («local», sem título no desenho) recebe R1, R2, …, fora da
  sequência de letras, para os cortes automáticos do edifício na emissão continuarem A-A, B-B; os demais, a próxima
  letra livre. A planta e as pranchas não mudam.
- Chamado na importação (depois de ler os cortes rebatidos) e na abertura do arquivo: obra já importada e salva com o
  defeito abre corrigida, sem reimportar e sem perder dados da ponte.
- `modelo.proxima_letra_corte` passa a ser a regra única de letras (o comando Corte da tela usa a mesma).

Testes: `tests/test_tqs_cortes_rebatidos_titulo_13_12.py` (importação pela pasta do TQS com dois cortes rebatidos na
Cobertura sem erro de validação; arquivo salvo com o defeito abre corrigido). Rodados também os testes de cortes,
importação pela pasta e emissão EO.2.

Pendências: nenhuma.
