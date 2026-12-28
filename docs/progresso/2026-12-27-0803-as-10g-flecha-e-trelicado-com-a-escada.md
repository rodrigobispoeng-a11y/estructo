## 27/12/2026 — AS.10g: flecha dos perfis e pilar treliçado inteiro com quem sobe na escada marinheiro

**O que mudou**
- A flecha das vigas, terças e longarinas repete cada combinação com o peso da escada e uma pessoa nela, em serviço (D-3815).
- Conta nova, «Movimento da face que segura a escada»: o quanto o perfil anda e gira onde a escada se prende, contra o limite da flecha. Vale também no pilar, medido entre os pontos que o seguram.
- O pilar treliçado inteiro conta com a escada, e o que a 2ª ordem dele cresce vai aos banzos, às diagonais e às travessas (D-3816).
- A solda do braço direto no perfil é verificada nos filetes que cabem na face plana (D-3817).
- Os três avisos correspondentes saíram da Central. Ficam os da barra emendada ou curva, do pilar com mais de um perfil no vão e do braço sem face plana.

**Efeito no galpão de teste:** a longarina Ue 200 × 75 × 25 × 2,65 com a escada na mesa, que já não passava à torção, também não passa no movimento, com até 2,4 vezes o limite. A W 200 × 26,6 fica em 0,22 e o
TQ 150 × 4,75, em 0,04. A solda do braço usa 20 % da resistência.

**Testes:** `tests/test_marinheiro_flecha_e_trelicado_as10g.py`, com as contas à mão no próprio arquivo.

**Revisão:** três revisões independentes. A primeira achou o pilar emendado medido por pedaço e o topo solto sem o balanço; a segunda, o pilar rotulado nas duas pontas com o limite do balanço. Os dois eram
contra a segurança e estão corrigidos, com teste.

**Pendências:** o deslocamento lateral do pórtico inteiro (H/300) segue sem verificação no programa. A peça em balanço que chega ao pilar e termina solta ainda conta como travamento na flambagem dele; no movimento da
face, não conta.
