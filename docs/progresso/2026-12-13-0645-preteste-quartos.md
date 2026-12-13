## 13/12/2026 — Fila: pré-teste com muitos afetados em duas metades seguidas por parte

Mesmo com 3 processos (#1535), o pré-teste dos PRs que escolhem a suíte inteira (#1528 núcleo Rust, #1538) caía com
«runner has received a shutdown signal» perto de 90 % da parte: a memória cresce ao longo de uma rodada longa do
pytest. Com mais de 400 afetados, cada uma das 2 partes roda agora em duas rodadas seguidas do pytest (quartos da
suíte, `CI_PARTE` 1/4 e 2/4 na parte 1, 3/4 e 4/4 na parte 2), cada uma com processos novos; juntas as duas partes
cobrem a suíte inteira. PR pequeno segue como antes.
