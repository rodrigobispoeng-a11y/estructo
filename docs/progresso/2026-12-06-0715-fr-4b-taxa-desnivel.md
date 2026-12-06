## 06/12/2026 — FR.4b: taxa do negativo sobre a viga de desnível (FR-LAJ-11, D-1165)

- Conferência do projeto ganha o FR-LAJ-11 (procedimento França 9504): em cada viga entre duas lajes maciças de níveis
  diferentes, a maior taxa ρ = As/(b·d) do negativo que a atravessa, com d da laje mais fina; até 1,0 % OK, até 1,2 %
  «consultar o responsável», acima «rever o trecho». Critérios `lajes_desnivel_taxa_consultar` e `_rever`.
- Revisor reprovou a 1.ª rodada (barra sem faixa dava OK calado; laje fora do painel sumia): barra sem faixa vira «conferir à mão», `grupos` contam, lajes fora do painel entram na observação.
- Testes: tests/test_conferencia_lajes_desnivel_fr4b.py (8, oráculos de taxa à mão: φ12,5 c/7 em h = 10 → 2,55 %;
  φ8 c/7 → 1,01 %; h = 12 → 0,79 %); contagem de itens da FR.1b/FR.1c sobe para 11 FR-LAJ.
- Sem mudança de desenho. O ROADMAP marca a FR.4b quando o #1007 (FR.4a, que cria as linhas) mesclar.
