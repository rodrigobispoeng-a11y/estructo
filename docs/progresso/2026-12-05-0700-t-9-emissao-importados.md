## 05/12/2026 — T.9: emissão dos detalhes importados do TQS como os nativos

**O que mudou**
- `estructo/tqs/forma_importada.py` (novo): assinatura da fôrma (SHA-1 da geometria arredondada a 0,1 mm) de cada
  elemento com armadura do TQS (viga com os apoios, pilar com as plantas, bloco e sapata com os pilares que nascem
  neles, lajes por pavimento com as vigas), gravada na importação (`edificio_pasta.importar` → `registrar`). D-1015.
- `aplicacoes/detalhar.py`: detalhe importado com a fôrma alterada não é refeito; fica marcado ⚠ e vai em
  `Resultado.forma_tqs_alterada`. «Refazer pelo cálculo» mantém a marca enquanto a fôrma não for confirmada.
- Árvore (`arvore_detalhes`): a marca ⚠ aparece logo que a fôrma muda, antes do Detalhar.
- Tela: o Detalhar (e o passo de detalhamento do global) pergunta «Manter a armadura do TQS na fôrma nova?»
  (sim: grava a fôrma de agora, `confirmar`, com desfazer, e detalha de novo; não: fica ⚠, e o editor tem o «Liberar
  armadura do TQS»). O Emitir pede confirmação quando a folha tem detalhe importado de fôrma alterada; a emissão de
  domínio (MCP) avisa.
- Prancha: sem marca de origem. A primeira versão punha «(TQS)» no título da tabela geral e uma legenda sob o resumo;
  o Eng. Rodrigo recusou na revisão visual (05/12/2026 10h43 Cuiabá: «Não insira a marca TQS»). A origem fica no
  memorial.
- Memorial: pendência de origem (e de fôrma alterada) na memória do elemento e na conclusão; observação com a lista dos
  elementos importados (`memorias_do_edificio`, `memorial_pdf`).
- Puxar por pavimento, montagem automática, lista de emissão e revisões: o detalhe importado já é um documento do
  edifício como o nativo; os testes passam o caminho inteiro (puxar, relação, emitir com revisão).

**Revisão independente (revisor):** reprovada na 1ª rodada (detalhe novo e «Refazer pelo cálculo» punham a armadura do
TQS na fôrma nova sem confirmação; grupo de iguais só conferia o primeiro; furos, nível auxiliar, pilares da laje e
cobrimento fora da fôrma; nome da abertura marcava; confirmação das lajes em dois desfazer; sem comando da IA; legenda
sem a marca com «só resumo»). Tudo corrigido: detalhe novo fica pendente, refazer recusa, comando
`manter_armadura_tqs`, macro de desfazer, D-1015 atualizada.

**Testes:** `tests/test_tqs_emissao_t9.py` (24; 2ª rodada da revisão: grupo de iguais que se divide com parte pendente fica inteiro, marcado ⚠), oráculos à mão (1 mm marca, 0,01 mm e campos fora da fôrma não
marcam; o desenho do detalhe marcado é o de antes). Conferência no Guilherme-Anna (backup da nuvem, só leitura): 47
elementos importados com a fôrma gravada, 27 detalhes de fundação e pilares, nenhum marcado depois de detalhar, salvar
e abrir.

**Pendências:** D-1015 (lajes por pavimento; elementos importados antes da T.9 sem referência). T.10 [validação].
