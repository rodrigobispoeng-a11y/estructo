## 28/11/2026 — U.15o (M.7) Memorial pela janela de Relatórios

- `relatorios_resultados.py`: o cabeçalho de cada grupo ganha «Memorial de cálculo do grupo» (`acao:memorial/<grupo>`);
  a página do pilar e a da viga, «Memorial de cálculo» (`acao:memorial/<grupo>/<id>`); a tabela das sapatas e dos
  blocos, «Memorial» ao lado do «3D».
- `aplicacoes/memorias.py`: `chave_do_grupo` (o grupo dos Relatórios pelo tipo do elemento), `memorias_do_grupo`
  (pilares, vigas, lajes, sapatas, blocos, muros, cortinas; com `elemento_id`, só o elemento) e
  `avisos_de_conferencia`: os grupos do memorial que o último processamento registrou sem o aceite da mesma assinatura
  (ou com o resultado mudado desde o aceite). O aviso vai para as pendências do memorial (R.1b: avisa, não bloqueia).
- `desenho/emitir.py`: `memorial_do_relatorio` (grupo ou elemento, fora da lista de emissão) e o memorial da seleção
  também com o aviso de conferência (`_gravar_memorial`, comum aos dois).
- Janela: a ação «memorial» pergunta onde gravar e gera o PDF com os processamentos da sessão.
- Testes: `test_memorial_m7_relatorios.py` (4: grupo e elemento, aviso sem aceite, com aceite e com resultado mudado,
  PDF e grupo sem resultado, links das páginas).
- Capturas: `/mnt/project-files/estructo/memorial/m7/`.
- Pendente (U.15p): guardar o resultado do processamento junto do projeto. Mexe no formato do projeto; recomendação:
  um arquivo de resultados ao lado do projeto, com a assinatura do modelo, lido só quando a assinatura confere.
