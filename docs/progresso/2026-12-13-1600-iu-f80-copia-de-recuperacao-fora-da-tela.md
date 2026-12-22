## 13/12/2026 — IU.F80 Cópia de recuperação montada fora da linha da tela

3º ranking de desempenho (13/12), item 8 (A.5): a cópia de recuperação da OBRA-7 parava a tela 0,84 s (P95 2,1 s), 70 %
no `asdict` dos documentos. Desde a preparação das folhas em segundo plano (EM.9) os 509 documentos ficam montados logo
depois de abrir, e a memória de textos da IU.F35/IU.F37 errava em todos eles.

O que mudou:
- `documentos_sob_demanda.lido_igual(doc)`: o documento montado guarda de que dicionário lido veio (referência fraca);
  com a mesma revisão de quando foi lido (nenhum comando mexeu), o texto gravado é o do dicionário lido, como se não
  tivesse sido montado. Vale para o `.estr` (`arquivo.texto_do_documento`) e para a cópia de recuperação.
- `estructo/modelo/dicionario_rapido.como_dicionario`: o `asdict` para JSON, com uma função gerada por classe e as
  listas de valores simples passadas como estão (esqueleto da OBRA-7 205 → 127 ms, texto igual).
- `estructo/modelo/json_em_pedacos.dumps`: o mesmo texto de `json.dumps` (bit a bit), escrito em pedaços de até 20 mil
  valores com `prioridade.ceder()` entre eles; no Python 3.13 o codificador em C faz o texto inteiro (com recuo) numa
  chamada só, segurando o GIL. Usado só nas linhas de baixa prioridade.
- Janela: `salvar_recuperacao` em segundo plano monta o texto na linha «copia-de-recuperacao-texto» (baixa
  prioridade), com a marca do modelo da IU.F43: mudou no meio → largado, tenta de novo depois. A gravação em disco também
  cede a vez (escritas de 1 MB, a conversão para UTF-8 de um pedaço grande segurava o GIL).

Medido (OBRA-7, nuvem, 509 documentos montados, 10 cópias pelo temporizador, P50/P95): chamada na linha da tela
788/1.820 → 28/37 ms; maior bloco da tela até a cópia gravada 788/1.820 → 144/198 ms; cópia gravada em 1,4 s (antes 1,2).
Salvar sem a janela 1.078 → 787 ms. Arquivo `.estr` e cópia iguais aos de antes (testes).

Testes: `tests/test_gravar_documentos_lidos_item8.py` (documento montado sem mudança grava o lido; com mudança grava o
novo; `.estr` e cópia iguais com e sem montar; cópia em segundo plano igual à de sempre; largada se o modelo muda),
`tests/test_json_em_pedacos_item8.py` (igual a `json.dumps` em casos sorteados, com pedaços de 3 valores).
Roteiros: privado/DESEMPENHO/abrir-gravar-item7-8/ (rec3.py, rec4.py).
