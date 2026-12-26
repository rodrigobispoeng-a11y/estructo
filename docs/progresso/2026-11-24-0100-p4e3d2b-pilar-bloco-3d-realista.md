## 24/11/2026 01h00 — P.4e3d2b: pilar e bloco no 3D com estribo realista (frente «Detalhe de armadura em 3D», fatia 2)

Continuação da fatia 1 (#586). O Eng. Rodrigo escolheu a opção A da D-551 (23/11/2026 20h31 de Cuiabá): onde a barra
engarrafada ou de encosto toca a de canto, o gancho abraça as duas e a ponta entra depois delas.

O que mudou:
- `estructo/colisao/realista.py`: `estribo_com_ganchos(local=..., abraco_ini=..., abraco_fim=...)`: defasagem local
  (no plano até 3r + rampa 1:6 antes do vértice do gancho do fim) e abraço (90° no canto + 45° depois da barra que
  encosta); `realista(livrar=True, contatos=...)` escolhe o canto do gancho pela verificação de interpenetração exata
  (`_ganchos_livres`), depois o abraço (`_abraco`), por último a defasagem para o outro lado.
- `estructo/colisao/colocacao.py`: pilar e bloco entram no ferro realista; pino do estribo do pilar = máx(mínimo da
  Tabela 9.2; ø da barra de canto); `do_documento(realista=False)` para os oráculos de posição do anel.
- Testes: oráculos à mão da defasagem local e do abraço (`test_armadura_3d_realista.py`); os testes de posição do
  pilar e do bloco reconhecem o estribo aberto (`_anel`); todos os casos de engarrafamento sem grave.
- Capturas: `docs/capturas/P.4e3d2b-*.png`.

Pendências: o bloco de 4 estacas do exemplo da captura tem os mesmos 90 C1 de antes (cintas e malhas, D-384, nada
novo do estribo realista). Próximo: P.4e3d2c (lajes e estaca).
