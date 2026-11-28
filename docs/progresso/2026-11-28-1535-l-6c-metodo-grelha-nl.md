## 28/11/2026 — L.6c: grelha não linear incremental nas flechas de vigas e lajes

D-821 decidida pelo Eng. Rodrigo (cartão, 15h29 Cuiabá): incremental com relaxação. `els_grelha.resolver_pelo_criterio`
lê `grelha_nl_metodo` (padrão «Incremental com relaxação»; «Secante (D-404)» como opção) e `grelha_nl_etapas` (padrão 1)
e substitui o `resolver` nas flechas das vigas, na vibração das vigas e nos modos fissurados. Contagem de critérios
251 (+2). Testes de vigas, modal, global e critérios passam (173). Pendência: a thread TQS × Estructo troca a chamada
em `flechas_grelha.calcular` para `resolver_pelo_criterio`.
