## 25/12/2026 — MET.20a: tipo de estrutura «Metálica»

- Dados do edifício › Tipo de estrutura ganha «Metálica» (`modelo/pre_moldado.py`, `METALICA`, `e_metalico`). Grava no arquivo e entra na
  assinatura do processamento; os dados do pré-moldado não entram. Edifício de concreto não muda.
- No edifício metálico a ribbon, as etapas, os atalhos e a linha de comando ficam só com o que serve a ele (D-3070). Com dois edifícios no
  projeto, a ribbon acompanha o pavimento de trabalho. A busca diz por que o comando está fora.
- Vigas e pilares lançados continuam de concreto até a MET.20b, que põe o perfil do catálogo na barra.
- Testes: `tests/test_edificio_metalico_met20a.py`.
