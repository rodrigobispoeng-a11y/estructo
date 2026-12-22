## 13/12/2026 — PC.1 Planta de cargas como a do TQS

Pedido do Eng. Rodrigo (13/12): «vamos reproduzir os casos de carga que o TQS dispõe e a forma de geração de tabela de
cargas (planta de cargas)» e «a tabela de cargas pode ser gerada na documentação e inserida como tabela desenhada na
prancha de locação».

Levantamento no TQS V26 (notebook, só leitura): ESPACIAL/PORLID2.DAT (estado do diálogo: casos com Sel e Fx..Mz,
majorador, módulo, sistema, planta de fundações, tabela global/por pilar, escala 50, opções da tabela global),
FOR0001.POR e CARRPOR.DAT (títulos e fatores das combinações, grupos ELU1/ELU2/FOGO/ELS/COMBFLU), PORLID.DXF (formato
da tabela), docs.tqs.com.br. Listas medidas: EST-OP-VA 86 casos, OBRA-1 62, OBRA-4 143. Entrega real da OBRA-1 (folha
002): tabela no alto da locação das estacas, ELU2 FZ/MX/MY MAX e MIN com Fz, Mx e My («6 séries»).

O que mudou:
- `estructo/fundacoes/planta_cargas.py` (sem Qt): a lista de casos com os nomes e a numeração do TQS, as combinações
  características (ELU ÷ γf), FOGO e COMBFLU, as cópias VTN, as envoltórias com os concomitantes; uma linha por bloco
  (o bloco de vários pilares somado no centro, envoltória pelo valor do bloco); majorador, módulo, sistema local;
  opções (`OpcoesPlantaCargas`) guardadas em `Edificio.planta_cargas` (só o que difere do padrão).
- `estructo/desenho/planta_cargas_desenho.py`: a tabela global desenhada no formato do PORLID (Elem 12 mm crescendo até
  caber o nome, 18 mm por componente, linhas de 4 mm, texto de 2 mm), blocos de três casos, «TABELA GERAL DE CARGAS» e
  «OBSERVAÇÕES IMPORTANTES»; documento de tipo `planta_cargas`.
- `gerar_folhas`: a tabela entra na prancha de locação (a das estacas, quando a obra tem estacas) no alto, junto das
  notas e ao lado da planta, ao gerar o detalhamento; `tabela_de_cargas_na_locacao` troca a tabela anterior no mesmo
  canto superior direito, numa ação só do desfazer.
- Tela: Documentação › Tabelas › «Planta de cargas» (ícone novo), diálogo como o do TQS (Nº/Título/Sel/Fx..Mz, clique
  no cabeçalho desliga a componente em todos, grupos «Valor das reações», «Elementos de desenho» e «Tabela global»;
  as opções ainda sem desenho ficam desligadas com a dica «próxima fatia»), botões grandes Reinicializar, Cancelar e
  Gerar tabela.

Testes: `tests/test_planta_cargas.py` (9; nomes e fatores do TQS, superposição e envoltórias à mão, bloco de dois
pilares somado no centro, sistema local, tabela de 174 mm como a da entrega, diálogo).

Dúvidas: D-2260 (FOGO/COMBFLU), D-2261 (1ª ordem), D-2262 (sem as favoráveis), D-2263 (linha por bloco), D-2264 (blocos
de três casos). Próximas: PC.2 a PC.5 em `docs/roadmap/33-pc.md`.
