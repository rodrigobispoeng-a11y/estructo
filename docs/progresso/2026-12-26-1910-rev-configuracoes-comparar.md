## 26/12/2026 — REV: Configurações, comparação com o TQS e fator da ligação

Terceira parte da revisão das telas (ligações, perfis metálicos, configurações e comparação lidas inteiras).

- Configurações: mudar só o tamanho do texto, o nível da IA, o servidor MCP ou «Ocultar os comandos em construção» deixava o OK desligado
  («Nada alterado»), e a mudança só se gravava junto com outra. Todos os campos ligam o OK.
- Comparar com o TQS: trocar a pasta, a planta ou o pavimento deixava a comparação anterior na tela, e o CSV saía com o nome da planta nova.
  Agora ela sai da tela, e uma comparação vazia limpa a tabela, o gráfico e as hipóteses e diz o motivo.
- Ligação viga-pilar pré-moldada: depois de «Aplicar na viga», o «fator em uso» do alto continuava o de quando a janela abriu.

Testes: `test_configuracoes`, `test_comparar_tqs_janela` (novo) e `test_calculadora_ligacao_pre6c`; os novos falham no código de antes.
Pendência: a janela da comparação mostra os esforços em kN e kN·m; passar para tf muda a tela e espera o ok visual.
