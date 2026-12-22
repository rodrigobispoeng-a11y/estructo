## 14/12/2026 — EM.16 a EM.18 Desenhos da folha refeitos nos processos e folha mais leve

Continuação do EM.15, pedido do Eng. Rodrigo (14/12): cortar o tempo da emissão até as metas do cartão de 14/12
(OBRA-3 ≤ 10 s, OBRA-7 ≤ 45 s, no máximo 3 GB além da obra aberta).

Medida com a OBRA-7 gerada na main de hoje (141 folhas; nuvem, 4 processadores, xvfb, sem perfilador): 170 s na main,
85–94 s com o EM.15. O caminho crítico era o refazer das plantas de fôrmas na linha da tela (~50 s).

O que mudou:
- EM.16: `emitir(desenho_no_processo=)`: a tela passa `desenhos_da_folha.refeito` (a conta de
  `planta_para_folha` e `corte_para_folha`, agora no módulo `estructo_ui/principal/desenhos_da_folha.py`). Cada
  processo refaz a planta, o corte e as notas da folha que grava, confere os conflitos e os avisos depois e devolve as
  trocas, que a tela aplica numa ação só. O refazer da tela fica com o resto (`refazer(excluir)`).
  - O principal não monta os documentos das folhas que vão aos processos (`_leve`: o tipo lido do pendente).
  - Parado, o principal pega as últimas folhas da fila que nenhum processo começou (sem isso, 85 s).
  - No processo, a vista da planta é apagada na hora (sem laço de eventos o `deleteLater` não chegava).
  - Número de processos: `processos_trabalho.processos_da_emissao`, a meta de 3 GB com cada processo estimado em
    1,3 × a memória da janela.
- EM.17: `_bloco_da_vista` tira a XDATA das entidades antes do `Importer`, que a copiava (deepcopy) e descartava. O
  DXF da vista para a folha sai sem o JSON dos objetos (`exportar(guardar_objetos=False)`). Montagem da OBRA-3
  6,5 → 4,8 s.
- EM.18: o PDF lê cada cor uma vez e monta os «x y l» do caminho de uma vez; o texto do PDF é o mesmo.

Resultado:
- OBRA-7: 170 s → 70 s, com 2 processos pela meta de memória (+3,2 GB; com 3 processos, 62 s e +4,3 GB).
- OBRA-3: 10,5–10,9 s.
- Os 266 arquivos da OBRA-7 e os 66 da OBRA-3 são iguais aos da main: DXF entidade por entidade, PDF fora a data e o
  ID. Os avisos também são os mesmos.

Tentado e descartado: devolver a pendentes os documentos montados por folha no processo (86 s: remontava os mesmos).

Testes: `tests/test_emitir_desenhos_no_processo_em16.py`:
- planta refeita no processo igual ao refazer da tela;
- folha que passa a sobrepor trava igual;
- folha pega da fila pelo principal;
- sem processos, a conta fica com o refazer da tela;
- número de processos pela meta.

Pendências para os 45 s da OBRA-7:
- O tempo é de processador: a OBRA-7 soma ~220 s de trabalho, ~1,5 s por folha, com as plantas de fôrmas e o desenho
  do PDF (texto Romans em caminhos) à frente.
- Com mais núcleos (o notebook) cabem mais processos, até a meta de memória.
