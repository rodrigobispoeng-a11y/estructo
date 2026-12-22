## 13/12/2026 — IU.F64/IU.F65 (M3, M4, M6): planta refeita só perto do que mudou e histórico mais leve

Frente «Modelador sem travar» (meta do Eng. Rodrigo, 12/12: mover viga, pilar, laje e trocar de pavimento abaixo de
100 ms). Itens M3, M4 e M6 do 2º diagnóstico de desempenho (RANKING-DESEMPENHO-2026-12-12).

## O que mudou

- IU.F64 (M3) `estructo/planta.py`: `figuras_da_planta` passa as vigas por `_vigas_da_planta_guardadas`. As figuras
  das vigas do pavimento ficam guardadas com a assinatura de cada viga, a caixa (eixo + largura + excentricidade), as
  lajes (assinatura e caixa do contorno), as figuras dos pilares e os níveis auxiliares. No comando seguinte só as
  vigas a até 1 m do que mudou, e as que encostam nelas (as faces vistas de `arestas_visiveis` leem o contorno das
  vizinhas), são refeitas; a conta roda com elas e mais duas voltas de vizinhas. Mudou mais de meia planta, ids
  repetidos ou níveis auxiliares: conta inteira. Com `ESTRUCTO_CONFERIR_PLANTA=1` (ligado no `conftest`) cada conta
  por partes é conferida contra a inteira e a diferença levanta erro.
- IU.F64 `vazios()`: guardados pelo valor dos eixos e contornos das lajes (4 últimos).
- IU.F64 `estructo_ui/planta/cargas.py`: os itens das cargas ficam guardados por grupo (região, área, linear, viga,
  pontual, reservatório, cobertura, impacto) com o valor de cada carga e o contexto (cena, escala, fundo); o grupo
  igual volta à cena com os mesmos itens, o que mudou é desenhado de novo.
- IU.F64 `desenho._desenhar_as_figuras`: a soma de coerência numa passada.
- IU.F65 (M4) `Historico._instantaneo(edificio, dif)`: guarda os campos só dos objetos que o comando altera ou apaga
  (as listas continuam inteiras); com `DesenhoPlanta` ou `GrupoTitulosPlanta` na diferença, instantâneo inteiro.
- IU.F65 (M6) `Historico.validar_agora(logo_a_seguir=True)`: a conferência adiada da janela marca a validação como
  recém-feita e o `problemas` seguinte não refaz o retrato do projeto.
- Teste novo `tests/test_planta_por_partes_m3.py` (7 casos): por partes = inteira depois de mover, desfazer, refazer,
  alterar e apagar; sem mudança volta os mesmos objetos; a conferência acusa diferença; cargas por grupo = desenho
  inteiro; instantâneo só do que mudou (com volta atrás); retrato pulado uma vez depois da conferência.

## Conferência

- `igual_planta.py` (50 comandos sorteados, conferência ligada) em 10 obras, sementes 1 a 5: nenhuma diferença. A
  semente 4 achou numa obra a viga diagonal cujas faces vistas dependiam de uma vizinha a 2,5 m do que mudou: daí a
  volta das vigas que encostam nas refeitas.
- `igual_cena.py` (cena do modelador × cena desenhada inteira): 10 obras iguais, salvo diferenças que a main também
  tem (ordem de empilhamento de um rótulo de pilar, tracejado das cubetas, polígono não triangulável nos vazios de
  uma obra).
- ~900 testes do modelador, planta, histórico, cargas, conferência e consistência verdes.

## Medidas (OBRA-7, 04-TÉRREO, 69 vigas, janela real no xvfb, só planta, 20 repetições, P50/P95 em ms)

| comando | síncrono antes | síncrono depois | até o quadro antes | até o quadro depois |
|---|---|---|---|---|
| mover pilar | 137/200 | 81/105 | 205/299 | 136/171 |
| Ctrl+Z | — | 77/112 | 200/238 | 130/192 |
| Ctrl+Y | — | 80/104 | 199/236 | 134/169 |
| mover viga | — | 121/159 | 228/250 | 181/217 |
| Ctrl+Z viga | — | 101/131 | 206/226 | 158/206 |

Cronômetros (mover pilar): `planta.aplicar` 108–120 → 71 ms (figuras 45 → 24), `executar` 9–15 → 1,7 ms, pintura
~50 ms (item M1a, outra frente). Roteiros: privado/DESEMPENHO/m3/ (mover.py, igual_planta.py, igual_cena.py).

## Pendências

- Pintura da planta (~50 ms) = M1a (camada transitória + imagem guardada), frente própria.
- Mover viga ainda refaz ~25 vigas na OBRA-7 (figuras 36 ms): refazer as que encostam só quando o contorno da
  refeita mudou de fato (2ª passada) e `_desenhar_as_figuras`/desenhos (~20 ms) são as próximas fatias.
