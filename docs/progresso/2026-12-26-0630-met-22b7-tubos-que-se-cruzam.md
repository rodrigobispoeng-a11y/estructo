## 26/12/2026 — MET.22b7: dois tubos que se cruzam no mesmo plano

- **Cruzamento:** no X de tubos, um passa inteiro e rasgado, com a chapa soldada nele de fábrica; o outro é interrompido e emendado nas pontas dela, com solda de obra. Antes saía num aviso, com as barras inteiras uma dentro da
  outra. Corte dos tubos, lista, 3D, IFC e prancha saem da mesma geometria. D-3407.
- **Verificação:** a emenda e o tubo rasgado entram no processamento global, com 45 kN pelo menos. No galpão da MET.21b o maior aproveitamento é 23 %, no rasgo.
- **Desenho:** o detalhe «Cruzamento do X» de tubos, com a vista ao longo do que passa. Os tubos redondos cortados tinham perdido os lados em todos os detalhes de ligação e nas vistas com corte: agora aparecem.
- **Testes:** `tests/test_tubos_que_se_cruzam_met22b7.py`, com a chapa e o rasgo conferidos à mão. Os testes do galpão de tubos contam agora os quatro cruzamentos; em `test_escala_do_detalhe_tela_met28b.py` os dois detalhes novos
  saem da folha antes da troca de escala, porque ela ficou cheia.
- **Capturas:** `docs/capturas/met22b7-1-cruzamento.png`, `met22b7-2-folha.png` e `met22b7-3-conjunto.png`, por `tools/bench/capturar_met22b.py <pasta> tubo`.

**Pendências:** ver o fim da D-3407; o corte dos tubos na folha dos conjuntos sai hachurado como barra maciça, sem a parede (já era assim); suporte de terça nas pranchas (D-3162), com a thread das terças.
