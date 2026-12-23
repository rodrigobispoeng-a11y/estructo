## 23/12/2026 — P.12e3: Conversor de unidades

- `estructo/conversor.py`: 11 grandezas (força, momento, pressão e tensão, carga por metro, peso específico, coeficiente de reação,
  comprimento, área, área de aço, área de aço por metro e inércia), com os fatores montados das unidades de força e comprimento.
- As GRANDEZAS do projeto não mudaram: a janela de unidades do projeto continua com as mesmas opções.
- Tela `conversor_unidades.py` no grupo «Unidades» da aba Calculadora: converte ao digitar, sem Calcular; duplo clique copia.
- A aba Calculadora tem no máximo 8 grupos: a Escada passou para o grupo «Lajes e escadas», com a Punção.
- Testes: `test_conversor_unidades_p12e3.py` (valores à mão, coerência dimensional pelo nome da unidade e a tela).
- Captura: `docs/capturas/P.12e3-conversor.png`. Falta o ok visual do Eng. Rodrigo.
