## 28/11/2026 — U.15j (M.4b) Arranque da sapata com o Ø do pilar

- `fundacoes/sapatas/processamento.py`: `bitola_do_arranque(pilares, ids)` pega o maior Ø (com as barras de canto) do
  lance mais baixo de cada pilar que nasce na sapata, no processamento dos pilares; `processar(..., pilares=None)`
  passa o Ø a `calculo.calcular_sapata(phi_pilar_mm=)` → `motor.projeto` (`materials.column_bar_diameter`). Sem o
  processamento dos pilares, ou com um pilar sem lance dimensionado, o arranque segue NÃO VERIFICADO.
- `execucao_global.py`: o passo das sapatas (que vem depois dos pilares) recebe `r.pilares`.
- Memorial: a seção «Arranque dos pilares» da sapata sai com ATENDE ou NÃO ATENDE e a conta do motor
  (ℓb,nec × h − c − Øx − Øy − 3,5·Øp, 22.6.4.1.2); a pendência some.
- Testes: `tests/test_memorial_m4b_arranque.py` (3, oráculo à mão: Ø16 não atende em h = 60 cm, Ø12,5 atende);
  `test_andamento_global.py` compara agora com a sapata processada com os mesmos pilares.
- Pendência: U.15k (viga alavanca, corrida, bloco flexível).
