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

- Laje cruzada por viga (decisão do Eng. Rodrigo por cartão, 28/11): a L2, a L4 e a L6 da Cobertura do edifício-exemplo
  passam sobre a V20 invertida (D-510, hipótese 3), e no TQS só a parte acima dela virou laje. A ida agora divide essas
  lajes numa cópia do edifício pela regra do próprio Estructo (`dividir_pelas_vigas`, D-510): L7, L8 e L9 são as partes
  novas, e o modelo do usuário não muda.

- Cruzamentos de vigas (D-990, decisão por cartão): a ida leva os apoios escolhidos no Estructo e o script marca os
  nós no TQS; os cruzamentos em X sem escolha (no exemplo, V5 × V20 e V6 × V20 na Cobertura) saem como aviso.

**Pendências.** Confirmar pelo texto do gerenciador se o erro do FXEXTME na Cobertura vinha só da laje ou também da
V20 invertida. D-681: o Open + SaveAs do modelo padrão
copia também as pastas antigas dele (Fundacao, TERREO, SUPERIOR, PILAR).

### 29/11/2026: conferência «Trazer do TQS» com 72 diferenças

- O TQS renumerou os pilares na ordem de criação (P2..P17): `_ident` agora grava `renumerable = 0`.
- Pilar que muda de seção no Reservatório (P6, P7, P11) saía como pilar novo nascendo sem fundação; o trecho de cima
  agora nasce no de baixo (`COLUMNSTART_NASCEPIFU`, mesmo número; hipótese D-681 a confirmar na próxima rodada).
- Cargas na conferência com três casas (0,102 contra 0,10 do LDF). Falta saber se o TQS arredonda por dentro.
- DFS da V8 (5 no Estructo, 0 lido do TQS): o LDF tem DFS 5; leitura corrigida no #777 (T.4a).

### 29/11/2026: segunda montagem com a correção

- Com `renumerable = 0` nos dados atuais, os pilares saíram marcados «não renumerar» no TQS, mas ainda com o número
  errado (Reservatório: P8, P10, P14, P16 no lugar de P6, P7, P10, P11). O número agora também é gravado no pilar
  devolvido pelo `CreateColumn`.
- O trecho de cima do pilar deixa de ser lançado à parte: um pilar só, da primeira à última planta, com uma seção por
  trecho (`ColumnCreateSection`, `ColumnGetSection`, `ColumnSectionUpdateGeometry`). Hipótese D-681; o log da montagem
  mostra a última planta de cada seção para conferir.
- 3ª rodada: o TQS recusou `ColumnCreateSection(0, …)` («BASME_PILARES_SECPIL_CRIAR isec==0»). Pelo exemplo
  TSTMODEL2 do manual, a seção nova k usa isec = k e lastfloor = última planta do trecho de baixo.
- 4ª rodada: montagem completa e Reservatório processado; parou na Cobertura em «Cruzamento da viga V4 indefinido».
  No LDF a ponta da V20 saiu «B» (apoia), mas o mesmo nó na V4 ficou «N» (indefinido), não «cruzamento»: o script só
  marcava nós «cruzamento». Agora marca também os indefinidos, e o encontro em T (uma termina no meio da outra) vai sem
  precisar de escolha. Os X sem escolha (V5 × V20, V6 × V20) seguem pendentes pela D-990.
- 5ª rodada: P6, P7, P10 e P11 ficaram com seção constante até o Reservatório. A seção nova agora é criada com a
  última planta do próprio trecho, e a última planta das duas seções é gravada explicitamente (`sectionLastFloor`).
