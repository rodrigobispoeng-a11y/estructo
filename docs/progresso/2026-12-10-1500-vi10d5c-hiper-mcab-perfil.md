## 10/12/2026 — VI.10d5c Hiperestático, Mcab e perfil do cabo da OBRA-4 × TQS

- Item: VI.10d5c da comparação OBRA-4 (lajes protendidas PavPlus). D-1511..D-1516.
- O que mudou:
  - `estructo/tqs/rpu_dat.py`: vetores 38/39 (nervuras, mesa), `secao_t` e `mcab_por_metro`; P0/P∞ do bloco são da
    RPU inteira. Mcab fecha 8328/8328 valores (antes 45/127 RPUs).
  - `estructo/lajes/elevacao_rpu.py`: raspão de cubeta menor que 1 cm não é vazio (D-1513); o cabo desce nas
    nervuras, a capa sobre vazio não limita mais o cabo quando há nervura ou trecho maciço (`Secao.capas`, D-1514).
  - `docs/inventario/TQS-RPU-DAT.md`: diagramas 3..12 = (mín, máx) de M/b nas barras de laje; 11/12 = hiperestático.
- Conferências (privado/OBRA4/vi10d5c, fora do repo): v11/v12 × caso hiper da grelha ELU (mediana 0,011–0,034 tf·m/m
  nas plantas da mesma rodada); perfil gerado × TQS nas 127 RPUs: ponto baixo mediana 0,29 cm, |Δe| 1,5 cm por RPU.
- Testes: `tests/test_tqs_rpu_dat.py` (seção T e Mcab à mão), `tests/test_lajes_protendidas_secao_nervurada.py`.
- Pendências: ok visual do perfil (D-1514); D-1511 extração mín/máx M/b; D-1515 lajes 22/12 na importação; D-1516
  apoios do perfil (VI.10d5d).
