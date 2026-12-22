## 16/12/2026 — IU.F123 Conferência das figuras em blocos

Pedido: Eng. Rodrigo (15/12), modelador até as metas avançadas (comandos ≤ 50 ms). Depois do IU.F122, o passo das
figuras do redesenho do grip no LAZER da OBRA-7 ainda custava ~10 ms de CPU, quase tudo em laços Python por ~3.500
figuras para refazer uma: a fila por chave (`antigos`), a conferência de cada figura, o primeiro item da próxima, os
dicionários repostos e a soma das entradas.

O que mudou (`estructo_ui/planta/desenho.py`):
- `_plano_em_blocos`: as figuras são comparadas com as do desenho anterior em C (`compress`/`map(is_not, ...)`); só passam
  pelo passo do laço (`_passo_lento`) as que mudaram, as que o laço sempre confere (laje, cortina, vizinho, valor que não
  depende só da figura, marcadas no desenho anterior), as dos elementos sujos (o grip marca a viga) e as que uma lenta
  tira da fila. Entre elas, `("b", início, fim)`: os segmentos ficam todos, menos os até o último que ficou, como no laço.
  Figura a mais ou a menos (lançar, apagar): depois do primeiro lugar diferente, a comparação é deslocada pela diferença
  (no laço a figura achava o mesmo segmento pela chave, com o mesmo valor).
- Volta ao laço de sempre (`_plano_figura_a_figura`, o código do IU.F122) com chave repetida no desenho anterior ou
  partes lidas mudadas.
- O laço final copia os blocos por fatias (segmentos, marcas) e soma as entradas pelo prefixo guardado (um campo de 32
  bits por dicionário); `coerente` confere cada dicionário como antes.
- Tudo visível no modelo de vista: as figuras visíveis são a lista inteira (sem passar figura por figura).
- `_apoios_perto`: a caixa de cada viga e pilar guardada pelo objeto entre um redesenho e outro.

Prova: `tests/test_figuras_em_blocos_iu_f123.py` (oráculo: o laço figura a figura rodado no mesmo estado, e a planta
desenhada inteira) e `tools/bench/igual_plano_blocos.py` (o mesmo nas obras reais, com comandos aleatórios): OBRA-7
LAZER/GARAGEM/TÉRREO, OBRA-2 COBERTURA, OBRA-3 TÉRREO/SUPERIOR, 454 redesenhos com plano igual e 42 retratos iguais à
planta inteira.

Medida (LAZER da OBRA-7, `medir_modelador.py PASSOS=1 CPU=1`, A/B alternado main × ramo, n = 20, 3 rodadas): passo das
figuras 10,0 → 4,6 ms; passos do redesenho 31,6/33,4/32,2 → 28,7/27,3/27,5 ms; «depois» do grip P50 47,8/51,1/48,9 →
44,9/43,8/43,8 ms (P95 59/56/53 → 49/48/49). Apagar viga 37,9/39,2 → 31,7/32,3; mover viga 63,3/65,0 → 59,6/59,0.

Pendências: cargas (~4,5 ms), desenhos (~4), vazios (~3,5), o resto do passo das figuras (lajes em `_valor_da_figura`
~1,4), o bloco das figuras do pavimento (~17 ms, vigas por partes ~10) e a pintura.
