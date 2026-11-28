## 28/11/2026 19h30 UTC — T.6a: conferência contra a tabela de ferros do TQS

- `tqs/tabela_ferros.py`: lê as `<prancha>_TB.LST` do edifício do TQS (título por elemento, aço, posição, ø,
  quantidade, C unitário e total) e compara com as posições do detalhe do Estructo (`relacao_ferros.posicoes`):
  aço, bitola, quantidade e C com 1 cm de tolerância; posição a mais ou a menos é divergência.
- «Importar do TQS» guarda a tabela na armadura importada de cada elemento (`armadura_tqs["tabela"]`, lajes por
  «<planta> - ARMADURA POSITIVA/NEGATIVA»). «TQS › Conferir com o Estructo» mostra por elemento «Tabela de ferros
  do TQS: confere» ou as divergências; as sapatas entraram na conferência (pendência da revisão do T.5N3e).
- Achado no edifício real: o desenho da viga do TQS tem o número da viga (V201 → `<projeto>0201.DWG`), não a ordem do
  NOMVIG.DAT; nenhuma viga do Guilherme-Anna era lida. Agora 20 das 24 (V901–V904 = «PAR1..3» no NOMVIG, pendente).
- Conferido no Guilherme-Anna: 27/27 sapatas conferem com a tabela do TQS. As vigas não detalham ainda porque a grelha
  das plantas não monta (nó sem barra, nervuradas sem fôrma): fica para o T.1b.
- Testes: `tests/test_tqs_tabela_ferros.py` (5); 924 passaram em TQS, sapatas, importação e conferência.
