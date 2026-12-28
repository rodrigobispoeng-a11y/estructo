## 27/12/2026 — MET.25s: chapa parafusada no tubo, tubo redondo, viga de tubo e mísula dupla inclinada

- A aba «Soldas» confere a parede do pilar de tubo retangular puxada pelos parafusos da chapa de topo e empurrada pela mesa (D-4007).
- Viga soldada no pilar de tubo redondo: flexão e punção da parede, com a compressão do pilar e as vigas de lado. A solda passa a se medir em volta da viga, e não numa faceta da curva (D-4008).
- Viga de tubo retangular ou Ue na alma ou na parede do pilar (D-4009).
- Mísula dos dois lados na viga a mais de 12°: o binário é entre as duas mesas delas (D-4009).

Conferência: exemplo 3 do SCI P358 (437 e 862 kN), ensaio publicado de uma IPE 240 em tubo redondo, a Tabela 7.14 da EN 1993-1-8 como limite de cima, e contas à mão. Testes:
`tests/test_tubo_parafusado_e_redondo_met25s.py`. Capturas: `tools/bench/capturar_met25s.py`, em `docs/capturas/met25s-*.png`.

A revisão independente achou e ficou corrigido, com teste: a viga que passa por cima do tubo redondo se media num quadrado; a viga fora do eixo dele saía «Atende» sem aviso; a chapa de topo
nele não avisava; a punção com viga de tubo contava as duas bordas; a esbeltez que só falha com o pilar comprimido podia não aparecer. Na segunda rodada: a viga que entalha o topo do tubo, e o limite de d0/t0 com vigas dos dois lados, que não se aplicava.

Pendências: recorte da ponta da viga na curva do tubo redondo no 3D e na prancha; mísula no tubo redondo; viga de tubo redondo.
