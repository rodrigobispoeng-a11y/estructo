## 25/12/2026 — MET.11: casca elastoplástica em camadas para as ligações metálicas

- `estructo/mef/plasticidade.py`: aço de von Mises em estado plano de tensão com patamar quase plano (E/1000) e a casca da calculadora com a
  tensão integrada na espessura (D-3050).
- `estructo/mef/nao_linear.py`: a carga da combinação sobe em passos até o valor pedido ou até a deformação plástica chegar a 5 %. Devolve a
  parte da carga que a estrutura leva, deslocamentos, reações, tensões e deformação plástica nas duas faces. Barras, molas e apoios seguem
  elásticos. Parafuso, solda e contato entram como novas parcelas na MET.12.
- Testes (`tests/test_mef_plastica.py`), com oráculo independente: o ponto igual ao retorno radial em 3D com descarga (1e-6 MPa); momento ×
  curvatura exato da tira (2,5 %); placa circular apoiada no colapso de Hopkins e Wang, q·R²/mp = 6,51 (entre −3 % e +4 %); viga I em flexão
  pura no colapso Z·fy (até +4 %, o do patamar inclinado); abaixo do escoamento, igual à análise linear.
- Nada muda na calculadora nem no edifício: ainda não há tela.
- Tempo: viga de 1920 elementos até 5 % de deformação em cerca de 18 s na nuvem.
- Pendências: comparar com o CYPE Connect; MET.10 e MET.12.
