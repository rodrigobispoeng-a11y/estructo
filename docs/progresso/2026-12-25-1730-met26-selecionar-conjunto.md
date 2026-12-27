## 25/12/2026 — MET.26 Selecionar conjunto

Pedido do Eng. Rodrigo (25/12/2026): com uma peça escolhida, «Selecionar conjunto» marca todas as anexadas, em vermelho, e o conjunto se isola
ou se oculta.

- `modelo/conjunto_de_pecas.py`: anexada é a peça soldada na fábrica ou unida numa peça composta e, na tesoura e no pilar treliçado das macros,
  a barra da mesma treliça. Os parafusos que prendem o conjunto vão junto. Solda de obra e parafuso não emendam dois conjuntos.
- Vermelho na planta, no 3D e nas vistas de trabalho enquanto a seleção for o conjunto inteiro.
- Ocultar e isolar usam o estado da caixa de layers (IU.LM1), agora também por peça: todas as telas seguem, «Estado anterior» e «Reexibir
  todos» valem, e a barra de estado avisa. Dura a sessão; as pranchas saem completas.
- Layers novos «Chapas» e «Parafusos» (nasceram na MET.25, depois da IU.LM1).
- A «Estrutura 3D» das vistas de trabalho passou a desenhar e a escolher as chapas e os parafusos.
- Junta os PRs #2371 e #2372, com os conflitos entre eles resolvidos.

**Pendências:** nenhuma; aprovado pelo Eng. Rodrigo em 25/12/2026.
