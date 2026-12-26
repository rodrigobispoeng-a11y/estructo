## 06/12/2026 — PB.6: viga e pilar fictícios, níveis auxiliares e escadas na ponte TQS

Fila da ponte completa e sem perda (T.13), itens A13 e B4–B6 do levantamento. API lida no pacote oficial tqs-3.0.23
(só leitura, no notebook; o texto fica em `privado`). D-1174.

O que mudou:
- `estructo/tqs/importar_ldf.py`: a viga `FIC` (gerada pelo TQS para o apoio da escada no pavimento de baixo) não
  entra; as escadas importadas ganham os apoios pela geometria (`_apoios_das_escadas`, viga real de qualquer planta no
  nível da ponta); pilar `FICTICIO` → `Pilar.ficticio` e «Detalhar» desligado.
- `estructo/modelo/elementos.py`: `Pilar.ficticio` (dado do TQS guardado para a ponte).
- `estructo/tqs/ida.py`: níveis auxiliares da planta, pilar fictício/«Detalhar», escadas (registro e metade da carga
  em cada ponta, na viga de apoio como carga em trecho marcada «escada» ou como carga linear da planta/PAX). Escadas
  saem de `FORA_DA_FATIA`.
- `tools/tqs_ponte/montar_no_tqs.py`: `pisos_auxiliares` (SetAuxiliaryFloorsNumber/Underneath), `pax` (o
  `auxiliaryFloor` do objeto recém-criado: viga, laje, carga), `pilar_detalhe` (isFictitious, isDetailable).
- `tools/tqs_ponte/ler_do_tqs.py` e `estructo/tqs/volta.py`: rebaixo dos pisos auxiliares lido pela API troca o
  deduzido.
- `estructo/tqs/atualizar_original.py`: carga da escada descontada da viga do TQS, nível auxiliar de viga e laje,
  pilar fictício e desnível dos PAX (linha «Fica») na fusão de três vias.
- `tools/tqs_ponte/rodada_pb6.py`: preparar/conferir EST-PB6.
- Testes: `tests/test_tqs_ponte_pb6.py` (10, oráculos à mão), `test_viga_ficticia_com_desnivel_por_no` passa a cobrar
  que a FIC não entra.

Rodadas no TQS V26.8.42 (notebook, segundo plano): EST-PB6 a EST-PB6E. Achados (D-1174): o PAX só grava com a planta
marcada «com elementos inclinados» e, gravado, derruba o FXEXTME (vai como rebaixo no nível da planta); G e Q da
escada no mesmo trecho em dois objetos derrubam o FXEXTME (vão num objeto só); LDF com 2 casas (desconto com meia
unidade); viga do PAX não divide laje. Pilar fictício confirmado («NDETALHAR FICTICIO»). Rodada EST-PB6E: FXEXTME em
todas as plantas, uma DIP por trecho, RESULTADO: CONFERE. Na mesma tarde a vigia do TQS (janelas.py) estava cega desde
05/12: PR #1022.

Pendências: nenhuma da PB.6; próxima PB.7.
