## 23/12/2026 — N.5: união, diferença e interseção dos sólidos de volumetria

- BIM › Volumetria ganhou o grupo «Operações»: União, Diferença, Interseção e Separar. O resultado é um sólido só, que se
  move, gira, espelha, copia e escala como os outros; a operação pode ser trocada no painel.
- Domínio: `combinar_volumetria` e `separar_volumetria`, com desfazer, e as duas ferramentas na IA. Um composto pode entrar
  em outra operação. No IFC sai como malha fechada, com a operação no Pset.
- Kernel: manifold3d 4.0.0 (Apache-2.0), dependência nova em `requirements.txt` e `LICENCAS.md`; ADR-0020 e D-2710.
- Testes: `tests/test_volumetria_booleanas.py`, com volumes à mão, malha fechada, transformações contra os sólidos soltos,
  gravação, IFC lido de volta, IA e tela. Captura: `docs/capturas/N5-operacoes.png` (`tools/bench/capturar_n5.py`).
- Revisor independente: reprovou a 1ª rodada; corrigidos a caixa do 3D com partes soltas, o grupo da cópia, o Separar em
  enchimento de piscina, a falta do módulo e a prévia da IA. O volume conferiu com amostragem própria em 141 casos.
- Pendência: instalar o manifold3d no ambiente do notebook na próxima atualização da pasta local.
