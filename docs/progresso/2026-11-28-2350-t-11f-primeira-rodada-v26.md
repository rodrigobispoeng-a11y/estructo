## 28/11/2026 — T.11f primeira rodada na V26 (correções do MONTAR-NO-TQS)

**O que aconteceu.** O Eng. Rodrigo rodou o `MONTAR-NO-TQS.bat` com o `Edificio-exemplo-3D.estr` na V26.8.42. O
edifício `EST-EDIFÍCIO-EXEMPLO-3D` foi criado e salvo com as 5 plantas, pilares, vigas e lajes. O processamento global
parou no FXEXTME (extração gráfica de formas) da Cobertura (ERROS.TXT), e o script mesmo assim escreveu «Pronto».

**O que mudou.**
- O pacote TQS muda a pasta atual para a do último pavimento montado. O `tqs_edificio.json` (caminho relativo) e o
  `GERENCIADOR.DAT` foram parar em `Reservatório`. Agora o ida.json é resolvido antes de abrir o TQS e o
  processamento entra na raiz do edifício novo.
- `processar` devolve o texto do `ERROS.TXT` gravado na rodada; o script avisa, grava `processado: false` e sai com
  código 2, em vez de «Pronto».
- Testes: pasta atual trocada pelo TQS, GERENCIADOR na raiz, ERROS.TXT novo × antigo, aviso de processamento parado.

**Pendências.** Causa do erro da Cobertura (V20 com DFS −50 e h 60 cruza V4 a V7, de 40 cm, sem tocá-las; a laje
L2 do Estructo passa sobre a V20 e, no TQS, ficou só a parte acima dela). D-681: o Open + SaveAs do modelo padrão
copia também as pastas antigas dele (Fundacao, TERREO, SUPERIOR, PILAR).
