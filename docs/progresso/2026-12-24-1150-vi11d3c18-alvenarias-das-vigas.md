## 24/12/2026 — VI.11d3c18: verificação «Alvenarias» das vigas

- **Defeito:** com a flecha diferida tirada da própria grelha (método do TQS, que é o padrão, e fluência pelo módulo efetivo), nenhuma viga
  tinha a verificação das alvenarias (ℓ/500 e 10 mm); saía o aviso «resultado de outro snapshot». A das lajes saía certa.
- **Causa:** a diferença entre o longo prazo e o peso próprio era lida como um resultado do snapshot do peso próprio.
- **O que mudou:** cada estado é lido no seu snapshot, com a parcela da carga no vão dele, e a diferença é feita entre as duas
  deformadas, nas mesmas estações (a parede em trecho cria estações que o peso próprio não tem). Lajes, visual e vibração não mudam.
- **Teste:** `test_flecha_alvenarias_vigas.py`, viga de 7 m sem fissura, à mão: alvenaria = visual − metade da imediata (razão 10/13 no método
  do TQS), a 1e-6. Só trocar a identificação do resultado, sem a parcela da carga no vão, reprova o teste. A parede
  partida em três trechos dá a flecha da carga corrida.
- **Efeito:** passam a aparecer linhas de vigas nessa verificação; uma viga pode não atender onde antes só havia o aviso.
- **Pendências:** nenhuma.
