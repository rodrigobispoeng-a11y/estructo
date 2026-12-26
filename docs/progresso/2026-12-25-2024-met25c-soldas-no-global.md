## 25/12/2026 — MET.25c: soldas no processamento global e enrijecedores

- O processamento global verifica as soldas lançadas junto com os perfis, numa leitura só do pórtico. A que não atende vira erro na Central de avisos (MET-04) e nas
  ocorrências; a que ficou sem conta vira aviso (MET-05). O relatório «Perfis de aço» ganha o quadro «Soldas».
- O enrijecedor na altura da mesa da viga recebe a força dela (D-3413); antes aparecia como «Sem esforço».
- **Corrigido:** o canto entre a mesa e a alma contava como cordão no enrijecedor sem chanfro, o que aumentava o comprimento da solda.

Testes: `tests/test_soldas_do_modelo_met25b.py`, com a força da mesa calculada à mão. Capturas: `tools/bench/capturar_met25b.py <pasta> global`.

AGUARDA VALIDAÇÃO: ok visual da Central e do quadro «Soldas» do relatório.

VALIDADO por Eng. Rodrigo em 26/12/2026: Central, relatório e aba «Soldas» aprovados.
