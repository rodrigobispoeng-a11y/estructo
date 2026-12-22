## 20/12/2026 — JA.29: Seção oblíqua com as abas N, M, 1/r e ELS montadas só quando aparecem

Depois do JA.27, a 1ª abertura da Seção oblíqua no notebook (OBRA-7) ficava em ~0,7 s; no perfil, 0,1 s no pyqtgraph
do diagrama N, M, 1/r e 0,13 s no painel de serviço (ELS), duas abas que só calculam quando aparecem.

- `estructo_ui/janelas/secao_obliqua.py`: as abas 2 e 3 nascem como páginas vazias; `_montar_aba` monta o painel na
  1ª vez que a aba é escolhida (ligado antes das contas das abas; `atualizar_nm1r`/`atualizar_servico` também montam
  se precisarem). `diagrama` e `servico` ficam None até lá, como antes.
- `tools/bench/telas_iguais_janela.py`: inicia a pré-carga como o `app.py` e espera o fim. Sem ela, o pyqtgraph era
  importado na hora da 1ª curva e a largura do eixo das curvas Mx-My variava de rodada para rodada com o tempo do
  construtor (corrida da captura, não da tela).

Medidas (nuvem, xvfb 1920×1080, Mod-Padrao, `perfil_comando_janela.py` CLASSE=…JanelaSecaoObliqua, 3 processos novos
alternados main × novo): 1ª abertura 178/197/275 → 88/92/112 ms; construtor 150/167/232 → 65/69/80 ms. A 1ª troca para
a aba N, M, 1/r leva ~1,5 s nos dois (a conta do diagrama); a de ELS ~0,1 s nos dois.

Telas iguais (`telas_iguais_janela.py`, 3 rodadas de cada lado, 1920×1080 e 1366×768, abertura e as três abas):
iguais pixel a pixel, salvo o buffer não iniciado da vista 3D no xvfb (lixo de memória que também varia entre duas
rodadas da main). Testes da Seção oblíqua e das calculadoras (45) passam. Sem mudança de tela.

Pendência: remedir no notebook.
