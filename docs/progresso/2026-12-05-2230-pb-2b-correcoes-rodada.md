## 05/12/2026 — PB.2b: correções da rodada PB.2 no TQS

Fila da ponte completa e sem perda (T.13). Rodada PB.2 no TQS V26.8.42 (notebook): sapatas e bloco de 4 estacas como
no Estructo; três achados, corrigidos aqui.

O que mudou:
- `tools/tqs_ponte/montar_no_tqs.py`: viga sem nome «V<n>» (VA1, VB1, V3A) vai com o próximo número livre da planta
  (`_numeros_livres`, depois do maior «V<n>») e o nome como título. Na rodada, a viga alavanca VA1 com número 0 parou
  a extração gráfica (FXEXTME) da planta da fundação.
- `estructo/tqs/ida.py`: bloco com estacas fora da malha retangular vai no formato 1 do TQS (triangular/poligonal,
  como a importação lê no LDF) com o espaçamento = a menor distância entre eixos nas duas direções. Na rodada, o
  triângulo de 3 estacas saiu em linha (formato 0, espaçamento 90 × 0). D-1117 atualizada.
- `tools/tqs_ponte/janelas.py` (novo): vigia que, durante a montagem e o lote, fecha só as CAIXAS DE MENSAGEM
  (MessageBox: «#32770» com o texto no controle 0xFFFF e só textos e botões) dos programas do TQS iniciados depois
  dela ou da própria API dentro do Python da ponte, e copia título e textos para `JANELAS-TQS.TXT` (raiz do edifício
  no lote; pasta da ida na montagem) e para a saída. Janela de progresso, diálogo com campos e um TQS aberto pelo
  usuário antes da rodada ficam intocados. Pedido do Eng. Rodrigo: nenhuma janela de erro nas rodadas em segundo
  plano. Só ctypes com as assinaturas declaradas, sem dependência nova; erro do Windows na varredura não derruba o
  lote. As chamadas reais ao Windows não têm teste aqui (só Windows); as regras de filtro têm.
- D-1116 com o resultado da rodada.
- Testes: `tests/test_tqs_ponte_pb2b.py` (numeração, vigia com janelas simuladas, lote dentro da vigia) e o teste do
  triângulo em `tests/test_tqs_ponte_fundacoes_pb2.py` (formato 1, 90 × 90).

Pendências: nova rodada no TQS (posição do triângulo no formato 1; VA1 numerada passa no FXEXTME; o texto das caixas
do FCARPIL/PESPLER diz qual arquivo falta, para corrigir a causa).

Revisor, 1ª rodada (reprovado) e correções: varredura final protegida e só com o fio parado; assinaturas ctypes
declaradas (HWND/HANDLE de 64 bits); filtro restrito a MessageBox de processos do lote; registro também na montagem.
