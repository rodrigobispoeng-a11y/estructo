## 28/11/2026 — Piscina: detalhamento com prainha (fundo em degrau, D-833)

- `piscina_fundo_desenho.documentos`: plantas positiva e negativa por laje do fundo; paredes filtradas por fundo e altura
  pela laje da própria parede.
- `piscina_desenho._corte`: várias lajes cortadas, cada parede na sua laje, faces «+»/«−» da parede do degrau, plano do
  corte no meio da maior laje; croquis das verticais na cota da laje da parede.
- `armacao`: sem L de canto entre paredes colineares; horizontais em faixas por fileira (`Trecho.primeira`), com
  traspasse ℓ0t (α0t = 2,0) no degrau, formas U, L e reta.
- D-831 e D-832 fechadas pelos cartões («Só o L»; lâmina 3 cm).
- Teste `tests/test_piscina_prainha.py` com contas à mão (ℓ0t 95,3 cm, L 48/311, fileiras por cota).
