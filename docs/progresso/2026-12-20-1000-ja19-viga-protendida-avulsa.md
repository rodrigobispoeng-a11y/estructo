## 20/12/2026 — JA.19: viga protendida avulsa sem importar o processamento das vigas

Perfil da 1ª abertura da calculadora de viga protendida na OBRA-7 (nuvem, `PERFIL=1a`): 0,16 s no import de
`estructo.vigas.processamento` (dataclasses) feito por `_viga_protendida_escolhida` antes de conferir a seleção, e
0,14 s na varredura do `gc.get_referrers` ao fechar o diálogo da viga avulsa (fica para o JA.20).

- `JanelaPrincipal._viga_protendida_escolhida`: `processamento` e `vpro` importados só depois de achar a viga
  protendida escolhida.
- `tools/bench/perfil_comando_janela.py`: `PERFIL=1a` perfila a 1ª abertura (e o perfil não se perde mais quando a
  última abertura não é a perfilada).

1ª abertura (3 processos novos cada, alternados): 334–731 (mediana 507) → 247–319 (290) ms. Sem mudança de tela.
