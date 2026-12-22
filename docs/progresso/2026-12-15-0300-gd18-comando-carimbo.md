## 15/12/2026 — GD.18 primeiro comando da folha sem refazer a cópia do carimbo

**O que mudou**
- `estructo_ui/folha/desenho_vista.py`, `_grupo_fixo`: a cópia pronta do carimbo e da tarja é feita só na linha de
  fundo (`de_baixa_prioridade`). A aba pede o molde a cada redesenho (`_plano_da_folha`). Depois que o 1º comando
  levava a cópia pronta, o GD.16 refazia outra ali mesmo, na linha da tela: +15–20 ms no 1º comando de cada folha.
- `Molde._copias(nativos=)`: os itens do próprio Qt (cena de rascunho, nova a cada cópia) só na cópia pronta da linha
  de fundo. Na linha da tela, as classes do Python. Criar pelo Qt custa ~2,5 vezes mais (10 mil caminhos: 50 × 20 ms),
  e uma única cena de rascunho ficava mais lenta a cada item, sem laço de eventos na linha de fundo.

**Medida (OBRA-3, mover detalhe, P95 de 6 comandos, nuvem)**
- Todos os tipos: 25–47 ms. Antes: 1º comando de 45–64 ms; lajes positiva 62 ms no GD.14.
- Abrir folha: igual ao GD.17 (fôrmas 301 ms, demais 150–273 ms).
