## 27/11/2026 17h UTC — planta de fôrmas e corte esquemático como desenhos da folha

- «Eu não achei uma forma de inserir as plantas de formas e o corte esquemático na folha correspondente» (12h35
  Cuiabá). Antes, a folha de fôrmas era só um contêiner: a planta entrava direto no DXF/PDF ao Emitir (P.7l) e o corte
  não entrava. Decisão do Eng. Rodrigo no cartão: «Desenhos na folha (como os detalhes)».
- `estructo/desenho/planta_folha.py`: documento `planta_formas` / `corte_esquematico` com o DXF da tela guardado
  (mm do modelo, comprimido em `aplicacao["dxf"]`) e um retângulo na caixa dele; `saida_folha.dxf_da_vista` devolve o
  DXF guardado. `trocar_dxf` e `mesmo_desenho` para refazer.
- «Gerar detalhamento › Fôrmas» (`gerar_folhas._planta_e_corte`): cada folha de fôrmas escolhida, nova ou já
  existente (inclusive emitida), recebe a planta (escala da vista; não cabendo, a seguinte, D-645) e o corte
  esquemático com o pavimento destacado, centrado na área reservada a ele (não é conflito estar ali).
- Emitir refaz a planta e o corte das folhas escolhidas pelo modelo atual antes de gravar (só o que mudou entra no
  desfazer). Duplo clique na planta abre o modelador do pavimento; no corte, os Dados do edifício.
- Testes: `tests/test_planta_corte_na_folha_27_11.py`. Capturas `emissao-27..29`.
