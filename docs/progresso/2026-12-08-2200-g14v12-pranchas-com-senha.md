## 08/12/2026 — G14V.12 pranchas do viewer no site com a senha da obra; 3D aberto

- Pedido do Eng. Rodrigo (08/12 17h39 Cuiabá): só pessoas autorizadas veem as pranchas; «manter o 3D aberto».
  Decisão no cartão (17h44): senha por obra (o login por pessoa fica pronto no site para depois).
- «Gerar viewer» com «Pranchas só com a senha da obra» (padrão quando há a senha do site no computador): o HTML leva só
  o 3D; as folhas PDF da pasta vão uma a uma ao depósito privado do site (`publicar.publicar_pranchas`) com a senha da
  obra gerada pelo Estructo (10 letras sem 0/o/1/l/i), mantida nas próximas publicações no `.link` ao lado do viewer.
  O link e a senha vão para a área de transferência e aparecem numa caixa.
- Viewer: a aba «Pranchas» pede a senha ao site (`/v/<código>/entrar`), lista e abre as folhas; aberto do arquivo
  local, avisa que as pranchas ficam no site.
- Site: estructocalc-site#10 (hash scrypt, cookie só do viewer, troca de senha derruba quem entrou, 10 tentativas).
- Conferido com o site rodando local (memória no lugar do Supabase) no Chromium: 3D aberto, pede só a senha, «Senha
  incorreta.», com a senha certa lista e abre a folha, e continua entrando ao recarregar.
- Testes: tests/test_viewer_pranchas_login.py; no site, 6 testes novos em tests/test_viewer.py.
- Pendente: merge e deploy do site#10 (Eng. Rodrigo), depois conferir no site real.
