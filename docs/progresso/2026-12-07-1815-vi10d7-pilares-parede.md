## 07/12/2026 — VI.10d7: desempenho dos pilares-parede da OBRA-4

Thread «Acelerar os pilares-parede da Park View». Medição na nuvem (4 núcleos, 15 GB), pórtico da OBRA-4 resolvido
uma vez e guardado; só o dimensionamento dos 14 pilares-parede (266 lances, uniformização incluída).

Diagnóstico:
- Não era a uniformização sozinha: dois gargalos e a memória.
- (1) Nos lances em que a faixa da 15.9.3 governa, `verificar_faixas` era a última verificação e recusava arranjo após
  arranjo DEPOIS da verificação inteira das seções do lance. P14 (lance do 02-01_PAV-LAZER): 26 arranjos passavam nas
  seções (~6 s cada) e caíam na mesma demanda (faixa L1-3, ELU17): 189 s num lance.
- (2) A uniformização entre lances refaz o lance inteiro (3 buscas: estribo mínimo, estribo final, torção). O PG.22
  guardava só as recusas, e só das últimas 64 buscas: na OBRA-4 a uniformização vem depois de ~800 buscas, tudo
  esquecido; e o arranjo que passa (e os recusados pela faixa) era sempre refeito. P14: 26 lances refeitos, 299 de 575 s.
- (3) A memória dividida das seções (IU.F16) crescia ~108 MB por lance de parede (~380 mil planos de ruína, ~285 bytes
  cada) até o teto de 400 seções: o processo passava de 4 GB, e com 2–3 processos faltava memória (por isso a OBRA-4
  rodava com 1 processo).

Correções (PR #1092):
- `FiltroFaixas.previa` (D-1267, decisão do Eng. Rodrigo no cartão): a demanda que recusou o arranjo anterior é testada
  antes das seções nos arranjos seguintes. Mesma armadura; muda só o motivo de alguns arranjos descartados.
- PG.22 guarda também os aproveitamentos do arranjo que passou; `primeira_falha_das_faixas` guardada pelos argumentos;
  `_AVALIADOS_MAX` 64 → 2048. Bit a bit igual (lance repetido: 11 s → 0,0 s).
- `_POR_CONTEUDO_ENTRADAS_MAX` = 1 milhão de entradas (~280 MB) além das 400 seções.

Medição (14 pilares-parede, 266 lances; as rodadas dividiam a máquina):
| Versão | Processos | Tempo |
|---|---:|---:|
| main (1036c98) | 1 | 9 420 s |
| só a prévia das faixas | 1 | 8 606 s |
| PR completo | 1 | 7 163 s (−24 %) |
| PR completo | 3 | 2 826 s (−70 %), pico de 3,7 GB na máquina |

Resultado: os 266 lances iguais à main no repr inteiro sem a lista de recusados (8 lances com erro, iguais); a lista
de recusados difere em 3 lances (motivo da faixa, D-1267); 1 e 3 processos dão o mesmo resultado.

Testes: `tests/test_pilar_parede_previa_vi10d7.py` (5); pilares, arranjos e uniformização: 844 passam.

Pendências: rodar a OBRA-4 inteira de novo com `--processos 3` (agora cabe na memória) na próxima rodada do VI.10.
