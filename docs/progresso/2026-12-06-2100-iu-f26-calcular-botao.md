## 06/12/2026 — IU.F26: calculadoras individuais só calculam pelo botão Calcular

Pedido do Eng. Rodrigo (06/12/2026 16h58 Cuiabá): «Sobre as calculadoras individuais: deixe todas com botões de
calcular, ao invés de fazer isso em tempo real».

- Calculadora de viga, pilar isolado, viga/laje protendida e seção à flexão composta oblíqua deixaram de recalcular a
  cada campo: ganharam o botão «Calcular» (F5) no cabeçalho, como as de laje, estaca, sapata, bloco, muro, punção,
  escada e chumbamento, que já eram assim. Mudar um campo marca a faixa de estado como «Desatualizado» (o resultado
  anterior fica na tela até o Calcular); a visibilidade dos campos (forma da seção, seção T) continua imediata.
- Helper comum `ferramenta_isolada.botao_calcular` e `marcar_desatualizado`. Some o rodapé «Atualização automática».
- A calculadora de viga protendida (V-PRO, editor de cabos) já só recalculava por ação explícita; o editor da viga
  alavanca segue atualizando o desenho (é editor de documento, não calculadora).
- Testes das janelas ajustados para clicar no Calcular depois de mudar a entrada.
