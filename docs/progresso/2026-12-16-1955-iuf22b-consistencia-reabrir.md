## 16/12/2026 — IU.F22b: «Consistência da planta» volta a reabrir (janela guardada não é mais apagada)

**Pedido:** Eng. Rodrigo, 16/12/2026 — o botão «Consistência da planta» dava «RuntimeError: Internal C++ object
(PySide6.QtWidgets.QListWidget) already deleted».

**Causa:** a limpeza das janelas fechadas (IU.F22, `JanelaPrincipal._liberar_janelas_fechadas`) só apaga a janela que
ninguém guarda, conferindo com `gc.get_referrers`. Essa função não enxerga a geração permanente, e o `coleta_lixo`
congela (`gc.freeze`) a janela principal com o dicionário dos atributos. A janela da consistência aberta pelo «!» da
barra de estado (fora de comando), fechada e guardada em `janela_consistencia` parecia solta no comando seguinte e era
apagada; a próxima Consistência da planta usava a janela morta.

**O que mudou:**
- `_liberar_janelas_fechadas` confere também os atributos da janela principal (e, um nível abaixo, listas, tuplas,
  conjuntos e valores de dicionários guardados neles) antes de apagar; a conta só roda quando há candidata.
- `mostrar_janela_consistencia` e `alternar_janela_consistencia` refazem a janela se ela tiver sido apagada (rede de
  segurança).
- Varredura: é o único lugar do código que decide apagar pelo `gc.get_referrers`; as demais janelas flutuantes guardadas
  em atributo da principal ficam cobertas pela mesma correção; as do editor de documento usam `destroyed` e não são
  filhas diretas da principal.

**Teste:** `tests/test_janelas_liberadas_iuf22.py::test_janela_guardada_fica_com_a_principal_congelada_pelo_coletor`
(com `gc.freeze` como o app.py; falha sem a correção, passa com ela). Testes da consistência e da aba Modelo: 25 passam.

**Pendências:** nenhuma.
