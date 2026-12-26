## 26/12/2026 — REV.2: resultados da sessão que ficavam na tela sem valer

Revisão linha a linha de `estructo_ui/principal/` (processamento, verificação do elemento, tela inicial, armaduras).

- Abrir outro projeto, ou reabrir o mesmo arquivo, larga os processamentos, os relatórios, o painel e as folhas abertas do anterior. A aba do
  modelador passa a levar o nome do edifício novo.
- Pavimento ou grupo que dá erro no processamento perde o resultado antigo, que continuava na tela como se fosse o de agora.
- O aviso «modelo mudou depois do resultado» olha a marca do grupo do próprio elemento (vigas, pilares, sapatas, blocos), e não a do último
  processamento, que podia ter rodado só outro grupo.
- A central de verificação recebe só as vigas dos pavimentos do edifício processado.
- `JanelaPrincipal` tinha dois `_marca_do_modelo`, e o segundo (AS.2, #2459, de 26/12) encobria o primeiro (IU.F43): critério, material ou valor do
  painel Propriedades mudado depois do processamento não marcava o resultado como desatualizado, e o estilo do 3D trocado durante o salvamento automático saía
  marcado como salvo sem estar no arquivo. Ficou só o primeiro. Teste novo impede nome repetido na mesma classe; `_gira`, repetido igual em
  `verificacao_edificio.py`, saiu.

Sem mudança de aparência nem de cálculo.
