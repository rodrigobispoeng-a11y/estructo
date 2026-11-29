## 28/11/2026 — Calculadoras: campo numérico e seção de formulário comuns (simplificação)

- `ferramenta_isolada.campo_numero` (QDoubleSpinBox pt-BR com faixa, casas e unidade) e `secao_formulario` (seção
  recolhível com formulário, rótulo None ocupa a linha) no lugar das cópias de `_numero` e `secao` nas calculadoras de
  escada, estaca, laje, muro e punção (cinco cópias de cada a menos). Sem mudança de comportamento.
- Pilar e sondagem ficam como estão (a seção do pilar guarda o formulário de cada campo; mudar exige o teste dela).
- Testes das calculadoras, `test_aparencia_controles` e `test_etapas`: 133 passaram.
- Faixa de estado: `FaixaEstado.definir(..., nao_atende=True)` troca o ✓ verde por ✕ vermelho quando o resultado atual
  tem verificação que não atende (o estado continua «Atualizado»; estado nunca só por cor). Ligado nas calculadoras de
  escada, estaca, laje, muro e punção; captura `docs/capturas/P12c-escada2-patamar-flecha.png` refeita.
