## 26/12/2026 — REV: o edifício novo leva o vento e os estilos do template

Revisão das telas linha a linha.

- «Criar com base em template»: S1, S2, S3, turbulência, excentricidade, casos de vento, cobertura e paredes do template não entravam; o edifício saía com os padrões. O V0
  continua fora, porque é do local da obra: fica o que já estava na janela.
- Os estilos de plotagem, as hachuras e as opções da planta de cargas do template também se perdiam.

Testes: `tests/test_rev_template_edificio.py` (o oráculo é o edifício salvo como template).

Obras já lançadas: conferir a aba Vento dos edifícios criados com base num template.
