## 07/12/2026 — DT.5b Detalhe típico de reforço de furo retangular em viga

- Item: DT.5b da frente DET. TÍPICOS (fila da DT.5, PR #1112 aprovado pelo Eng. Rodrigo em 07/12/2026). Hipóteses em
  D-1380 (faixa D-1380..1389; próxima D-1381).
- O que mudou:
  - `estructo/desenho/tipico_furo_viga.py`: `Variante` (CIRCULAR, RETANGULAR, `VARIANTES`); o retangular desenha o
    furo L × hf com o X, a cadeia «lb | L | lb», «a | hf | a» no corte, n = ⌊L/15⌋ + 1 estribos curtos N3/N4 ao longo de L
    (`n_estribos_curtos`) e notas próprias. O circular sai idêntico ao aprovado (comparado pelo JSON do detalhe).
  - `tools/tipico_furo_viga.py`: põe as duas variantes na biblioteca padrão (troca as de mesmo nome, mantendo o id).
- Testes: `tests/test_tipico_furo_viga.py` (14; 7 novos): n de estribos curtos e medidas do F8 à mão, padrão dos
  típicos, N3/N4 na elevação, zero texto × linha/texto, circular intacto, biblioteca com as duas variantes.
- Biblioteca padrão em privado regerada (77 detalhes, 23,7 MB; anterior guardada como -DT5); a do PC só quando o
  Eng. Rodrigo pedir.
- Pendências: ok visual (capturas em det-tipicos/dt5b/, lado a lado com o F8 do V5); fila DT.5c típico paramétrico.
