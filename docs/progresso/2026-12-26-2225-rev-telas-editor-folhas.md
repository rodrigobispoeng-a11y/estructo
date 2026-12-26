## 26/12/2026 — REV: editor de armaduras e folha sem comando esquecido

Revisão linha a linha de `estructo_ui/desenho2d` e `estructo_ui/folha`, lidos inteiros.

- Ponta do ferro presa ao cursor (clique sem arrasto): ligar outro comando, desfazer ou trocar de detalhe agora a larga. Antes, o clique dado para o comando novo mudava a
  ponta do ferro.
- Número começado e não usado («12», clique) não se junta mais ao do comando seguinte («5» virava 125).
- Punção e faixas de laje: Esc, Selecionar, outra ferramenta ou outra planta encerram a espera do clique.
- «A armadura está abaixo da calculada. Gravar assim mesmo?» com «Não»: o pedido de fechar (igualar, novo, salvar como, outra planta) é esquecido. Antes ele valia no OK seguinte.
- Viga: «Duplicar», «Juntar» e «Agrupar» num estribo ou na armadura lateral avisam e não mudam nada. Antes viravam pedido de barra longitudinal.
- Propriedades: sair de um campo sem mexer não grava o valor arredondado dele; objetos de níveis diferentes mostram o nível em branco.
- Folha: o desenho inserido fica escolhido sozinho (antes o de antes ficava junto, e arrastar ou apagar levava os dois). «Descartar» só desfaz o que a aba da folha fez, e
  avisa quando sobra alteração.

Testes: `tests/test_rev_editor_pendencias.py`. Sem mudança de cálculo nem de aparência.

Conferir: vigas com «Duplicar» usado em estribo (pode haver barra longitudinal a mais) e folhas fechadas com «Descartar» depois de Ctrl+Z.
