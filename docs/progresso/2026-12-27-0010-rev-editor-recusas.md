## 26/12/2026 — REV: edição recusada, folha e planta negativa no editor de armaduras

- **Barra da viga recusada**: ao esticar, dobrar ou desenhar uma barra longitudinal no detalhe calculado, a recusa (da armação ou do
  modelo) só mostrava o aviso; o desenho ficava com a barra nova e a viga com a antiga. Agora a barra volta também no desenho.
- **Folha**: depois de tirar um desenho, a barra continuava com a escala dele habilitada.
- **Planta negativa na mesma janela**: os botões «Momentos positivos» e «Momentos negativos» e as faixas seguem a face da planta que
  entra; com as armaduras escondidas, elas continuam escondidas na planta nova.
- Testes em `tests/test_rev_editor_recusas.py`.

Conferir: detalhes de vigas em que o editor avisou «ferro inválido» ou recusou a edição: o desenho pode ter uma barra que a viga não tem;
«Refazer pelo cálculo» resolve.
