## 16/11/2026 — Fase T: importação de edifício detalhado do TQS (planejamento)

Pedido do Eng. Rodrigo em 16/11/2026 (chat do projeto): depois que a edição, o detalhamento e a emissão estiverem
prontos, sem análise nem dimensionamento, importar um edifício do TQS com as armaduras já verificadas e detalhadas lá,
montar as plantas de fôrmas no Estructo, detalhar as fôrmas por ele e emitir as armaduras vindas do TQS.

O que mudou (só documentação, nada implementado):
- `docs/PLANEJAMENTO.md` v0.19: entrega intermediária RT (seção 2), seção 13.8 com fontes, escopo, aceite e o que fica
  fora, gate G11T e dependência (16), backlog P1 (18), riscos R13 a R16 (20.1), decisão D-10 (20.2) e histórico (23).
- `docs/ROADMAP.md`: fase T (T.0 a T.10), antes da fase F.

Escolha registrada: o caminho principal da geometria é o LDF (textual, já lido no K.7a/K.7b para o Mod-Padrão, D-98),
com o DXF da planta de fôrmas como reserva e conferência; para as armaduras, ferros do Estructo conferidos contra a
tabela de ferros do próprio DXF, com reserva como desenho.

Pendências: T.0 (edifícios de teste e tolerâncias) é ponto de validação e só abre quando a fase começar.
