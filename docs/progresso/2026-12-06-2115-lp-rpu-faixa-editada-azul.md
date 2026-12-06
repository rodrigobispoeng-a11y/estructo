## 06/12/2026 — LP: RPU e faixa editadas em azul

Pedido do Eng. Rodrigo (06/12/2026 21h05–21h07 UTC): no EAGLPRO a RPU nasce verde e fica azul depois de editada (duplo
clique, elevação e volta à planta); no editor de faixas das lajes a faixa gerada é verde e a editada era magenta;
«podemos padronizar e deixar uma cor azul também».

- `RegiaoProtensaoUniforme.editada` (fora da assinatura do «Detalhar todas») e `protensao_lajes.rpu_editada`: editada,
  com perfil editado ou detalhada pelo «Detalhar todas».
- Editor de lajes protendidas: RPU verde ao ser lançada, azul depois de editada; o duplo clique na RPU abre a elevação
  dela (como o EAGLPRO; os dados pelo «Alterar RPU»); sair da elevação (ou trocar de RPU nela) grava a marca num
  comando que o Ctrl+Z desfaz.
- Editor de faixas das lajes: faixa editada em azul (`visualizar.COR_FAIXA_EDITADA`, o mesmo azul da RPU), em vez de
  magenta; a gerada no processamento continua verde.

Pendências: aguarda ok visual.
