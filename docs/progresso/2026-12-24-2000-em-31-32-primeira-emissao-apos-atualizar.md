## 24/12/2026 — EM.31 e EM.32: 1ª emissão depois de atualizar o programa

Pedido: a 1ª emissão depois de uma atualização refaz todas as plantas (a marca do desenho leva a versão do programa) e
custava quase o dobro da repetida. Nenhuma prancha muda; a marca continua levando a versão, e nenhum desenho deixa de ser
conferido.

Onde ia o tempo (nuvem, OBRA-7, 14 plantas e 14 cortes): metade do desenhar era a tabela de consumo, que montava os sólidos
do edifício inteiro em cada planta.

O que mudou:

- EM.31, `desenho/emitir.py` e `desenho/folha.py`: os sólidos do edifício ficam no processo da emissão entre uma folha e
  outra (`memoria(estrutura=…)`); um comando que muda um elemento os esquece.
- EM.31, `modelo/enchimentos.py` e `geometria/solidos.py`: os sólidos pedem só a pegada de cada vazio, com o seno e o cosseno
  contados uma vez.
- EM.31, `desenho/planta_folha.py`: a assinatura contada ao conferir serve à troca do mesmo desenho.
- EM.32, `ProcessosProntos.adiantar`: com a janela «Emitir» aberta, os processos já refazem os desenhos cuja marca não é a de
  agora. Cada resultado fica na pasta temporária deles, com uma chave de tudo o que ele leu (marca do modelo, vista,
  documentos da folha, conta do refazer). A emissão usa só o de mesma chave; o resto ela refaz. Cancelar a janela apaga tudo.

Medidas (nuvem, 89 folhas sem as perspectivas, 3 processos, uma rodada cada, todas as plantas mudadas):

| 1ª emissão depois de atualizar | Antes | Depois |
|---|---|---|
| Janela aberta 20 s | 27,5 s | 16,4 s |
| Janela aberta 8 s | 26,8 s | 18,7 s |
| Janela aberta 3 s | 27,4 s | 24,6 s |
| Emissão repetida | 14,6 s | 13,8 s |

Pico de memória na 1ª emissão: 2,9 a 3,0 GB antes, 3,0 a 3,2 GB depois.

Iguais: 178 arquivos (DXF e PDF) em cada tempo de janela, os avisos, e os 28 desenhos refeitos, texto a texto.

Testes: `tests/test_adiantar_emissao_em32.py`.

Medir: `tools/bench/refazer_por_desenho.py` (desenho a desenho) e `medir_emissao_processos.py` com `JANELA=s`.

Pendências: medir no notebook.

Revisão independente: aprovada. Dela saíram a espera que acaba quando o resultado já está gravado, o nome e a escala do
documento na chave e o teste do processo morto no meio.
