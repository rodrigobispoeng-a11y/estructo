## 26/12/2026 — MET.22b2: cruzamentos em X, treliça em K e contraventamento em tubo

Fecha o que a MET.22b tinha deixado de eixo a eixo ou sem detalhe nas pranchas da metálica.

- **Treliçado em K:** as diagonais se prendem no meio do montante, cortadas na face dele ou em chapa de nó. A diagonal muito deitada leva chapa também no banzo. D-3401.
- **Cruzamento do X:** nos contraventamentos, calço da espessura da chapa de nó e um parafuso, com o furo no comprimento de corte de cada barra; nas tesouras em X, uma diagonal de cada lado do plano,
  soldadas no cruzamento. D-3402.
- **Contraventamento em tubo:** o nó recebe nome «DET.», detalhe com o rasgo, a solda de obra e o ponto de trabalho, e linha no quadro.
- **Pranchas:** «Cruzamento do X» no quadro e no desenho dos nós; os números das posições das diagonais em X saem fora do cruzamento.
- **Corrigido:** na macro de chapa de nó, com barras dos dois lados do perfil, o deslocamento mandava as duas chapas para lados opostos.
- **Testes:** `tests/test_chapas_de_no_met22b.py`, com a diagonal do K, os furos do cruzamento e o vão do X conferidos à mão.
- **Capturas:** `docs/capturas/met22b2-*.png`, por `tools/bench/capturar_met22b.py` com `k`, `x` e `tubo`.

**Pendências:** suporte de terça (outra frente); mudar a escala de um detalhe numa folha já cheia não reorganiza a folha (ela avisa; gerar as folhas de novo resolve); dois tubos que se cruzam no mesmo plano; verificação da resistência das ligações típicas.
