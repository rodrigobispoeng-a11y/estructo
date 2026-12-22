## 11/12/2026 — IU.F32: IFC lido fora da linha da tela

- Vigia do notebook (06–11/12, v0.1.1586): a leitura dos IFC das outras disciplinas travou a tela até 35 s.
- `JanelaVista3D._refazer_ifc` e `carregar_ifc` e `JanelaPrincipal.verificar_interferencias` chamam `ler_ifc` (domínio
  puro, guardado em `leitura_ifc`) por `em_segundo_plano.executar`, com a janela de andamento «Ler IFC»; erros de leitura
  voltam como antes (o modelo fica na lista em vermelho).
- Teste: `tests/test_ifc_disciplinas.py::test_ifc_lido_fora_da_linha_da_tela`.
