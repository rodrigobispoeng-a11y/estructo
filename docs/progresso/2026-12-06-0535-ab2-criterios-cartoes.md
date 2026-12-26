## 06/12/2026 — AB.2 Central de critérios em cartões, com chaves e seletores

Pedido do Eng. Rodrigo (06/12/2026 00h55 Cuiabá): «menus organizados, com chaves seletoras de fácil manipulação e
uma tela mais clean». Novo `estructo_ui/janelas/criterios_cartoes.py`; a Central abre em «Cartões» e mantém a tabela
de antes em «Tabela» (sobrescritas por edifício/pavimento e comparação «+ Edifício»).

- Um cartão por assunto (`DefinicaoCriterio.grupo`); cada linha com nome, situação («Padrão x» ou «Alterado · padrão
  x», na unidade do campo), o controle e a marca ● (âmbar = alterado; clique volta ao padrão).
- Controles: sim/não e número «(1 sim, 0 não)» em chave; escolha de 2 a 4 opções que cabem em seletor segmentado,
  as demais em lista; lista com opções (bitolas) em pastilhas; número com unidade; texto conferido ao sair.
- O controle grava a sobrescrita de escopo escritório (valor do projeto); igual ao padrão apaga a sobrescrita.
  «+n» abre a tabela no critério quando há valores por edifício/pavimento.
- Busca «Buscar critério…» acima do menu, filtra cartões e tabela.
- Fluidez: 40 linhas na hora e o resto aos poucos (abrir com os 402 critérios: 0,4 s; montar tudo de uma vez: 1,5 s).
- Testes: `tests/test_criterios_cartoes_ab2.py`. Capturas: `docs/capturas/AB2-*.png`.
- Pendência anotada: rótulos do catálogo que citam kN («em kN/m») enquanto o campo mostra tf/m (AB.5).
