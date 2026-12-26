## 05/12/2026 — IU.F13 estabilidade global pelo pórtico guardado

Monitoramento contínuo de travamentos (fila do HANDOFF «Interface fluida»). O relatório de estabilidade global
(`estabilidade.do_edificio`) gerava, carregava e transferia o pórtico de novo a cada abertura: 38,6 s no
edifício-modelo (4 núcleos na nuvem), dos quais a transferência das grelhas é a maior parte.

- `PorticoResolvido.transferido`: (pórtico carregado e transferido, antes das ações horizontais; texto do erro da
  transferência ou None). O global e o visualizador de esforços já guardam o pórtico (IU.F10), agora com ele.
- `execucao_global.portico_transferido`: o do pórtico guardado; sem ele, `portico_para_consulta` (grelhas nos
  processos de trabalho, PG.16) e fica guardado também para o visualizador. Erro ao montar: None, e a estabilidade
  refaz e dá a mensagem dela, como antes.
- `estabilidade.do_edificio(projeto, edificio, transferido=None)`: com ele, pula a geração e a transferência; o aviso
  de transferência que falhou é o mesmo texto.
- Medido no edifício-modelo: 38,6 s → 12,5 s com o pórtico guardado; relatório igual em pickle (bit a bit) e o
  pórtico guardado não muda. Sem pórtico guardado, 26 s do pórtico em processos + 13 s.
- Teste: `tests/test_estabilidade_portico_iuf13.py` (oráculo: o relatório como antes, no próprio teste).
- Fica na fila: os 12,5 s restantes (casos resolvidos de novo com o vento e o desaprumo; `com_hash` do snapshot).
