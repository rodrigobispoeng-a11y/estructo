# 22/11/2026 14h00 Cuiabá: S.5, armadura das nervuras do shaft e reforço das aberturas (treliçada)

Pedidos do Eng. Rodrigo (22/11/2026): «Adicione a armadura transversal nas nervuras e o reforço das aberturas»; «a ordem
dos blocos EPS fique abaixo dos demais elementos do desenho» (desfeita a interrupção das linhas sob os textos).

- `estructo/lajes/aberturas.py`: nervura b × h (flexão, cortante sem estribos por 19.4.1, detalhamento) e reforço das faces com bitola mínima e comprimento além da face nos critérios (D-447 itens 8 e 9).
- `lajes/processamento.py`: `nervuras_armadas`, `reforcos_aberturas`, `vazios_laje` na laje treliçada.
- Desenho: `laje_desenho.ferros_das_nervuras`; positiva (montagem) com `aplicacao["formato_ferros"]` = laje
  (`ferro_desenho.formato_dos_ferros`, usado no DXF e na tela); tipo da vigota vai para o outro lado da vigota quando
  uma chamada ocupa o vão; nome da laje se afasta 0,40 m do shaft com reforço.
- Blocos de EPS: primeiros no documento e logo depois das hachuras no DXF da folha.
- Testes: oráculos manuais da nervura e do reforço; desenho do shaft; ordem dos blocos.

Pendente: ok visual do Eng. Rodrigo (PR #563 em rascunho); armadura das nervuras de shafts sem fôrma unidirecional.
